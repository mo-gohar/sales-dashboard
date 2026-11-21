"""
Interactive Sales Dashboard
===========================

Run:  streamlit run app.py

Upload your own monthly sales files (Excel/CSV, any column names that match
cleaning.COLUMN_ALIASES) or explore the built-in demo data. Filter by date,
region, product and channel; every number and chart updates instantly, and the
filtered data can be downloaded as Excel.
"""

from __future__ import annotations

import io
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from cleaning import clean, load_folder, read_any, standardize

st.set_page_config(page_title="Sales Dashboard", page_icon="📊", layout="wide")

NAVY = "#1F3A5F"
PALETTE = ["#1F3A5F", "#3C6E9F", "#6FA3CF", "#A9CCE8", "#E0A458", "#C2665A", "#7A9E7E"]
# Client edition sets SALES_DATA_DIR to its input folder; otherwise use the demo data.
CLIENT_DIR = os.environ.get("SALES_DATA_DIR")
DATA_DIR = Path(CLIENT_DIR) if CLIENT_DIR else Path(__file__).parent / "data"
DATA_TYPES = {".xlsx", ".xls", ".csv"}

st.markdown(
    """
    <style>
      .block-container {padding-top: 1.6rem;}
      div[data-testid="stMetric"] {background:#F3F6FA; border-radius:10px; padding:14px 16px;}
      div[data-testid="stMetricValue"] {color:#1F3A5F; font-size:1.75rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------ data
def folder_signature() -> tuple:
    """Changes whenever a file in the data folder is added, removed or saved."""
    return tuple(sorted((p.name, p.stat().st_mtime) for p in DATA_DIR.iterdir()
                        if p.suffix.lower() in DATA_TYPES and not p.name.startswith("~$")))


@st.cache_data(show_spinner="Cleaning your data ...")
def folder_data(signature: tuple):
    return load_folder(DATA_DIR)


@st.cache_data(show_spinner="Cleaning your files ...")
def uploaded_data(files: list[tuple[str, bytes]]):
    frames, skipped = [], []
    for name, data in files:
        df = standardize(read_any(io.BytesIO(data) if not name.lower().endswith(".csv")
                                  else io.StringIO(data.decode("utf-8", "ignore")), name), name)
        (frames if df is not None else skipped).append(df if df is not None else name)
    if not frames:
        return None, {}, skipped
    df, stats = clean(frames)
    return df, stats, skipped


def money(x: float) -> str:
    """Compact money for KPI cards: 8,815,020 -> '8.82M EGP'."""
    for size, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(x) >= size * 10 or (suffix == "M" and abs(x) >= size):
            return f"{x / size:,.2f}{suffix} {currency}"
    return f"{x:,.0f} {currency}"


def pct_delta(now: float, before: float) -> str | None:
    return f"{(now - before) / before:+.1%}" if before else None


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("Data")
    uploads = st.file_uploader("Upload sales files (Excel or CSV)", type=["xlsx", "xls", "csv"],
                               accept_multiple_files=True)
    currency = st.text_input("Currency label", os.environ.get("SALES_CURRENCY", "EGP"))

if uploads:
    df, stats, skipped = uploaded_data([(f.name, f.getvalue()) for f in uploads])
    if skipped:
        st.sidebar.warning("Skipped (missing date/product/qty/price columns): " + ", ".join(skipped))
    if df is None:
        st.error("None of the uploaded files had the required columns.")
        st.stop()
    source_label = f"{len(uploads)} uploaded file(s)"
else:
    signature = folder_signature() if DATA_DIR.is_dir() else ()
    if not signature:
        st.title("📊 Sales Dashboard")
        st.info(f"No sales files yet. Put your monthly Excel/CSV files in:\n\n`{DATA_DIR}`\n\n"
                "then refresh this page, or upload files with the button in the sidebar.")
        st.stop()
    try:
        df, stats = folder_data(signature)
    except ValueError as exc:
        st.error(str(exc))
        st.stop()
    source_label = "your input folder" if CLIENT_DIR else "demo data"

with st.sidebar:
    st.header("Filters")
    dmin, dmax = df["date"].min().date(), df["date"].max().date()
    date_range = st.date_input("Date range", (dmin, dmax), min_value=dmin, max_value=dmax)
    regions = st.multiselect("Region", sorted(df["region"].unique()))
    products = st.multiselect("Product", sorted(df["product"].unique()))
    channels = st.multiselect("Channel", sorted(df["channel"].unique()))
    st.caption(f"Leave a filter empty to include everything. Source: {source_label}.")
    with st.expander("Data cleaning summary"):
        st.write(f"Rows read: **{stats['rows_in']:,}**")
        st.write(f"Duplicates removed: **{stats['duplicates']:,}**")
        st.write(f"Missing prices filled: **{stats['prices_filled']:,}**")
        st.write(f"Unusable rows excluded: **{stats['excluded']:,}**")
        st.write(f"Rows used: **{stats['rows_out']:,}**")

start, end = (date_range if isinstance(date_range, tuple) and len(date_range) == 2 else (dmin, dmax))
mask = df["date"].between(pd.Timestamp(start), pd.Timestamp(end) + pd.Timedelta(days=1), inclusive="left")
for col, chosen in (("region", regions), ("product", products), ("channel", channels)):
    if chosen:
        mask &= df[col].isin(chosen)
f = df[mask]

# previous period of equal length, same filters, for the KPI deltas
span = pd.Timestamp(end) - pd.Timestamp(start) + pd.Timedelta(days=1)
prev_mask = df["date"].between(pd.Timestamp(start) - span, pd.Timestamp(start), inclusive="left")
for col, chosen in (("region", regions), ("product", products), ("channel", channels)):
    if chosen:
        prev_mask &= df[col].isin(chosen)
p = df[prev_mask]

# ------------------------------------------------------------------ header + KPIs
st.title("📊 Sales Dashboard")
st.caption(f"{start:%d %b %Y} – {end:%d %b %Y} · {len(f):,} order lines")

if f.empty:
    st.info("No sales match these filters.")
    st.stop()

rev, orders, units = f["revenue"].sum(), f["order_id"].nunique(), f["qty"].sum()
p_rev, p_orders = p["revenue"].sum(), p["order_id"].nunique()
aov, p_aov = rev / orders, (p_rev / p_orders if p_orders else 0)

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Revenue", money(rev), pct_delta(rev, p_rev))
k2.metric("Orders", f"{orders:,}", pct_delta(orders, p_orders))
k3.metric("Units sold", f"{units:,.0f}")
k4.metric("Avg order value", money(aov), pct_delta(aov, p_aov))
k5.metric("Customers", f"{f['customer'].nunique():,}")
if not p.empty:
    st.caption("Change vs. the previous period of the same length.")


def style(fig: go.Figure, height: int = 340) -> go.Figure:
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=40, b=10),
                      plot_bgcolor="white", paper_bgcolor="white",
                      font=dict(family="Inter, Segoe UI, sans-serif", size=13),
                      title_font=dict(size=15, color=NAVY), legend_title_text="")
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#EEF1F5")
    return fig


# ------------------------------------------------------------------ charts
c1, c2 = st.columns([3, 2])
monthly = f.groupby("month", as_index=False)["revenue"].sum()
fig = px.line(monthly, x="month", y="revenue", markers=True, title="Revenue by month",
              labels={"month": "", "revenue": currency})
fig.update_traces(line=dict(color=NAVY, width=3), marker=dict(size=8))
c1.plotly_chart(style(fig), width="stretch")

by_channel = f.groupby("channel", as_index=False)["revenue"].sum()
fig = px.pie(by_channel, names="channel", values="revenue", hole=0.55, title="Revenue by channel",
             color_discrete_sequence=PALETTE)
fig.update_traces(textinfo="percent+label", showlegend=False)
c2.plotly_chart(style(fig), width="stretch")

c3, c4 = st.columns(2)
by_product = f.groupby("product", as_index=False)["revenue"].sum().sort_values("revenue")
fig = px.bar(by_product, x="revenue", y="product", orientation="h", title="Revenue by product",
             labels={"revenue": currency, "product": ""}, color_discrete_sequence=[NAVY])
c3.plotly_chart(style(fig), width="stretch")

heat = (f.assign(month_lbl=f["month"].dt.strftime("%b %y"))
          .pivot_table(index="region", columns="month_lbl", values="revenue", aggfunc="sum",
                       sort=False)
          .fillna(0))
heat = heat[sorted(heat.columns, key=lambda m: pd.to_datetime(m, format="%b %y"))]
fig = px.imshow(heat, aspect="auto", color_continuous_scale=["#F3F6FA", "#6FA3CF", NAVY],
                title="Revenue heatmap: region × month", labels=dict(color=currency, x="", y=""))
c4.plotly_chart(style(fig), width="stretch")

# ------------------------------------------------------------------ tables + download
t1, t2 = st.columns(2)
with t1:
    st.subheader("Top customers")
    top = (f.groupby("customer")
             .agg(Revenue=("revenue", "sum"), Orders=("order_id", "nunique"),
                  **{"Last order": ("date", "max")})
             .sort_values("Revenue", ascending=False).head(10).reset_index()
             .rename(columns={"customer": "Customer"}))
    st.dataframe(top, hide_index=True, width="stretch",
                 column_config={"Revenue": st.column_config.NumberColumn(format=f"%,.0f {currency}"),
                                "Last order": st.column_config.DateColumn(format="YYYY-MM-DD")})
with t2:
    st.subheader("Region summary")
    reg = (f.groupby("region")
             .agg(Revenue=("revenue", "sum"), Orders=("order_id", "nunique"), Units=("qty", "sum"))
             .sort_values("Revenue", ascending=False).reset_index()
             .rename(columns={"region": "Region"}))
    reg["Share"] = reg["Revenue"] / reg["Revenue"].sum()
    st.dataframe(reg, hide_index=True, width="stretch",
                 column_config={"Revenue": st.column_config.NumberColumn(format=f"%,.0f {currency}"),
                                "Share": st.column_config.ProgressColumn(format="%.0f%%", min_value=0,
                                                                         max_value=1)})

export = f.drop(columns=["month"]).rename(columns=str.title)
buf = io.BytesIO()
export.to_excel(buf, index=False, sheet_name="Filtered Sales")
st.download_button("⬇ Download filtered data (Excel)", buf.getvalue(),
                   file_name=f"sales_{start:%Y%m%d}_{end:%Y%m%d}.xlsx",
                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
