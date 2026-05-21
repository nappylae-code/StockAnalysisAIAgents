import json
import feedparser
import requests

# Google News RSS — region variants
GOOGLE_NEWS_US = "https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
GOOGLE_NEWS_JP = "https://news.google.com/rss/search?q={query}&hl=ja&gl=JP&ceid=JP:ja"
GOOGLE_NEWS_CN = "https://news.google.com/rss/search?q={query}&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"

# Yahoo Finance RSS feeds
YAHOO_US_RSS = "https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US"
YAHOO_JP_RSS = "https://finance.yahoo.co.jp/rss/headline?code={code}"


def _detect_region(ticker: str) -> str:
    """Return 'jp', 'cn', 'fund', or 'us' based on ticker suffix."""
    ticker_upper = ticker.upper()
    if ticker_upper.endswith(".T"):
        return "jp"
    if ticker_upper.endswith(".SS") or ticker_upper.endswith(".SZ"):
        return "cn"
    if ticker_upper.endswith(".OF"):
        return "fund"
    return "us"


def _fetch_rss(url: str, max_items: int = 8) -> list[dict]:
    try:
        feed = feedparser.parse(url)
        return [
            {
                "title": e.get("title", ""),
                "summary": e.get("summary", "")[:300],
                "published": e.get("published", ""),
                "link": e.get("link", ""),
            }
            for e in feed.entries[:max_items]
        ]
    except Exception:
        return []


def _fetch_brave(query: str, api_key: str, max_items: int = 8) -> list[dict]:
    try:
        resp = requests.get(
            "https://api.search.brave.com/res/v1/news/search",
            headers={"Accept": "application/json", "X-Subscription-Token": api_key},
            params={"q": query, "count": max_items, "freshness": "pw"},
            timeout=10,
        )
        resp.raise_for_status()
        return [
            {
                "title": item.get("title", ""),
                "summary": item.get("description", "")[:300],
                "published": item.get("age", ""),
                "link": item.get("url", ""),
            }
            for item in resp.json().get("results", [])
        ]
    except Exception:
        return []


def _fetch_us(ticker: str, max_items: int) -> list[dict]:
    articles = _fetch_rss(YAHOO_US_RSS.format(ticker=ticker), max_items)
    if len(articles) < 5:
        query = f"{ticker}+stock+news"
        articles.extend(
            _fetch_rss(GOOGLE_NEWS_US.format(query=query), max_items - len(articles))
        )
    return articles


def _fetch_jp(ticker: str, max_items: int) -> list[dict]:
    # Yahoo Japan uses numeric code only (e.g. "7203" from "7203.T")
    code = ticker.split(".")[0]
    articles = _fetch_rss(YAHOO_JP_RSS.format(code=code), max_items)
    if len(articles) < 5:
        query = f"{code}+株価+ニュース"
        articles.extend(
            _fetch_rss(GOOGLE_NEWS_JP.format(query=query), max_items - len(articles))
        )
    # Also try English news for broader coverage
    if len(articles) < max_items:
        query_en = f"{code}+Japan+stock"
        articles.extend(
            _fetch_rss(GOOGLE_NEWS_US.format(query=query_en), max_items - len(articles))
        )
    return articles


def _fetch_cn(ticker: str, max_items: int) -> list[dict]:
    code = ticker.split(".")[0]
    query = f"{code}+股票+新闻"
    articles = _fetch_rss(GOOGLE_NEWS_CN.format(query=query), max_items)
    if len(articles) < 5:
        query_en = f"{ticker}+China+stock"
        articles.extend(
            _fetch_rss(GOOGLE_NEWS_US.format(query=query_en), max_items - len(articles))
        )
    return articles


def _fetch_fund(ticker: str, max_items: int) -> list[dict]:
    code = ticker.split(".")[0]
    # Search for fund name + news in Google News CN
    query = f"{code}+基金+净值"
    articles = _fetch_rss(GOOGLE_NEWS_CN.format(query=query), max_items)
    # Also search for fund market news (基金市场动态)
    if len(articles) < 5:
        query2 = f"{code}+公募基金"
        articles.extend(
            _fetch_rss(GOOGLE_NEWS_CN.format(query=query2), max_items - len(articles))
        )
    return articles


class NewsSearchTool:
    def __init__(self, brave_api_key: str = ""):
        self.brave_api_key = brave_api_key

    def run(self, ticker: str, max_items: int = 10) -> str:
        region = _detect_region(ticker)

        if region == "jp":
            articles = _fetch_jp(ticker, max_items)
        elif region == "cn":
            articles = _fetch_cn(ticker, max_items)
        elif region == "fund":
            articles = _fetch_fund(ticker, max_items)
        else:
            articles = _fetch_us(ticker, max_items)

        # Brave API as supplemental source if key is set
        if self.brave_api_key and len(articles) < max_items:
            query_map = {
                "jp": f"{ticker.split('.')[0]} 株価",
                "cn": f"{ticker.split('.')[0]} 股票",
                "fund": f"{ticker.split('.')[0]} 基金",
                "us": f"{ticker} stock",
            }
            articles.extend(
                _fetch_brave(query_map[region], self.brave_api_key, max_items - len(articles))
            )

        # Deduplicate by title
        seen, unique = set(), []
        for a in articles:
            if a["title"] not in seen:
                seen.add(a["title"])
                unique.append(a)

        return json.dumps(
            {
                "ticker": ticker,
                "region": region,
                "article_count": len(unique),
                "articles": unique[:max_items],
            },
            ensure_ascii=False,
            indent=2,
        )
