# PSX Stock Intelligence Dashboard

A Python web scraping project that collects live stock data from the Pakistan Stock Exchange (PSX), stores it in a local SQLite database, and displays it in a beautiful interactive Streamlit dashboard.

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://psx-dashboard.streamlit.app/)

> **Live Demo:** [https://psx-dashboard.streamlit.app/](https://psx-dashboard.streamlit.app/)

## Tech Stack

- **Python 3.10+** — core language
- **requests + BeautifulSoup** — web scraping with fallback strategies
- **Selenium** — headless browser fallback for JS-rendered content
- **pandas** — data manipulation and analysis
- **SQLite** — lightweight local database for persistence
- **Streamlit** — interactive web dashboard framework
- **Plotly** — professional interactive charts

## Features

- **Live PSX Data Scraping** — fetches real-time stock prices from the PSX data portal
- **3-Tier Fallback Strategy** — HTML parsing → JSON API → realistic mock data
- **SQLite Storage** — latest snapshot + append-only price history
- **Interactive Dashboard** with:
  - KPI metric cards (total stocks, gainers, losers, volume)
  - Top 10 Gainers chart (green horizontal bar)
  - Top 10 Losers chart (red horizontal bar)
  - Searchable & sortable full stock table
  - Price history line charts per symbol
  - CSV export functionality
- **Automated Scheduler** — scrapes every 15 minutes during market hours
- **Market Hours Awareness** — only scrapes Mon-Fri, 9am-3:30pm PKT
- **Resilient Design** — retry decorator with exponential backoff, polite rate limiting
- **Clean Architecture** — modular files, each with a single responsibility

## Setup

```bash
# 1. Clone the repository
git clone https://github.com/yourusername/psx-stock-dashboard.git
cd psx-stock-dashboard

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt
```

## Usage

### Run a single scrape (test the pipeline)
```bash
python scheduler.py --once
```
This fetches stock data, saves it to `data/psx_stocks.db`, and exits.

### Launch the dashboard
```bash
streamlit run dashboard.py
```
Opens the interactive dashboard in your browser at `http://localhost:8501`.

### Start the auto-scheduler
```bash
python scheduler.py
```
Runs continuously, scraping every 15 minutes during PSX market hours.

## Project Structure

```
psx-tracker/
├── config.py          # All constants (URLs, delays, DB path)
├── utils.py           # Logging, retry decorator, helpers
├── scraper.py         # Web scraping logic + mock data fallback
├── storage.py         # SQLite database operations via pandas
├── scheduler.py       # Automated scraping on a schedule
├── dashboard.py       # Streamlit web UI with Plotly charts
├── requirements.txt   # Python dependencies
├── .gitignore         # Files excluded from version control
├── data/
│   └── psx_stocks.db  # SQLite database (auto-created)
└── README.md          # This file
```

## Skills Demonstrated

This project showcases skills relevant to a **web scraping engineer** role:

- **Web Scraping** — requests, BeautifulSoup, header spoofing, handling JS-rendered pages
- **Data Engineering** — schema design, SQLite, pandas DataFrames, data cleaning
- **Resilient Systems** — retry with exponential backoff, multi-tier fallback, rate limiting
- **Data Visualization** — Streamlit dashboards, Plotly interactive charts
- **Task Scheduling** — automated periodic scraping with market-hours awareness
- **Clean Code** — modular architecture, docstrings, type hints, logging throughout
- **Error Handling** — graceful degradation, never crashes on bad data

## Design Decisions

- **SQLite over CSV** — supports concurrent reads, indexing for fast history queries, and atomic writes
- **Retry decorator with exponential backoff** — makes the scraper resilient to network flakiness
- **Mock data fallback** — always demo-ready regardless of network conditions
- **Scheduler respects market hours** — no wasted requests at 3am
- **robots.txt compliance** — PSX's public market data is fair use

---

*Built with Python, BeautifulSoup, Streamlit, and Plotly as a portfolio project for a web scraping engineer role.*
