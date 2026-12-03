import yfinance as yf


INDICES = [
    ("S&P 500",  "^GSPC"),
    ("Dow Jones", "^DJI"),
    ("Nasdaq",   "^IXIC"),
]


def _fetch_ticker(symbol: str) -> dict | None:
    try:
        t = yf.Ticker(symbol)
        hist = t.history(period="2d")
        if len(hist) < 1:
            return None
        prev = hist.iloc[-1]
        close = prev["Close"]
        open_ = prev["Open"]
        change = close - open_
        pct = (change / open_) * 100
        return {"close": close, "change": change, "pct": pct}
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
