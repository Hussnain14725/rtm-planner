"""Booker sizing and beats. Verifies FR-06, FR-07, FR-08."""
import numpy as np

from rtm.config import DEFAULT
from rtm.sizing import balanced_kmeans, build_beats, expand_visits, plan_feasible, size_distributor


def test_balanced_kmeans_balances_weight():
    rng = np.random.default_rng(0)
    X = np.vstack([rng.normal(0, 1, (300, 2)), rng.normal(6, 0.5, (60, 2))])   # one dense, one sparse blob
    w = rng.uniform(5, 30, len(X))
    lab = balanced_kmeans(X, w, 6)
    loads = np.bincount(lab, weights=w, minlength=6)
    assert loads.max() <= w.sum() / 6 * 1.05 + w.max()


def _d01(data):
    o = data["outlets"]
    return o[o.distributor_id == "D01"].drop(columns=["booker_id", "beat_day"])


def test_visit_frequencies(data):
    """FR-07: A twice a week, B weekly, C once a fortnight."""
    plan = build_beats(_d01(data), 10, "D01")
    plan["distributor_id"] = "D01"
    v = expand_visits(plan)
    per = v.groupby(["outlet_id", "outlet_class"]).size().reset_index(name="visits_2w")
    expected = {"A": 4, "B": 2, "C": 1}
    assert (per.visits_2w == per.outlet_class.map(expected)).all()
    # the two A visits fall on paired days (Mon/Thu, Tue/Fri, Wed/Sat)
    a = v[v.outlet_class == "A"].groupby("outlet_id").beat_day.agg(lambda s: tuple(sorted(set(s))))
    assert a.map(lambda t: len(t) == 2 and t[1] - t[0] == 3).all()


def test_sizing_finds_smallest_feasible(data):
    """FR-06: the chosen count fits the day; one fewer booker does not."""
    o = _d01(data)
    wh = data["distributors"].set_index("distributor_id").loc["D01"]
    n, plan, res, trace = size_distributor(o, "D01", (wh.wh_lat, wh.wh_lon))
    assert plan_feasible(res.beats, DEFAULT)
    assert any(t["bookers"] == n - 1 and not t["feasible"] for t in trace)
    assert set(plan.outlet_id) == set(o.outlet_id)          # every outlet is in a beat


def test_current_plan_measured(baseline):
    """FR-08: today's beats are routed and measured for every distributor."""
    for _did, p in baseline.current.plans.items():
        assert p.kpis["bookers"] > 0 and p.kpis["km_per_booker_day"] > 0
