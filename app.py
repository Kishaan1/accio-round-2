"""
Zippto Night Owl — Interactive Analytics Dashboard (M5 + Bonus Ask-the-Data)
Run: streamlit run app.py
"""

import json
import re
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from scipy import stats
import streamlit as st

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "outputs"
DB_PATH = OUT_DIR / "zippto.duckdb"

st.set_page_config(
    page_title="Zippto Night Owl — Analytics & Experiment Dashboard",
    page_icon="🦉",
    layout="wide",
)

# Theme-adaptive CSS using Streamlit CSS variables (fixes Dark Mode contrast & truncation)
st.markdown(
    """
    <style>
    .block-container {padding-top: 1.4rem; padding-bottom: 2rem;}
    .hero-box {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
        color: #f8fafc;
        padding: 1.35rem 1.7rem;
        border-radius: 14px;
        border-left: 6px solid #ef4444;
        margin-bottom: 1.1rem;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.25);
    }
    .hero-badge {
        display: inline-block;
        background: rgba(239, 68, 68, 0.2);
        color: #fca5a5;
        border: 1px solid rgba(239, 68, 68, 0.45);
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        font-size: 0.75rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        margin-bottom: 0.45rem;
    }
    .hero-title {font-size: 1.55rem; font-weight: 800; margin: 0 0 0.35rem 0; color: #ffffff;}
    .hero-sub {font-size: 0.94rem; color: #cbd5e1; margin: 0; line-height: 1.5;}
    div[data-testid="stMetric"] {
        background-color: var(--secondary-background-color);
        border: 1px solid rgba(128, 128, 128, 0.22);
        border-top: 3px solid #3b82f6;
        padding: 0.85rem 1rem;
        border-radius: 10px;
    }
    div[data-testid="stMetricLabel"] > div {
        color: var(--text-color);
        opacity: 0.82;
        font-weight: 600;
    }
    div[data-testid="stMetricValue"] > div {
        color: var(--text-color);
        font-weight: 700;
    }
    button[data-baseweb="tab"] {
        font-weight: 600;
        font-size: 0.95rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

PALETTE = {"Day": "#3b82f6", "Night": "#f43f5e", "Actual": "#3b82f6", "Forecast": "#f59e0b"}


def style_fig(fig):
    """Apply transparent backgrounds so Plotly charts adapt cleanly to Light and Dark themes."""
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=20, r=20, t=50, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="rgba(128,128,128,0.18)")
    return fig


@st.cache_resource
def ensure_data():
    if not DB_PATH.exists():
        import analysis
        analysis.main()
    return str(DB_PATH)


@st.cache_data(ttl=600)
def load_data():
    db = ensure_data()
    con = duckdb.connect(db, read_only=True)
    deliv = con.execute("SELECT * FROM delivered_clean").fetchdf()
    stores = con.execute("SELECT * FROM stores").fetchdf()
    exp = con.execute("SELECT * FROM experiment_assignment").fetchdf()
    con.close()

    with open(OUT_DIR / "audit_and_bonus.json") as f:
        meta = json.load(f)
    with open(OUT_DIR / "q1_q12_results.json") as f:
        q12 = json.load(f)
    return deliv, stores, exp, meta, q12


deliv, stores, exp, meta, q12 = load_data()

# Sidebar filters
st.sidebar.title("🦉 Zippto Night Owl")
st.sidebar.caption("16-Week Order & Experiment Analytics (IST)")

scope = st.sidebar.radio(
    "Time Window",
    ["Since Launch (Weeks 9–16)", "All 16 Weeks (Weeks 1–16)"],
    index=0,
)
cities = sorted(deliv["city_clean"].unique())
sel_cities = st.sidebar.multiselect("City", cities, default=cities)

hour_bands = [
    "00-04 Night",
    "04-08 Early Morning",
    "08-12 Morning",
    "12-17 Afternoon",
    "17-22 Evening",
    "22-24 Late Evening",
]
sel_bands = st.sidebar.multiselect("Hour Band", hour_bands, default=hour_bands)

all_weeks = sorted(deliv["week"].unique())
avail_weeks = [w for w in all_weeks if w >= 9] if scope.startswith("Since Launch") else all_weeks
sel_weeks = st.sidebar.multiselect("Week", avail_weeks, default=avail_weeks)

exp_groups = sorted(deliv["experiment_group"].dropna().unique())
sel_exp = st.sidebar.multiselect("Experiment Group", exp_groups, default=exp_groups)

# Apply filters
df = deliv[
    (deliv["city_clean"].isin(sel_cities))
    & (deliv["hour_band"].isin(sel_bands))
    & (deliv["week"].isin(sel_weeks))
    & (deliv["experiment_group"].isin(sel_exp))
].copy()

night_weeks = [w for w in sel_weeks if w >= 9]
n_nights_selected = len(night_weeks) * 7
n_night_stores_selected = int(
    stores[(stores["city"].isin(sel_cities)) & (stores["night_enabled"])].shape[0]
)
apply_store_cost = ("00-04 Night" in sel_bands) and (len(night_weeks) > 0)
exp_share = len(sel_exp) / 2.0 if len(sel_exp) > 0 else 0.0
night_store_cost_total = (
    n_night_stores_selected * n_nights_selected * 2300.0 * exp_share
    if apply_store_cost
    else 0.0
)

# Locked Baseline Verdict Banner (explicitly scoped to 8-week night baseline)
st.markdown(
    """
    <div class="hero-box">
        <div class="hero-badge">LOCKED 8-WEEK NIGHT BASELINE (W9–W16 · ALL 4 CITIES · 00:00–04:00 IST)</div>
        <div class="hero-title">🦉 Zippto Night Owl: Do Late-Night Orders Make or Lose Money?</div>
        <p class="hero-sub">
            Late-night orders <b>lose ₹24.36 per order</b> (<b>₹-714,893</b> total), driven by
            <b>₹2,300/store-night</b> fixed costs in low-volume cities (<b>Hyderabad ₹-54.67</b>, <b>Gurugram ₹-53.49</b>).
            The free-delivery +14.85% lift was a <b>temporary novelty effect</b> that decayed from
            <b>+36.6% (Week 9)</b> to <b>0.0% (Week 16)</b>, with no daytime habit halo.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# Empty-state guard
if df.empty:
    st.warning("No orders match your current sidebar filter selection. Please select at least one City, Hour Band, Week, and Experiment Group.")
    st.stop()

st.caption(
    f"**Active Filter Scope:** {len(sel_cities)}/4 cities · {len(sel_bands)}/6 hour bands · "
    f"Weeks {min(sel_weeks)}–{max(sel_weeks)} ({len(sel_weeks)} wks) · {', '.join(sel_exp)}"
)

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "📊 Overview & KPIs",
        "💰 Unit Economics (M2)",
        "🧪 Experiment Readout (M4)",
        "🧹 Data Quality & 12 Questions",
        "🤖 Bonus: Halo, Forecast & Ask Data",
    ]
)

# ---------------------------------------------------------
# TAB 1: OVERVIEW & KPIs
# ---------------------------------------------------------
with tab1:
    total_orders = len(df)
    total_net_gmv = df["net_gmv"].sum()
    aov = df["gmv"].mean()
    on_time_pct = df["on_time"].mean() * 100
    cust_counts = df.groupby("customer_id").size()
    repeat_rate = (cust_counts >= 2).mean() * 100
    cm_total = df["cm_pre_store"].sum() - night_store_cost_total
    cm_per_order = cm_total / total_orders

    # 2 rows of 3 KPI cards prevents value/label truncation on all screen widths
    r1c1, r1c2, r1c3 = st.columns(3)
    r1c1.metric("Delivered Orders", f"{total_orders:,}")
    r1c2.metric("Net GMV", f"₹{total_net_gmv / 1e6:,.2f}M", help=f"Exact: ₹{total_net_gmv:,.2f}")
    r1c3.metric("AOV (GMV)", f"₹{aov:,.2f}")

    r2c1, r2c2, r2c3 = st.columns(3)
    r2c1.metric("Contribution Margin / Order", f"₹{cm_per_order:,.2f}")
    r2c2.metric("Active Repeat Rate (≥2 orders)", f"{repeat_rate:.2f}%")
    r2c3.metric("On-Time %", f"{on_time_pct:.2f}%")

    col_l, col_r = st.columns(2)
    with col_l:
        wk_band = (
            df.groupby(["week", "band"], as_index=False)
            .agg(orders=("order_id", "count"), net_gmv=("net_gmv", "sum"))
        )
        fig_wk = px.line(
            wk_band,
            x="week",
            y="orders",
            color="band",
            color_discrete_map=PALETTE,
            markers=True,
            title="Weekly Delivered Orders (Day vs Night)",
            labels={"week": "Week", "orders": "Delivered Orders", "band": "Window"},
        )
        st.plotly_chart(style_fig(fig_wk), use_container_width=True)

    with col_r:
        city_summary = (
            df.groupby(["city_clean", "band"], as_index=False)
            .agg(
                orders=("order_id", "count"),
                net_gmv=("net_gmv", "sum"),
                aov=("gmv", "mean"),
                on_time_pct=("on_time", lambda s: s.mean() * 100),
            )
        )
        fig_city = px.bar(
            city_summary,
            x="city_clean",
            y="net_gmv",
            color="band",
            color_discrete_map=PALETTE,
            barmode="group",
            title="Net GMV by City & Time Window",
            labels={"city_clean": "City", "net_gmv": "Net GMV (₹)", "band": "Window"},
        )
        st.plotly_chart(style_fig(fig_city), use_container_width=True)

    st.subheader("City & Window Drill-Down")
    st.dataframe(
        city_summary.style.format(
            {"orders": "{:,}", "net_gmv": "₹{:,.2f}", "aov": "₹{:,.2f}", "on_time_pct": "{:.2f}%"}
        ),
        use_container_width=True,
    )

# ---------------------------------------------------------
# TAB 2: UNIT ECONOMICS (M2)
# ---------------------------------------------------------
with tab2:
    if len(night_weeks) == 0:
        st.info("Select at least one post-launch week (Weeks 9–16) to view Night Owl unit economics.")
    else:
        n_nights_unit = len(night_weeks) * 7
        sl = deliv[
            deliv["week"].isin(night_weeks)
            & deliv["city_clean"].isin(sel_cities)
            & deliv["experiment_group"].isin(sel_exp)
        ]
        sl_night_wf = sl[sl["is_night"]]

        st.subheader(f"Night Order Contribution Margin Waterfall (Weeks {min(night_weeks)}–{max(night_weeks)})")
        if len(sl_night_wf) > 0:
            n_wf = len(sl_night_wf)
            wf_store_cost = (
                stores[(stores["city"].isin(sel_cities)) & (stores["night_enabled"])].shape[0]
                * n_nights_unit
                * 2300.0
                * exp_share
                / n_wf
            )
            gm_goods = sl_night_wf["gross_margin_goods"].mean()
            del_fee = sl_night_wf["delivery_fee"].mean()
            rider_c = -sl_night_wf["rider_cost_per_order"].mean()
            pack_c = -sl_night_wf["packaging_cost"].mean()
            store_c = -wf_store_cost
            final_cm = gm_goods + del_fee + rider_c + pack_c + store_c

            fig_wf = go.Figure(
                go.Waterfall(
                    orientation="v",
                    measure=["relative", "relative", "total", "relative", "relative", "relative", "total"],
                    x=[
                        "22% Margin on<br>Net GMV-Disc",
                        "Delivery Fee",
                        "Net Revenue",
                        "Rider Cost",
                        "Packaging",
                        "Night Store Cost",
                        "Contribution<br>Margin",
                    ],
                    y=[gm_goods, del_fee, 0, rider_c, pack_c, store_c, 0],
                    text=[
                        f"₹{gm_goods:.2f}",
                        f"+₹{del_fee:.2f}",
                        f"₹{gm_goods + del_fee:.2f}",
                        f"₹{rider_c:.2f}",
                        f"₹{pack_c:.2f}",
                        f"₹{store_c:.2f}",
                        f"₹{final_cm:.2f}",
                    ],
                    textposition="outside",
                    increasing={"marker": {"color": "#10b981"}},
                    decreasing={"marker": {"color": "#ef4444"}},
                    totals={"marker": {"color": "#3b82f6"}},
                )
            )
            fig_wf.update_layout(
                title="Per-Order Economics Build-Up (00:00–04:00 IST)",
                yaxis_title="₹ per Night Order",
                showlegend=False,
                height=400,
            )
            fig_wf.add_hline(y=0, line_dash="dash", line_color="#94a3b8")
            st.plotly_chart(style_fig(fig_wf), use_container_width=True)

        st.subheader("Contribution Margin Build-Up by Hour Band")
        hb = (
            sl.groupby("hour_band", as_index=False)
            .agg(
                orders=("order_id", "count"),
                avg_gmv=("gmv", "mean"),
                avg_net_gmv=("net_gmv", "mean"),
                avg_discount=("discount", "mean"),
                avg_gross_margin=("gross_margin_goods", "mean"),
                avg_delivery_fee=("delivery_fee", "mean"),
                avg_net_revenue=("net_revenue", "mean"),
                avg_rider=("rider_cost_per_order", "mean"),
                avg_packaging=("packaging_cost", "mean"),
                avg_cm_pre_store=("cm_pre_store", "mean"),
            )
        )
        hb["avg_night_store_cost"] = 0.0
        if "00-04 Night" in hb["hour_band"].values:
            n_night_ord = hb.loc[hb["hour_band"] == "00-04 Night", "orders"].values[0]
            full_store_cost = (
                stores[(stores["city"].isin(sel_cities)) & (stores["night_enabled"])].shape[0]
                * n_nights_unit
                * 2300.0
                * exp_share
            )
            hb.loc[hb["hour_band"] == "00-04 Night", "avg_night_store_cost"] = full_store_cost / max(n_night_ord, 1)
        hb["cm_per_order"] = hb["avg_cm_pre_store"] - hb["avg_night_store_cost"]

        st.dataframe(
            hb.style.format(
                {
                    "orders": "{:,}",
                    "avg_gmv": "₹{:.2f}",
                    "avg_net_gmv": "₹{:.2f}",
                    "avg_discount": "₹{:.2f}",
                    "avg_gross_margin": "₹{:.2f}",
                    "avg_delivery_fee": "₹{:.2f}",
                    "avg_net_revenue": "₹{:.2f}",
                    "avg_rider": "₹{:.2f}",
                    "avg_packaging": "₹{:.2f}",
                    "avg_cm_pre_store": "₹{:.2f}",
                    "avg_night_store_cost": "₹{:.2f}",
                    "cm_per_order": "₹{:.2f}",
                }
            ),
            use_container_width=True,
        )

        col_a, col_b = st.columns(2)
        with col_a:
            fig_hb = px.bar(
                hb,
                x="hour_band",
                y="cm_per_order",
                color="cm_per_order",
                color_continuous_scale=["#ef4444", "#fbbf24", "#10b981"],
                title="Contribution Margin per Order by Hour Band (₹)",
                labels={"hour_band": "Hour Band", "cm_per_order": "CM / Order (₹)"},
            )
            fig_hb.add_hline(y=0, line_dash="dash", line_color="#94a3b8")
            st.plotly_chart(style_fig(fig_hb), use_container_width=True)

        with col_b:
            sl_night = sl[sl["is_night"]]
            if not sl_night.empty:
                nc = (
                    sl_night.groupby("city_clean", as_index=False)
                    .agg(
                        night_orders=("order_id", "count"),
                        cm_pre_store_sum=("cm_pre_store", "sum"),
                        avg_cm_pre_store=("cm_pre_store", "mean"),
                    )
                )
                city_store_cnt = stores[stores["night_enabled"]].groupby("city")["store_id"].count().to_dict()
                nc["night_store_cost_total"] = nc["city_clean"].map(city_store_cnt) * n_nights_unit * 2300.0 * exp_share
                nc["cm_per_order"] = (nc["cm_pre_store_sum"] - nc["night_store_cost_total"]) / nc["night_orders"]

                fig_nc = px.bar(
                    nc.sort_values("cm_per_order"),
                    x="city_clean",
                    y="cm_per_order",
                    text=nc.sort_values("cm_per_order")["cm_per_order"].map(lambda v: f"₹{v:.2f}"),
                    color="cm_per_order",
                    color_continuous_scale=["#b91c1c", "#fca5a5"],
                    title="Night Contribution Margin per Order by City (₹)",
                    labels={"city_clean": "City", "cm_per_order": "Night CM / Order (₹)"},
                )
                fig_nc.update_traces(textposition="outside")
                fig_nc.add_hline(y=0, line_dash="dash", line_color="#94a3b8")
                st.plotly_chart(style_fig(fig_nc), use_container_width=True)

        st.subheader("Store-Level Night Drill-Down (Includes Zero-Order Store-Nights)")
        enabled_stores = stores[stores["night_enabled"] & stores["city"].isin(sel_cities)][["store_id", "city"]].rename(
            columns={"city": "city_clean"}
        )
        store_orders = (
            sl_night.groupby(["store_id", "city_clean"], as_index=False)
            .agg(
                night_orders=("order_id", "count"),
                avg_gmv=("gmv", "mean"),
                cm_pre_store_sum=("cm_pre_store", "sum"),
            )
        )
        store_night = enabled_stores.merge(store_orders, on=["store_id", "city_clean"], how="left").fillna(
            {"night_orders": 0, "avg_gmv": 0.0, "cm_pre_store_sum": 0.0}
        )
        store_night["orders_per_night"] = store_night["night_orders"] / max(n_nights_unit, 1)
        store_night["store_cost_inr"] = n_nights_unit * 2300.0 * exp_share
        store_night["total_cm_inr"] = store_night["cm_pre_store_sum"] - store_night["store_cost_inr"]
        store_night["cm_per_order"] = np.where(
            store_night["night_orders"] > 0, store_night["total_cm_inr"] / store_night["night_orders"], np.nan
        )
        st.dataframe(
            store_night.sort_values("total_cm_inr").style.format(
                {
                    "night_orders": "{:,.0f}",
                    "orders_per_night": "{:.1f}",
                    "avg_gmv": "₹{:.2f}",
                    "cm_pre_store_sum": "₹{:,.0f}",
                    "store_cost_inr": "₹{:,.0f}",
                    "total_cm_inr": "₹{:,.0f}",
                    "cm_per_order": "₹{:.2f}",
                }
            ),
            use_container_width=True,
        )

# ---------------------------------------------------------
# TAB 3: EXPERIMENT READOUT (M4)
# ---------------------------------------------------------
with tab3:
    st.subheader("Free-Delivery Experiment Readout (Full RCT: All 42,000 Users, Weeks 9–16)")
    st.caption("RCT readout uses the full randomised cohort (21,098 free_delivery vs 20,902 control) to preserve randomisation balance.")
    sl_night_all = deliv[deliv["since_launch"] & deliv["is_night"]]
    user_night = (
        sl_night_all.groupby("customer_id", as_index=False)
        .agg(night_orders=("order_id", "count"), night_cm_pre=("cm_pre_store", "sum"))
    )
    u_exp = exp.merge(user_night, on="customer_id", how="left").fillna({"night_orders": 0, "night_cm_pre": 0.0})
    u_exp["converted"] = (u_exp["night_orders"] > 0).astype(int)

    metrics_rows = []
    for label, col in [
        ("Night Conversion Rate", "converted"),
        ("Night Orders / Assigned User", "night_orders"),
        ("Pre-Store Margin / Assigned User (₹)", "night_cm_pre"),
    ]:
        g1 = u_exp.loc[u_exp["experiment_group"] == "free_delivery", col]
        g0 = u_exp.loc[u_exp["experiment_group"] == "control", col]
        diff = g1.mean() - g0.mean()
        se = np.sqrt(g1.var(ddof=1) / len(g1) + g0.var(ddof=1) / len(g0))
        _, p = stats.ttest_ind(g1, g0, equal_var=False)
        metrics_rows.append(
            {
                "Metric": label,
                "Free Delivery": g1.mean(),
                "Control": g0.mean(),
                "Diff": diff,
                "95% CI Low": diff - 1.96 * se,
                "95% CI High": diff + 1.96 * se,
                "Lift %": (diff / g0.mean()) * 100,
                "p-value": p,
            }
        )
    st.dataframe(
        pd.DataFrame(metrics_rows).style.format(
            {
                "Free Delivery": "{:.4f}",
                "Control": "{:.4f}",
                "Diff": "{:+.4f}",
                "95% CI Low": "{:+.4f}",
                "95% CI High": "{:+.4f}",
                "Lift %": "{:+.2f}%",
                "p-value": "{:.2e}",
            }
        ),
        use_container_width=True,
    )

    n_free = (exp["experiment_group"] == "free_delivery").sum()
    n_ctrl = (exp["experiment_group"] == "control").sum()
    wk_exp = sl_night_all.groupby(["week", "experiment_group"]).size().unstack(fill_value=0).reset_index()
    wk_exp["free_per_user"] = wk_exp["free_delivery"] / n_free
    wk_exp["ctrl_per_user"] = wk_exp["control"] / n_ctrl
    wk_exp["lift_pct"] = (wk_exp["free_per_user"] - wk_exp["ctrl_per_user"]) / wk_exp["ctrl_per_user"] * 100

    fig_nov = px.bar(
        wk_exp,
        x="week",
        y="lift_pct",
        color="lift_pct",
        color_continuous_scale=["#ef4444", "#fbbf24", "#10b981"],
        text=wk_exp["lift_pct"].map(lambda v: f"{v:+.1f}%"),
        title="Novelty Decay: Weekly Lift in Night Orders / User (Free Delivery vs Control)",
        labels={"week": "Week (Post-Launch)", "lift_pct": "Lift (%)"},
    )
    fig_nov.update_traces(textposition="outside")
    fig_nov.add_hline(y=0, line_dash="dash", line_color="#94a3b8")
    st.plotly_chart(style_fig(fig_nov), use_container_width=True)

# ---------------------------------------------------------
# TAB 4: DATA QUALITY & 12 QUESTIONS (M1 & M3)
# ---------------------------------------------------------
with tab4:
    st.subheader("M1: Data Quality Audit")
    audit = meta["audit"]
    audit_df = pd.DataFrame(
        [
            {"Issue": "Raw rows in orders.csv", "Rows Affected": audit["raw_rows"], "Fix Applied": "Source baseline"},
            {"Issue": "Mixed UTC & IST timestamps (legacy_pos)", "Rows Affected": audit["utc_raw_rows"], "Fix Applied": "Converted UTC (`...Z`) to Asia/Kolkata (IST)"},
            {"Issue": "City spelling/case variants", "Rows Affected": audit["city_rows_standardized"], "Fix Applied": "Mapped BLR/Bangalore/Bombay/Gurgaon/Hyd & lowercase/whitespace to 4 canonical cities"},
            {"Issue": "Duplicate order_id rows (exact + cross-system)", "Rows Affected": audit["order_id_duplicate_rows_removed"], "Fix Applied": "Deduplicated on order_id (verified 100% identical post-IST/city cleaning)"},
            {"Issue": "QA / Test orders (is_test=True, C_TEST_QA)", "Rows Affected": audit["test_orders_removed_after_dedup"], "Fix Applied": "Excluded all is_test=True rows"},
            {"Issue": "Cancelled orders", "Rows Affected": audit["status_counts_after_dedup_no_test"]["CANCELLED"], "Fix Applied": "Excluded from delivered orders analysis"},
            {"Issue": "Refunds as separate negative rows (-R)", "Rows Affected": audit["status_counts_after_dedup_no_test"]["REFUNDED"], "Fix Applied": "Linked via stripped order_id to compute Net GMV"},
            {"Issue": "Final cleaned DELIVERED orders (16 weeks)", "Rows Affected": audit["delivered_clean_rows"], "Fix Applied": "Analytical base table"},
        ]
    )
    st.dataframe(audit_df, use_container_width=True)

    st.subheader("M3: The 12 Business Questions & SQL Queries")
    for qid, payload in q12.items():
        with st.expander(f"{qid}: {payload['title']}", expanded=(qid in ["Q1", "Q6", "Q7", "Q12"])):
            st.dataframe(pd.DataFrame(payload["rows"]), use_container_width=True)
            st.code(payload["sql"], language="sql")

# ---------------------------------------------------------
# TAB 5: BONUS (HALO, FORECAST & ASK THE DATA)
# ---------------------------------------------------------
with tab5:
    col_h, col_f = st.columns(2)
    with col_h:
        st.subheader("Bonus 1: Do Night Users Order More During the Day?")
        halo_exp = meta["bonus"]["halo_experimental_itt"]
        halo_obs = meta["bonus"]["halo_observational_ols"]
        st.info(
            f"""
            - **Experimental ITT (Free Delivery vs Control on Day Orders):**
              - Post-launch day orders/user: `{halo_exp['post_day_orders']['free_delivery']:.3f}` vs `{halo_exp['post_day_orders']['control']:.3f}` (`p = {halo_exp['post_day_orders']['p_value']:.4f}`)
              - Diff-in-Diff (Post minus Pre): `{halo_exp['day_diff']['diff']:+.4f}` orders/user (`p = {halo_exp['day_diff']['p_value']:.4f}`)
            - **Observational OLS (controlling for pre-launch orders & city):**
              - `is_night_user` coefficient: `{halo_obs['ols_is_night_user_coef']:+.4f}` orders (`p = {halo_obs['ols_is_night_user_p']:.4f}`)
            - **Conclusion:** **No statistically significant daytime halo effect.**
            """
        )

    with col_f:
        st.subheader("Bonus 2: 4-Week Night Demand Forecast (W17–W20)")
        wk_hist = pd.DataFrame(
            [{"week": int(k), "orders": v, "type": "Actual"} for k, v in meta["bonus"]["weekly_night_orders"].items()]
        )
        fc_rows = pd.DataFrame(meta["bonus"]["forecast_linear"]["weeks_17_20"])
        fc_plot = pd.concat(
            [
                wk_hist,
                fc_rows.rename(columns={"forecast": "orders"}).assign(type="Forecast")[["week", "orders", "type"]],
            ],
            ignore_index=True,
        )
        fig_fc = px.line(
            fc_plot,
            x="week",
            y="orders",
            color="type",
            color_discrete_map=PALETTE,
            markers=True,
            title="Night Orders: Actual (W9–W16) & Forecast (W17–W20)",
        )
        fig_fc.add_trace(
            go.Scatter(
                x=list(fc_rows["week"]) + list(fc_rows["week"])[::-1],
                y=list(fc_rows["ci_high"]) + list(fc_rows["ci_low"])[::-1],
                fill="toself",
                fillcolor="rgba(245, 158, 11, 0.18)",
                line=dict(color="rgba(255,255,255,0)"),
                name="95% Prediction Interval",
            )
        )
        st.plotly_chart(style_fig(fig_fc), use_container_width=True)

    st.divider()
    st.subheader("Bonus 3: Ask the Data (Interactive DuckDB Chat)")
    st.caption("Ask a natural-language question or enter a read-only SQL query against `delivered_clean` / `orders_clean`.")

    preset = st.selectbox(
        "Quick Questions",
        [
            "-- Select a question or type below --",
            "What is the night contribution margin by city?",
            "How many orders were placed in each hour of the day?",
            "What is the weekly trend of night orders by city?",
            "Which promo codes are used most at night vs day?",
            "What is the on-time % by city at night?",
        ],
    )
    user_q = st.text_input("Your question or SQL (SELECT ...):", value="" if preset.startswith("--") else preset)

    def nl_to_sql(q: str) -> str:
        ql = q.lower().strip()
        if ql.startswith("select") or ql.startswith("with"):
            return q
        if "promo" in ql:
            return """
            SELECT band, COALESCE(promo_code, 'NONE') AS promo_code, COUNT(*) AS orders, ROUND(AVG(discount), 2) AS avg_discount
            FROM delivered_clean WHERE since_launch
            GROUP BY 1, 2 ORDER BY 1 DESC, 3 DESC;
            """
        if "hour" in ql:
            return """
            SELECT hour, COUNT(*) AS orders, ROUND(AVG(gmv), 2) AS avg_gmv, ROUND(AVG(cm_pre_store), 2) AS avg_cm_pre_store
            FROM delivered_clean WHERE since_launch
            GROUP BY hour ORDER BY hour;
            """
        if "weekly" in ql or "trend" in ql:
            return """
            SELECT week, city_clean AS city, COUNT(*) AS night_orders, ROUND(SUM(net_gmv), 2) AS net_gmv
            FROM delivered_clean WHERE since_launch AND is_night
            GROUP BY 1, 2 ORDER BY 1, 2;
            """
        if "on-time" in ql or "ontime" in ql:
            return """
            SELECT city_clean AS city, ROUND(100.0 * AVG(CASE WHEN on_time THEN 1.0 ELSE 0.0 END), 2) AS night_on_time_pct, COUNT(*) AS night_orders
            FROM delivered_clean WHERE since_launch AND is_night
            GROUP BY 1 ORDER BY 2 DESC;
            """
        return """
        SELECT city_clean AS city, COUNT(*) AS night_orders, ROUND(AVG(gmv), 2) AS avg_gmv,
               ROUND((SUM(cm_pre_store) - (4 * 56 * 2300.0)) / COUNT(*), 2) AS night_cm_per_order
        FROM delivered_clean WHERE since_launch AND is_night
        GROUP BY 1 ORDER BY 4 ASC;
        """

    if user_q:
        sql_to_run = nl_to_sql(user_q)
        if re.search(r"\b(drop|delete|insert|update|alter|create|attach)\b", sql_to_run, re.I):
            st.error("Read-only queries only.")
        else:
            con = duckdb.connect(str(DB_PATH), read_only=True)
            try:
                res_df = con.execute(sql_to_run).fetchdf()
                with st.chat_message("assistant"):
                    st.code(sql_to_run.strip(), language="sql")
                    st.dataframe(res_df, use_container_width=True)
            except Exception as exc:
                st.error(f"Query error: {exc}")
            finally:
                con.close()
