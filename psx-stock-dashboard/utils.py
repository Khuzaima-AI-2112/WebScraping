# utils.py — Shared helper utilities

"""
Common utilities used across the PSX Stock Intelligence Dashboard:
- Logging setup (console + file)
- Polite request delays
- Retry decorator with exponential backoff
- Market hours checker (PKT timezone)
- Number cleaning/parsing
"""

import logging
import time
import random
import re
import functools
from datetime import datetime, timezone, timedelta
from config import REQUEST_DELAY_MIN, REQUEST_DELAY_MAX, MARKET_OPEN_HOUR, MARKET_CLOSE_HOUR


# Pakistan Standard Time is UTC+5
PKT = timezone(timedelta(hours=5))


def setup_logger(name: str) -> logging.Logger:
    """
    Returns a configured logger for the given module name.
    Outputs to both console and psx_tracker.log file.

    Format: [2024-01-15 09:30:00] INFO scraper.py:42 — Fetching market data...
    """
    logger = logging.getLogger(name)

    # Avoid adding duplicate handlers if logger already configured
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)

    formatter = logging.Formatter(
        "[%(asctime)s] %(levelname)s %(filename)s:%(lineno)d — %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler — prints to terminal
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler — writes to psx_tracker.log
    file_handler = logging.FileHandler("psx_tracker.log", encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


def polite_delay():
    """Sleep a random amount between REQUEST_DELAY_MIN and REQUEST_DELAY_MAX seconds."""
    delay = random.uniform(REQUEST_DELAY_MIN, REQUEST_DELAY_MAX)
    time.sleep(delay)


def retry(max_attempts: int = 3, delay: float = 2.0, exceptions=(Exception,)):
    """
    Decorator: retries the wrapped function up to max_attempts times
    with exponential backoff. Logs a warning on each failure.
    Raises the last exception if all attempts fail.

    Usage:
        @retry(max_attempts=3, delay=2.0)
        def fetch_data(): ...
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_attempts:
                        wait_time = delay * (2 ** (attempt - 1))  # exponential backoff
                        logging.getLogger(func.__module__).warning(
                            f"{func.__name__} failed (attempt {attempt}/{max_attempts}): {e}. "
                            f"Retrying in {wait_time:.1f}s..."
                        )
                        time.sleep(wait_time)
                    else:
                        logging.getLogger(func.__module__).error(
                            f"{func.__name__} failed after {max_attempts} attempts: {e}"
                        )
            raise last_exception
        return wrapper
    return decorator


def is_market_open() -> bool:
    """
    Returns True if PSX market is currently open.
    Market hours: Monday-Friday, 9:00 AM - 3:30 PM PKT (UTC+5).
    """
    now_pkt = datetime.now(PKT)

    # Market is closed on weekends (Saturday=5, Sunday=6)
    if now_pkt.weekday() >= 5:
        return False

    # Check if current time is within trading hours
    market_open = now_pkt.replace(hour=MARKET_OPEN_HOUR, minute=0, second=0, microsecond=0)
    market_close = now_pkt.replace(hour=MARKET_CLOSE_HOUR, minute=30, second=0, microsecond=0)

    return market_open <= now_pkt <= market_close


def clean_number(value: str) -> float:
    """
    Convert messy string numbers to float.

    Handles formats like:
    - '1,234.56'  → 1234.56
    - '(45.2)'    → -45.2  (parentheses = negative in finance)
    - '-45.2'     → -45.2
    - '45.2%'     → 45.2
    - 'N/A', ''   → 0.0
    - None        → 0.0

    Returns 0.0 for any unparseable value.
    """
    if value is None:
        return 0.0

    value = str(value).strip()

    # Handle empty strings and common null indicators
    if not value or value.upper() in ("N/A", "NA", "-", "--", "NULL"):
        return 0.0

    # Handle parentheses notation: (45.2) → -45.2
    is_negative = False
    if value.startswith("(") and value.endswith(")"):
        is_negative = True
        value = value[1:-1]

    # Remove commas, percentage signs, and whitespace
    value = value.replace(",", "").replace("%", "").strip()

    # Handle explicit negative sign
    if value.startswith("-"):
        is_negative = True
        value = value[1:]

    try:
        result = float(value)
        return -result if is_negative else result
    except ValueError:
        # Try extracting just the numeric part as a last resort
        match = re.search(r"[\d.]+", value)
        if match:
            try:
                result = float(match.group())
                return -result if is_negative else result
            except ValueError:
                pass
        return 0.0
