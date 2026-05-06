# config.py — All project constants

"""
Central configuration for the PSX Stock Intelligence Dashboard.
All URLs, headers, rate limits, database paths, and scheduling
parameters are defined here for easy maintenance.
"""

# ── PSX Data Portal URLs ─────────────────────────────────────
PSX_MARKET_WATCH_URL = "https://dps.psx.com.pk/market-watch"
PSX_BASE_URL = "https://dps.psx.com.pk"

# ── Realistic browser headers — always use these ─────────────
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Referer": "https://dps.psx.com.pk/",
}

# ── Rate limiting — be polite to the server ──────────────────
REQUEST_DELAY_MIN = 1.5   # seconds minimum between requests
REQUEST_DELAY_MAX = 3.5   # seconds maximum between requests
REQUEST_TIMEOUT = 15      # seconds before request times out
MAX_RETRIES = 3           # number of retry attempts

# ── Database configuration ───────────────────────────────────
DB_PATH = "data/psx_stocks.db"
TABLE_NAME = "stock_data"
HISTORY_TABLE = "stock_history"

# ── Scheduler settings ──────────────────────────────────────
SCRAPE_INTERVAL_MINUTES = 15

# ── Dashboard settings ───────────────────────────────────────
TOP_N = 10  # number of stocks shown in top gainers/losers charts

# ── PSX trading hours (PKT = UTC+5) ─────────────────────────
MARKET_OPEN_HOUR = 9     # 9:00 AM PKT
MARKET_CLOSE_HOUR = 15   # 3:30 PM PKT (close at 15:30)
