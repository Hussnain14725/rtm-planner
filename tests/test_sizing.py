"""Booker sizing and beats. Verifies FR-06, FR-07, FR-08."""
import numpy as np
import pytest

from rtm.config import DEFAULT, VisitPolicy
from rtm.sizing import balanced_kmeans, build_beats, cycle_weeks, expand_visits, plan_feasible, size_distributor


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
    assert cycle_weeks(DEFAULT) == 2
    per = v.groupby(["outlet_id", "outlet_class"]).size().reset_index(name="visits_2w")
    expected = {"A": 4, "B": 2, "C": 1}
    assert (per.visits_2w == per.outlet_class.map(expected)).all()
    # the two A visits fall on paired days (Mon/Thu, Tue/Fri, Wed/Sat)
    a = v[v.outlet_class == "A"].groupby("outlet_id").beat_day.agg(lambda s: tuple(sorted(set(s))))
    assert a.map(lambda t: len(t) == 2 and t[1] - t[0] == 3).all()


def test_monthly_visit_cycle(data):
    """FR-23: weekly, fortnightly and four-weekly visits over a four-week cycle, spread evenly over the weeks."""
    a = DEFAULT.with_(visit=VisitPolicy(visits_per_week={"A": 1.0, "B": 0.5, "C": 0.25},
                                        service_min=dict(DEFAULT.visit.service_min)))
    plan = build_beats(_d01(data), 6, "D01", a)
    plan["distributor_id"] = "D01"
    v = expand_visits(plan, a)
    assert cycle_weeks(a) == 4 and set(v.week) == {1, 2, 3, 4}
    per = v.groupby(["outlet_id", "outlet_class"]).size().reset_index(name="n")
    assert (per.n == per.outlet_class.map({"A": 4, "B": 2, "C": 1})).all()
    calls = v.groupby("week").size()
    assert calls.max() - calls.min() <= 0.05 * calls.mean()       # every week carries about the same load


def test_visit_policy_rejects_unsupported_frequency():
    """FR-23: only frequencies the planner can schedule are accepted."""
    with pytest.raises(ValueError):
        VisitPolicy(visits_per_week={"A": 3.0, "B": 1.0, "C": 0.5})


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
