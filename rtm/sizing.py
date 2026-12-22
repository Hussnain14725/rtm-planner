"""Order-booker sizing and beat design.

Workload model
--------------
Each outlet needs visits_per_week[class] calls: 2 (twice a week), 1 (weekly),
0.5 (fortnightly) or 0.25 (every four weeks). A call costs its service time
plus the ride from the previous shop. A booker's day is day_minutes, of which
fixed_minutes go on the morning briefing at the distributor and the ride out.

Beat design
-----------
1. Split the distributor's outlets into one balanced patch per booker
   (balanced k-means on weekly workload).
2. Split each patch into three balanced zones. Zone z is worked on day z and
   day z+3 (Mon/Thu, Tue/Fri, Wed/Sat):
     - outlets visited twice a week are on both days,
     - the others are split into two halves, one per day,
     - outlets visited less than weekly get a cycle week (1-2 or 1-4) so each
       week of the cycle carries a similar load.
3. Route every beat (OR-Tools) from the warehouse and measure the real day.

Sizing loop: start from a workload estimate, add bookers until 95% of beat
days fit in the working day and under the call cap, then try removing
bookers while that still holds.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from .config import DEFAULT, Assumptions
from .geo import to_local_km
from .routing import route_beat

PAIR = {1: 4, 2: 5, 3: 6, 4: 1, 5: 2, 6: 3}


# ---------------------------------------------------------------- clustering
def balanced_kmeans(X: np.ndarray, w: np.ndarray, k: int, tol: float = 1.05,
                    iters: int = 20, seed: int = 0) -> np.ndarray:
    """k-means whose clusters carry roughly equal total weight.

    Greedy regret assignment under a capacity of tol * total / k, then centres
    move to the weighted mean. Plain, explainable, good enough for beats.
    """
    n = len(X)
    if k <= 1 or n <= k:
        return np.arange(n) % max(k, 1) if n <= k else np.zeros(n, dtype=int)
    km = KMeans(n_clusters=k, n_init=4, random_state=seed).fit(X, sample_weight=w)
    centres = km.cluster_centers_
    cap = w.sum() / k * tol
    labels = np.full(n, -1)
    for _ in range(iters):
        d = np.linalg.norm(X[:, None, :] - centres[None, :, :], axis=2)
        srt = np.sort(d, axis=1)
        regret = srt[:, 1] - srt[:, 0]
        load = np.zeros(k)
        new = np.empty(n, dtype=int)
        for i in np.argsort(-regret):
            for c in np.argsort(d[i]):
                if load[c] + w[i] <= cap:
                    break
            else:
                c = int(np.argmin(load))
            new[i] = c
            load[c] += w[i]
        if np.array_equal(new, labels):
            break
        labels = new
        for c in range(k):
            m = labels == c
            if m.any():
                centres[c] = np.average(X[m], axis=0, weights=w[m])
    return labels


# ---------------------------------------------------------------- plans
def weekly_service_minutes(cls: pd.Series, a: Assumptions) -> np.ndarray:
    v, s = a.visit.visits_per_week, a.visit.service_min
    return np.array([v[c] * s[c] for c in cls])


def build_beats(outlets: pd.DataFrame, n_bookers: int, distributor_id: str,
                a: Assumptions = DEFAULT, seed: int = 0) -> pd.DataFrame:
    """Return outlets with booker_id, beat_day (1-6) and cycle_week (0 = every week)."""
    df = outlets.copy()
    lat0, lon0 = df.lat.mean(), df.lon.mean()
    x, y = to_local_km(df.lat, df.lon, lat0, lon0)
    X = np.column_stack([x, y])
    # weight = service time plus a flat ride allowance per call, so both time and calls balance
    visits = np.array([a.visit.visits_per_week[c] for c in df.outlet_class])
    w = weekly_service_minutes(df.outlet_class, a) + 5.0 * visits

    booker = balanced_kmeans(X, w, n_bookers, seed=seed)
    days = np.zeros(len(df), dtype=int)
    for b in range(n_bookers):
        mb = np.where(booker == b)[0]
        if len(mb) == 0:
            continue
        zone = balanced_kmeans(X[mb], w[mb], 3, seed=seed + b)
        for z in range(3):
            mz = mb[zone == z]
            twice = visits[mz] >= 2
            days[mz[twice]] = z + 1                     # home day; also visited on the PAIR day
            rest = mz[~twice]
            if len(rest) >= 2:
                half = balanced_kmeans(X[rest], w[rest], 2, tol=1.08, seed=seed + 7 * b + z)
            else:
                half = np.zeros(len(rest), dtype=int)
            days[rest] = np.where(half == 0, z + 1, z + 4)
    df["booker_id"] = [f"{distributor_id}-N{b + 1:02d}" for b in booker]
    df["beat_day"] = days
    df["cycle_week"] = assign_cycle_week(df, a, X)
    return df


def cycle_weeks(a: Assumptions) -> int:
    """Length of the visit cycle in weeks: 1, 2 or 4."""
    slots = [int(round(1 / v)) for v in a.visit.visits_per_week.values() if 0 < v < 1]
    return max(slots, default=1)


def assign_cycle_week(df: pd.DataFrame, a: Assumptions = DEFAULT, X: np.ndarray | None = None) -> np.ndarray:
    """Outlets visited less than weekly get a week slot, spread around each beat so every week looks alike."""
    if X is None:
        x, y = to_local_km(df.lat, df.lon, df.lat.mean(), df.lon.mean())
        X = np.column_stack([x, y])
    visits = np.array([a.visit.visits_per_week[c] for c in df.outlet_class])
    week = np.zeros(len(df), dtype=int)
    keys = df.booker_id.astype(str) + "|" + df.beat_day.astype(str)
    start: dict[int, int] = {}          # carry the remainder on, so leftovers do not all land in week 1
    for _, idx in pd.Series(np.arange(len(df))).groupby(keys.to_numpy()):
        idx = idx.to_numpy()
        for v in sorted({float(x) for x in visits[idx] if 0 < x < 1}):
            k = int(round(1 / v))
            c = idx[visits[idx] == v]
            cx, cy = X[c].mean(axis=0)
            ang = np.arctan2(X[c, 1] - cy, X[c, 0] - cx)
            s0 = start.get(k, 0)
            week[c[np.argsort(ang)]] = (np.arange(len(c)) + s0) % k + 1
            start[k] = (s0 + len(c)) % k
    return week


def expand_visits(plan: pd.DataFrame, a: Assumptions = DEFAULT) -> pd.DataFrame:
    """One row per (outlet, day, week) visit over one full visit cycle."""
    base = plan[["outlet_id", "distributor_id", "booker_id", "beat_day", "outlet_class",
                 "lat", "lon", "cycle_week"]].copy()
    v = base.outlet_class.map(a.visit.visits_per_week).astype(float)
    k = np.where(v < 1, np.round(1 / v.clip(lower=1e-9)), 1).astype(int)
    rows = []
    for week in range(1, cycle_weeks(a) + 1):
        due = (v >= 1) | ((week - 1) % k == base.cycle_week.to_numpy() - 1)
        w = base[due].copy()
        w["week"] = week
        rows.append(w)
        twice = base[v >= 2].copy()
        twice["beat_day"] = twice.beat_day.map(PAIR)
        twice["week"] = week
        rows.append(twice)
    return pd.concat(rows, ignore_index=True)


@dataclass
class PlanResult:
    beats: pd.DataFrame       # one row per booker x day x week
    routes: dict              # (booker, day, week) -> list of outlet_ids in visit order


def evaluate_plan(plan: pd.DataFrame, depots: dict, a: Assumptions = DEFAULT,
                  time_limit_ms: int = 0, keep_routes: bool = False) -> PlanResult:
    """Route every beat of a plan and measure its day."""
    f, s = a.force, a.visit.service_min
    visits = expand_visits(plan, a)
    rows, routes = [], {}
    for (dist, booker, day, week), v in visits.groupby(["distributor_id", "booker_id", "beat_day", "week"]):
        order, km = route_beat(depots[dist], v.lat.to_numpy(), v.lon.to_numpy(), f.road_factor, time_limit_ms)
        travel = km / f.bike_speed_kmh * 60.0
        service = float(sum(s[c] for c in v.outlet_class))
        rows.append(dict(distributor_id=dist, booker_id=booker, beat_day=int(day), week=int(week),
                         calls=len(v), km=km, travel_min=travel, service_min=service,
                         total_min=f.fixed_minutes + travel + service))
        if keep_routes:
            routes[(booker, int(day), int(week))] = v.outlet_id.to_numpy()[order].tolist()
    beats = pd.DataFrame(rows)
    beats["over_time"] = beats.total_min > f.day_minutes
    beats["over_calls"] = beats.calls > f.max_calls_per_day
    return PlanResult(beats, routes)


def plan_feasible(beats: pd.DataFrame, a: Assumptions = DEFAULT) -> bool:
    f = a.force
    return (beats.total_min.quantile(0.95) <= f.day_minutes and
            beats.calls.quantile(0.95) <= f.max_calls_per_day)


def first_estimate(outlets: pd.DataFrame, a: Assumptions = DEFAULT) -> int:
    f = a.force
    service = weekly_service_minutes(outlets.outlet_class, a).sum()
    calls = sum(a.visit.visits_per_week[c] for c in outlets.outlet_class)
    by_time = service / ((f.day_minutes - f.fixed_minutes) * 0.7 * f.working_days_per_week)
    by_calls = calls / (f.max_calls_per_day * f.working_days_per_week)
    return max(1, math.ceil(max(by_time, by_calls)))


def size_distributor(outlets: pd.DataFrame, distributor_id: str, depot: tuple[float, float],
                     a: Assumptions = DEFAULT, max_steps: int = 12, seed: int = 0
                     ) -> tuple[int, pd.DataFrame, PlanResult, list[dict]]:
    """Smallest booker count whose routed beats fit the day. Returns (n, plan, result, trace)."""
    depots = {distributor_id: depot}
    out = outlets.copy()
    out["distributor_id"] = distributor_id
    tried: dict[int, tuple[pd.DataFrame, PlanResult, bool]] = {}

    def attempt(n):
        if n not in tried:
            plan = build_beats(out, n, distributor_id, a, seed)
            res = evaluate_plan(plan, depots, a)
            tried[n] = (plan, res, plan_feasible(res.beats, a))
        return tried[n]

    n = first_estimate(out, a)
    for _ in range(max_steps):
        if attempt(n)[2]:
            break
        n += 1
    while n > 1 and len(tried) < max_steps + 4 and attempt(n - 1)[2]:
        n -= 1
    trace = [dict(bookers=k, feasible=v[2], p95_minutes=float(v[1].beats.total_min.quantile(0.95)),
                  p95_calls=float(v[1].beats.calls.quantile(0.95))) for k, v in sorted(tried.items())]
    plan, res, _ = tried[n]
    return n, plan, res, trace


def plan_kpis(beats: pd.DataFrame, a: Assumptions = DEFAULT) -> dict:
    """Headline numbers for a set of beats (the visit cycle averaged to a week)."""
    f = a.force
    if beats.empty:
        return {}
    bookers = beats.booker_id.nunique()
    weekly = beats.groupby("week")
    km_week = weekly.km.sum().mean()
    calls_week = weekly.calls.sum().mean()
    productive = calls_week * f.strike_rate
    weeks_pm = f.working_days_per_month / f.working_days_per_week
    fuel_pm = km_week * weeks_pm / f.bike_km_per_litre * f.petrol_rs_per_litre
    return dict(
        bookers=int(bookers),
        beat_days=int(len(beats) / 2),
        calls_per_day=float(beats.calls.mean()),
        calls_per_day_sd=float(beats.calls.std(ddof=0)),
        km_per_booker_day=float(beats.km.mean()),
        km_per_productive_call=float(km_week / productive) if productive else float("nan"),
        travel_share=float(beats.travel_min.sum() / (beats.travel_min.sum() + beats.service_min.sum())),
        minutes_per_day_p95=float(beats.total_min.quantile(0.95)),
        share_days_over_time=float(beats.over_time.mean()),
        fuel_rs_pm=float(fuel_pm),
        booker_cost_rs_pm=float(bookers * f.booker_salary_pm + fuel_pm),
    )
