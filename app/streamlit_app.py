"""Route-to-market planner: manager dashboard.

Run:  streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import hashlib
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
from rtm.config import ALLOWED_VISITS, Assumptions, VisitPolicy  # noqa: E402
from rtm.coverage import white_space_summary  # noqa: E402
from rtm.export import action_plan_workbook  # noqa: E402
from rtm.export import journey_plan as export_journey_plan  # noqa: E402
from rtm.generate import generate, to_input_tables  # noqa: E402
from rtm.impact import BriefInputs, brief_model, measured  # noqa: E402
from rtm.ingest import prepare, read_tables  # noqa: E402
from rtm.profiles import PROFILES, cycle_text, visit_label, visit_policy_text  # noqa: E402
from rtm.sizing import cycle_weeks  # noqa: E402
from rtm.templates import tables_workbook, template_workbook  # noqa: E402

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


def cell_size(grid_deg: float) -> str:
    m = grid_deg * 105_000
    return f"{m / 1000:.0f} km" if m >= 1500 else f"{round(m, -2):.0f} m"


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


# ------------------------------------------------------------------ step 0: industry (sidebar)
st.sidebar.header("Industry")
INDUSTRY = st.sidebar.selectbox("Industry", list(PROFILES), format_func=lambda k: PROFILES[k].name,
                                label_visibility="collapsed",
                                help="Sets the words used, the visit rules, travel and cost defaults, and the demo.")
P = PROFILES[INDUSTRY]
T = P.terms
st.sidebar.caption(P.description)

# ------------------------------------------------------------------ step 1: data (sidebar)
st.sidebar.header("1. Data")
source = st.sidebar.radio("Data source", ["Demo (synthetic)", "My data"], label_visibility="collapsed",
                          format_func=lambda s: P.demo_name if s.startswith("Demo") else s)
uploads = []
if source == "My data":
    uploads = st.sidebar.file_uploader(
        "Upload one Excel workbook (sheets: outlets, distributors, monthly) or CSV files",
        type=["xlsx", "csv"], accept_multiple_files=True)
st.sidebar.download_button("Download input template (.xlsx)", template_workbook(), "rtm_input_template.xlsx",
                           help="Empty sheets plus a 'Read me' sheet that explains every column")


@st.cache_data(show_spinner=False)
def demo_input_bytes(industry: str) -> bytes:
    return tables_workbook(to_input_tables(generate(industry=industry)))


st.sidebar.download_button("Download the demo as input (.xlsx)", demo_input_bytes(INDUSTRY),
                           f"rtm_demo_input_{INDUSTRY}.xlsx",
                           help="A filled example in the same format")

# ------------------------------------------------------------------ step 2: assumptions (sidebar)
st.sidebar.header("2. Assumptions")
st.sidebar.caption("Defaults and their sources are in docs/assumptions.md.")
saved = st.sidebar.file_uploader("Load saved assumptions (.json)", type=["json"], key="assumptions_file")
BASE = P.assumptions
if saved is not None:
    try:
        BASE = Assumptions.from_dict(json.loads(saved.getvalue()))
    except (ValueError, TypeError, KeyError) as err:
        st.sidebar.error(f"Could not read that file: {err}")
with st.sidebar:
    strike = st.slider("Strike rate (productive / planned calls)", 0.50, 0.90, BASE.force.strike_rate, 0.05,
                       key=f"strike_{INDUSTRY}")
    max_calls = st.slider(f"Max calls per {T.rep} per day", 4, 40, BASE.force.max_calls_per_day,
                          key=f"calls_{INDUSTRY}")
    st.markdown(f"**How often each class of {T.outlet} is visited**")
    vc = st.columns(3)
    options = sorted(ALLOWED_VISITS, reverse=True)
    visits = {c: col.selectbox(f"Class {c}", options, options.index(BASE.visit.visits_per_week[c]),
                               format_func=visit_label, key=f"visit_{INDUSTRY}_{c}")
              for col, c in zip(vc, ("A", "B", "C"), strict=True)}
    salary = st.number_input(f"{T.cap('rep')} pay, Rs a month", 20_000, 500_000, int(BASE.force.booker_salary_pm),
                             1_000, key=f"pay_{INDUSTRY}")
    petrol = st.number_input("Petrol, Rs a litre", 200, 450, int(BASE.force.petrol_rs_per_litre), 1,
                             key=f"petrol_{INDUSTRY}")
    win = st.slider(f"Share of an uncovered {T.outlet}'s potential we can win", 0.2, 1.0, BASE.coverage.win_share,
                    0.05, key=f"win_{INDUSTRY}")

A: Assumptions = BASE.with_(
    force=replace(BASE.force, strike_rate=strike, max_calls_per_day=max_calls,
                  booker_salary_pm=float(salary), petrol_rs_per_litre=float(petrol)),
    visit=VisitPolicy(visits_per_week=visits, service_min=dict(BASE.visit.service_min)),
    coverage=replace(BASE.coverage, win_share=win),
)
st.sidebar.download_button("Save these assumptions (.json)", json.dumps(A.to_dict(), indent=2),
                           f"rtm_assumptions_{INDUSTRY}.json", "application/json")

if source == "My data":
    files = {f.name: f.getvalue() for f in (uploads or [])}
    DATA_KEY = "upload:" + hashlib.sha256(b"".join(k.encode() + v for k, v in sorted(files.items()))).hexdigest()
else:
    files = None
    DATA_KEY = "demo"
KEY = INDUSTRY + "|" + DATA_KEY + "|" + json.dumps(A.to_dict(), sort_keys=True)


@st.cache_resource(show_spinner="Checking the data...")
def get_data(key: str):
    if files is None:
        return prepare(to_input_tables(generate(industry=INDUSTRY)), A)
    if not files:
        return None, None
    try:
        return prepare(read_tables(files), A)
    except Exception as err:   # unreadable file: report it instead of crashing
        from rtm.ingest import Report
        r = Report()
        r.add("error", "file", "readable", f"Could not read the upload: {err}")
        return None, r


@st.cache_resource(show_spinner="Measuring today's plan...")
def get_baseline(key: str):
    return planner.run_baseline(get_data(key)[0], A)


@st.cache_resource(show_spinner="Redrawing the plan for every distributor...")
def get_replan(key: str):
    return planner.scenario_replan(get_baseline(key))


@st.cache_resource(show_spinner="Filling freed time with the best uncovered customers...")
def get_more(key: str):
    return planner.scenario_same_bookers_more_outlets(get_baseline(key))


@st.cache_resource(show_spinner="Sizing the new distributor...")
def get_new(key: str, area: str, classes: tuple, c_share: float):
    return planner.scenario_new_distributor(get_baseline(key), area=area, classes=classes, c_share=c_share)


@st.cache_resource(show_spinner="Building the action plan workbook...")
def get_workbook(key: str, choice: str) -> bytes:
    b = get_baseline(key)
    results = [b.current, get_replan(key), get_more(key)]
    chosen = results[2] if choice == "more" else results[1]
    return action_plan_workbook(b, chosen, results, get_data(key)[1], terms=T)


def show_report(report, counts: dict | None):
    if counts:
        c = st.columns(5)
        c[0].metric(T.cap("outlets"), f"{counts['outlets']:,}")
        c[1].metric("Covered today", f"{counts['covered']:,}")
        c[2].metric("Distributors", counts["distributors"])
        c[3].metric("Months of sales", counts["months"])
        rebuilt = (st.session_state.get("rebuilt_today") or [])
        c[4].metric(f"Today's {T.beat}s given", ("Partly" if rebuilt else "Yes") if counts["has_current_beats"] else "No")
    df = report.to_frame()
    if df.empty:
        st.markdown("No problems found.")
        return
    st.markdown(f"**{report.n('error')} errors**, {report.n('warning')} warnings, {report.n('info')} notes. "
                "Errors stop the analysis; warnings say what was set aside or repaired.")
    df["level"] = df.level.str.capitalize()
    df["rows"] = df.rows.map(lambda v: f"{v:,}" if v else "")
    st.dataframe(df, hide_index=True, width="stretch", column_config={
        "level": "Level", "table": "Table", "check": "Check", "message": "What happened",
        "rows": "Rows", "examples": "Examples"})


# ------------------------------------------------------------------ header
st.title("Route-to-market planner")
data, REPORT = get_data(KEY)
if source == "My data" and REPORT is None:
    st.markdown(f"**Start here.** Download the input template from the sidebar, fill the *outlets* sheet (one row "
                f"per {T.outlet}) and the *distributors* sheet (and *monthly* if you have it), then upload the file. "
                "The planner checks it, runs the analysis and gives you an action plan to download.")
    st.stop()
if data is None:
    st.subheader("Data check")
    show_report(REPORT, None)
    st.stop()

B = get_baseline(KEY)
outlets, dists = data["outlets"], data["distributors"]
today = B.current.summary
st.session_state["rebuilt_today"] = today.get("rebuilt_today")
VIEW = fit_view(outlets.lat, outlets.lon)
CELL_M = cell_size(A.coverage.grid_deg)
if source == "My data":
    st.markdown('<div class="note">Your data. Planning figures are estimates built on the assumptions in the '
                'sidebar.</div>', unsafe_allow_html=True)
else:
    st.markdown(f'<div class="note">{P.demo_name}: real place names, made-up {T.outlets}, distributors and '
                'sales. Outputs show the method, not a real market answer.</div>', unsafe_allow_html=True)
if today.get("rebuilt_today"):
    st.markdown(f'<div class="note">No current {T.beat}s for ' + ", ".join(today["rebuilt_today"]) + ": 'Today' uses "
                f"the planner's {T.beat}s with each distributor's current team.</div>", unsafe_allow_html=True)

tabs = st.tabs(["Overview", "Coverage gaps", "Distributor scorecard", f"{T.cap('reps')} and {T.beat}s",
                "Scenarios", "Impact", "Action plan", "Data check"])

# ------------------------------------------------------------------ overview
with tabs[0]:
    c = st.columns(5)
    c[0].metric(f"{T.cap('outlet')} universe", f"{len(outlets):,}")
    c[1].metric("Numeric distribution", pct(today["numeric_distribution"]))
    c[2].metric(T.cap("reps"), today["bookers"])
    c[3].metric("Secondary sales a month", rs(today["sales_rs_pm"]))
    c[4].metric("Distributors flagged", int((B.scorecard["issues"] != "").sum()), help="See the scorecard tab")

    left, right = st.columns([3, 2])
    with left:
        st.subheader("Coverage by area")
        nd = B.nd_by_area.sort_values("numeric_distribution")
        fig = go.Figure(go.Bar(x=nd.numeric_distribution, y=nd.area, orientation="h", marker_color=BLUE,
                               text=[pct(v) for v in nd.numeric_distribution], textposition="outside",
                               hovertemplate="%{y}: %{x:.0%} of %{customdata:,} " + T.outlets + "<extra></extra>",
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
            st.markdown(f"**{r.area}**: {r.uncovered:,} {T.outlets} with no distributor nearby, "
                        f"about {rs(r.expected_sales_rs_wk * 52 / 12)} a month of winnable sales.")
        top = area_ranking(B.cells)
        top = top[~top.needs_new_distributor].head(3)
        st.markdown(f"**Best areas to add next** (sales per {T.rep}-minute): " +
                    ", ".join(f"{r.area} ({r.uncovered:,} {T.outlets}, {r.bookers_needed:.1f} {T.reps})"
                              for r in top.itertuples()) + ".")

# ------------------------------------------------------------------ coverage
with tabs[1]:
    st.subheader(f"Where the uncovered {T.outlets} are")
    st.markdown(f'<div class="note">Each circle is a ~{CELL_M} square. Size is winnable sales; darker means more '
                f'sales per minute of {T.rep} time. Grey dots are covered {T.outlets}.</div>', unsafe_allow_html=True)
    cells = B.cells.copy()
    hi = cells.rs_per_booker_min.quantile(0.95)
    cells["shade"] = (cells.rs_per_booker_min / hi).clip(0, 1)
    ramp = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
    cells["color"] = [hex_rgb(ramp[min(int(s * 5), 4)], 210) for s in cells.shade]
    cells["radius"] = (cells.expected_sales_rs_wk ** 0.5) * 1.6
    cells["label"] = [f"{r.area} | {r.uncovered} uncovered ({r.uncovered_A} class A) | "
                      f"{rs(r.expected_sales_rs_wk)}/week | Rs {r.rs_per_booker_min:,.0f} per {T.rep}-minute | "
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
    ], **VIEW, tooltip={"text": "{label}{name}"}, height=560)

    st.subheader(f"Areas ranked by sales per minute of {T.rep} time")
    ar = area_ranking(B.cells)
    st.dataframe(ar.drop(columns=["added_min_wk"]), hide_index=True, width="stretch", column_config={
        "area": "Area", "uncovered": f"Uncovered {T.outlets}", "uncovered_A": "Uncovered A",
        "expected_sales_rs_wk": st.column_config.NumberColumn("Winnable sales / week (Rs)", format="%,.0f"),
        "rs_per_booker_min": st.column_config.NumberColumn(f"Rs per {T.rep}-minute", format="%,.0f"),
        "bookers_needed": st.column_config.NumberColumn(f"{T.cap('reps')} to cover all", format="%.1f"),
        "serve_from": "Serve from", "needs_new_distributor": "New distributor?",
    })
    st.subheader(f"Top 25 hotspots ({CELL_M} squares)")
    show = as_pct(cells.head(25), ["numeric_distribution"])[["rank", "area", "uncovered", "uncovered_A", "numeric_distribution",
                           "expected_sales_rs_wk", "rs_per_booker_min", "bookers_needed",
                           "suggested_distributor", "needs_new_distributor"]]
    st.dataframe(show, hide_index=True, width="stretch", column_config={
        "numeric_distribution": st.column_config.NumberColumn("ND now", format=PCT),
        "rank": "Rank", "area": "Area", "uncovered": "Uncovered",
        "expected_sales_rs_wk": st.column_config.NumberColumn("Winnable sales / week (Rs)", format="%,.0f"),
        "rs_per_booker_min": st.column_config.NumberColumn(f"Rs per {T.rep}-minute", format="%,.0f"),
        "bookers_needed": st.column_config.NumberColumn(f"{T.cap('reps')} needed", format="%.2f"),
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
        "cost_per_case": st.column_config.NumberColumn(f"Cost per {T.unit} (Rs)", format="%.0f"),
        "roi_annual": st.column_config.NumberColumn("Distributor ROI", format=PCT),
        "sales_rs_pm": st.column_config.NumberColumn("Sales a month (Rs)", format="%,.0f"),
        "distributor_id": "ID", "name": "Distributor", "issues": "Issues", "action": "Suggested action",
    })
    cv = A.coverage
    st.markdown(f'<div class="note">Thresholds: fill rate below {cv.min_fill_rate:.0%}, primary more than '
                f'{cv.max_primary_secondary_gap:.0%} over secondary, stock above {cv.max_stock_days:.0f} days, numeric '
                f'distribution below {cv.min_numeric_distribution:.0%}, cost per {T.unit} '
                f'{cv.max_cost_per_case_vs_median - 1:.0%} above the median, ROI below {A.econ.min_distributor_roi:.0%}. '
                'Change them in a saved assumptions file.</div>', unsafe_allow_html=True)

    if B.monthly_kpi.empty:
        st.markdown("No monthly sales were loaded, so fill rate, stock and ROI are blank. Add a *monthly* sheet to "
                    "see them.")
    else:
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

# ------------------------------------------------------------------ reps and beats
with tabs[3]:
    R = get_replan(KEY)
    st.subheader(f"How many {T.reps} each distributor needs")
    t = planner.distributor_table(B.current).set_index("distributor_id")
    beat_dists = list(t.index)
    n = planner.distributor_table(R).set_index("distributor_id")
    comp = pd.DataFrame({
        T.cap("outlets"): t.outlets,
        f"{T.cap('reps')} today": t.bookers, f"{T.cap('reps')} needed": n.bookers,
        "Calls/day today": t.calls_per_day.round(1), "Calls/day planned": n.calls_per_day.round(1),
        "km/day today": t.km_per_booker_day.round(1), "km/day planned": n.km_per_booker_day.round(1),
        "Longest day today (p95, min)": t.p95_minutes.round(0), "Longest day planned (p95, min)": n.p95_minutes.round(0),
    })
    st.dataframe(comp.rename_axis("Distributor"), width="stretch")
    sm = A.visit.service_min
    st.markdown(f'<div class="note">Visits: {visit_policy_text(A)}. Time per visit {sm["A"]:.0f}/{sm["B"]:.0f}/'
                f'{sm["C"]:.0f} minutes. Day of {A.force.day_minutes:.0f} minutes with {A.force.fixed_minutes:.0f} '
                f'fixed. A plan fits when 95% of {T.beat} days end on time and under {A.force.max_calls_per_day} '
                f'calls. {cycle_text(A)}</div>', unsafe_allow_html=True)

    st.subheader(f"One {T.rep}'s {T.beat}, today and redrawn")
    did = st.selectbox("Distributor ", beat_dists, key="beat_dist")
    dc = st.columns([3, 1])
    day = dc[0].radio("Day", [1, 2, 3, 4, 5, 6], horizontal=True,
                      format_func=lambda d: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][d - 1])
    W = cycle_weeks(A)
    week = dc[1].selectbox("Week of the cycle", list(range(1, W + 1))) if W > 1 else 1
    cols = st.columns(2)
    for col, res, label in [(cols[0], B.current, "Today"), (cols[1], R, "Redrawn")]:
        p = res.plans[did]
        bookers = sorted(p.outlets.booker_id.unique())
        bk = col.selectbox(f"{label}: {T.rep}", bookers, key=f"bk_{label}")
        routes = p.result.routes
        if not routes:   # sizing does not keep routes; route this booker now
            from rtm.sizing import evaluate_plan
            sub = p.outlets[p.outlets.booker_id == bk]
            routes = evaluate_plan(sub, {did: planner.depots_of(dists)[did]}, A, keep_routes=True).routes
        ids = routes.get((bk, day, week), [])
        o = p.outlets.set_index("outlet_id")
        stops = o.loc[ids, ["lat", "lon"]] if ids else o.iloc[:0][["lat", "lon"]]
        wh = dists.set_index("distributor_id").loc[did]
        path = [[wh.wh_lon, wh.wh_lat]] + stops[["lon", "lat"]].values.tolist()
        mine = o[o.booker_id == bk].reset_index()
        beat_row = p.result.beats
        br = beat_row[(beat_row.booker_id == bk) & (beat_row.beat_day == day) & (beat_row.week == week)]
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
    st.markdown(f'<div class="note">Grey: all of this {T.rep}\'s {T.outlets}. Blue: the route for the chosen day and '
                'week, starting at the warehouse (black).</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ scenarios
with tabs[4]:
    st.subheader("Compare options before acting")
    st.markdown('<div class="note">Each option reruns coverage, sizing, routing and distributor economics on the '
                'same data.</div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    areas_sorted = sorted(outlets.area.unique())
    ws_areas = white_space_summary(B.cells).area.tolist()
    default_area = ws_areas[0] if ws_areas else B.nd_by_area.sort_values("numeric_distribution").area.iat[0]
    area = c1.selectbox("New distributor area", areas_sorted, index=areas_sorted.index(default_area))
    classes = tuple(c2.multiselect("Classes it covers fully", ["A", "B", "C"], ["A", "B", "C"]))
    c_share = c3.slider("Share of class C it covers (if C not selected)", 0.0, 1.0, 0.5, 0.1)
    run_more = st.checkbox("Include 'Same team, more customers' (10 to 60 seconds the first time)", True,
                           help=f"Fills the time a redrawn plan frees with the best uncovered {T.outlets}.")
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
        "active_outlets": (f"Active {T.outlets}", "{:,.0f}"),
        "numeric_distribution": ("Numeric distribution", "{:.0%}"),
        "bookers": (T.cap("reps"), "{:,.0f}"),
        "outlets_per_booker": (f"{T.cap('outlets')} per {T.rep}", "{:,.0f}"),
        "calls_per_day": (f"Calls per {T.rep} per day", "{:.1f}"),
        "calls_per_day_sd": ("Spread of daily calls (sd)", "{:.1f}"),
        "km_per_booker_day": (f"km per {T.rep} per day", "{:.1f}"),
        "km_per_productive_call": ("km per productive call", "{:.2f}"),
        "share_days_over_time": (f"{T.cap('beat')} days over time", "{:.0%}"),
        "sales_rs_pm": ("Secondary sales a month", "rs"),
        "booker_cost_rs_pm": (f"{T.cap('rep')} pay + fuel a month", "rs"),
        "cost_per_case": (f"Distributor cost per {T.unit} (Rs)", "{:,.0f}"),
        "company_cost_per_case": (f"Company cost per {T.unit} (Rs)", "{:,.0f}"),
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
        k[0].metric(T.cap("outlets"), f"{nd_['outlets']:,}")
        k[1].metric(T.cap("reps"), nd_["bookers"])
        k[2].metric("Sales a month", rs(nd_["sales_rs_pm"]))
        k[3].metric("Net profit a month", rs(nd_["net_profit_rs_pm"]))
        k[4].metric("Distributor ROI", pct(nd_["roi_annual"]))
        verdict = ("Viable on these assumptions." if nd_["roi_annual"] >= A.econ.min_distributor_roi else
                   f"Below the {A.econ.min_distributor_roi:.0%} ROI a distributor needs. Try covering more class C "
                   f"{T.outlets}, serving it as a sub-distributor of the nearest warehouse, or a higher incentive.")
        st.markdown(verdict)

# ------------------------------------------------------------------ impact
with tabs[5]:
    st.subheader("Measured on this data" if source == "My data" else "Measured on the synthetic demo")
    R = get_replan(KEY)
    M = get_more(KEY) if run_more else None
    if M is not None:
        money, measures = measured(today, R.summary, M.summary, T)
        mcols = st.columns(len(money))
        for col, r in zip(mcols, money.itertuples(), strict=False):
            col.metric(r.lever, rs(r.per_year_rs) + " a year", help=f"{rs(r.per_month_rs)} a month")
        def fmt(m, v):
            return f"{v:.0%}" if m == "Numeric distribution" else (f"{v:,.2f}" if v < 10 else f"{v:,.0f}")
        measures["today"] = [fmt(m, v) for m, v in zip(measures.measure, measures.today, strict=True)]
        measures["with_planner"] = [fmt(m, v) for m, v in zip(measures.measure, measures.with_planner, strict=True)]
        st.dataframe(measures, hide_index=True, width="stretch",
                     column_config={"measure": "Measure", "today": "Today", "with_planner": "With the planner"})
        st.markdown('<div class="note">The size of these gains depends on how untidy the "today" plan is. In the demo '
                    'it was built to look like hand-drawn plans (overlaps, unbalanced days), not calibrated to a real '
                    'company. Do not quote these as results.</div>', unsafe_allow_html=True)

with tabs[5]:
    if P.has_brief_example:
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

# ------------------------------------------------------------------ action plan
with tabs[6]:
    st.subheader("Download the action plan")
    st.markdown(f"One Excel workbook for the team: a summary of decisions, distributor actions, the {T.plan_name} "
                f"(every {T.rep}, day and stop), {T.rep} workloads, {T.outlets} to add, white space, scenarios, the "
                "assumptions used and the data checks.")
    choice = st.radio("Plan to export", ["more", "replan"], horizontal=True, format_func=lambda c: {
        "more": "Same team, more customers", "replan": f"Redraw {T.beat}s (same {T.outlets}, right-sized team)"}[c])
    if st.button("Build the action plan", type="primary"):
        st.session_state["wb_ready"] = (KEY, choice)
    if st.session_state.get("wb_ready") == (KEY, choice):
        wb = get_workbook(KEY, choice)
        st.download_button("Download action plan (.xlsx)", wb, f"rtm_action_plan_{choice}.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        chosen = get_more(KEY) if choice == "more" else get_replan(KEY)
        jp = export_journey_plan(chosen, B)
        st.markdown(f"Preview: first stops of the {T.plan_name} ({len(jp):,} stops in a {cycle_weeks(A)}-week cycle).")
        st.dataframe(jp.head(30), hide_index=True, width="stretch")

# ------------------------------------------------------------------ data check
with tabs[7]:
    st.subheader("Data check")
    show_report(REPORT, REPORT.counts)
    st.subheader("Data used")
    which = st.selectbox("Table", [t for t in ("outlets", "distributors", "monthly", "areas") if t in data])
    st.dataframe(data[which], width="stretch", hide_index=True)
    st.download_button("Download as CSV", data[which].to_csv(index=False), f"{which}.csv", "text/csv")
