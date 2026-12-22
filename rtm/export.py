"""Action plan export.

One Excel workbook a manager can hand to the team:

    Summary             headline numbers today vs the chosen plan, and the decisions
    Distributor actions scorecard with issues, reasons and the suggested action
    Journey plan        the permanent journey plan (PJP): booker, day, week, stop order, outlet
    Booker days         calls, km and minutes of every beat day, flagged when over time
    Outlets to add      uncovered outlets the plan brings in, with their booker and day
    White space         areas that need a new distributor
    Scenarios           all options side by side
    Assumptions         every planning number used
    Data checks         the import report
"""
from __future__ import annotations

import io
from dataclasses import asdict
from datetime import date

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .config import Assumptions
from .coverage import white_space_summary
from .planner import Baseline, ScenarioResult, compare, depots_of
from .profiles import FMCG, Terms, cycle_text
from .sizing import evaluate_plan

DAYS = {1: "Mon", 2: "Tue", 3: "Wed", 4: "Thu", 5: "Fri", 6: "Sat"}
HEADER_FILL = PatternFill("solid", fgColor="EEF2F7")
BOLD = Font(bold=True)


# ------------------------------------------------------------------ tables
def journey_plan(plan: ScenarioResult, b: Baseline, routing_ms: int = 0) -> pd.DataFrame:
    """Stop-by-stop PJP for every booker, day and cycle week of a scenario."""
    depots = depots_of(b.data["distributors"])
    rows = []
    for did, p in plan.plans.items():
        routes = p.result.routes or evaluate_plan(p.outlets, {did: depots[did]}, b.a, routing_ms, keep_routes=True).routes
        o = p.outlets.set_index("outlet_id")
        is_new = o["is_new"] if "is_new" in o.columns else pd.Series(False, index=o.index)
        for (booker, day, week), ids in sorted(routes.items()):
            for seq, oid in enumerate(ids, start=1):
                r = o.loc[oid]
                rows.append(dict(distributor_id=did, booker_id=booker, day=DAYS[day], day_no=day, week=week,
                                 stop=seq, outlet_id=oid, area=r.area, outlet_type=r.outlet_type,
                                 outlet_class=r.outlet_class, lat=round(float(r.lat), 6), lon=round(float(r.lon), 6),
                                 new_outlet="Yes" if bool(is_new.get(oid, False)) else ""))
    jp = pd.DataFrame(rows)
    if jp.empty:
        return jp
    return (jp.sort_values(["distributor_id", "booker_id", "week", "day_no", "stop"])
              .drop(columns="day_no").reset_index(drop=True))


def booker_days(plan: ScenarioResult, a: Assumptions) -> pd.DataFrame:
    beats = pd.concat([p.result.beats for p in plan.plans.values()], ignore_index=True)
    beats["day"] = beats.beat_day.map(DAYS)
    beats["status"] = [
        "Over time" if ot else ("Over call cap" if oc else "OK")
        for ot, oc in zip(beats.over_time, beats.over_calls, strict=True)
    ]
    cols = ["distributor_id", "booker_id", "week", "day", "calls", "km", "travel_min", "service_min", "total_min",
            "status"]
    return beats.sort_values(["distributor_id", "booker_id", "week", "beat_day"])[cols].round(1).reset_index(drop=True)


def outlets_to_add(plan: ScenarioResult, b: Baseline) -> pd.DataFrame:
    rows = []
    for did, p in plan.plans.items():
        if "is_new" not in p.outlets.columns:
            continue
        new = p.outlets[p.outlets.is_new.fillna(False).astype(bool)]
        for r in new.itertuples():
            rows.append(dict(distributor_id=did, outlet_id=r.outlet_id, area=r.area, outlet_type=r.outlet_type,
                             outlet_class=r.outlet_class, booker_id=r.booker_id, first_day=DAYS[int(r.beat_day)],
                             expected_sales_rs_wk=round(r.weekly_potential_rs * b.a.coverage.win_share),
                             lat=round(r.lat, 6), lon=round(r.lon, 6)))
    df = pd.DataFrame(rows)
    return df.sort_values(["distributor_id", "expected_sales_rs_wk"], ascending=[True, False]) if len(df) else df


def distributor_actions(b: Baseline) -> pd.DataFrame:
    sc = b.scorecard
    cols = ["distributor_id", "name", "action", "issues", "reasons", "numeric_distribution", "fill_rate",
            "primary_secondary_gap", "stock_days", "cost_per_case", "roi_annual", "sales_rs_pm", "uncovered_outlets"]
    return sc[[c for c in cols if c in sc.columns]]


def summary_lines(b: Baseline, plan: ScenarioResult, results: list[ScenarioResult],
                  terms: Terms = FMCG.terms) -> list[tuple[str, str]]:
    T = terms
    t, p = b.current.summary, plan.summary
    lines = [
        ("Plan chosen", f"{plan.name}: {plan.description}"),
        (f"{T.cap('outlets')} covered", f"{t['active_outlets']:,} today -> {p['active_outlets']:,} "
                            f"(numeric distribution {t['numeric_distribution']:.0%} -> {p['numeric_distribution']:.0%})"),
        (T.cap("reps"), f"{t['bookers']} today -> {p['bookers']}"),
        ("km per productive call", f"{t['km_per_productive_call']:.2f} -> {p['km_per_productive_call']:.2f}"),
        (f"Calls per {T.rep} per day", f"{t['calls_per_day']:.1f} -> {p['calls_per_day']:.1f}"),
        (f"{T.cap('beat')} days over time", f"{t['share_days_over_time']:.0%} -> {p['share_days_over_time']:.0%}"),
        ("Expected secondary sales a month", f"Rs {t['sales_rs_pm'] / 1e6:,.1f}M -> Rs {p['sales_rs_pm'] / 1e6:,.1f}M"),
        (f"{T.cap('rep')} pay + fuel a month", f"Rs {t['booker_cost_rs_pm'] / 1e6:,.2f}M -> Rs {p['booker_cost_rs_pm'] / 1e6:,.2f}M"),
    ]
    flagged = b.scorecard[b.scorecard["issues"] != ""]
    for r in flagged.itertuples():
        lines.append((f"Distributor {r.distributor_id} {r.name}", f"{r.action} ({r.reasons})"))
    ws = white_space_summary(b.cells)
    for r in ws.itertuples():
        lines.append((f"White space: {r.area}", f"{r.uncovered:,} uncovered {T.outlets} beyond reach of every warehouse; "
                                                f"about Rs {r.expected_sales_rs_wk * 52 / 12 / 1e6:,.1f}M a month winnable"))
    if b.current.summary.get("rebuilt_today"):
        lines.append(("Note", "No current beats for " + ", ".join(b.current.summary["rebuilt_today"]) +
                      ": 'today' uses the planner's beats with today's team, so beat-redraw savings are understated."))
    return lines


def assumptions_table(a: Assumptions) -> pd.DataFrame:
    rows = []
    for group, vals in asdict(a).items():
        for k, v in vals.items():
            rows.append(dict(group=group, parameter=k, value=str(v)))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ workbook
def _write(ws, df: pd.DataFrame, title: str | None = None, pct_cols=(), money_cols=()):
    r0 = 1
    if title:
        ws.cell(row=1, column=1, value=title).font = Font(bold=True, size=12)
        r0 = 3
    for j, c in enumerate(df.columns, start=1):
        cell = ws.cell(row=r0, column=j, value=str(c).replace("_", " ").capitalize())
        cell.font, cell.fill = BOLD, HEADER_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    for i, row in enumerate(df.itertuples(index=False), start=r0 + 1):
        for j, v in enumerate(row, start=1):
            if isinstance(v, float) and pd.isna(v):
                v = None
            elif hasattr(v, "item"):
                v = v.item()
            cell = ws.cell(row=i, column=j, value=v)
            col = df.columns[j - 1]
            if col in pct_cols:
                cell.number_format = "0%"
            elif col in money_cols:
                cell.number_format = "#,##0"
    for j, c in enumerate(df.columns, start=1):
        width = max([len(str(c))] + [len(str(x)) for x in df.iloc[:200, j - 1].tolist()]) + 2
        ws.column_dimensions[get_column_letter(j)].width = min(max(width, 8), 60)
    ws.freeze_panes = ws.cell(row=r0 + 1, column=1)


def action_plan_workbook(b: Baseline, plan: ScenarioResult, results: list[ScenarioResult],
                         report=None, routing_ms: int = 0, terms: Terms = FMCG.terms) -> bytes:
    T = terms
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    ws["A1"] = "Route-to-market action plan"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"Prepared {date.today():%d %B %Y} with rtm-planner. Figures are estimates from the planning model."
    ws["A2"].font = Font(italic=True, color="666666")
    for i, (k, v) in enumerate(summary_lines(b, plan, results, T), start=4):
        ws.cell(row=i, column=1, value=k).font = BOLD
        ws.cell(row=i, column=2, value=v).alignment = Alignment(wrap_text=True)
    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 110

    _write(wb.create_sheet("Distributor actions"), distributor_actions(b),
           pct_cols=("numeric_distribution", "fill_rate", "primary_secondary_gap", "roi_annual"),
           money_cols=("cost_per_case", "sales_rs_pm"))
    jp = journey_plan(plan, b, routing_ms)
    _write(wb.create_sheet("Journey plan"), jp,
           title=f"{T.cap('plan_name')}. {cycle_text(b.a)}")
    _write(wb.create_sheet(f"{T.cap('rep')} days"[:31]), booker_days(plan, b.a))
    add = outlets_to_add(plan, b)
    _write(wb.create_sheet(f"{T.cap('outlets')} to add"[:31]), add if len(add) else
           pd.DataFrame({"note": [f"This plan adds no new {T.outlets}. Choose 'Same team, more customers' to add them."]}),
           money_cols=("expected_sales_rs_wk",))
    _write(wb.create_sheet("White space"), white_space_summary(b.cells), money_cols=("expected_sales_rs_wk",))
    cmp = compare(results).reset_index(names="measure")
    _write(wb.create_sheet("Scenarios"), cmp)
    _write(wb.create_sheet("Assumptions"), assumptions_table(b.a))
    if report is not None:
        _write(wb.create_sheet("Data checks"), report.to_frame())
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
