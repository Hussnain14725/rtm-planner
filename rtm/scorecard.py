"""Distributor scorecard: SQL views (sql/scorecard.sql) run in DuckDB, plus flags.

Flags follow practitioner thresholds held in config.CoverageModel and
DistributorEconomics, so a reviewer can change them in one place.
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from .config import DEFAULT, Assumptions

SQL = Path(__file__).resolve().parent.parent / "sql" / "scorecard.sql"


def territory_table(outlets: pd.DataFrame) -> pd.DataFrame:
    o = outlets[outlets.territory_distributor.notna()].copy()
    o["own_cover"] = o.covered & (o.distributor_id == o.territory_distributor)
    o["is_a"] = o.outlet_class == "A"
    g = o.groupby("territory_distributor")
    return pd.DataFrame({
        "universe": g.size(),
        "covered": g.own_cover.sum(),
        "universe_a": g.is_a.sum(),
        "covered_a": g.apply(lambda x: (x.own_cover & x.is_a).sum(), include_groups=False),
    }).rename_axis("distributor_id").reset_index()


def build_scorecard(monthly: pd.DataFrame, distributors: pd.DataFrame, outlets: pd.DataFrame,
                    fuel_rs_pm: dict | None = None, a: Assumptions = DEFAULT) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (scorecard, monthly_kpi). With no monthly data the scorecard shows coverage only."""
    e, f = a.econ, a.force
    monthly = complete_monthly(monthly, distributors, a)
    params = pd.DataFrame({
        "key": ["case_price_rs", "days_per_month", "booker_salary_pm", "van_cost_pm", "warehouse_cost_pm",
                "overhead_share", "distributor_margin", "company_incentive", "subsidy_share", "cash_float_days"],
        "value": [e.case_price_rs, f.working_days_per_month, f.booker_salary_pm, e.van_cost_pm,
                  e.warehouse_cost_pm, e.overhead_share, e.distributor_margin, e.company_incentive,
                  e.company_subsidy_share, e.cash_float_days],
    })
    fuel = pd.DataFrame({"distributor_id": list((fuel_rs_pm or {}).keys()),
                         "fuel_rs_pm": [float(v) for v in (fuel_rs_pm or {}).values()]})
    if fuel.empty:
        fuel = pd.DataFrame({"distributor_id": pd.Series(dtype=str), "fuel_rs_pm": pd.Series(dtype=float)})
    con = duckdb.connect()
    con.register("monthly", monthly)
    con.register("distributors", distributors)
    con.register("territory", territory_table(outlets))
    con.register("params", params)
    con.register("fuel", fuel)
    con.execute(SQL.read_text())
    sc = con.execute("SELECT * FROM scorecard").df()
    mk = con.execute("SELECT * FROM monthly_kpi ORDER BY distributor_id, month").df()
    con.close()
    return add_flags(sc, a), mk


MONTHLY_COLUMNS = ["distributor_id", "month", "bookers", "vans", "booked_cases", "delivered_cases", "primary_cases",
                   "opening_stock_cases", "closing_stock_cases", "secondary_value_rs"]


def complete_monthly(monthly: pd.DataFrame | None, distributors: pd.DataFrame, a: Assumptions) -> pd.DataFrame:
    """Fill optional monthly columns (bookers, vans, value) so the SQL always sees the same shape."""
    if monthly is None or len(monthly) == 0:
        m = pd.DataFrame({c: pd.Series(dtype="float64") for c in MONTHLY_COLUMNS})
        m["distributor_id"] = m.distributor_id.astype(str)
        m["month"] = m.month.astype(str)
        return m
    m = monthly.copy()
    for c in MONTHLY_COLUMNS:
        if c not in m.columns:
            m[c] = np.nan
    bookers = distributors.set_index("distributor_id").bookers
    m["bookers"] = m.bookers.fillna(m.distributor_id.map(bookers)).fillna(0)
    m["secondary_value_rs"] = m.secondary_value_rs.fillna(m.delivered_cases * a.econ.case_price_rs)
    vans = np.ceil(m.delivered_cases / a.force.working_days_per_month / a.econ.cases_per_van_day)
    m["vans"] = m.vans.fillna(vans)
    m["opening_stock_cases"] = m.opening_stock_cases.fillna(m.closing_stock_cases)
    num = [c for c in MONTHLY_COLUMNS if c not in ("distributor_id", "month")]
    m[num] = m[num].astype(float)
    return m[MONTHLY_COLUMNS]


def add_flags(sc: pd.DataFrame, a: Assumptions = DEFAULT) -> pd.DataFrame:
    c, e = a.coverage, a.econ
    sc = sc.copy()
    median_cpc = sc.cost_per_case.median()
    rules = [
        ("Low coverage", sc.numeric_distribution < c.min_numeric_distribution,
         lambda r: f"numeric distribution {r.numeric_distribution:.0%} < {c.min_numeric_distribution:.0%}"),
        ("Poor fill rate", sc.fill_rate < c.min_fill_rate,
         lambda r: f"fill rate {r.fill_rate:.0%} < {c.min_fill_rate:.0%}"),
        ("Stock loading", sc.primary_secondary_gap > c.max_primary_secondary_gap,
         lambda r: f"primary {r.primary_secondary_gap:+.0%} over secondary (limit {c.max_primary_secondary_gap:.0%})"),
        ("Excess stock", sc.stock_days > c.max_stock_days,
         lambda r: f"{r.stock_days:.0f} stock days > {c.max_stock_days:.0f}"),
        ("High cost to serve", sc.cost_per_case > median_cpc * c.max_cost_per_case_vs_median,
         lambda r: f"Rs {r.cost_per_case:.0f} per case vs median Rs {median_cpc:.0f}"),
        ("Low ROI", sc.roi_annual < e.min_distributor_roi,
         lambda r: f"distributor ROI {r.roi_annual:.0%} < {e.min_distributor_roi:.0%}"),
    ]
    flags, reasons = [[] for _ in range(len(sc))], [[] for _ in range(len(sc))]
    for name, mask, why in rules:
        for i in np.where(mask.fillna(False).to_numpy())[0]:
            flags[i].append(name)
            reasons[i].append(why(sc.iloc[i]))
    sc["issues"] = [", ".join(x) for x in flags]
    sc["reasons"] = ["; ".join(x) for x in reasons]
    sc["action"] = [recommend(x) for x in flags]
    return sc


def recommend(flags: list[str]) -> str:
    """Grow / fix / replace, the way an RSM would phrase it."""
    s = set(flags)
    if not s:
        return "Grow: give more outlets or a new area"
    if {"Poor fill rate", "Low ROI"} <= s or len(s) >= 3:
        return "Replace or split: service and economics both failing"
    if s & {"Stock loading", "Excess stock"}:
        return "Fix: stop loading, align primary to secondary"
    if "Poor fill rate" in s:
        return "Fix: stock availability and order-to-delivery"
    if "Low coverage" in s:
        return "Fix: add bookers or redraw beats to cover more outlets"
    return "Watch: review cost to serve"
