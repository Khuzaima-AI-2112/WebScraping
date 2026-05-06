# scheduler.py — Automated scraping scheduler

"""
Runs the PSX scraper automatically every 15 minutes during market hours.
Can be run standalone or as a one-shot command.

Usage:
    python scheduler.py          # runs forever, scrapes every 15 minutes
    python scheduler.py --once   # single scrape then exit
"""

import schedule
import time
import sys
from datetime import datetime
from scraper import scrape_psx
from storage import init_db, save_snapshot
from utils import setup_logger, is_market_open
from config import SCRAPE_INTERVAL_MINUTES

logger = setup_logger(__name__)


def scrape_and_save():
    """
    Single scrape + save cycle with full logging.
    Skips scraping if the PSX market is closed (weekends, outside 9am-3:30pm PKT).
    """
    logger.info(f"Scheduled scrape starting at {datetime.now().strftime('%H:%M:%S')}")

    if not is_market_open():
        logger.info("Market is closed. Skipping scrape (will still run for --once mode).")
        # For --once mode, we still scrape so the user can test the pipeline
        if "--once" not in sys.argv:
            return

    df = scrape_psx()
    if not df.empty:
        save_snapshot(df)
        logger.info(f"Saved {len(df)} stocks to database")
    else:
        logger.warning("Scrape returned empty data")


def main():
    """
    Entry point for the scheduler.
    Initializes the database, runs an immediate scrape,
    then schedules recurring scrapes every 15 minutes.
    """
    logger.info("=" * 60)
    logger.info("PSX Stock Intelligence — Scheduler Starting")
    logger.info("=" * 60)

    init_db()

    # Run one scrape immediately on startup
    scrape_and_save()

    # Exit if --once flag was passed (useful for testing)
    if "--once" in sys.argv:
        logger.info("--once flag detected. Single scrape complete. Exiting.")
        return

    # Schedule recurring scrapes
    schedule.every(SCRAPE_INTERVAL_MINUTES).minutes.do(scrape_and_save)

    logger.info(f"Scheduler running. Scraping every {SCRAPE_INTERVAL_MINUTES} minutes.")
    logger.info("Press Ctrl+C to stop.")

    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        logger.info("Scheduler stopped by user (Ctrl+C)")


if __name__ == "__main__":
    main()
