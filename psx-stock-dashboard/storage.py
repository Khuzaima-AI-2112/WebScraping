# storage.py — SQLite database operations

"""
Handles all data persistence using SQLite + pandas.

Two tables:
1. stock_data   — latest snapshot (overwritten each scrape)
2. stock_history — append-only history for price tracking over time
"""

import sqlite3
import os
import pandas as pd
from datetime import datetime, timedelta
from config import DB_PATH, TABLE_NAME, HISTORY_TABLE
from utils import setup_logger

logger = setup_logger(__name__)


def _get_connection() -> sqlite3.Connection:
    """Create and return a database connection."""
    return sqlite3.connect(DB_PATH)


def init_db():
    """
    Create database and tables if they don't exist.
    Also creates the data/ directory if missing.

    Tables:
    - stock_data:    latest market snapshot (replaced on each scrape)
    - stock_history: append-only log for tracking prices over time
    """
    # Ensure data directory exists
    db_dir = os.path.dirname(DB_PATH)
    if db_dir and not os.path.exists(db_dir):
        os.makedirs(db_dir, exist_ok=True)
        logger.info(f"Created database directory: {db_dir}")

    conn = _get_connection()
    cursor = conn.cursor()

    # Latest snapshot table — overwritten each scrape
    cursor.execute(f"""
        CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
            symbol TEXT,
            company_name TEXT,
            current_price REAL,
            change REAL,
            change_pct REAL,
            volume INTEGER,
            high REAL,
            low REAL,
            scraped_at TEXT
        )
    """)

    # Historical data table — append-only for price tracking
    cursor.execute(f"""
        CREATE TABLE IF NOT EXISTS {HISTORY_TABLE} (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT,
            current_price REAL,
            change_pct REAL,
            volume INTEGER,
            scraped_at TEXT
        )
    """)

    # Index for fast history queries by symbol and time
    cursor.execute(f"""
        CREATE INDEX IF NOT EXISTS idx_history_symbol_time
        ON {HISTORY_TABLE} (symbol, scraped_at)
    """)

    conn.commit()
    conn.close()
    logger.info("Database initialized successfully")


def save_snapshot(df: pd.DataFrame):
    """
    Save current scrape to stock_data (replaces all existing rows)
    and append the same data to stock_history for tracking.

    Args:
        df: DataFrame with stock data matching the STOCK_SCHEMA
    """
    if df.empty:
        logger.warning("Attempted to save empty DataFrame — skipping")
        return

    conn = _get_connection()

    # Replace the latest snapshot entirely
    df.to_sql(TABLE_NAME, conn, if_exists="replace", index=False)

    # Append key fields to history for price tracking
    history_cols = ["symbol", "current_price", "change_pct", "volume", "scraped_at"]
    history_df = df[history_cols].copy()
    history_df.to_sql(HISTORY_TABLE, conn, if_exists="append", index=False)

    conn.close()
    logger.info(f"Saved {len(df)} stocks to database (snapshot + history)")


def load_latest() -> pd.DataFrame:
    """
    Load the most recent snapshot from stock_data.
    Returns an empty DataFrame if no data exists.
    """
    try:
        conn = _get_connection()
        df = pd.read_sql(f"SELECT * FROM {TABLE_NAME}", conn)
        conn.close()
        return df
    except Exception as e:
        logger.warning(f"Could not load latest data: {e}")
        return pd.DataFrame()


def load_history(symbol: str = None, days: int = 7) -> pd.DataFrame:
    """
    Load price history from stock_history table.

    Args:
        symbol: Filter by stock symbol (e.g. 'ENGRO'). None = all stocks.
        days:   Limit to the last N days of data.

    Returns:
        DataFrame sorted by scraped_at ascending.
    """
    try:
        conn = _get_connection()
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()

        if symbol:
            query = (
                f"SELECT * FROM {HISTORY_TABLE} "
                f"WHERE symbol = ? AND scraped_at >= ? "
                f"ORDER BY scraped_at ASC"
            )
            df = pd.read_sql(query, conn, params=[symbol, cutoff])
        else:
            query = (
                f"SELECT * FROM {HISTORY_TABLE} "
                f"WHERE scraped_at >= ? "
                f"ORDER BY scraped_at ASC"
            )
            df = pd.read_sql(query, conn, params=[cutoff])

        conn.close()
        return df
    except Exception as e:
        logger.warning(f"Could not load history: {e}")
        return pd.DataFrame()


def get_db_stats() -> dict:
    """
    Return database statistics for the dashboard footer.

    Returns dict with:
    - total_snapshots: number of rows in stock_history
    - unique_stocks:   number of distinct symbols tracked
    - oldest_record:   earliest scraped_at timestamp
    - newest_record:   latest scraped_at timestamp
    - db_size_kb:      SQLite file size in kilobytes
    """
    stats = {
        "total_snapshots": 0,
        "unique_stocks": 0,
        "oldest_record": None,
        "newest_record": None,
        "db_size_kb": 0,
    }

    try:
        # File size
        if os.path.exists(DB_PATH):
            stats["db_size_kb"] = os.path.getsize(DB_PATH) / 1024

        conn = _get_connection()
        cursor = conn.cursor()

        # Total history rows
        cursor.execute(f"SELECT COUNT(*) FROM {HISTORY_TABLE}")
        stats["total_snapshots"] = cursor.fetchone()[0]

        # Unique stock symbols
        cursor.execute(f"SELECT COUNT(DISTINCT symbol) FROM {HISTORY_TABLE}")
        stats["unique_stocks"] = cursor.fetchone()[0]

        # Date range
        cursor.execute(f"SELECT MIN(scraped_at), MAX(scraped_at) FROM {HISTORY_TABLE}")
        row = cursor.fetchone()
        stats["oldest_record"] = row[0]
        stats["newest_record"] = row[1]

        conn.close()
    except Exception as e:
        logger.warning(f"Could not get DB stats: {e}")

    return stats
