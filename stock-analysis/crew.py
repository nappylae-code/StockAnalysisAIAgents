import os
import json
from langchain_openai import ChatOpenAI

from tools import StockDataTool, TechnicalAnalysisTool, NewsSearchTool, FundDataTool
from agents import (
    run_news_agent,
    run_financial_agent,
    run_technical_agent,
    run_sentiment_agent,
    run_synthesis_agent,
)


def _is_fund(ticker: str) -> bool:
    return ticker.upper().endswith(".OF")


def _build_llm() -> ChatOpenAI:
    provider = os.getenv("LLM_PROVIDER", "openrouter").lower()
    if provider == "deepseek":
        return ChatOpenAI(
            base_url="https://api.deepseek.com/v1",
            api_key=os.environ["DEEPSEEK_API_KEY"],
            model="deepseek-chat",
            temperature=0.3,
        )
    model = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free")
    return ChatOpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=os.environ["OPENROUTER_API_KEY"],
        model=model,
        temperature=0.3,
    )


def run_stock_analysis(ticker: str) -> dict:
    llm = _build_llm()
    brave_key = os.getenv("BRAVE_API_KEY", "")
    is_fund_ticker = _is_fund(ticker)

    news_tool = NewsSearchTool(brave_api_key=brave_key)
    financial_tool = FundDataTool() if is_fund_ticker else StockDataTool()
    technical_tool = TechnicalAnalysisTool()

    print(f"[1/5] 获取 {ticker} 相关新闻...")
    news_data = news_tool.run(ticker=ticker)
    news_analysis = run_news_agent(llm, ticker, news_data)

    print(f"[2/5] 获取 {ticker} {'净值与基金' if is_fund_ticker else '财务'}数据...")
    financial_data = (
        financial_tool.run(fund_ticker=ticker)
        if is_fund_ticker
        else financial_tool.run(ticker=ticker)
    )
    financial_analysis = run_financial_agent(llm, ticker, financial_data, is_fund=is_fund_ticker)

    print(f"[3/5] 计算 {ticker} 技术指标...")
    reports_dir = os.path.join(os.path.dirname(__file__), "reports")
    technical_data = technical_tool.run(ticker=ticker, output_dir=reports_dir)
    technical_analysis = run_technical_agent(llm, ticker, technical_data)

    print(f"[4/5] 分析 {ticker} 市场情绪...")
    sentiment_analysis = run_sentiment_agent(llm, ticker, news_data)

    label = "基金" if is_fund_ticker else "股票"
    entity_name = _extract_entity_name(financial_data, is_fund_ticker)

    print(f"[5/5] 综合生成{label}分析报告...")
    report = run_synthesis_agent(
        llm, ticker, news_analysis, financial_analysis,
        technical_analysis, sentiment_analysis,
        is_fund=is_fund_ticker,
        entity_name=entity_name,
    )

    return {
        "report": report,
        "headlines": _extract_headlines(news_data),
        "chart_path": _extract_chart_path(technical_data),
        "entity_name": entity_name,
        "holdings": _extract_holdings(financial_data) if is_fund_ticker else [],
        "is_fund": is_fund_ticker,
    }


def _extract_chart_path(technical_data: str) -> str:
    try:
        return json.loads(technical_data).get("chart_path", "")
    except Exception:
        return ""


def _extract_headlines(news_data: str, n: int = 5) -> list[dict]:
    try:
        return json.loads(news_data).get("articles", [])[:n]
    except Exception:
        return []


def _extract_entity_name(financial_data: str, is_fund: bool) -> str:
    try:
        data = json.loads(financial_data)
        if is_fund:
            return data.get("fund_name", "")
        return data.get("company_name", "")
    except Exception:
        return ""


def _extract_holdings(financial_data: str) -> list[dict]:
    try:
        return json.loads(financial_data).get("top_holdings", [])
    except Exception:
        return []
