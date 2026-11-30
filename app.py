import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import re

# 1. Page Configuration
st.set_page_config(
    page_title="Maruti Suzuki Delhi | ASM Command Center",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Executive Styling
st.markdown("""
<style>
    div[data-testid="stMetric"] {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        padding: 14px 18px;
        border-radius: 10px;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }
    .story-banner {
        background: linear-gradient(90deg, #0f172a 0%, #1d4ed8 100%);
        color: white;
        padding: 18px 24px;
        border-radius: 10px;
        margin-bottom: 20px;
        font-size: 1.03rem;
        line-height: 1.55;
    }
    .story-banner b { color: #fde047; }
</style>
""", unsafe_allow_html=True)

# 2. Data Connection (Live Google Sheet OR Excel File)
SHEET_ID = ""  # <-- Paste Google Sheet ID here for live cloud sync, or leave blank for Excel

@st.cache_data(ttl=60)
def load_data():
    if SHEET_ID.strip():
        url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv"
        df = pd.read_csv(url)
    else:
        df = pd.read_excel("Maruti Suzuki Delhi Dealership Sales (Sample).xlsx", sheet_name="Daily Sales")

    df['Date'] = pd.to_datetime(df['Date'])
    df['Revenue (Cr)'] = df['Revenue (INR)'] / 1e7
    df['Day_Type'] = df['Date'].dt.dayofweek.apply(lambda x: 'Weekend' if x >= 5 else 'Weekday')
    df['Month'] = df['Date'].dt.strftime('%B %Y')
    return df

# Sidebar Controls
st.sidebar.title("🚗 Delhi ASM Controls")
if st.sidebar.button("🔄 Sync Latest Daily Data", use_container_width=True):
    st.cache_data.clear()
    st.rerun()

uploaded = st.sidebar.file_uploader("Or Drop Updated Excel/CSV", type=["xlsx", "csv"])
if uploaded is not None:
    df = pd.read_csv(uploaded) if uploaded.name.endswith(".csv") else pd.read_excel(uploaded)
    df['Date'] = pd.to_datetime(df['Date'])
    df['Revenue (Cr)'] = df['Revenue (INR)'] / 1e7
    df['Day_Type'] = df['Date'].dt.dayofweek.apply(lambda x: 'Weekend' if x >= 5 else 'Weekday')
    df['Month'] = df['Date'].dt.strftime('%B %Y')
else:
    df = load_data()

st.sidebar.markdown("---")
st.sidebar.subheader("🎛️ Slice & Dice Any Combination")

min_d, max_d = df['Date'].min().date(), df['Date'].max().date()
date_range = st.sidebar.date_input("📅 Date Window", value=(min_d, max_d), min_value=min_d, max_value=max_d)

sel_channels = st.sidebar.multiselect("🏢 Channel (Arena / Nexa)", options=sorted(df['Channel'].unique()), default=sorted(df['Channel'].unique()))
sel_zones = st.sidebar.multiselect("📍 Delhi Zone", options=sorted(df['Zone'].unique()), default=sorted(df['Zone'].unique()))

avail_dealers = sorted(df[df['Zone'].isin(sel_zones) & df['Channel'].isin(sel_channels)]['Dealership'].unique())
sel_dealers = st.sidebar.multiselect("🏪 Dealership (16 Outlets)", options=avail_dealers, default=avail_dealers)

sel_segments = st.sidebar.multiselect("🚙 Vehicle Segment", options=sorted(df['Segment'].unique()), default=sorted(df['Segment'].unique()))
avail_models = sorted(df[df['Segment'].isin(sel_segments) & df['Channel'].isin(sel_channels)]['Model'].unique())
sel_models = st.sidebar.multiselect("🚘 Car Model", options=avail_models, default=avail_models)

# Filter Dataset
if len(date_range) == 2:
    s_date, e_date = date_range
    fdf = df[
        (df['Date'].dt.date >= s_date) &
        (df['Date'].dt.date <= e_date) &
        (df['Channel'].isin(sel_channels)) &
        (df['Zone'].isin(sel_zones)) &
        (df['Dealership'].isin(sel_dealers)) &
        (df['Segment'].isin(sel_segments)) &
        (df['Model'].isin(sel_models))
    ].copy()
else:
    s_date, e_date = min_d, max_d
    fdf = df.copy()

# ---------------------------------------------------------
# SMART DATA CHATBOT ENGINE
# ---------------------------------------------------------
def answer_sales_question(question: str, data: pd.DataFrame) -> str:
    q = question.lower().strip()
    sub = data.copy()
    applied_notes = []

    for ch in ['arena', 'nexa']:
        if re.search(rf'\b{ch}\b', q):
            sub = sub[sub['Channel'].str.lower() == ch]
            applied_notes.append(f"Channel: **{ch.title()}**")

    for z in sorted(data['Zone'].unique(), key=len, reverse=True):
        if z.lower() in q:
            sub = sub[sub['Zone'] == z]
            applied_notes.append(f
