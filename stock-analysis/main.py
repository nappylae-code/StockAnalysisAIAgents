import sys
import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()


def _is_fund(ticker: str) -> bool:
    return ticker.upper().endswith(".OF")


def _is_japan(ticker: str) -> bool:
    return ticker.upper().endswith(".T")


def _report_title(ticker: str, entity_name: str, is_fund: bool) -> str:
    if is_fund:
        report_type = "基金分析报告"
    elif _is_japan(ticker):
        report_type = "股票分析报告（日本市场）"
    else:
        report_type = "股票分析报告"
    name_part = f" — {entity_name}" if entity_name else ""
    return f"# {report_type}{name_part}（{ticker}）"


def _holdings_table(holdings: list[dict]) -> str:
    if not holdings:
        return "_暂无持仓数据。_\n"
    lines = ["| 排名 | 股票代码 | 股票名称 | 占净值比例 | 今日涨跌幅 |"]
    lines.append("|:---:|:---:|---|:---:|:---:|")
    for h in holdings:
        change = h.get("change_pct")
        if change is None:
            change_str = "N/A"
        elif change > 0:
            change_str = f"**+{change}%**"
        elif change < 0:
            change_str = f"**{change}%**"
        else:
            change_str = f"{change}%"
        lines.append(
            f"| {h['rank']} | {h['stock_code']} | {h['stock_name']} "
            f"| {h['nav_ratio']}% | {change_str} |"
        )
    return "\n".join(lines) + "\n"


def main():
    if len(sys.argv) < 2:
        print("Usage: python main.py <TICKER>")
        print("Examples:")
        print("  python main.py AAPL          # 美股")
        print("  python main.py 7203.T        # 日本股票（东证）")
        print("  python main.py 600519.SS     # A股（上交所）")
        print("  python main.py 019318.OF     # 中国基金")
        sys.exit(1)

    ticker = sys.argv[1].upper()

    provider = os.getenv("LLM_PROVIDER", "openrouter").lower()
    if provider == "deepseek" and not os.getenv("DEEPSEEK_API_KEY"):
        print("Error: DEEPSEEK_API_KEY not set in .env")
        sys.exit(1)
    if provider == "openrouter" and not os.getenv("OPENROUTER_API_KEY"):
        print("Error: OPENROUTER_API_KEY not set in .env")
        sys.exit(1)

    print(f"\n{'='*60}")
    print(f"  分析目标：{ticker}")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"{'='*60}\n")

    from crew import run_stock_analysis

    result = run_stock_analysis(ticker)

    report = result["report"]
    headlines = result["headlines"]
    chart_path = result["chart_path"]
    entity_name = result["entity_name"]
    holdings = result["holdings"]
    is_fund = result["is_fund"]

    print(f"\n{'='*60}")
    print("  最终报告")
    print(f"{'='*60}\n")
    print(report)

    os.makedirs("reports", exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    filename = f"reports/{ticker}_{timestamp}.md"
    chart_rel = os.path.basename(chart_path) if chart_path and os.path.exists(chart_path) else ""

    with open(filename, "w", encoding="utf-8") as f:
        # Title with entity name and ticker
        f.write(_report_title(ticker, entity_name, is_fund) + "\n\n")
        f.write(f"**生成时间：** {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n")
        f.write("---\n\n")
        f.write(report)

        # Top 10 holdings table (funds only)
        if is_fund:
            f.write("\n\n---\n\n")
            f.write("## 前10大重仓股\n\n")
            f.write("> 持仓数据来源：东方财富（最新季报）\n\n")
            f.write(_holdings_table(holdings))

        # K-line / NAV chart
        f.write("\n\n---\n\n")
        chart_title = "净值走势图（近60日）" if is_fund else "K 线图（近60日）"
        f.write(f"## {chart_title}\n\n")
        if chart_rel:
            f.write(f"![{ticker} {chart_title}]({chart_rel})\n")
        else:
            f.write("_图表生成失败或数据不足。_\n")

        # Latest headlines
        f.write("\n\n---\n\n")
        f.write("## 最新新闻\n\n")
        if headlines:
            for i, article in enumerate(headlines, 1):
                title = article.get("title", "（无标题）")
                published = article.get("published", "")
                link = article.get("link", "")
                date_str = f" — {published}" if published else ""
                if link:
                    f.write(f"{i}. [{title}]({link}){date_str}\n")
                else:
                    f.write(f"{i}. {title}{date_str}\n")
        else:
            f.write("_未能获取最新新闻。_\n")

    print(f"\n报告已保存至：{filename}")
    if chart_rel:
        chart_type = "净值走势图" if is_fund else "K 线图"
        print(f"{chart_type}已保存至：reports/{chart_rel}")


if __name__ == "__main__":
    main()
