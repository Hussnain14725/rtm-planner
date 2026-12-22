"""Scenarios. Verifies FR-09, FR-10, FR-11, FR-12, NFR-01."""
import time

from rtm import planner


def test_replan_keeps_outlets_and_needs_no_more_bookers(baseline, replan):
    """FR-09"""
    assert replan.summary["active_outlets"] == baseline.current.summary["active_outlets"]
    assert replan.summary["bookers"] <= baseline.current.summary["bookers"]
    assert replan.summary["share_days_over_time"] <= 0.05


def test_same_team_covers_more(baseline, more):
    """FR-10: same bookers per distributor, more outlets, every plan still fits the day."""
    for did, p in more.plans.items():
        assert p.kpis["bookers"] <= baseline.current.plans[did].kpis["bookers"]
        assert p.kpis["minutes_per_day_p95"] <= 480
    assert more.summary["active_outlets"] > baseline.current.summary["active_outlets"]


def test_new_distributor_reports_viability(baseline):
    """FR-11"""
    r = planner.scenario_new_distributor(baseline, area="Shahdara", classes=("A", "B", "C"))
    nd = r.summary["new_distributor"]
    assert nd["outlets"] > 700 and nd["bookers"] >= 1
    assert "roi_annual" in nd


def test_compare_table(baseline, replan, more):
    """FR-12"""
    t = planner.compare([baseline.current, replan, more])
    assert list(t.columns) == ["Today", "Redraw plan", "Same team, more customers"]
    assert "numeric_distribution" in t.index


def test_scenario_speed(baseline):
    """NFR-01: a full redraw finishes within 30 s."""
    t = time.time()
    planner.scenario_replan(baseline)
    assert time.time() - t < 30
