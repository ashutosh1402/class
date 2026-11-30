import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import timedelta

# 1. Page Config & Custom Executive Styling
st.set_page_config(
    page_title="Delhi Territory | Executive Sales Story",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    /* Clean card styling for KPIs and Narrative Callouts */
    div[data-testid="stMetric"] {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        padding: 15px 20px;
        border-radius: 10px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }
    .story-banner {
        background: linear-gradient(90deg, #1e3a8a 0%, #2563eb 100%);
        color: white;
        padding: 18px 24px;
        border-radius: 10px;
        margin-bottom: 20px;
        font-size: 1.05rem;
        line-height: 1.5;
    }
    .story-banner b {
        color: #fde047;
    }
</style>
""", unsafe_allow_html=True)

# 2. Live Google Sheet Connection
SHEET_ID = "YOUR_SHEET_ID"  # <-- Paste your Google Sheet ID here
DATA_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv"

@st.cache_data(ttl=60)
def load_sales_data():
    df = pd.read_csv(DATA_URL)
    df['Date'] = pd.to_datetime(df['Date'])
    return df

# Sidebar: Sync & Dynamic Combinations
st.sidebar.title("🎛️ Presentation Controls")
if st.sidebar.button("🔄 Sync Latest Daily Data", use_container_width=True):
    st.cache_data.clear()
    st.rerun()

try:
    df = load_sales_data()
except Exception:
    st.error("⚠️ Unable to read Google Sheet. Verify your SHEET_ID and ensure link sharing is set to 'Anyone with the link'.")
    st.stop()

st.sidebar.markdown("### Build Your View")
min_date, max_date = df['Date'].min().date(), df['Date'].max().date()

date_range = st.sidebar.date_input(
    "📅 Time Horizon",
    value=(max_date - timedelta(days=30), max_date),
    min_value=min_date,
    max_value=max_date
)

selected_zones = st.sidebar.multiselect(
    "📍 Delhi Sub-Zones",
    options=sorted(df['Delhi_Zone'].dropna().unique()),
    default=sorted(df['Delhi_Zone'].dropna().unique())
)

selected_reps = st.sidebar.multiselect(
    "👤 Sales Representatives",
    options=sorted(df['Sales_Rep'].dropna().unique()),
    default=sorted(df['Sales_Rep'].dropna().unique())
)

selected_categories = st.sidebar.multiselect(
    "📦 Product Categories",
    options=sorted(df['Category'].dropna().unique()),
    default=sorted(df['Category'].dropna().unique())
)

selected_channels = st.sidebar.multiselect(
    "🏪 Channels",
    options=sorted(df['Channel'].dropna().unique()),
    default=sorted(df['Channel'].dropna().unique())
)

# Apply Filters
if len(date_range) == 2:
    start_date, end_date = date_range
    mask = (
        (df['Date'].dt.date >= start_date) &
        (df['Date'].dt.date <= end_date) &
        (df['Delhi_Zone'].isin(selected_zones)) &
        (df['Sales_Rep'].isin(selected_reps)) &
        (df['Category'].isin(selected_categories)) &
        (df['Channel'].isin(selected_channels))
    )
    fdf = df[mask].copy()
else:
    fdf = df.copy()

# Header
st.title("Delhi Region — Sales Performance & Growth Story")
st.caption(f"Reporting Window: **{start_date.strftime('%d %b %Y')}** to **{end_date.strftime('%d %b %Y')}** • Live Feed Updated Daily")

if fdf.empty:
    st.warning("No sales data matches this combination. Try selecting more zones, reps, or dates in the sidebar.")
    st.stop()

# 3. Dynamic Storytelling Engine (Auto-generates insights for the ASM)
total_rev = fdf['Revenue'].sum()
total_target = fdf['Target'].sum()
achievement = (total_rev / total_target * 100) if total_target > 0 else 0
gap = total_rev - total_target

top_zone = fdf.groupby('Delhi_Zone')['Revenue'].sum().idxmax()
top_zone_rev = fdf.groupby('Delhi_Zone')['Revenue'].sum().max()
top_rep = f
