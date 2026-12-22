"""Rupee impact.

Two views:
  brief_model    the worked example from the project brief, every input editable
  measured       the same levers measured on the synthetic city (Today vs scenarios)
Neither is a measured real-world result.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import pandas as pd


@dataclass
class BriefInputs:
    bookers: int = 12
    calls_per_day: float = 25
    working_days_pm: int = 26
    working_days_pw: int = 6
    booker_pay_pm: float = 45_000
    km_per_booker_day: float = 40
    bike_km_per_litre: float = 45
    petrol_rs: float = 311
    strike_rate: float = 0.70
    weekly_order_rs: float = 3_000
    beat_shorter: float = 0.20        # vendor-reported low end (Locus)
    fewer_beats: float = 0.08         # vendor-reported low end (Locus)
    minutes_per_call: float = 10.0    # time one extra call needs, incl. the short ride
    day_minutes: float = 480.0
    distributors: int = 100           # company scale, assumption


def brief_model(i: BriefInputs) -> pd.DataFrame:
    km_month = i.bookers * i.km_per_booker_day * i.working_days_pm
    km_saved = km_month * i.beat_shorter
    litres = km_saved / i.bike_km_per_litre
    fuel_pm = litres * i.petrol_rs
    # minutes freed: travel share of the day shrinks by beat_shorter
    travel_min = i.km_per_booker_day / 18.0 * 60.0
    freed = travel_min * i.beat_shorter
    extra_calls = freed / i.minutes_per_call
    extra_visits_wk = extra_calls * i.bookers * i.working_days_pw
    sales_wk = extra_visits_wk * i.strike_rate * i.weekly_order_rs
    bookers_freed = i.bookers * i.fewer_beats
    redeploy_pm = bookers_freed * (i.booker_pay_pm + i.km_per_booker_day * i.working_days_pm / i.bike_km_per_litre * i.petrol_rs)
    rows = [
        ("Fuel", f"{km_month:,.0f} km a month x {i.beat_shorter:.0%} shorter = {km_saved:,.0f} km = {litres:,.0f} litres",
         fuel_pm, fuel_pm * 12),
        ("Booker time", f"{freed:.0f} minutes freed a day = {extra_calls:.1f} more calls per booker",
         float("nan"), float("nan")),
        ("Option A: cover more outlets", f"{extra_visits_wk:,.0f} visits a week x {i.strike_rate:.0%} strike x Rs {i.weekly_order_rs:,.0f}",
         sales_wk * i.working_days_pm / i.working_days_pw, sales_wk * 52),
        ("Option B: same coverage, fewer beats", f"{i.fewer_beats:.0%} fewer beats = {bookers_freed:.1f} bookers redeployed",
         redeploy_pm, redeploy_pm * 12),
    ]
    df = pd.DataFrame(rows, columns=["lever", "calculation", "per_month_rs", "per_year_rs"])
    df["company_scale_per_year_rs"] = df.per_year_rs * i.distributors
    return df


def measured(today: dict, replan: dict, more: dict, terms=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Levers measured on the loaded data. Inputs are ScenarioResult.summary dicts; terms is a profiles.Terms.

    Returns (rupee levers, operating measures).
    """
    if terms is None:
        from .profiles import FMCG
        terms = FMCG.terms
    T = terms
    rows = [
        (f"Fuel (redraw {T.beat}s)", today["fuel_rs_pm"] - replan["fuel_rs_pm"]),
        (f"{T.cap('rep')} cost (redraw {T.beat}s, fewer {T.reps})", today["booker_cost_rs_pm"] - replan["booker_cost_rs_pm"]),
        (f"Sales (same team, more {T.outlets})", more["sales_rs_pm"] - today["sales_rs_pm"]),
    ]
    df = pd.DataFrame(rows, columns=["lever", "per_month_rs"])
    df["per_year_rs"] = df.per_month_rs * 12
    extra = [
        (f"{T.cap('reps')} needed for today's {T.outlets}", today["bookers"], replan["bookers"]),
        (f"{T.cap('outlets')} covered with today's {T.reps}", today["active_outlets"], more["active_outlets"]),
        ("Numeric distribution", today["numeric_distribution"], more["numeric_distribution"]),
        ("km per productive call", today["km_per_productive_call"], replan["km_per_productive_call"]),
        (f"Calls per {T.rep} per day", today["calls_per_day"], replan["calls_per_day"]),
        ("Spread of daily calls (sd)", today["calls_per_day_sd"], replan["calls_per_day_sd"]),
    ]
    return df, pd.DataFrame(extra, columns=["measure", "today", "with_planner"])


def inputs_dict(i: BriefInputs) -> dict:
    return asdict(i)
