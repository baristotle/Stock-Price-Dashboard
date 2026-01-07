import requests
import streamlit as st
import pandas as pd
from datetime import datetime, timezone
from io import StringIO

st.set_page_config(page_title="Stock Price Dashboard", layout="centered")
st.title("Stock Price Dashboard")

api_key = st.secrets.get("FINNHUB_API_KEY")
if not api_key:
    st.error("Missing FINNHUB_API_KEY in Streamlit secrets.")
    st.stop()

ticker = st.text_input("Enter a ticker (ex: AAPL)", "AAPL").strip().upper()

lookback_days = st.selectbox(
    "Chart range (daily)",
    options=[30, 90, 180, 365, 730],
    index=1,
    format_func=lambda x: f"Last {x} days",
)

show_ma10 = st.checkbox("Show 10-day moving average", value=True)
show_ma50 = st.checkbox("Show 50-day moving average", value=True)


def to_float(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def fetch_quote(symbol: str) -> dict:
    url = "https://finnhub.io/api/v1/quote"
    params = {"symbol": symbol, "token": api_key.strip()}
    r = requests.get(url, params=params, timeout=10)

    if r.status_code != 200:
        st.error(f"Finnhub quote error {r.status_code}: {r.text}")
        return {}

    return r.json()


def fetch_profile(symbol: str) -> dict:
    url = "https://finnhub.io/api/v1/stock/profile2"
    params = {"symbol": symbol, "token": api_key.strip()}
    r = requests.get(url, params=params, timeout=10)

    if r.status_code != 200:
        st.error(f"Finnhub profile error {r.status_code}: {r.text}")
        return {}

    return r.json()


def fetch_daily_stooq(symbol: str, lookback: int) -> pd.DataFrame:
    # Stooq uses tickers like aapl.us
    stooq_symbol = f"{symbol}.US".lower()
    url = f"https://stooq.com/q/d/l/?s={stooq_symbol}&i=d"
    r = requests.get(url, timeout=10)
    r.raise_for_status()

    df = pd.read_csv(StringIO(r.text))
    if df.empty or "Date" not in df.columns or "Close" not in df.columns:
        return pd.DataFrame()

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df = df.dropna(subset=["Date"]).sort_values("Date")

    cutoff = pd.Timestamp.now() - pd.Timedelta(days=lookback)
    df = df[df["Date"] >= cutoff]

    # Normalize columns we use
    df = df.rename(columns={"Date": "time", "Close": "close"})
    keep_cols = ["time", "close"]
    if "Volume" in df.columns:
        keep_cols.append("Volume")

    return df[keep_cols]


def fmt_market_cap(mcap_millions):
    # Finnhub returns marketCapitalization in millions (commonly)
    if mcap_millions is None:
        return "—"
    try:
        m = float(mcap_millions)
    except (TypeError, ValueError):
        return "—"

    dollars = m * 1_000_000
    # Format nicely
    if dollars >= 1_000_000_000_000:
        return f"${dollars/1_000_000_000_000:.2f}T"
    if dollars >= 1_000_000_000:
        return f"${dollars/1_000_000_000:.2f}B"
    if dollars >= 1_000_000:
        return f"${dollars/1_000_000:.2f}M"
    return f"${dollars:,.0f}"


if not ticker:
    st.stop()

# ----- Finnhub: quote + profile -----
quote = fetch_quote(ticker)
profile = fetch_profile(ticker)

if not quote:
    st.stop()

current = to_float(quote.get("c"))
open_price = to_float(quote.get("o"))
high = to_float(quote.get("h"))
low = to_float(quote.get("l"))
prev_close = to_float(quote.get("pc"))
ts = quote.get("t")

if current is None or prev_close is None:
    st.warning("No usable price returned for this ticker. Try another symbol.")
    st.write(quote)
    st.stop()

abs_change = current - prev_close
pct_change = (abs_change / prev_close) * 100 if prev_close else 0.0

last_updated = (
    datetime.fromtimestamp(int(ts), tz=timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
    if ts else "Unknown"
)

# ----- Stooq: daily chart data (+ volume) -----
try:
    daily_df = fetch_daily_stooq(ticker, lookback=lookback_days)
except Exception as e:
    daily_df = pd.DataFrame()
    st.warning(f"Could not load daily chart data: {e}")

# Latest daily volume (if available)
latest_vol = None
if not daily_df.empty and "Volume" in daily_df.columns:
    latest_vol = daily_df["Volume"].iloc[-1]

# ----- Header: Company / Profile -----
name = profile.get("name") if isinstance(profile, dict) else None
exchange = profile.get("exchange") if isinstance(profile, dict) else None
industry = profile.get("finnhubIndustry") if isinstance(profile, dict) else None
weburl = profile.get("weburl") if isinstance(profile, dict) else None
mcap = profile.get("marketCapitalization") if isinstance(profile, dict) else None

header = f"{ticker}"
if name:
    header = f"{ticker} — {name}"

st.subheader(header)

p1, p2, p3 = st.columns(3)
p1.metric("Market Cap", fmt_market_cap(mcap))
p2.metric("Exchange", exchange if exchange else "—")
p3.metric("Latest Daily Volume", f"{int(latest_vol):,}" if latest_vol is not None else "—")

if industry or weburl:
    meta_bits = []
    if industry:
        meta_bits.append(f"Industry: {industry}")
    if weburl:
        meta_bits.append(f"Website: {weburl}")
    st.caption(" | ".join(meta_bits))

st.divider()

# ----- Quote cards -----
st.subheader("Live Quote")

c1, c2, c3 = st.columns(3)
c1.metric("Current", f"${current:,.2f}", f"{pct_change:+.2f}%")
c2.metric("Day High", f"${high:,.2f}" if high is not None else "—")
c3.metric("Day Low", f"${low:,.2f}" if low is not None else "—")

c4, c5, c6 = st.columns(3)
c4.metric("Open", f"${open_price:,.2f}" if open_price is not None else "—")
c5.metric("Prev Close", f"${prev_close:,.2f}")
c6.metric("Abs Change", f"${abs_change:+,.2f}")

st.caption(f"Last updated: {last_updated}")

st.divider()

# ----- Chart + Moving Averages -----
st.subheader("Price Chart (Daily)")

if daily_df.empty:
    st.info("No daily chart data returned (chart source may not support this ticker).")
    st.stop()

chart = daily_df.copy()
chart = chart.sort_values("time")
chart["time"] = pd.to_datetime(chart["time"])
chart = chart.set_index("time")

chart_series = pd.DataFrame(index=chart.index)
chart_series["Close"] = chart["close"]

if show_ma10:
    chart_series["MA10"] = chart["close"].rolling(10).mean()

if show_ma50:
    chart_series["MA50"] = chart["close"].rolling(50).mean()

st.line_chart(chart_series)


