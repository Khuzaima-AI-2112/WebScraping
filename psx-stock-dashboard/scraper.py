# scraper.py — All web scraping logic

"""
Web scraper for Pakistan Stock Exchange (PSX) data.

Strategy:
1. First attempt: Direct requests to PSX data portal with BeautifulSoup
2. Second attempt: Look for XHR/JSON API endpoint in the page
3. Final fallback: Generate realistic mock data for demo purposes

The scraper returns a standardized DataFrame regardless of which method succeeds.
"""

import requests
from bs4 import BeautifulSoup
import pandas as pd
import random
from datetime import datetime
from config import PSX_MARKET_WATCH_URL, PSX_BASE_URL, HEADERS, REQUEST_TIMEOUT
from utils import setup_logger, polite_delay, retry, clean_number

logger = setup_logger(__name__)

# ── Data Schema ──────────────────────────────────────────────
# Every scrape returns a list of dicts with EXACTLY these keys:
STOCK_SCHEMA = {
    "symbol": str,          # e.g. "ENGRO"
    "company_name": str,    # e.g. "Engro Corporation"
    "current_price": float, # e.g. 285.50
    "change": float,        # e.g. +5.20 or -3.10
    "change_pct": float,    # e.g. +1.85 or -1.07
    "volume": int,          # e.g. 1234567
    "high": float,          # day high
    "low": float,           # day low
    "scraped_at": str,      # ISO datetime string
}


@retry(max_attempts=3)
def fetch_page(url: str) -> str:
    """
    Fetches a URL and returns HTML content.
    Uses realistic headers and respects rate limits.
    Raises on HTTP errors or timeouts.
    """
    polite_delay()
    logger.info(f"Fetching: {url}")
    response = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
    response.raise_for_status()
    logger.info(f"Response: {response.status_code} ({len(response.text):,} bytes)")
    return response.text


def parse_market_watch(html: str) -> list[dict]:
    """
    Parse HTML from PSX market watch page.
    Returns list of stock dicts matching STOCK_SCHEMA.

    PSX uses a DataTable to display market data. We try multiple
    selector strategies to find the stock table.
    """
    soup = BeautifulSoup(html, "lxml")
    stocks = []
    now = datetime.now().isoformat()

    # Strategy 1: Look for table with common PSX selectors
    table = (
        soup.find("table", {"id": "tbl"})
        or soup.find("table", class_=lambda c: c and "dataTable" in c)
        or soup.find("table", class_=lambda c: c and "table" in c)
        or soup.find("table")
    )

    if not table:
        logger.warning("No table found in HTML")
        return stocks

    # Parse table rows (skip header)
    rows = table.find_all("tr")
    for row in rows[1:]:  # skip header row
        cols = row.find_all("td")
        if len(cols) < 6:
            continue

        try:
            stock = {
                "symbol": cols[0].get_text(strip=True),
                "company_name": cols[1].get_text(strip=True) if len(cols) > 1 else cols[0].get_text(strip=True),
                "current_price": clean_number(cols[2].get_text(strip=True)) if len(cols) > 2 else 0.0,
                "change": clean_number(cols[3].get_text(strip=True)) if len(cols) > 3 else 0.0,
                "change_pct": clean_number(cols[4].get_text(strip=True)) if len(cols) > 4 else 0.0,
                "volume": int(clean_number(cols[5].get_text(strip=True))) if len(cols) > 5 else 0,
                "high": clean_number(cols[6].get_text(strip=True)) if len(cols) > 6 else 0.0,
                "low": clean_number(cols[7].get_text(strip=True)) if len(cols) > 7 else 0.0,
                "scraped_at": now,
            }
            # Only include rows with a valid symbol
            if stock["symbol"] and stock["symbol"] != "Symbol":
                stocks.append(stock)
        except (IndexError, ValueError) as e:
            logger.debug(f"Skipping row: {e}")
            continue

    logger.info(f"Parsed {len(stocks)} stocks from HTML table")
    return stocks


def try_json_api() -> list[dict] | None:
    """
    Many sites load table data via XHR/JSON. Try known PSX API patterns
    with JSON-specific headers.

    Returns parsed data if successful, None if not JSON.
    """
    json_headers = {**HEADERS, "Accept": "application/json", "X-Requested-With": "XMLHttpRequest"}
    now = datetime.now().isoformat()

    try:
        polite_delay()
        logger.info("Trying JSON API endpoint...")
        response = requests.get(
            PSX_MARKET_WATCH_URL,
            headers=json_headers,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()

        # Check if response is actually JSON
        data = response.json()

        # PSX API may return data in various structures
        if isinstance(data, list):
            records = data
        elif isinstance(data, dict):
            # Try common keys where data might be nested
            records = data.get("data", data.get("rows", data.get("stocks", [])))
        else:
            return None

        if not records:
            return None

        stocks = []
        for item in records:
            if isinstance(item, dict):
                stock = {
                    "symbol": item.get("symbol", item.get("SYMBOL", "")),
                    "company_name": item.get("company_name", item.get("COMPANY", item.get("name", ""))),
                    "current_price": clean_number(str(item.get("current", item.get("CURRENT", item.get("price", 0))))),
                    "change": clean_number(str(item.get("change", item.get("CHANGE", 0)))),
                    "change_pct": clean_number(str(item.get("change_pct", item.get("CHANGE_PCT", item.get("percent", 0))))),
                    "volume": int(clean_number(str(item.get("volume", item.get("VOLUME", 0))))),
                    "high": clean_number(str(item.get("high", item.get("HIGH", 0)))),
                    "low": clean_number(str(item.get("low", item.get("LOW", 0)))),
                    "scraped_at": now,
                }
                if stock["symbol"]:
                    stocks.append(stock)

        logger.info(f"JSON API returned {len(stocks)} stocks")
        return stocks if stocks else None

    except (requests.exceptions.JSONDecodeError, ValueError):
        logger.info("Response is not JSON — skipping JSON API approach")
        return None
    except requests.exceptions.RequestException as e:
        logger.warning(f"JSON API request failed: {e}")
        return None


def generate_mock_data() -> list[dict]:
    """
    Generate realistic mock PSX stock data for 30 major Pakistani stocks.
    Used as fallback when scraping fails — ensures the dashboard always works for demo.

    Uses real symbols, company names, and approximate base prices.
    Adds random daily changes between -5% and +5%.
    """
    # Real PSX stocks with approximate base prices (PKR)
    psx_stocks = [
        ("OGDC", "Oil & Gas Development Co.", 180),
        ("PPL", "Pakistan Petroleum Ltd.", 100),
        ("PSO", "Pakistan State Oil", 350),
        ("ENGRO", "Engro Corporation", 285),
        ("LUCK", "Lucky Cement", 900),
        ("HBL", "Habib Bank Limited", 145),
        ("MCB", "MCB Bank Limited", 195),
        ("UBL", "United Bank Limited", 175),
        ("NBP", "National Bank of Pakistan", 40),
        ("BAHL", "Bank AL Habib Limited", 65),
        ("HUBC", "Hub Power Company", 90),
        ("KAPCO", "Kot Addu Power Company", 35),
        ("FFC", "Fauji Fertilizer Company", 115),
        ("FATIMA", "Fatima Fertilizer Company", 35),
        ("EFERT", "Engro Fertilizers", 115),
        ("DGKC", "D.G. Khan Cement", 85),
        ("MLCF", "Maple Leaf Cement", 55),
        ("PIOC", "Pioneer Cement", 75),
        ("CHCC", "Cherat Cement", 185),
        ("ACPL", "Attock Cement", 265),
        ("SEARL", "Searle Company", 110),
        ("ABOT", "Abbott Laboratories", 850),
        ("GLAXO", "GlaxoSmithKline Pakistan", 145),
        ("SNGP", "Sui Northern Gas", 55),
        ("SSGC", "Sui Southern Gas", 20),
        ("HCAR", "Honda Atlas Cars", 325),
        ("INDU", "Indus Motor Company", 1650),
        ("PSMC", "Pak Suzuki Motor", 280),
        ("ATLH", "Atlas Honda", 380),
        ("TRG", "TRG Pakistan", 115),
    ]

    now = datetime.now().isoformat()
    stocks = []

    for symbol, name, base_price in psx_stocks:
        # Random daily change between -5% and +5%
        change_pct = round(random.uniform(-5.0, 5.0), 2)
        change = round(base_price * change_pct / 100, 2)
        current_price = round(base_price + change, 2)

        # Generate realistic high/low around current price
        day_range = base_price * random.uniform(0.01, 0.03)
        high = round(current_price + random.uniform(0, day_range), 2)
        low = round(current_price - random.uniform(0, day_range), 2)

        # Random volume between 100K and 10M
        volume = random.randint(100_000, 10_000_000)

        stocks.append({
            "symbol": symbol,
            "company_name": name,
            "current_price": current_price,
            "change": change,
            "change_pct": change_pct,
            "volume": volume,
            "high": high,
            "low": low,
            "scraped_at": now,
        })

    logger.info(f"Generated mock data for {len(stocks)} PSX stocks")
    return stocks


def scrape_psx() -> pd.DataFrame:
    """
    Main entry point for data collection. Tries all methods in order
    and returns a standardized DataFrame.

    Flow:
    1. Try fetching PSX market watch page + parsing HTML table
    2. If empty, try the JSON API endpoint
    3. If still empty, fall back to realistic mock data
    4. Convert to DataFrame, validate, and return
    """
    logger.info("Starting PSX data collection...")
    stocks = []
    is_mock = False

    # Attempt 1: HTML scraping
    try:
        html = fetch_page(PSX_MARKET_WATCH_URL)
        stocks = parse_market_watch(html)
    except Exception as e:
        logger.warning(f"HTML scraping failed: {e}")

    # Attempt 2: JSON API
    if not stocks:
        json_data = try_json_api()
        if json_data:
            stocks = json_data

    # Attempt 3: Mock data fallback
    if not stocks:
        logger.warning("All scraping methods failed — using mock data for demo")
        stocks = generate_mock_data()
        is_mock = True

    # Convert to DataFrame
    df = pd.DataFrame(stocks)

    # Add metadata flag for dashboard to detect mock data
    df["is_mock"] = is_mock

    logger.info(f"Collected {len(df)} stocks {'(mock data)' if is_mock else '(live data)'}")
    return df


def get_market_summary(df: pd.DataFrame) -> dict:
    """
    Compute summary statistics from scraped DataFrame.

    Returns dict with market overview metrics for the dashboard KPI cards.
    """
    if df.empty:
        return {
            "total_stocks": 0,
            "gainers": 0,
            "losers": 0,
            "unchanged": 0,
            "total_volume": 0,
            "avg_change_pct": 0.0,
            "top_gainer": {"symbol": "N/A", "change_pct": 0.0},
            "top_loser": {"symbol": "N/A", "change_pct": 0.0},
            "scraped_at": "N/A",
            "is_mock": True,
        }

    gainers = df[df["change_pct"] > 0]
    losers = df[df["change_pct"] < 0]
    unchanged = df[df["change_pct"] == 0]

    # Find top gainer and loser
    top_gainer_row = df.loc[df["change_pct"].idxmax()]
    top_loser_row = df.loc[df["change_pct"].idxmin()]

    return {
        "total_stocks": len(df),
        "gainers": len(gainers),
        "losers": len(losers),
        "unchanged": len(unchanged),
        "total_volume": int(df["volume"].sum()),
        "avg_change_pct": round(df["change_pct"].mean(), 2),
        "top_gainer": {
            "symbol": top_gainer_row["symbol"],
            "change_pct": round(top_gainer_row["change_pct"], 2),
        },
        "top_loser": {
            "symbol": top_loser_row["symbol"],
            "change_pct": round(top_loser_row["change_pct"], 2),
        },
        "scraped_at": df["scraped_at"].iloc[0] if "scraped_at" in df.columns else "N/A",
        "is_mock": bool(df["is_mock"].iloc[0]) if "is_mock" in df.columns else False,
    }
