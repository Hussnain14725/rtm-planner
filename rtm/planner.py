"""Baseline and scenarios.

The baseline measures today's plan (current coverage, current hand-drawn beats).
Each scenario changes the setup, reruns sizing and routing, and returns the same
KPIs so a manager can compare them side by side.
"""
from __future__ import annotations

import multiprocessing
import os
import warnings
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .config import DEFAULT, Assumptions
from .coverage import cell_opportunities, numeric_distribution, outlet_opportunities
from .economics import distributor_pnl
from .scorecard import build_scorecard
from .sizing import (
    PlanResult,
    assign_cycle_week,
    build_beats,
    evaluate_plan,
    plan_feasible,
    plan_kpis,
    size_distributor,
)

STOCK_DAYS_TARGET = 12.0


@dataclass
class DistributorPlan:
    distributor_id: str
    outlets: pd.DataFrame          # outlets served, with booker_id / beat_day / cycle_week
    result: PlanResult
    kpis: dict
    pnl: dict
    trace: list = field(default_factory=list)


@dataclass
class ScenarioResult:
    name: str
    description: str
    plans: dict[str, DistributorPlan]
    summary: dict


def depots_of(distributors: pd.DataFrame) -> dict:
    return {r.distributor_id: (r.wh_lat, r.wh_lon) for r in distributors.itertuples()}


def weekly_sales(outlets: pd.DataFrame, a: Assumptions) -> float:
    """Expected weekly sales: covered today at strike rate, newly added at win share."""
    new = outlets.get("is_new", pd.Series(False, index=outlets.index)).fillna(False).astype(bool)
    rate = np.where(new, a.coverage.win_share, a.force.strike_rate)
    return float((outlets.weekly_potential_rs * rate).sum())


def _finish(did: str, outlets: pd.DataFrame, res: PlanResult, a: Assumptions, trace=None) -> DistributorPlan:
    k = plan_kpis(res.beats, a)
    cases_pm = weekly_sales(outlets, a) * a.force.working_days_per_month / a.force.working_days_per_week / a.econ.case_price_rs
    stock = cases_pm / a.force.working_days_per_month * STOCK_DAYS_TARGET
    pnl = distributor_pnl(cases_pm, k["bookers"], k["fuel_rs_pm"], stock, a)
    return DistributorPlan(did, outlets, res, k, pnl, trace or [])


def summarise(name: str, description: str, plans: dict[str, DistributorPlan], universe: int,
              a: Assumptions) -> ScenarioResult:
    if not plans:
        raise ValueError("No distributor serves any outlet, so there is no plan to measure.")
    active = sum(len(p.outlets) for p in plans.values())
    beats = pd.concat([p.result.beats for p in plans.values()], ignore_index=True)
    k = plan_kpis(beats, a)
    sales = sum(p.pnl["sales_rs_pm"] for p in plans.values())
    cases = sales / a.econ.case_price_rs
    opex = sum(p.pnl["opex_rs_pm"] for p in plans.values())
    company = sum(p.pnl["incentive_rs_pm"] + p.pnl["booker_subsidy_rs_pm"] for p in plans.values())
    summary = dict(
        active_outlets=active,
        numeric_distribution=active / universe,
        bookers=k["bookers"],
        calls_per_day=k["calls_per_day"],
        calls_per_day_sd=k["calls_per_day_sd"],
        km_per_booker_day=k["km_per_booker_day"],
        km_per_productive_call=k["km_per_productive_call"],
        share_days_over_time=k["share_days_over_time"],
        outlets_per_booker=active / k["bookers"],
        fuel_rs_pm=k["fuel_rs_pm"],
        booker_cost_rs_pm=k["booker_cost_rs_pm"],
        sales_rs_pm=sales,
        cost_per_case=opex / cases if cases else float("nan"),
        company_cost_per_case=company / cases if cases else float("nan"),
        distributors=len(plans),
    )
    return ScenarioResult(name, description, plans, summary)


# --------------------------------------------------------------------- baseline
@dataclass
class Baseline:
    data: dict
    a: Assumptions
    current: ScenarioResult
    scorecard: pd.DataFrame
    monthly_kpi: pd.DataFrame
    opportunities: pd.DataFrame
    cells: pd.DataFrame
    nd_by_area: pd.DataFrame


def run_baseline(data: dict, a: Assumptions = DEFAULT) -> Baseline:
    outlets, dists = data["outlets"], data["distributors"]
    depots = depots_of(dists)
    plans, rebuilt = {}, []
    for r in dists.itertuples():
        did = r.distributor_id
        o = outlets[outlets.distributor_id == did].copy()
        if o.empty:
            continue
        if o.beat_day.notna().all() and o.booker_id.notna().all():
            o["beat_day"] = o.beat_day.astype(int)
            o["cycle_week"] = assign_cycle_week(o, a)
        else:
            # no usable beats given: today's team on the planner's beats
            o = build_beats(o.drop(columns=["booker_id", "beat_day"]), max(int(r.bookers), 1), did, a)
            rebuilt.append(did)
        res = evaluate_plan(o, {did: depots[did]}, a, keep_routes=True)
        plans[did] = _finish(did, o, res, a)
    desc = "Current coverage and today's visit plan"
    if rebuilt:
        desc += f" (no beats given for {', '.join(rebuilt)}: planner's beats with today's team used instead)"
    current = summarise("Today", desc, plans, len(outlets), a)
    current.summary["rebuilt_today"] = rebuilt
    fuel = {d: p.kpis["fuel_rs_pm"] for d, p in plans.items()}
    sc, mk = build_scorecard(data.get("monthly"), dists, outlets, fuel, a)
    opps = outlet_opportunities(outlets, dists, a)
    cells = cell_opportunities(opps, outlets, a)
    nd = numeric_distribution(outlets, "area")
    return Baseline(data, a, current, sc, mk, opps, cells, nd)


# --------------------------------------------------------------------- scenarios
def _replan_one(args):
    did, o, depot, a = args
    n, plan, res, trace = size_distributor(o, did, depot, a)
    return did, _finish(did, plan, res, a, trace)


def _one_thread():
    """Each worker process uses one core, so k-means threads do not fight each other."""
    from threadpoolctl import threadpool_limits
    threadpool_limits(1)


def parallel_map(fn, items, workers: int | None = None):
    """Run per-distributor work in parallel processes where the OS can fork.

    Only the fork start method is used: spawn (the Windows default) would
    re-run the dashboard script in every worker. Without fork, work runs
    serially, which is slower but gives the same answer.
    """
    items = list(items)
    workers = workers if workers is not None else min(len(items), os.cpu_count() or 1)
    if workers <= 1 or len(items) <= 1 or "fork" not in multiprocessing.get_all_start_methods():
        return [fn(x) for x in items]
    try:
        ctx = multiprocessing.get_context("fork")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)   # fork from a threaded parent: workers only compute
            with ProcessPoolExecutor(max_workers=workers, mp_context=ctx, initializer=_one_thread) as ex:
                return list(ex.map(fn, items))
    except (OSError, RuntimeError):
        return [fn(x) for x in items]


def scenario_replan(b: Baseline) -> ScenarioResult:
    """Option B: same outlets, beats redrawn, fewest bookers that fit the day."""
    a, dists = b.a, b.data["distributors"]
    depots = depots_of(dists)
    jobs = [(did, p.outlets.drop(columns=["booker_id", "beat_day", "cycle_week"]), depots[did], a)
            for did, p in b.current.plans.items()]
    plans = dict(parallel_map(_replan_one, jobs))
    return summarise("Redraw plan", "Same customers; visit plan redrawn and team right-sized", plans,
                     len(b.data["outlets"]), a)


def _fits(o: pd.DataFrame, n: int, did: str, depot, a: Assumptions):
    plan = build_beats(o, n, did, a)
    res = evaluate_plan(plan, {did: depot}, a)
    return plan_feasible(res.beats, a), plan, res


def _more_one(args):
    did, n, base, cand, depot, a = args

    def with_k(k):
        return pd.concat([base, cand.iloc[:k]], ignore_index=True)

    ok, plan, res = _fits(base, n, did, depot, a)
    if not ok:   # today's outlets alone do not fit the redrawn beats: keep them, add nothing
        return did, _finish(did, plan, res, a, [dict(added_outlets=0)])
    # upper bound: weekly call capacity left after today's outlets
    v = a.visit.visits_per_week
    used = sum(v[c] for c in base.outlet_class)
    room = n * a.force.working_days_per_week * a.force.max_calls_per_day - used
    cum = np.cumsum([v[c] for c in cand.outlet_class])
    hi = int(np.searchsorted(cum, max(room, 0), side="right"))
    lo, best = 0, (plan, res)
    while lo < hi:                       # largest k that still fits n bookers
        mid = (lo + hi + 1) // 2
        ok, p2, r2 = _fits(with_k(mid), n, did, depot, a)
        if ok:
            lo, best = mid, (p2, r2)
        else:
            hi = mid - 1
    plan, res = best
    return did, _finish(did, plan, res, a, [dict(added_outlets=lo)])


def scenario_same_bookers_more_outlets(b: Baseline) -> ScenarioResult:
    """Option A: keep today's bookers, redraw beats and add the best uncovered outlets that fit."""
    a, dists, outlets = b.a, b.data["distributors"], b.data["outlets"]
    depots = depots_of(dists)
    opps = b.opportunities
    jobs = []
    for r in dists.itertuples():
        did, n = r.distributor_id, max(int(r.bookers), 1)
        if did not in b.current.plans:
            continue
        base = b.current.plans[did].outlets.drop(columns=["booker_id", "beat_day", "cycle_week"]).copy()
        base["is_new"] = False
        cand = opps[(opps.suggested_distributor == did) & ~opps.needs_new_distributor]
        cand = cand.sort_values("rs_per_booker_min", ascending=False)
        cand = outlets.loc[cand.index].assign(is_new=True, distributor_id=did)
        jobs.append((did, n, base, cand, depots[did], a))
    plans = dict(parallel_map(_more_one, jobs))
    return summarise("Same team, more customers",
                     "Today's team; visit plan redrawn and freed time used on the best uncovered customers",
                     plans, len(outlets), a)


def scenario_new_distributor(b: Baseline, area: str = "Shahdara", name: str = "New distributor",
                             classes: tuple = ("A", "B"), c_share: float = 0.5,
                             lat: float | None = None, lon: float | None = None) -> ScenarioResult:
    """Appoint a distributor for an uncovered area; everything else stays as today."""
    a, outlets = b.a, b.data["outlets"]
    pool = outlets[(outlets.area == area) & ~outlets.covered]
    rng = np.random.default_rng(0)
    take = pool.outlet_class.isin(classes) | ((pool.outlet_class == "C") & (rng.random(len(pool)) < c_share))
    if take.sum() == 0:
        raise ValueError(f"No uncovered outlets to serve in {area}")
    o = pool[take].copy()
    o["is_new"] = True
    did = "NEW"
    o["distributor_id"] = did
    if lat is None:
        lat, lon = float(o.lat.median()), float(o.lon.median())
    n, plan, res, trace = size_distributor(o.drop(columns=["booker_id", "beat_day"], errors="ignore"),
                                           did, (lat, lon), a)
    plans = dict(b.current.plans)
    plans[did] = _finish(did, plan, res, a, trace)
    r = summarise(f"New distributor in {area}",
                  f"{name} at ({lat:.4f}, {lon:.4f}) covering class {'/'.join(classes)} customers"
                  + ("" if "C" in classes else f" and {c_share:.0%} of class C")
                  + f" in {area}; others unchanged", plans, len(outlets), a)
    r.summary["new_distributor"] = dict(area=area, lat=lat, lon=lon, outlets=len(o), bookers=n,
                                        **{k: v for k, v in plans[did].pnl.items()})
    return r


def compare(results: list[ScenarioResult]) -> pd.DataFrame:
    rows = {r.name: r.summary for r in results}
    df = pd.DataFrame(rows)
    df = df.drop(index=["new_distributor", "rebuilt_today"], errors="ignore")
    return df


def distributor_table(r: ScenarioResult) -> pd.DataFrame:
    rows = []
    for did, p in r.plans.items():
        rows.append(dict(distributor_id=did, outlets=len(p.outlets), bookers=p.kpis["bookers"],
                         calls_per_day=p.kpis["calls_per_day"], km_per_booker_day=p.kpis["km_per_booker_day"],
                         km_per_productive_call=p.kpis["km_per_productive_call"],
                         p95_minutes=p.kpis["minutes_per_day_p95"], sales_rs_pm=p.pnl["sales_rs_pm"],
                         cost_per_case=p.pnl["cost_per_case"], roi_annual=p.pnl["roi_annual"]))
    return pd.DataFrame(rows)
