# dashboard.py — Streamlit dashboard

"""
PSX Stock Intelligence Dashboard — interactive web UI.

Run with: streamlit run dashboard.py

Features:
- KPI metric cards (total stocks, gainers, losers, volume, last update)
- Top Gainers tab with green horizontal bar chart
- Top Losers tab with red horizontal bar chart
- All Stocks tab with search, sort, and CSV download
- Price History tab with line chart per symbol
"""

import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime
from scraper import scrape_psx, get_market_summary
from storage import init_db, save_snapshot, load_latest, load_history, get_db_stats
from utils import setup_logger

logger = setup_logger(__name__)

# ── Page configuration ───────────────────────────────────────
st.set_page_config(
    layout="wide",
    page_title="PSX Stock Intelligence Dashboard",
    page_icon="\U0001f1f5\U0001f1f0",
)

# ── Custom CSS ───────────────────────────────────────────────
st.markdown("""
<style>
    /* Subtle header bar with Pakistan green */
    .stApp > header {
        background-color: rgba(0, 100, 0, 0.05);
    }

    /* Metric card styling */
    div[data-testid="metric-container"] {
        background-color: rgba(255, 255, 255, 0.05);
        border: 1px solid rgba(128, 128, 128, 0.2);
        border-radius: 8px;
        padding: 12px 16px;
    }

    /* Positive delta = green */
    div[data-testid="metric-container"] [data-testid="stMetricDelta"] svg {
        stroke: #00c853;
    }

    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }

    /* Data table improvements */
    .stDataFrame {
        border-radius: 8px;
    }
</style>
""", unsafe_allow_html=True)


# ── Helper functions ─────────────────────────────────────────

def color_change(val):
    """Streamlit styler function: green for positive, red for negative values."""
    if isinstance(val, (int, float)):
        if val > 0:
            return "color: #00c853"
        elif val < 0:
            return "color: #d32f2f"
    return "color: inherit"


def highlight_rows(row):
    """Color entire row background based on change direction."""
    if row["change_pct"] > 0:
        return ["background-color: rgba(0,200,83,0.1)"] * len(row)
    elif row["change_pct"] < 0:
        return ["background-color: rgba(211,47,47,0.1)"] * len(row)
    return [""] * len(row)


def format_volume(vol) -> str:
    """Format volume: 1234567 -> '1.23M', 1234567890 -> '1.23B'."""
    try:
        vol = float(vol)
    except (TypeError, ValueError):
        return "0"

    if vol >= 1_000_000_000:
        return f"{vol / 1_000_000_000:.2f}B"
    elif vol >= 1_000_000:
        return f"{vol / 1_000_000:.2f}M"
    elif vol >= 1_000:
        return f"{vol / 1_000:.1f}K"
    return str(int(vol))


def time_ago(dt_str: str) -> str:
    """Convert ISO datetime string to '2 minutes ago' style string."""
    if not dt_str or dt_str == "N/A":
        return "Unknown"
    try:
        dt = datetime.fromisoformat(dt_str)
        diff = datetime.now() - dt
        seconds = int(diff.total_seconds())

        if seconds < 60:
            return f"{seconds} seconds ago"
        elif seconds < 3600:
            minutes = seconds // 60
            return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
        elif seconds < 86400:
            hours = seconds // 3600
            return f"{hours} hour{'s' if hours != 1 else ''} ago"
        else:
            days = seconds // 86400
            return f"{days} day{'s' if days != 1 else ''} ago"
    except (ValueError, TypeError):
        return "Unknown"


# ── Data loading ─────────────────────────────────────────────

@st.cache_data(ttl=60)
def load_data():
    """Load latest data from DB, or scrape fresh if DB is empty."""
    df = load_latest()
    if df.empty:
        df = scrape_psx()
        if not df.empty:
            save_snapshot(df)
    return df


def refresh_data():
    """Force a fresh scrape and save to database."""
    st.cache_data.clear()
    df = scrape_psx()
    if not df.empty:
        save_snapshot(df)
    return df


# ── Main Dashboard ───────────────────────────────────────────

def main():
    init_db()

    # ── Header row ────────────────────────────────────────────
    col_title, col_refresh = st.columns([5, 1])
    with col_title:
        st.title("\U0001f1f5\U0001f1f0 PSX Stock Intelligence Dashboard")
        st.caption("Pakistan Stock Exchange \u2014 Live Market Data")
    with col_refresh:
        st.write("")  # spacer
        st.write("")  # spacer
        if st.button("\U0001f504 Refresh Data", use_container_width=True):
            df = refresh_data()
        else:
            df = load_data()

    # Handle empty data
    if df.empty:
        st.error("No data available. Click 'Refresh Data' to scrape PSX.")
        return

    summary = get_market_summary(df)

    # ── Mock data notice ──────────────────────────────────────
    if summary.get("is_mock"):
        st.info(
            "\U0001f4cb **Demo Mode**: Showing realistic mock data. "
            "Live scraping will activate when PSX data portal is accessible."
        )

    # ── KPI Metrics Row ───────────────────────────────────────
    m1, m2, m3, m4, m5 = st.columns(5)

    with m1:
        st.metric("Total Stocks", summary["total_stocks"])
    with m2:
        st.metric(
            "Gainers \U0001f7e2",
            summary["gainers"],
            delta=f"{summary['gainers']} stocks up",
            delta_color="normal",
        )
    with m3:
        st.metric(
            "Losers \U0001f534",
            summary["losers"],
            delta=f"{summary['losers']} stocks down",
            delta_color="inverse",
        )
    with m4:
        st.metric("Total Volume", format_volume(summary["total_volume"]))
    with m5:
        st.metric("Last Updated", time_ago(summary["scraped_at"]))

    # ── Tabs ──────────────────────────────────────────────────
    tab1, tab2, tab3, tab4 = st.tabs([
        "\U0001f4c8 Top Gainers",
        "\U0001f4c9 Top Losers",
        "\U0001f4cb All Stocks",
        "\U0001f4ca Price History",
    ])

    # ── Tab 1: Top Gainers ────────────────────────────────────
    with tab1:
        top_gainers = df[df["change_pct"] > 0].nlargest(10, "change_pct")

        if top_gainers.empty:
            st.info("No gainers found in current data.")
        else:
            fig = px.bar(
                top_gainers,
                x="change_pct",
                y="symbol",
                orientation="h",
                color="change_pct",
                color_continuous_scale=["#ffffff", "#00c853"],
                title="Top 10 Gainers Today",
                labels={"change_pct": "% Change", "symbol": "Stock"},
                text="change_pct",
            )
            fig.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
            fig.update_layout(
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                yaxis={"categoryorder": "total ascending"},
                showlegend=False,
            )
            st.plotly_chart(fig, use_container_width=True)

            # Styled data table
            display_cols = ["symbol", "company_name", "current_price", "change", "change_pct", "volume"]
            styled = top_gainers[display_cols].style.applymap(
                color_change, subset=["change", "change_pct"]
            )
            st.dataframe(styled, use_container_width=True, hide_index=True)

    # ── Tab 2: Top Losers ─────────────────────────────────────
    with tab2:
        top_losers = df[df["change_pct"] < 0].nsmallest(10, "change_pct")

        if top_losers.empty:
            st.info("No losers found in current data.")
        else:
            fig = px.bar(
                top_losers,
                x="change_pct",
                y="symbol",
                orientation="h",
                color="change_pct",
                color_continuous_scale=["#d32f2f", "#ffffff"],
                title="Top 10 Losers Today",
                labels={"change_pct": "% Change", "symbol": "Stock"},
                text="change_pct",
            )
            fig.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
            fig.update_layout(
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                yaxis={"categoryorder": "total descending"},
                showlegend=False,
            )
            st.plotly_chart(fig, use_container_width=True)

            # Styled data table
            display_cols = ["symbol", "company_name", "current_price", "change", "change_pct", "volume"]
            styled = top_losers[display_cols].style.applymap(
                color_change, subset=["change", "change_pct"]
            )
            st.dataframe(styled, use_container_width=True, hide_index=True)

    # ── Tab 3: All Stocks ─────────────────────────────────────
    with tab3:
        # Search and sort controls
        col_search, col_sort = st.columns([3, 1])
        with col_search:
            search_query = st.text_input(
                "\U0001f50d Search by symbol or company name",
                placeholder="e.g. ENGRO, Habib Bank...",
            )
        with col_sort:
            sort_by = st.selectbox(
                "Sort by",
                ["Symbol", "Price", "Change %", "Volume", "High", "Low"],
            )

        # Filter data based on search
        filtered_df = df.copy()
        if search_query:
            mask = (
                filtered_df["symbol"].str.contains(search_query, case=False, na=False)
                | filtered_df["company_name"].str.contains(search_query, case=False, na=False)
            )
            filtered_df = filtered_df[mask]

        # Sort data
        sort_mapping = {
            "Symbol": ("symbol", True),
            "Price": ("current_price", False),
            "Change %": ("change_pct", False),
            "Volume": ("volume", False),
            "High": ("high", False),
            "Low": ("low", True),
        }
        sort_col, sort_asc = sort_mapping[sort_by]
        filtered_df = filtered_df.sort_values(sort_col, ascending=sort_asc)

        # Display count
        st.caption(f"Showing {len(filtered_df)} of {len(df)} stocks")

        # Styled data table with row highlighting
        display_cols = ["symbol", "company_name", "current_price", "change", "change_pct", "volume", "high", "low"]
        styled = filtered_df[display_cols].style.apply(
            highlight_rows, axis=1
        ).applymap(color_change, subset=["change", "change_pct"])
        st.dataframe(styled, use_container_width=True, hide_index=True)

        # CSV download button
        csv_data = filtered_df[display_cols].to_csv(index=False)
        st.download_button(
            label="\U0001f4e5 Download CSV",
            data=csv_data,
            file_name=f"psx_stocks_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
        )

    # ── Tab 4: Price History ──────────────────────────────────
    with tab4:
        # Symbol selector
        symbols = sorted(df["symbol"].unique().tolist())
        selected_symbol = st.selectbox("Select Stock Symbol", symbols)

        if selected_symbol:
            history_df = load_history(symbol=selected_symbol, days=7)

            if len(history_df) < 2:
                st.info(
                    f"Not enough history data for {selected_symbol} yet. "
                    f"Run the scheduler to collect more data points over time."
                )
                # Show single data point if available
                if not history_df.empty:
                    st.dataframe(history_df, use_container_width=True, hide_index=True)
            else:
                # Line chart of price over time
                fig = px.line(
                    history_df,
                    x="scraped_at",
                    y="current_price",
                    title=f"{selected_symbol} — Price History (Last 7 Days)",
                    labels={"scraped_at": "Time", "current_price": "Price (PKR)"},
                    markers=True,
                )
                fig.update_layout(
                    plot_bgcolor="rgba(0,0,0,0)",
                    paper_bgcolor="rgba(0,0,0,0)",
                    xaxis_title="Date/Time",
                    yaxis_title="Price (PKR)",
                )
                st.plotly_chart(fig, use_container_width=True)

                # History data table
                st.dataframe(history_df, use_container_width=True, hide_index=True)

    # ── Footer ────────────────────────────────────────────────
    db_stats = get_db_stats()
    st.divider()
    st.caption(
        f"\U0001f4e6 Database: {db_stats.get('db_size_kb', 0):.1f} KB | "
        f"\U0001f4c8 {db_stats.get('total_snapshots', 0):,} data points collected | "
        f"\U0001f552 Data updates every 15 minutes during market hours"
    )


if __name__ == "__main__":
    main()
