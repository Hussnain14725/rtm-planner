"""Route-to-market planner: manager dashboard.

Run:  streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import pydeck as pdk
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rtm import planner  # noqa: E402
from rtm.config import DEFAULT, Assumptions, VisitPolicy  # noqa: E402
from rtm.coverage import white_space_summary  # noqa: E402
from rtm.generate import load  # noqa: E402
from rtm.impact import BriefInputs, brief_model, measured  # noqa: E402

# ------------------------------------------------------------------ look
BLUE, BLUE_DARK, GREY, GREY_LIGHT = "#257de0", "#0f4a96", "#8c8c8c", "#d9d9d9"
CRITICAL, WARNING, GOOD = "#dc3c3d", "#fbb315", "#0aac23"
TEXT, TEXT_2 = "#191919", "#666666"

st.set_page_config(page_title="Route-to-market planner", layout="wide")
st.markdown("""
<style>
  .block-container {padding-top: 1.6rem; max-width: 1400px;}
  h1 {font-size: 1.6rem; font-weight: 600;}
  h2, h3 {font-weight: 600;}
  [data-testid="stMetricValue"] {font-size: 1.5rem;}
  .note {color: #666666; font-size: 0.85rem;}
</style>
""", unsafe_allow_html=True)


def rs(x: float) -> str:
    """Rupees in Pakistani units: thousand, lakh-free million notation managers use in decks."""
    if pd.isna(x):
        return "-"
    if abs(x) >= 1e6:
        return f"Rs {x / 1e6:,.1f}M"
    if abs(x) >= 1e3:
        return f"Rs {x / 1e3:,.0f}k"
    return f"Rs {x:,.0f}"


def pct(x: float) -> str:
    return "-" if pd.isna(x) else f"{x:.0%}"


def plot_layout(fig: go.Figure, height: int = 320, title: str | None = None) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=40 if title else 10, b=10),
        title=dict(text=title, font=dict(size=14, color=TEXT)) if title else None,
        plot_bgcolor="white", paper_bgcolor="white", font=dict(color=TEXT_2, size=12),
        showlegend=False, hoverlabel=dict(bgcolor="white"),
    )
    fig.update_xaxes(showgrid=False, linecolor=GREY_LIGHT)
    fig.update_yaxes(gridcolor="#eeeeee", zeroline=False)
    return fig


def deck(layers, lat=31.52, lon=74.33, zoom=10.6, tooltip=None, height=480):
    st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=pdk.ViewState(latitude=lat, longitude=lon, zoom=zoom),
                             map_style=None, tooltip=tooltip), height=height)


def as_pct(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Show shares as whole percentages in tables (0.6823 -> 68)."""
    df = df.copy()
    for c in cols:
        df[c] = (df[c] * 100).round(0)
    return df


PCT = "%.0f%%"


def fit_view(lat, lon) -> dict:
    """Centre and zoom that show every point."""
    import math
    lat, lon = pd.Series(lat, dtype=float), pd.Series(lon, dtype=float)
    span = max(lat.max() - lat.min(), (lon.max() - lon.min()) * 0.85, 0.004)
    zoom = max(9.0, min(15.0, math.log2(360 / span) - 1.6))
    return dict(lat=float((lat.max() + lat.min()) / 2), lon=float((lon.max() + lon.min()) / 2), zoom=zoom)


def area_ranking(cells: pd.DataFrame) -> pd.DataFrame:
    g = cells.groupby("area")
    out = pd.DataFrame({
        "uncovered": g.uncovered.sum(), "uncovered_A": g.uncovered_A.sum(),
        "expected_sales_rs_wk": g.expected_sales_rs_wk.sum(), "added_min_wk": g.added_min_wk.sum(),
        "bookers_needed": g.bookers_needed.sum(),
        "serve_from": g.suggested_distributor.agg(lambda x: x.mode().iat[0]),
        "needs_new_distributor": g.needs_new_distributor.mean() > 0.5,
    })
    out["rs_per_booker_min"] = out.expected_sales_rs_wk / out.added_min_wk
    return out.sort_values("rs_per_booker_min", ascending=False).reset_index()


def hex_rgb(h: str, alpha: int = 255) -> list[int]:
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)] + [alpha]


# ------------------------------------------------------------------ assumptions (sidebar)
st.sidebar.header("Assumptions")
st.sidebar.caption("Every number is editable. Defaults and their sources are in docs/assumptions.md.")
with st.sidebar:
    strike = st.slider("Strike rate (productive / planned calls)", 0.50, 0.90, DEFAULT.force.strike_rate, 0.05)
    max_calls = st.slider("Max calls per booker per day", 18, 40, DEFAULT.force.max_calls_per_day)
    c_weekly = st.checkbox("Visit class C outlets weekly (default fortnightly)", False)
    salary = st.number_input("Booker pay, Rs a month", 30_000, 90_000, int(DEFAULT.force.booker_salary_pm), 1_000)
    petrol = st.number_input("Petrol, Rs a litre", 200, 450, int(DEFAULT.force.petrol_rs_per_litre), 1)
    win = st.slider("Share of an uncovered outlet's potential we can win", 0.2, 1.0, DEFAULT.coverage.win_share, 0.05)

visits = dict(DEFAULT.visit.visits_per_week)
if c_weekly:
    visits["C"] = 1.0
A: Assumptions = DEFAULT.with_(
    force=replace(DEFAULT.force, strike_rate=strike, max_calls_per_day=max_calls,
                  booker_salary_pm=float(salary), petrol_rs_per_litre=float(petrol)),
    visit=VisitPolicy(visits_per_week=visits, service_min=dict(DEFAULT.visit.service_min)),
    coverage=replace(DEFAULT.coverage, win_share=win),
)
KEY = json.dumps(A.to_dict(), sort_keys=True)


@st.cache_resource(show_spinner=False)
def get_data():
    return load()


@st.cache_resource(show_spinner="Measuring today's plan...")
def get_baseline(key: str):
    return planner.run_baseline(get_data(), A)


@st.cache_resource(show_spinner="Redrawing beats for every distributor...")
def get_replan(key: str):
    return planner.scenario_replan(get_baseline(key))


@st.cache_resource(show_spinner="Filling freed booker time with the best uncovered outlets (about a minute)...")
def get_more(key: str):
    return planner.scenario_same_bookers_more_outlets(get_baseline(key))


@st.cache_resource(show_spinner="Sizing the new distributor...")
def get_new(key: str, area: str, classes: tuple, c_share: float):
    return planner.scenario_new_distributor(get_baseline(key), area=area, classes=classes, c_share=c_share)


data = get_data()
B = get_baseline(KEY)
outlets, dists = data["outlets"], data["distributors"]
today = B.current.summary

# ------------------------------------------------------------------ header
st.title("Route-to-market planner")
st.markdown('<div class="note">Synthetic Lahore-style city: real area names, made-up outlets, distributors and sales. '
            'Outputs show the method, not a real market answer.</div>', unsafe_allow_html=True)

tabs = st.tabs(["Overview", "Coverage gaps", "Distributor scorecard", "Bookers and beats",
                "Scenarios", "Impact", "Data"])

# ------------------------------------------------------------------ overview
with tabs[0]:
    c = st.columns(5)
    c[0].metric("Outlet universe", f"{len(outlets):,}")
    c[1].metric("Numeric distribution", pct(today["numeric_distribution"]))
    c[2].metric("Order bookers", today["bookers"])
    c[3].metric("Secondary sales a month", rs(today["sales_rs_pm"]))
    c[4].metric("Distributors flagged", int((B.scorecard["issues"] != "").sum()), help="See the scorecard tab")

    left, right = st.columns([3, 2])
    with left:
        st.subheader("Coverage by area")
        nd = B.nd_by_area.sort_values("numeric_distribution")
        fig = go.Figure(go.Bar(x=nd.numeric_distribution, y=nd.area, orientation="h", marker_color=BLUE,
                               text=[pct(v) for v in nd.numeric_distribution], textposition="outside",
                               hovertemplate="%{y}: %{x:.0%} of %{customdata:,} outlets<extra></extra>",
                               customdata=nd.universe))
        fig.update_xaxes(tickformat=".0%", range=[0, 1.05])
        st.plotly_chart(plot_layout(fig, 420), width="stretch")
    with right:
        st.subheader("What needs a decision")
        sc = B.scorecard
        for r in sc[sc["issues"] != ""].itertuples():
            st.markdown(f"**{r.distributor_id} {r.name}**: {r.issues}.  \n<span class='note'>{r.action}</span>",
                        unsafe_allow_html=True)
        ws = white_space_summary(B.cells)
        for r in ws.itertuples():
            st.markdown(f"**{r.area}**: {r.uncovered:,} outlets with no distributor nearby, "
                        f"about {rs(r.expected_sales_rs_wk * 52 / 12)} a month of winnable sales.")
        top = area_ranking(B.cells)
        top = top[~top.needs_new_distributor].head(3)
        st.markdown("**Best areas to add next** (sales per booker-minute): " +
                    ", ".join(f"{r.area} ({r.uncovered:,} outlets, {r.bookers_needed:.1f} bookers)"
                              for r in top.itertuples()) + ".")

# ------------------------------------------------------------------ coverage
with tabs[1]:
    st.subheader("Where the uncovered outlets are")
    st.markdown('<div class="note">Each circle is a ~600 m square. Size is winnable sales; darker means more sales '
                'per minute of booker time. Grey dots are covered outlets.</div>', unsafe_allow_html=True)
    cells = B.cells.copy()
    hi = cells.rs_per_booker_min.quantile(0.95)
    cells["shade"] = (cells.rs_per_booker_min / hi).clip(0, 1)
    ramp = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
    cells["color"] = [hex_rgb(ramp[min(int(s * 5), 4)], 210) for s in cells.shade]
    cells["radius"] = (cells.expected_sales_rs_wk ** 0.5) * 1.6
    cells["label"] = [f"{r.area} | {r.uncovered} uncovered ({r.uncovered_A} class A) | "
                      f"{rs(r.expected_sales_rs_wk)}/week | Rs {r.rs_per_booker_min:,.0f} per booker-minute | "
                      f"{'needs new distributor' if r.needs_new_distributor else 'serve from ' + r.suggested_distributor}"
                      for r in cells.itertuples()]
    cov = outlets[outlets.covered]
    deck([
        pdk.Layer("ScatterplotLayer", cov, get_position=["lon", "lat"], get_radius=25,
                  get_fill_color=hex_rgb(GREY, 90), pickable=False),
        pdk.Layer("ScatterplotLayer", cells, get_position=["lon", "lat"], get_radius="radius",
                  get_fill_color="color", get_line_color=[255, 255, 255], line_width_min_pixels=1,
                  stroked=True, pickable=True),
        pdk.Layer("ScatterplotLayer", dists, get_position=["wh_lon", "wh_lat"], get_radius=180,
                  get_fill_color=hex_rgb(TEXT), pickable=True),
    ], tooltip={"text": "{label}{name}"}, height=560)

    st.subheader("Areas ranked by sales per minute of booker time")
    ar = area_ranking(B.cells)
    st.dataframe(ar.drop(columns=["added_min_wk"]), hide_index=True, width="stretch", column_config={
        "area": "Area", "uncovered": "Uncovered outlets", "uncovered_A": "Uncovered A",
        "expected_sales_rs_wk": st.column_config.NumberColumn("Winnable sales / week (Rs)", format="%,.0f"),
        "rs_per_booker_min": st.column_config.NumberColumn("Rs per booker-minute", format="%,.0f"),
        "bookers_needed": st.column_config.NumberColumn("Bookers to cover all", format="%.1f"),
        "serve_from": "Serve from", "needs_new_distributor": "New distributor?",
    })
    st.subheader("Top 25 hotspots (600 m squares)")
    show = as_pct(cells.head(25), ["numeric_distribution"])[["rank", "area", "uncovered", "uncovered_A", "numeric_distribution",
                           "expected_sales_rs_wk", "rs_per_booker_min", "bookers_needed",
                           "suggested_distributor", "needs_new_distributor"]]
    st.dataframe(show, hide_index=True, width="stretch", column_config={
        "numeric_distribution": st.column_config.NumberColumn("ND now", format=PCT),
        "rank": "Rank", "area": "Area", "uncovered": "Uncovered",
        "expected_sales_rs_wk": st.column_config.NumberColumn("Winnable sales / week (Rs)", format="%,.0f"),
        "rs_per_booker_min": st.column_config.NumberColumn("Rs per booker-minute", format="%,.0f"),
        "bookers_needed": st.column_config.NumberColumn("Bookers needed", format="%.2f"),
        "uncovered_A": "Uncovered A", "suggested_distributor": "Serve from", "needs_new_distributor": "New distributor?",
    })
    st.subheader("White space: areas no warehouse can reach")
    st.dataframe(white_space_summary(B.cells), hide_index=True, width="stretch")

# ------------------------------------------------------------------ scorecard
with tabs[2]:
    st.subheader("Distributor scorecard, last quarter")
    sc = B.scorecard
    view = as_pct(sc, ["numeric_distribution", "fill_rate", "primary_secondary_gap", "roi_annual"])[["distributor_id", "name", "numeric_distribution", "fill_rate", "primary_secondary_gap", "stock_days",
               "cost_per_case", "roi_annual", "sales_rs_pm", "issues", "action"]]
    st.dataframe(view, hide_index=True, width="stretch", column_config={
        "numeric_distribution": st.column_config.NumberColumn("Numeric distribution", format=PCT),
        "fill_rate": st.column_config.NumberColumn("Fill rate", format=PCT),
        "primary_secondary_gap": st.column_config.NumberColumn("Primary over secondary", format=PCT),
        "stock_days": st.column_config.NumberColumn("Stock days", format="%.0f"),
        "cost_per_case": st.column_config.NumberColumn("Cost per case (Rs)", format="%.0f"),
        "roi_annual": st.column_config.NumberColumn("Distributor ROI", format=PCT),
        "sales_rs_pm": st.column_config.NumberColumn("Sales a month (Rs)", format="%,.0f"),
        "distributor_id": "ID", "name": "Distributor", "issues": "Issues", "action": "Suggested action",
    })
    st.markdown('<div class="note">Thresholds: fill rate below 85%, primary more than 20% over secondary, stock above '
                '21 days, numeric distribution below 60%, cost per case 25% above the median, ROI below 25%. '
                'Change them in rtm/config.py.</div>', unsafe_allow_html=True)

    st.subheader("Trend for one distributor")
    did = st.selectbox("Distributor", sc.distributor_id, format_func=lambda d: f"{d} {sc.set_index('distributor_id').name[d]}")
    mk = B.monthly_kpi[B.monthly_kpi.distributor_id == did]
    g = st.columns(3)
    for col, metric, title, fmt, limit in [
        (g[0], "fill_rate", "Fill rate", ".0%", A.coverage.min_fill_rate),
        (g[1], "stock_days", "Stock days", ".0f", A.coverage.max_stock_days),
        (g[2], "primary_secondary_gap", "Primary over secondary", ".0%", A.coverage.max_primary_secondary_gap),
    ]:
        fig = go.Figure(go.Scatter(x=mk.month, y=mk[metric], mode="lines+markers", line=dict(color=BLUE, width=2),
                                   marker=dict(size=8), hovertemplate=f"%{{x}}: %{{y:{fmt}}}<extra></extra>"))
        fig.add_hline(y=limit, line=dict(color=CRITICAL, width=1, dash="dot"),
                      annotation_text="limit", annotation_font_color=TEXT_2)
        fig.update_yaxes(tickformat=fmt)
        col.plotly_chart(plot_layout(fig, 260, title), width="stretch")

# ------------------------------------------------------------------ bookers and beats
with tabs[3]:
    R = get_replan(KEY)
    st.subheader("How many order bookers each distributor needs")
    t = planner.distributor_table(B.current).set_index("distributor_id")
    n = planner.distributor_table(R).set_index("distributor_id")
    comp = pd.DataFrame({
        "Outlets": t.outlets,
        "Bookers today": t.bookers, "Bookers needed": n.bookers,
        "Calls/day today": t.calls_per_day.round(1), "Calls/day planned": n.calls_per_day.round(1),
        "km/day today": t.km_per_booker_day.round(1), "km/day planned": n.km_per_booker_day.round(1),
        "Longest day today (p95, min)": t.p95_minutes.round(0), "Longest day planned (p95, min)": n.p95_minutes.round(0),
    })
    st.dataframe(comp.rename_axis("Distributor"), width="stretch")
    st.markdown(f'<div class="note">Visit policy: A twice a week, B weekly, C {"weekly" if c_weekly else "fortnightly"}. '
                f'Service 15/10/7 minutes. Day of {A.force.day_minutes:.0f} minutes with {A.force.fixed_minutes:.0f} '
                f'fixed. A plan fits when 95% of beat days end on time and under {A.force.max_calls_per_day} calls.</div>',
                unsafe_allow_html=True)

    st.subheader("One booker's beat, today and redrawn")
    did = st.selectbox("Distributor ", dists.distributor_id, key="beat_dist")
    day = st.radio("Day", [1, 2, 3, 4, 5, 6], horizontal=True,
                   format_func=lambda d: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][d - 1])
    cols = st.columns(2)
    for col, res, label in [(cols[0], B.current, "Today"), (cols[1], R, "Redrawn")]:
        p = res.plans[did]
        bookers = sorted(p.outlets.booker_id.unique())
        bk = col.selectbox(f"{label}: booker", bookers, key=f"bk_{label}")
        routes = p.result.routes
        if not routes:   # sizing does not keep routes; route this booker now
            from rtm.sizing import evaluate_plan
            sub = p.outlets[p.outlets.booker_id == bk]
            routes = evaluate_plan(sub, {did: planner.depots_of(dists)[did]}, A, keep_routes=True).routes
        ids = routes.get((bk, day, 1), [])
        o = p.outlets.set_index("outlet_id")
        stops = o.loc[ids, ["lat", "lon"]] if ids else o.iloc[:0][["lat", "lon"]]
        wh = dists.set_index("distributor_id").loc[did]
        path = [[wh.wh_lon, wh.wh_lat]] + stops[["lon", "lat"]].values.tolist()
        mine = o[o.booker_id == bk].reset_index()
        beat_row = p.result.beats
        br = beat_row[(beat_row.booker_id == bk) & (beat_row.beat_day == day) & (beat_row.week == 1)]
        with col:
            if len(br):
                r0 = br.iloc[0]
                st.markdown(f"**{label}**: {int(r0.calls)} calls, {r0.km:.1f} km, day of {r0.total_min:.0f} minutes")
            deck([
                pdk.Layer("ScatterplotLayer", mine, get_position=["lon", "lat"], get_radius=30,
                          get_fill_color=hex_rgb(GREY, 120)),
                pdk.Layer("PathLayer", [{"path": path}], get_path="path", get_color=hex_rgb(BLUE),
                          width_min_pixels=2),
                pdk.Layer("ScatterplotLayer", stops.reset_index(), get_position=["lon", "lat"], get_radius=45,
                          get_fill_color=hex_rgb(BLUE_DARK)),
                pdk.Layer("ScatterplotLayer", pd.DataFrame([wh]), get_position=["wh_lon", "wh_lat"],
                          get_radius=120, get_fill_color=hex_rgb(TEXT)),
            ], **fit_view([q[1] for q in path], [q[0] for q in path]), height=400)
    st.markdown('<div class="note">Grey: all of this booker\'s outlets for the week. Blue: the route for the chosen day '
                '(fortnight week 1), starting at the warehouse (black).</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ scenarios
with tabs[4]:
    st.subheader("Compare options before acting")
    st.markdown('<div class="note">Each option reruns coverage, sizing, routing and distributor economics on the '
                'same city.</div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    area = c1.selectbox("New distributor area", sorted(outlets.area.unique()),
                        index=sorted(outlets.area.unique()).index("Shahdara"))
    classes = tuple(c2.multiselect("Classes it covers fully", ["A", "B", "C"], ["A", "B", "C"]))
    c_share = c3.slider("Share of class C it covers (if C not selected)", 0.0, 1.0, 0.5, 0.1)
    run_more = st.checkbox("Include 'Same team, more outlets' (10 to 60 seconds the first time)", True)
    results = [B.current, get_replan(KEY)]
    if run_more:
        results.append(get_more(KEY))
    try:
        newr = get_new(KEY, area, classes or ("A",), c_share)
        results.append(newr)
    except ValueError as err:
        newr = None
        st.info(str(err))
    cmp = planner.compare(results)
    rows = {
        "active_outlets": ("Active outlets", "{:,.0f}"),
        "numeric_distribution": ("Numeric distribution", "{:.0%}"),
        "bookers": ("Order bookers", "{:,.0f}"),
        "outlets_per_booker": ("Outlets per booker", "{:,.0f}"),
        "calls_per_day": ("Calls per booker per day", "{:.1f}"),
        "calls_per_day_sd": ("Spread of daily calls (sd)", "{:.1f}"),
        "km_per_booker_day": ("km per booker per day", "{:.1f}"),
        "km_per_productive_call": ("km per productive call", "{:.2f}"),
        "share_days_over_time": ("Beat days over time", "{:.0%}"),
        "sales_rs_pm": ("Secondary sales a month", "rs"),
        "booker_cost_rs_pm": ("Booker pay + fuel a month", "rs"),
        "cost_per_case": ("Distributor cost per case (Rs)", "{:,.0f}"),
        "company_cost_per_case": ("Company cost per case (Rs)", "{:,.0f}"),
    }
    table = pd.DataFrame({lab: [rs(v) if f == "rs" else f.format(v) for v in cmp.loc[k]] for k, (lab, f) in rows.items()},
                         index=cmp.columns).T
    st.dataframe(table, width="stretch")
    for r in results:
        st.markdown(f"<span class='note'><b>{r.name}</b>: {r.description}</span>", unsafe_allow_html=True)

    nd_ = newr.summary["new_distributor"] if newr else None
    if nd_ is not None:
        st.subheader(f"Is a distributor in {nd_['area']} viable?")
        k = st.columns(5)
        k[0].metric("Outlets", f"{nd_['outlets']:,}")
        k[1].metric("Bookers", nd_["bookers"])
        k[2].metric("Sales a month", rs(nd_["sales_rs_pm"]))
        k[3].metric("Net profit a month", rs(nd_["net_profit_rs_pm"]))
        k[4].metric("Distributor ROI", pct(nd_["roi_annual"]))
        verdict = ("Viable on these assumptions." if nd_["roi_annual"] >= A.econ.min_distributor_roi else
                   f"Below the {A.econ.min_distributor_roi:.0%} ROI a distributor needs. Try covering more class C "
                   "outlets, serving it as a sub-distributor of the nearest warehouse, or a higher incentive.")
        st.markdown(verdict)

# ------------------------------------------------------------------ impact
with tabs[5]:
    st.subheader("Measured on the synthetic city")
    R = get_replan(KEY)
    M = get_more(KEY) if run_more else None
    if M is not None:
        money, measures = measured(today, R.summary, M.summary)
        mcols = st.columns(len(money))
        for col, r in zip(mcols, money.itertuples(), strict=False):
            col.metric(r.lever, rs(r.per_year_rs) + " a year", help=f"{rs(r.per_month_rs)} a month")
        def fmt(m, v):
            return f"{v:.0%}" if m == "Numeric distribution" else (f"{v:,.2f}" if v < 10 else f"{v:,.0f}")
        measures["today"] = [fmt(m, v) for m, v in zip(measures.measure, measures.today, strict=True)]
        measures["with_planner"] = [fmt(m, v) for m, v in zip(measures.measure, measures.with_planner, strict=True)]
        st.dataframe(measures, hide_index=True, width="stretch",
                     column_config={"measure": "Measure", "today": "Today", "with_planner": "With the planner"})
        st.markdown('<div class="note">The size of these gains depends on how untidy the synthetic "today" plan is. '
                    'It was built to look like hand-drawn beats (overlaps, unbalanced days), not calibrated to a real '
                    'company. Do not quote these as results.</div>', unsafe_allow_html=True)
    st.subheader("Worked example from the project brief (one territory)")
    i0 = BriefInputs()
    cc = st.columns(4)
    i = BriefInputs(
        bookers=cc[0].number_input("Order bookers", 1, 60, i0.bookers),
        km_per_booker_day=cc[1].number_input("km per booker per day", 5, 120, int(i0.km_per_booker_day)),
        weekly_order_rs=cc[2].number_input("Weekly order per outlet (Rs)", 500, 20_000, int(i0.weekly_order_rs), 100),
        distributors=cc[3].number_input("Distributors in the company", 1, 500, i0.distributors),
        strike_rate=strike, petrol_rs=float(petrol), booker_pay_pm=float(salary),
    )
    bm = brief_model(i)
    st.dataframe(bm, hide_index=True, width="stretch", column_config={
        "lever": "Lever", "calculation": "Calculation",
        "per_month_rs": st.column_config.NumberColumn("Per month (Rs)", format="%,.0f"),
        "per_year_rs": st.column_config.NumberColumn("Per year (Rs)", format="%,.0f"),
        "company_scale_per_year_rs": st.column_config.NumberColumn("Company scale per year (Rs)", format="%,.0f"),
    })
    st.markdown('<div class="note">Gains use the low end of vendor-reported results (beats 20% shorter, 8% fewer). '
                'Estimates, not measured results.</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ data
with tabs[6]:
    st.subheader("Data used")
    st.markdown("All data is synthetic, generated by `python -m rtm.generate` with a fixed seed.")
    which = st.selectbox("Table", ["outlets", "distributors", "monthly", "areas"])
    st.dataframe(data[which], width="stretch", hide_index=True)
    st.download_button("Download as CSV", data[which].to_csv(index=False), f"{which}.csv", "text/csv")
