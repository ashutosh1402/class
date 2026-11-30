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
    fdf = df.copy()

# ---------------------------------------------------------
# SMART DATA CHATBOT ENGINE (Queries Live Filtered Data)
# ---------------------------------------------------------
def answer_sales_question(question: str, data: pd.DataFrame) -> str:
    q = question.lower().strip()
    sub = data.copy()
    applied_notes = []

    # 1. Detect specific entities mentioned in the question
    for ch in ['arena', 'nexa']:
        if re.search(rf'\b{ch}\b', q):
            sub = sub[sub['Channel'].str.lower() == ch]
            applied_notes.append(f"Channel: **{ch.title()}**")

    # Match longest zone names first (so 'north west' matches before 'north')
    for z in sorted(data['Zone'].unique(), key=len, reverse=True):
        if z.lower() in q:
            sub = sub[sub['Zone'] == z]
            applied_notes.append(f"Zone: **{z}**")
            break

    # Match models
    matched_models = [m for m in sorted(data['Model'].unique(), key=len, reverse=True) if m.lower() in q]
    if matched_models:
        sub = sub[sub['Model'].isin(matched_models)]
        applied_notes.append(f"Model: **{', '.join(matched_models)}**")

    # Match segments
    matched_segs = [s for s in sorted(data['Segment'].unique(), key=len, reverse=True) if s.lower() in q]
    if matched_segs:
        sub = sub[sub['Segment'].isin(matched_segs)]
        applied_notes.append(f"Segment: **{', '.join(matched_segs)}**")

    # Match dealerships (by location keyword like Rohini, Saket, Dwarka, etc.)
    matched_dealers = []
    for d in data['Dealership'].unique():
        loc = d.split(" - ")[-1].lower()
        if loc in q:
            matched_dealers.append(d)
    if matched_dealers:
        sub = sub[sub['Dealership'].isin(matched_dealers)]
        applied_notes.append(f"Dealership: **{', '.join(matched_dealers)}**")

    # Match months (sep, oct, nov)
    month_map = {'sep': 9, 'september': 9, 'oct': 10, 'october': 10, 'nov': 11, 'november': 11}
    for m_str, m_num in month_map.items():
        if re.search(rf'\b{m_str}\b', q):
            sub = sub[sub['Date'].dt.month == m_num]
            applied_notes.append(f"Month: **{m_str.title()}**")
            break

    if sub.empty:
        return "⚠️ No records match that combination in the current view (for example, Central/North West zones don't have Nexa outlets). Try broadening your question or sidebar filters."

    context_tag = f" *(Filtered by {', '.join(applied_notes)})*\n\n" if applied_notes else ""

    # 2. Intent Routing
    # Intent A: Weekend vs Weekday
    if any(k in q for k in ['weekend', 'weekday', 'saturday', 'sunday']):
        grp = sub.groupby('Day_Type').agg(
            Days=('Date', 'nunique'),
            Units=('Units Sold', 'sum'),
            Rev_Cr=('Revenue (Cr)', 'sum')
        ).reset_index()
        grp['Daily_Avg_Cr'] = grp['Rev_Cr'] / grp['Days']
        lines = [f"- **{r['Day_Type']}**: ₹{r['Rev_Cr']:.2f} Cr total ({r['Units']:,} units) | **₹{r['Daily_Avg_Cr']:.2f} Cr/day** avg" for _, r in grp.iterrows()]
        return context_tag + "📅 **Weekend vs. Weekday Performance:**\n" + "\n".join(lines)

    # Intent B: Zero-sale / Dead stock
    if any(k in q for k in ['zero', 'dead', 'slow', 'unsold', '0 unit']):
        z_df = sub[sub['Units Sold'] == 0].groupby(['Model', 'Channel']).size().reset_index(name='Zero_Days').sort_values('Zero_Days', ascending=False).head(5)
        lines = [f"- **{r['Model']}** ({r['Channel']}): {r['Zero_Days']} zero-sale model-days" for _, r in z_df.iterrows()]
        return context_tag + "🚨 **Top Models with Zero-Sale Days:**\n" + "\n".join(lines)

    # Intent C: Monthly comparison / trend
    if any(k in q for k in ['month', 'monthly', 'trend', 'growth', 'october', 'november', 'september']) and not applied_notes:
        m_df = sub.groupby(['Month', sub['Date'].dt.month]).agg(Units=('Units Sold', 'sum'), Rev_Cr=('Revenue (Cr)', 'sum')).reset_index().sort_values('Date')
        lines = [f"- **{r['Month']}**: {r['Units']:,} units | **₹{r['Rev_Cr']:.2f} Cr**" for _, r in m_df.iterrows()]
        return context_tag + "📈 **Monthly Sales Trajectory:**\n" + "\n".join(lines)

    # Intent D: Dealership ranking / best / worst dealer
    if any(k in q for k in ['dealer', 'dealership', 'showroom', 'outlet', 'store']):
        ascending = any(k in q for k in ['worst', 'lowest', 'bottom', 'least', 'lagging'])
        label = "Lowest Performing" if ascending else "Top Performing"
        d_df = sub.groupby(['Dealership', 'Zone', 'Channel']).agg(Units=('Units Sold', 'sum'), Rev_Cr=('Revenue (Cr)', 'sum')).reset_index().sort_values('Rev_Cr', ascending=ascending).head(5)
        lines = [f"{i+1}. **{r['Dealership']}** ({r['Zone']}): **₹{r['Rev_Cr']:.2f} Cr** ({r['Units']:,} units)" for i, (_, r) in enumerate(d_df.iterrows())]
        return context_tag + f"🏪 **{label} Dealerships:**\n" + "\n".join(lines)

    # Intent E: Zone ranking
    if any(k in q for k in ['zone', 'area', 'region', 'territory']):
        ascending = any(k in q for k in ['worst', 'lowest', 'bottom', 'least', 'lagging'])
        z_df = sub.groupby('Zone').agg(Units=('Units Sold', 'sum'), Rev_Cr=('Revenue (Cr)', 'sum')).reset_index().sort_values('Rev_Cr', ascending=ascending)
        lines = [f"{i+1}. **{r['Zone']}**: **₹{r['Rev_Cr']:.2f} Cr** ({r['Units']:,} units)" for i, (_, r) in enumerate(z_df.iterrows())]
        return context_tag + "📍 **Zone Performance Breakdown:**\n" + "\n".join(lines)

    # Intent F: Model ranking
    if any(k in q for k in ['model', 'car', 'vehicle', 'suv', 'hatchback', 'sedan', 'mpv', 'top', 'best', 'worst', 'lowest']):
        ascending = any(k in q for k in ['worst', 'lowest', 'bottom', 'least', 'lagging'])
        m_df = sub.groupby(['Model', 'Channel']).agg(Units=('Units Sold', 'sum'), Rev_Cr=('Revenue (Cr)', 'sum')).reset_index().sort_values('Rev_Cr', ascending=ascending).head(5)
        lines = [f"{i+1}. **{r['Model']}** ({r['Channel']}): **₹{r['Rev_Cr']:.2f} Cr** ({r['Units']:,} units)" for i, (_, r) in enumerate(m_df.iterrows())]
        return context_tag + "🚘 **Model Ranking (by Revenue):**\n" + "\n".join(lines)

    # Intent G: Channel comparison (Arena vs Nexa)
    if 'arena' in q and 'nexa' in q or 'channel' in q:
        c_df = sub.groupby('Channel').agg(Units=('Units Sold', 'sum'), Rev_Cr=('Revenue (Cr)', 'sum')).reset_index()
        lines = [f"- **{r['Channel']}**: **₹{r['Rev_Cr']:.2f} Cr** ({r['Units']:,} units)" for _, r in c_df.iterrows()]
        return context_tag + "🏢 **Channel Split (Arena vs. Nexa):**\n" + "\n".join(lines)

    # Default Summary Answer for any filtered entity/question
    tot_u = sub['Units Sold'].sum()
    tot_r = sub['Revenue (Cr)'].sum()
    asp = (sub['Revenue (INR)'].sum() / tot_u / 1e5) if tot_u > 0 else 0
    best_d = sub.groupby('Dealership')['Revenue (Cr)'].sum().idxmax()
    best_m = sub.groupby('Model')['Units Sold'].sum().idxmax()

    return (
        context_tag +
        f"📊 **Summary Answer:**\n"
        f"- **Total Revenue:** ₹{tot_r:,.2f} Cr\n"
        f"- **Total Units Sold:** {tot_u:,} units (Blended ASP: ₹{asp:.2f} Lakh)\n"
        f"- **#1 Dealership:** {best_d}\n"
        f"- **#1 Model (Volume):** {best_m}"
    )

# ---------------------------------------------------------
# MAIN DASHBOARD HEADER & KPIs
# ---------------------------------------------------------
st.title("Maruti Suzuki Delhi — Territory Performance & Decision Hub")
st.caption(f"Period: **{s_date.strftime('%d %b %Y')}** to **{e_date.strftime('%d %b %Y')}** • Active Outlets: **{fdf['Dealership'].nunique()}** • Models Tracked: **{fdf['Model'].nunique()}**")

if fdf.empty:
    st.warning("No sales records match this combination. Adjust sidebar filters.")
    st.stop()

tot_rev_cr = fdf['Revenue (Cr)'].sum()
tot_units = fdf['Units Sold'].sum()
avg_asp = (fdf['Revenue (INR)'].sum() / tot_units) if tot_units > 0 else 0
top_dealer = fdf.groupby('Dealership')['Revenue (Cr)'].sum().idxmax()
top_dealer_rev = fdf.groupby('Dealership')['Revenue (Cr)'].sum().max()
top_model = fdf.groupby('Model')['Units Sold'].sum().idxmax()
top_model_units = fdf.groupby('Model')['Units Sold'].sum().max()
top_zone = fdf.groupby('Zone')['Revenue (Cr)'].sum().idxmax()

wknd_avg = fdf[fdf['Day_Type'] == 'Weekend'].groupby('Date')['Revenue (Cr)'].sum().mean()
wkdy_avg = fdf[fdf['Day_Type'] == 'Weekday'].groupby('Date')['Revenue (Cr)'].sum().mean()
uplift_str = f"Weekend daily run-rate averages <b>₹{wknd_avg:.2f} Cr/day</b> vs <b>₹{wkdy_avg:.2f} Cr/day</b> on weekdays." if pd.notna(wknd_avg) and pd.notna(wkdy_avg) else ""

st.markdown(f"""
<div class="story-banner">
    <b>ASM Executive Brief:</b> Across the selected combination, Delhi delivered <b>{tot_units:,} units</b> worth <b>₹{tot_rev_cr:,.2f} Cr</b> 
    (Blended ASP: <b>₹{avg_asp/1e5:.2f} Lakh</b>). <b>{top_zone} Zone</b> leads territory value, anchored by <b>{top_dealer}</b> 
    (<b>₹{top_dealer_rev:.2f} Cr</b>), while <b>{top_model}</b> drives volume leadership (<b>{top_model_units:,} units</b>). {uplift_str}
</div>
""", unsafe_allow_html=True)

k1, k2, k3, k4 = st.columns(4)
arena_share = (fdf[fdf['Channel'] == 'Arena']['Revenue (Cr)'].sum() / tot_rev_cr * 100) if tot_rev_cr > 0 else 0
k1.metric("Total Revenue", f"₹{tot_rev_cr:,.2f} Cr", f"Arena: {arena_share:.0f}% | Nexa: {100-arena_share:.0f}%")
k2.metric("Total Volume Sold", f"{tot_units:,} Units", f"Avg {tot_units / max((e_date - s_date).days + 1, 1):.1f} units/day")
k3.metric("Blended Realization (ASP)", f"₹{avg_asp/1e5:.2f} L", f"Top Model: {top_model}")
k4.metric("#1 Dealership", top_dealer.replace("Maruti Suzuki ", ""), f"₹{top_dealer_rev:.2f} Cr")

st.markdown("<br>", unsafe_allow_html=True)

# 5. Tabs including the Live AI Chatbot
t1, t2, t3, t4, t5 = st.tabs([
    "🏆 1. Dealership & Zone",
    "🚘 2. Model Mix & Pricing",
    "📈 3. Daily Pace & Surge",
    "🚨 4. Action Matrix",
    "💬 5. Ask Sales Chatbot"
])

# --- TAB 1 ---
with t1:
    c1, c2 = st.columns([1.25, 1])
    with c1:
        st.subheader("Dealership Revenue Leaderboard (Arena vs. Nexa)")
        d_perf = fdf.groupby(['Dealership', 'Channel', 'Zone'])[['Revenue (Cr)', 'Units Sold']].sum().reset_index()
        d_perf['Short_Name'] = d_perf['Dealership'].str.replace("Maruti Suzuki ", "", regex=False)
        d_perf = d_perf.sort_values('Revenue (Cr)', ascending=True)

        fig_d = px.bar(
            d_perf, x='Revenue (Cr)', y='Short_Name', color='Channel',
            orientation='h', text=d_perf['Revenue (Cr)'].apply(lambda x: f" ₹{x:.1f} Cr"),
            color_discrete_map={'Arena': '#1d4ed8', 'Nexa': '#0f172a'},
            hover_data=['Zone', 'Units Sold']
        )
        fig_d.update_traces(textposition='outside')
        fig_d.update_layout(height=520, xaxis_title="Revenue (₹ Crore)", yaxis_title="", plot_bgcolor="white")
        st.plotly_chart(fig_d, use_container_width=True)

    with c2:
        st.subheader("Zone × Channel Coverage Map")
        fig_sun = px.sunburst(
            fdf, path=['Zone', 'Channel', 'Dealership'], values='Revenue (Cr)',
            color='Channel', color_discrete_map={'Arena': '#2563eb', 'Nexa': '#334155'}
        )
        fig_sun.update_traces(textinfo="label+percent parent")
        fig_sun.update_layout(height=520, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig_sun, use_container_width=True)

# --- TAB 2 ---
with t2:
    c3, c4 = st.columns([1.2, 1])
    with c3:
        st.subheader("Model Volume vs. Revenue Contribution")
        m_perf = fdf.groupby(['Model', 'Segment', 'Channel']).agg(
            Units=('Units Sold', 'sum'),
            Revenue_Cr=('Revenue (Cr)', 'sum'),
            Avg_Price_L=('Avg Ex-Showroom Price (INR)', lambda x: x.mean()/1e5)
        ).reset_index().sort_values('Revenue_Cr', ascending=False)

        fig_m = px.scatter(
            m_perf, x='Units', y='Revenue_Cr', size='Avg_Price_L', color='Segment',
            text='Model', size_max=45
        )
        fig_m.update_traces(textposition='top center')
        fig_m.update_layout(height=460, plot_bgcolor="white")
        st.plotly_chart(fig_m, use_container_width=True)

    with c4:
        st.subheader("Model Scorecard")
        st.dataframe(
            m_perf[['Model', 'Channel', 'Units', 'Revenue_Cr',
