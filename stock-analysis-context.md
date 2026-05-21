# Stock Analysis Agent — Project Context

## Project Goal

Build a multi-agent stock analysis system in Python that:
1. Collects the latest news and sentiment around a given stock/fund ticker
2. Pulls historical price data, financial reports, or fund NAV data
3. Runs technical analysis (RSI, MACD, Bollinger Bands, EMA) with K-line / NAV chart output
4. Synthesizes everything into a Chinese-language Markdown report

---

## Supported Ticker Types

| Ticker Format | Market | Example |
|---|---|---|
| `AAPL` | US stocks | Apple |
| `7203.T` | Japan stocks (TSE) | Toyota |
| `600519.SS` | A-shares (Shanghai) | Moutai |
| `000858.SZ` | A-shares (Shenzhen) | Wuliangye |
| `019318.OF` | Chinese public funds (公募基金) | Huatianfu Guozheng 2000 |

---

## Tech Stack

| Component | Choice | Notes |
|---|---|---|
| Agent framework | Plain Python + LangChain | CrewAI dropped — incompatible with Python 3.14 |
| LLM | OpenRouter (configurable) | Default: `deepseek/deepseek-v4-flash` |
| LLM fallback | DeepSeek API | Set `LLM_PROVIDER=deepseek` in `.env` |
| US/JP stock data | yfinance | Also scrapes Yahoo Japan for JP small-caps |
| A-share / fund data | akshare | NAV history, holdings, spot prices |
| Fund metadata | Eastmoney scraping | Manager, type, AUM via `fundf10.eastmoney.com` |
| Technical indicators | Pure pandas | RSI, MACD, Bollinger Bands, EMA — no pandas-ta/numba |
| Chart generation | mplfinance | Candle chart (stocks), line chart (funds) |
| News | RSS feeds | Yahoo Finance, Google News (region auto-detected) |
| Language | Python 3.14.4 | Company Policy 56: must be ≥3.14 |

> **Why not CrewAI / pandas-ta?** Both depend on `numba`, which requires Python <3.14.
> Company policy requires Python ≥3.14. All indicators reimplemented in pure pandas.

---

## LLM Configuration (`.env`)

```dotenv
LLM_PROVIDER=openrouter          # or "deepseek"
OPENROUTER_API_KEY=sk-or-v1-...  # OpenRouter key
OPENROUTER_MODEL=deepseek/deepseek-v4-flash   # cheapest paid DeepSeek on OpenRouter
BRAVE_API_KEY=                   # optional, leave blank to use RSS
```

### LLM cost reference (OpenRouter)

| Model | Input | Output | Use case |
|---|---|---|---|
| `deepseek/deepseek-v4-flash` | $0.07/M | $0.28/M | Current default (paid) |
| `meta-llama/llama-3.3-70b-instruct:free` | free | free | Testing only (low quota) |

### DeepSeek direct API fallback

```dotenv
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=sk-...
```

---

## Project Structure

```
stock-analysis/
├── .env                        # API keys — NEVER commit
├── .gitignore                  # includes .env
├── requirements.txt
├── main.py                     # CLI entry point: python main.py <TICKER>
├── crew.py                     # Orchestrator — calls all 5 agents in sequence
├── agents/
│   ├── __init__.py
│   ├── news_agent.py           # Summarises news articles
│   ├── financial_agent.py      # Analyses financials or fund NAV data
│   ├── technical_agent.py      # Interprets technical indicators
│   ├── sentiment_agent.py      # Market sentiment from news
│   └── synthesis_agent.py      # Combines all 4 → final Markdown report
└── tools/
    ├── __init__.py
    ├── stock_data_tool.py      # yfinance + Yahoo Japan scraping supplement
    ├── fund_data_tool.py       # akshare fund NAV + Eastmoney metadata + holdings
    ├── news_search_tool.py     # RSS feeds, region-aware (JP/CN/US/fund)
    └── technical_tool.py       # Pure pandas indicators + mplfinance chart
```

Output directory (auto-created):
```
reports/
├── AAPL_20260521_1430.md       # Markdown report
└── AAPL_20260521_1430.png      # K-line chart (embedded in report)
```

---

## Agent Architecture

```
Input: Ticker (e.g. "019318.OF")
         |
    crew.py detects ticker type (_is_fund / region)
         |
   ______|_________________________________________
   |         |              |                     |
   v         v              v                     v
News      Financial/    Technical              (same news
Agent     Fund Agent    Agent                  data reused)
(RSS)     (akshare/     (pandas indicators       |
           yfinance)     + chart PNG)             v
   |         |              |               Sentiment Agent
   |_________|______________|___________________|
                         |
                         v
              Synthesis Agent
              Combines all 4 → Chinese Markdown report
                         |
                         v
              main.py writes .md file to reports/
```

---

## requirements.txt

```
langchain>=0.3.0
langchain-core>=0.3.0
langchain-openai>=0.2.0
yfinance>=0.2.50
akshare>=1.15.0
python-dotenv>=1.0.0
requests>=2.32.0
beautifulsoup4>=4.12.0
feedparser>=6.0.11
pandas>=2.2.0
mplfinance>=0.12.10b0
matplotlib>=3.9.0
```

---

## Report Output Format (Markdown)

### Stock report title
```
# 股票分析报告 — 股票名称（TICKER）
# 股票分析报告（日本市场） — 株式名（7203.T）
```

### Fund report title
```
# 基金分析报告 — 汇添富国证2000指数增强A（019318.OF）
```

### Fund report sections (执行摘要 example)
```markdown
## 执行摘要
- **基金代码**：019318.OF
- **基金名称**：汇添富国证2000指数增强A
- **分析日期**：2026-05-21
- **总体判断**：适合配置 / 中性观望 / 建议回避
- **置信度**：高 / 中 / 低
```

### Appended sections (main.py adds these after LLM report)
- **前10大重仓股** table (funds only) — rank, code, name, NAV ratio %, today's change %
- **K线图 / 净值走势图** PNG embed
- **最新新闻** top 5 headlines with links

---

## Key Implementation Details

### Fund name fetching (`tools/fund_data_tool.py`)

3-layer fallback to handle mismatches (e.g. `019318.OF` → "汇添富国证2000指数增强A"):

1. **Eastmoney search API** (most reliable — exact code match):
   `https://fundsuggest.eastmoney.com/FundSearch/api/FundSearchAPI.ashx?m=9&key={code}`
2. **Page title scraping**: `https://fund.eastmoney.com/{code}.html`
3. **JSONP fallback**: `http://fundgz.1234567.com.cn/js/{code}.js` (unreliable for newer codes)

> The JSONP API at `fundgz.1234567.com.cn` returns wrong names for codes issued after ~2022.
> Always prefer the search API (Method 1).

### Technical indicators (pure pandas, no pandas-ta)

- **RSI**: 14-period rolling gain/loss ratio
- **MACD**: EMA(12) − EMA(26), signal = EMA(9) of MACD
- **Bollinger Bands**: 20-period SMA ± 2σ
- **EMA**: 20-period and 50-period

### News region detection

```python
def _detect_region(ticker):
    if ticker.upper().endswith(".T"):   return "jp"
    if ticker.upper().endswith(".OF"):  return "fund"
    if re.search(r'\.(SS|SZ|BJ)$', ticker.upper()): return "cn"
    return "us"
```

### Fund vs stock routing in crew.py

```python
def _is_fund(ticker: str) -> bool:
    return ticker.upper().endswith(".OF")

financial_tool = FundDataTool() if is_fund_ticker else StockDataTool()
```

---

## CLI Usage

```powershell
cd C:\Users\li.h.li\Documents\Claude_workspace\StockAnalysis\stock-analysis
python main.py AAPL          # US stock
python main.py 7203.T        # Japan stock (TSE)
python main.py 600519.SS     # A-share (Shanghai)
python main.py 019318.OF     # Chinese public fund
```

---

## Known Issues / Workarounds

| Issue | Root Cause | Fix Applied |
|---|---|---|
| CrewAI / pandas-ta won't install | `numba` requires Python <3.14 | Replaced with plain LangChain + pure pandas |
| `deepseek/deepseek-r1:free` → 404 | Model deprecated on OpenRouter | Changed to `meta-llama/llama-3.3-70b-instruct:free` as free default |
| Wrong fund name for `019318.OF` | `fundgz.1234567.com.cn` JSONP maps wrong for new codes | Primary source changed to Eastmoney search API |
| Fund name missing in 执行摘要 | synthesis_agent didn't include 基金名称 field | `entity_name` param added; 基金名称 hardcoded in report structure |
| JP small-cap data missing | yfinance has limited coverage for smaller TSE stocks | Added Yahoo Japan Finance scraping supplement |

---

## Cost Summary (per analysis)

| Item | Cost |
|---|---|
| LLM — `deepseek/deepseek-v4-flash` | ~$0.001 |
| Stock/fund data (yfinance, akshare) | ¥0 |
| News (RSS feeds) | ¥0 |
| **Total** | **~¥0.01** |
