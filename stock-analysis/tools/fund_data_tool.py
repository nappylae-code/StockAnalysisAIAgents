import json
import re
import requests
from bs4 import BeautifulSoup
import pandas as pd

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Referer": "https://fund.eastmoney.com/",
    "Accept-Language": "zh-CN,zh;q=0.9",
}


def _strip_code(fund_ticker: str) -> str:
    return fund_ticker.split(".")[0]


# ── Fund name ──────────────────────────────────────────────────────────────────

def _get_fund_name(code: str) -> str:
    """Get fund name — tries three sources in order of reliability."""

    # Method 1: eastmoney fund search JSON API (most reliable, returns exact match by code)
    try:
        resp = requests.get(
            "https://fundsuggest.eastmoney.com/FundSearch/api/FundSearchAPI.ashx",
            params={"m": "9", "key": code},
            headers=HEADERS,
            timeout=10,
        )
        resp.encoding = "utf-8"
        # Response may be plain JSON or wrapped in a callback
        text = resp.text.strip()
        # Strip JSONP wrapper if present
        json_text = re.sub(r'^[^(]+\(', '', text).rstrip(');')
        data = json.loads(json_text)
        for item in data.get("Datas", []):
            if str(item.get("CODE", "")) == code:
                return item.get("NAME", "")
        # If no exact match, take first result if only one returned
        datas = data.get("Datas", [])
        if len(datas) == 1:
            return datas[0].get("NAME", "")
    except Exception:
        pass

    # Method 2: parse <title> from fund.eastmoney.com page
    # Title format: "基金名称(代码)-天天基金网"
    try:
        resp = requests.get(
            f"https://fund.eastmoney.com/{code}.html",
            headers=HEADERS,
            timeout=12,
        )
        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.text, "html.parser")
        title_tag = soup.find("title")
        if title_tag:
            raw = title_tag.get_text(strip=True)
            name = re.split(r'[-_]天天基金', raw)[0].strip()
            name = re.sub(r'\(\d+\)\s*$', '', name).strip()
            if name and name != raw:
                return name
    except Exception:
        pass

    # Method 3: fundgz JSONP (may mismatch for newer codes, last resort)
    try:
        resp = requests.get(
            f"http://fundgz.1234567.com.cn/js/{code}.js",
            headers=HEADERS,
            timeout=10,
        )
        resp.encoding = "utf-8"
        match = re.search(r'jsonpgz\((\{.*?\})\)', resp.text)
        if match:
            return json.loads(match.group(1)).get("name", "")
    except Exception:
        pass

    return ""


# ── Fund details (manager, type, AUM, etc.) ────────────────────────────────────

def _get_fund_details(code: str) -> dict:
    """Scrape fund manager and key details from eastmoney fund manager page."""
    info = {}

    # ── Manager page: fundf10.eastmoney.com/jjjl_{code}.html ──
    try:
        url = f"https://fundf10.eastmoney.com/jjjl_{code}.html"
        resp = requests.get(url, headers=HEADERS, timeout=12)
        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.text, "html.parser")

        # Manager names are in <a> tags within the manager table
        manager_links = soup.select("table.w782 a[href*='jjjl']")
        if manager_links:
            info["fund_manager"] = "、".join(
                a.get_text(strip=True) for a in manager_links[:3]
            )
    except Exception:
        pass

    # ── Overview page for type, AUM, inception date ──
    try:
        url2 = f"https://fundf10.eastmoney.com/jbgk_{code}.html"
        resp2 = requests.get(url2, headers=HEADERS, timeout=12)
        resp2.encoding = "utf-8"
        soup2 = BeautifulSoup(resp2.text, "html.parser")

        label_map = {
            "基金类型": "fund_type",
            "成立日期": "inception_date",
            "资产规模": "aum",
            "管理公司": "management_company",
            "跟踪标的": "benchmark_index",
            "业绩比较基准": "benchmark",
        }
        for li in soup2.find_all(["li", "tr", "dt"]):
            text = li.get_text(" ", strip=True)
            for cn, en in label_map.items():
                if cn in text and en not in info:
                    # Value is after the label, separated by space or next sibling
                    parts = text.split(cn, 1)
                    if len(parts) > 1:
                        val = parts[1].strip().lstrip("：:").strip()
                        if val and len(val) < 80:
                            info[en] = val
    except Exception:
        pass

    return info


# ── NAV history ────────────────────────────────────────────────────────────────

def _get_nav_history(code: str, days: int = 180) -> pd.DataFrame:
    import akshare as ak
    df = ak.fund_open_fund_info_em(fund=code, indicator="单位净值走势")
    df = df.rename(columns={"净值日期": "Date", "单位净值": "NAV", "日增长率": "DailyReturn"})
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.set_index("Date").sort_index()
    df["NAV"] = pd.to_numeric(df["NAV"], errors="coerce")
    df = df.dropna(subset=["NAV"])
    start = (pd.Timestamp.now() - pd.Timedelta(days=days)).strftime("%Y-%m-%d")
    return df[df.index >= start]


# ── Performance metrics ────────────────────────────────────────────────────────

def _compute_metrics(df: pd.DataFrame) -> dict:
    nav = df["NAV"]

    def _ret(n):
        return round((nav.iloc[-1] / nav.iloc[-n] - 1) * 100, 2) if len(nav) >= n else None

    roll_max = nav.cummax()
    daily_ret = nav.pct_change().dropna()
    rf = 0.02 / 252

    metrics = {
        "latest_nav": round(float(nav.iloc[-1]), 4),
        "nav_date": str(df.index[-1].date()),
        "return_1m": _ret(21),
        "return_3m": _ret(63),
        "return_6m": _ret(126),
        "return_1y": _ret(252) if len(nav) >= 252 else None,
        "max_drawdown": round(float(((nav - roll_max) / roll_max).min()) * 100, 2),
        "annualised_volatility": round(float(daily_ret.std() * (252 ** 0.5)) * 100, 2),
        "sharpe_ratio": (
            round(float((daily_ret - rf).mean() / daily_ret.std() * (252 ** 0.5)), 2)
            if daily_ret.std() > 0 else None
        ),
    }
    return metrics


# ── Top 10 holdings ────────────────────────────────────────────────────────────

def _get_top_holdings(code: str) -> list[dict]:
    import akshare as ak
    year = str(pd.Timestamp.now().year)
    df = None
    for y in [year, str(int(year) - 1)]:
        try:
            df = ak.fund_portfolio_hold_em(symbol=code, date=y)
            if df is not None and not df.empty:
                break
        except Exception:
            continue

    if df is None or df.empty:
        return []

    holdings = []
    for i, (_, row) in enumerate(df.head(10).iterrows(), 1):
        ratio_raw = str(row.get("占净值比例", "0")).replace("%", "").strip()
        try:
            ratio = float(ratio_raw)
        except ValueError:
            ratio = 0.0
        holdings.append({
            "rank": i,
            "stock_code": str(row.get("股票代码", "")),
            "stock_name": str(row.get("股票名称", "")),
            "nav_ratio": ratio,
            "change_pct": None,
        })
    return holdings


def _add_spot_changes(holdings: list[dict]) -> list[dict]:
    """Fetch today's price change for each holding via A-share spot data."""
    if not holdings:
        return holdings
    import akshare as ak
    try:
        spot = ak.stock_zh_a_spot_em()
        spot_dict = dict(zip(spot["代码"].astype(str), spot["涨跌幅"]))
        for h in holdings:
            code = h["stock_code"]
            if code in spot_dict:
                h["change_pct"] = round(float(spot_dict[code]), 2)
    except Exception:
        pass
    return holdings


# ── Main tool ──────────────────────────────────────────────────────────────────

class FundDataTool:
    def run(self, fund_ticker: str) -> str:
        code = _strip_code(fund_ticker)
        try:
            fund_name = _get_fund_name(code)
            details = _get_fund_details(code)
            if fund_name:
                details["fund_name"] = fund_name

            df = _get_nav_history(code)
            metrics = _compute_metrics(df)

            holdings = _get_top_holdings(code)
            holdings = _add_spot_changes(holdings)

            recent_nav = (
                {str(k.date()): v for k, v in df["NAV"].tail(10).round(4).items()}
                if not df.empty else {}
            )

            result = {
                "ticker": fund_ticker,
                "fund_code": code,
                **details,
                "performance_metrics": metrics,
                "recent_nav": recent_nav,
                "data_points": len(df),
                "top_holdings": holdings,
            }
            return json.dumps(result, default=str, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"error": str(e), "ticker": fund_ticker})
