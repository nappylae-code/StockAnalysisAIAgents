import json
import os
import yfinance as yf
import pandas as pd


def _is_ashare(ticker: str) -> bool:
    return ticker.endswith(".SS") or ticker.endswith(".SZ")


def _is_fund(ticker: str) -> bool:
    return ticker.upper().endswith(".OF")


def _get_price_df(ticker: str, period: str) -> pd.DataFrame:
    if _is_fund(ticker):
        return _get_fund_nav_df(ticker)
    if _is_ashare(ticker):
        import akshare as ak
        code = ticker.split(".")[0]
        df = ak.stock_zh_a_hist(
            symbol=code,
            period="daily",
            start_date=pd.Timestamp.now().date() - pd.Timedelta(days=180),
            end_date=pd.Timestamp.now().date(),
            adjust="qfq",
        )
        df = df.rename(columns={
            "日期": "Date", "开盘": "Open", "收盘": "Close",
            "最高": "High", "最低": "Low", "成交量": "Volume",
        })
        df["Date"] = pd.to_datetime(df["Date"])
        df = df.set_index("Date").sort_index()
    else:
        t = yf.Ticker(ticker)
        df = t.history(period=period)[["Open", "High", "Low", "Close", "Volume"]]
    return df.dropna()


def _get_fund_nav_df(ticker: str) -> pd.DataFrame:
    """Convert fund NAV history into an OHLCV-like DataFrame for indicator calculation."""
    import akshare as ak
    code = ticker.split(".")[0]
    df = ak.fund_open_fund_info_em(fund=code, indicator="单位净值走势")
    df = df.rename(columns={"净值日期": "Date", "单位净值": "NAV"})
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.set_index("Date").sort_index()
    df["NAV"] = pd.to_numeric(df["NAV"], errors="coerce")
    df = df.dropna(subset=["NAV"])
    # Replicate NAV as OHLCV so indicator functions work unchanged
    df["Open"] = df["NAV"]
    df["High"] = df["NAV"]
    df["Low"] = df["NAV"]
    df["Close"] = df["NAV"]
    df["Volume"] = 0
    return df[["Open", "High", "Low", "Close", "Volume"]].tail(180)


def _rsi(close: pd.Series, period: int = 14) -> float:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, float("nan"))
    rsi = 100 - (100 / (1 + rs))
    return round(float(rsi.iloc[-1]), 4)


def _macd(close: pd.Series, fast=12, slow=26, signal=9) -> tuple[float, float, float]:
    ema_fast = close.ewm(span=fast, adjust=False).mean()
    ema_slow = close.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    return (
        round(float(macd_line.iloc[-1]), 4),
        round(float(signal_line.iloc[-1]), 4),
        round(float((macd_line - signal_line).iloc[-1]), 4),
    )


def _bbands(close: pd.Series, period: int = 20, std: float = 2.0) -> tuple[float, float, float]:
    mid = close.rolling(period).mean()
    std_dev = close.rolling(period).std()
    return (
        round(float((mid + std * std_dev).iloc[-1]), 4),
        round(float(mid.iloc[-1]), 4),
        round(float((mid - std * std_dev).iloc[-1]), 4),
    )


def _ema(close: pd.Series, period: int) -> float:
    return round(float(close.ewm(span=period, adjust=False).mean().iloc[-1]), 4)


def _interpret(rsi, macd, macd_signal, close, bb_upper, bb_lower, ema20, ema50):
    signals = []
    if rsi > 70:
        signals.append(f"RSI {rsi} — 超买区间，存在回调风险。")
    elif rsi < 30:
        signals.append(f"RSI {rsi} — 超卖区间，存在反弹机会。")
    else:
        signals.append(f"RSI {rsi} — 中性区间。")
    if macd > macd_signal:
        signals.append("MACD 在信号线上方 — 看多动能。")
    else:
        signals.append("MACD 在信号线下方 — 看空动能。")
    if close >= bb_upper:
        signals.append("价格触及布林带上轨 — 超买/突破观察。")
    elif close <= bb_lower:
        signals.append("价格触及布林带下轨 — 超卖/跌破观察。")
    else:
        signals.append("价格在布林带内 — 正常波动范围。")
    if ema20 > ema50:
        signals.append("EMA20 > EMA50 — 上升趋势结构完整。")
    else:
        signals.append("EMA20 < EMA50 — 下降趋势或整理阶段。")
    return signals


def _generate_chart(df: pd.DataFrame, ticker: str, output_path: str) -> str:
    try:
        import mplfinance as mpf

        chart_df = df.tail(60)[["Open", "High", "Low", "Close", "Volume"]].copy()
        ema20 = chart_df["Close"].ewm(span=20, adjust=False).mean()
        ema50 = chart_df["Close"].ewm(span=50, adjust=False).mean()
        add_plots = [
            mpf.make_addplot(ema20, color="orange", width=1.2, label="EMA20"),
            mpf.make_addplot(ema50, color="blue", width=1.2, label="EMA50"),
        ]

        # Funds: line chart (no OHLCV spread); Stocks: candle chart
        chart_type = "line" if _is_fund(ticker) else "candle"
        title = f"{ticker} — 近60日净值走势图" if _is_fund(ticker) else f"{ticker} — 近60日K线图"

        mpf.plot(
            chart_df,
            type=chart_type,
            style="charles",
            title=title,
            volume=False if _is_fund(ticker) else True,
            addplot=add_plots,
            savefig=dict(fname=output_path, dpi=120, bbox_inches="tight"),
            figsize=(12, 7),
        )
        return output_path
    except Exception as e:
        return f"chart_error: {e}"


class TechnicalAnalysisTool:
    def run(self, ticker: str, period: str = "6mo", output_dir: str = "") -> str:
        try:
            df = _get_price_df(ticker, period)
            if len(df) < 10:
                return json.dumps({"error": "历史数据不足，无法计算技术指标。", "ticker": ticker})

            close = df["Close"]
            close_val = round(float(close.iloc[-1]), 4)

            # Some indicators need more data; use what's available
            min_len = len(df)
            rsi = _rsi(close) if min_len >= 15 else None
            macd, macd_sig, macd_hist = _macd(close) if min_len >= 30 else (None, None, None)
            bb_upper, bb_mid, bb_lower = _bbands(close) if min_len >= 20 else (None, None, None)
            ema20 = _ema(close, min(20, min_len - 1))
            ema50 = _ema(close, min(50, min_len - 1)) if min_len >= 10 else None

            signals = []
            if all(v is not None for v in [rsi, macd, macd_sig, bb_upper, bb_lower, ema20, ema50]):
                signals = _interpret(rsi, macd, macd_sig, close_val, bb_upper, bb_lower, ema20, ema50)
            else:
                signals = [f"数据点数量（{min_len}条）不足以计算全部指标，以下为可用指标。"]

            # Generate K-line chart if output_dir is provided
            chart_path = ""
            if output_dir:
                os.makedirs(output_dir, exist_ok=True)
                safe_ticker = ticker.replace(".", "_")
                chart_file = os.path.join(output_dir, f"{safe_ticker}_chart.png")
                chart_path = _generate_chart(df, ticker, chart_file)

            result = {
                "ticker": ticker,
                "data_points": min_len,
                "latest_close": close_val,
                "indicators": {
                    "RSI_14": rsi,
                    "MACD": macd,
                    "MACD_signal": macd_sig,
                    "MACD_histogram": macd_hist,
                    "BB_upper": bb_upper,
                    "BB_mid": bb_mid,
                    "BB_lower": bb_lower,
                    "EMA_20": ema20,
                    "EMA_50": ema50,
                },
                "signals": signals,
                "chart_path": chart_path,
            }
            return json.dumps(result, default=str, ensure_ascii=False, indent=2)
        except Exception as e:
            return json.dumps({"error": str(e), "ticker": ticker})
