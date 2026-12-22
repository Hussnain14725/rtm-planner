"""Industry profiles and the fertilizer demo. Verifies FR-22, FR-23, FR-24."""
import io

import pandas as pd
import pytest

from rtm import planner
from rtm.__main__ import main
from rtm.coverage import white_space_summary
from rtm.export import action_plan_workbook, journey_plan
from rtm.generate import demo
from rtm.profiles import PROFILES, get


@pytest.fixture(scope="module")
def fert():
    data, report = demo(industry="fertilizer")
    assert report.ok
    return planner.run_baseline(data, get("fertilizer").assumptions)


def test_profiles_are_complete():
    """FR-22: every profile has its words and valid assumptions."""
    for p in PROFILES.values():
        assert all(getattr(p.terms, f) for f in p.terms.__dataclass_fields__)
        assert set(p.assumptions.visit.visits_per_week) == {"A", "B", "C"}
    with pytest.raises(ValueError):
        get("cement-only")


def test_fertilizer_scorecard_catches_planted_problems(fert):
    """FR-24: the same checks find each planted dealer-network problem."""
    sc = fert.scorecard.set_index("distributor_id")["issues"]
    assert sc["F01"] == ""
    assert "Stock loading" in sc["F02"]
    assert "Low coverage" in sc["F03"]
    assert "Poor fill rate" in sc["F04"]
    assert "Low ROI" in sc["F05"]


def test_fertilizer_white_space(fert):
    """FR-24: Pakpattan has no distributor in reach."""
    assert white_space_summary(fert.cells).area.tolist() == ["Pakpattan"]


def test_fertilizer_plan_and_workbook(fert):
    """FR-22, FR-23: a four-week tour plan, and the workbook speaks the industry's words."""
    more = planner.scenario_same_bookers_more_outlets(fert)
    assert more.summary["active_outlets"] > fert.current.summary["active_outlets"]
    jp = journey_plan(more, fert)
    assert set(jp.week) == {1, 2, 3, 4}
    planned = pd.concat([p.outlets for p in more.plans.values()])
    visits = jp.groupby("outlet_id").size()
    expected = planned.set_index("outlet_id").outlet_class.map({"A": 4, "B": 2, "C": 1})
    assert visits.reindex(expected.index).eq(expected).all()
    wb = action_plan_workbook(fert, more, [fert.current, more], terms=get("fertilizer").terms)
    sheets = pd.read_excel(io.BytesIO(wb), sheet_name=None)
    assert {"Sales officer days", "Dealers to add"} <= set(sheets)
    assert sheets["Summary"].astype(str).apply(lambda c: c.str.contains("Sales officers")).any().any()


def test_cli_industry(tmp_path):
    """FR-21, FR-22: the command line plans a fertilizer network end to end."""
    assert main(["demo-data", str(tmp_path / "f.xlsx"), "--industry", "fertilizer"]) == 0
    assert main(["plan", str(tmp_path / "f.xlsx"), "--industry", "fertilizer", "--scenario", "replan",
                 "--out", str(tmp_path / "p.xlsx")]) == 0
    assert "Sales officer days" in pd.ExcelFile(tmp_path / "p.xlsx").sheet_names
