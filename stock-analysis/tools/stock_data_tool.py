import json
import yfinance as yf
import pandas as pd
import requests
from bs4 import BeautifulSoup


def _is_ashare(ticker: str) -> bool:
    return ticker.endswith(".SS") or ticker.endswith(".SZ")


def _is_japan(ticker: str) -> bool:
    return ticker.upper().endswith(".T")


def _fetch_yahoo_japan(ticker: str) -> dict:
    """Scrape Yahoo Japan Finance for supplemental fundamental data."""
    code = ticker.split(".")[0]
    url = f"https://finance.yahoo.co.jp/quote/{code}"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "ja,en;q=0.9",
    }
    try:
        resp = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")

        data = {}

        # Company name from page title or h1
        title_tag = soup.find("h1")
        if title_tag:
            data["company_name"] = title_tag.get_text(strip=True)

        # Look for key-value pairs in definition lists and tables
        # Yahoo Japan Finance uses <dt>/<dd> pairs and various table structures
        label_map = {
            "現在値": "latest_price",
            "前日比": "price_change",
            "時価総額": "market_cap",
            "PER": "pe_ratio",
            "PBR": "pb_ratio",
            "EPS": "eps",
            "配当利回り": "dividend_yield",
            "発行済み株式数": "shares_outstanding",
            "売上高": "revenue",
            "営業利益": "operating_profit",
            "純利益": "net_profit",
            "ROE": "roe",
        }

        # Try <dt>/<dd> pairs
        for dt in soup.find_all("dt"):
            label = dt.get_text(strip=True)
            for jp_label, en_key in label_map.items():
                if jp_label in label:
                    dd = dt.find_next_sibling("dd")
                    if dd:
                        data[en_key] = dd.get_text(strip=True)
                    break

        # Try table rows as fallback
        for tr in soup.find_all("tr"):
            cells = tr.find_all(["th", "td"])
            if len(cells) >= 2:
                label = cells[0].get_text(strip=True)
                value = cells[1].get_text(strip=True)
                for jp_label, en_key in label_map.items():
                    if jp_label in label and en_key not in data:
                        data[en_key] = value
                        break

        data["source"] = "Yahoo Japan Finance"
        data["url"] = url
        return data

    except Exception as e:
        return {"yahoo_japan_error": str(e)}


def _fetch_yfinance(ticker: str, period: str) -> dict:
    t = yf.Ticker(ticker)
    hist = t.history(period=period)
    info = t.info

    price_summary = {}
    if not hist.empty:
        latest = hist.iloc[-1]
        price_summary = {
            "latest_close": round(float(latest["Close"]), 4),
            "latest_volume": int(latest["Volume"]),
            "period_high": round(float(hist["High"].max()), 4),
            "period_low": round(float(hist["Low"].min()), 4),
            "price_change_pct": round(
                (hist["Close"].iloc[-1] / hist["Close"].iloc[0] - 1) * 100, 2
            ),
        }

    financials = {
        "market_cap": info.get("marketCap"),
        "pe_ratio": info.get("trailingPE"),
        "eps": info.get("trailingEps"),
        "revenue": info.get("totalRevenue"),
        "profit_margin": info.get("profitMargins"),
        "debt_to_equity": info.get("debtToEquity"),
        "52w_high": info.get("fiftyTwoWeekHigh"),
        "52w_low": info.get("fiftyTwoWeekLow"),
        "analyst_rating": info.get("recommendationMean"),
    }

    result = {
        "ticker": ticker,
        "company_name": info.get("longName", ticker),
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "price_summary": price_summary,
        "financials": financials,
        "recent_prices": (
            hist["Close"].tail(10).round(4).to_dict() if not hist.empty else {}
        ),
    }

    # For Japanese stocks, supplement with Yahoo Japan data when yfinance is sparse
    if _is_japan(ticker):
        sparse = not price_summary or all(v is None for v in financials.values())
        if sparse:
            yj_data = _fetch_yahoo_japan(ticker)
            result["yahoo_japan_supplement"] = yj_data
        else:
            # Always add Yahoo Japan for richer local data
            yj_data = _fetch_yahoo_japan(ticker)
            if yj_data and "yahoo_japan_error" not in yj_data:
                result["yahoo_japan_supplement"] = yj_data

    return result


def _fetch_akshare(ticker: str, period: str) -> dict:
    try:
        import akshare as ak

        code = ticker.split(".")[0]
        hist = ak.stock_zh_a_hist(
            symbol=code,
            period="daily",
            start_date=pd.Timestamp.now().date() - pd.Timedelta(days=90),
            end_date=pd.Timestamp.now().date(),
            adjust="qfq",
        )

        price_summary = {}
        if not hist.empty:
            hist = hist.sort_values("日期")
            price_summary = {
                "latest_close": round(float(hist["收盘"].iloc[-1]), 4),
                "latest_volume": int(hist["成交量"].iloc[-1]),
                "period_high": round(float(hist["最高"].max()), 4),
                "period_low": round(float(hist["最低"].min()), 4),
                "price_change_pct": round(
                    (hist["收盘"].iloc[-1] / hist["收盘"].iloc[0] - 1) * 100, 2
                ),
            }

        return {
            "ticker": ticker,
            "company_name": ticker,
            "price_summary": price_summary,
            "recent_prices": (
                hist.set_index("日期")["收盘"].tail(10).round(4).to_dict()
                if not hist.empty
                else {}
            ),
            "financials": {},
        }

    except Exception as e:
        return {"ticker": ticker, "error": str(e)}


class StockDataTool:
    def run(self, ticker: str, period: str = "3mo") -> str:
        try:
            if _is_ashare(ticker):
                result = _fetch_akshare(ticker, period)
            else:
                result = _fetch_yfinance(ticker, period)
            return json.dumps(result, default=str, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"error": str(e), "ticker": ticker})
