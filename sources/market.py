import pandas as pd
import yfinance as yf


INDICES = [
    ("S&P 500",  "^GSPC"),
    ("Dow Jones", "^DJI"),
    ("Nasdaq",   "^IXIC"),
]


def _fetch_ticker(symbol: str) -> dict | None:
    """Latest close plus % change vs the previous close and vs the close a week earlier."""
    try:
        hist = yf.Ticker(symbol).history(period="1mo")["Close"].dropna()
        if len(hist) < 2:
            return None
        close = hist.iloc[-1]
        prev = hist.iloc[-2]
        # Compare by calendar date so it works for both weekday-only stocks and 24/7 crypto.
        week_ago = hist[hist.index <= hist.index[-1] - pd.Timedelta(days=7)]
        week_pct = (close / week_ago.iloc[-1] - 1) * 100 if len(week_ago) else None
        return {"close": close, "pct": (close / prev - 1) * 100, "week_pct": week_pct}
    except Exception:
        return None


def fetch(config: dict) -> dict:
    results = {"indices": [], "watchlist": []}

    for name, symbol in INDICES:
        data = _fetch_ticker(symbol)
        if data:
            results["indices"].append({"name": name, "symbol": symbol, **data})

    for item in config.get("watchlist", []):
        symbol = item if isinstance(item, str) else item.get("symbol", "")
        label  = symbol if isinstance(item, str) else item.get("name", symbol)
        data = _fetch_ticker(symbol)
        if data:
            results["watchlist"].append({"name": label, "symbol": symbol, **data})

    return results
