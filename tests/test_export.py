"""Action plan workbook and command line. Verifies FR-19, FR-20, FR-21."""
import io
import json

import pandas as pd

from rtm.__main__ import main
from rtm.config import DEFAULT, Assumptions
from rtm.export import action_plan_workbook, journey_plan


def test_workbook_sheets_and_journey_plan(baseline, replan, more):
    """FR-19: the workbook has every sheet, and the journey plan covers every outlet at the right frequency."""
    wb = action_plan_workbook(baseline, more, [baseline.current, replan, more])
    sheets = pd.read_excel(io.BytesIO(wb), sheet_name=None)
    assert {"Summary", "Distributor actions", "Journey plan", "Order booker days", "Outlets to add", "White space",
            "Scenarios", "Assumptions"} <= set(sheets)
    jp = journey_plan(more, baseline)
    planned = pd.concat([p.outlets for p in more.plans.values()])
    visits = jp.groupby("outlet_id").size()
    expected = planned.set_index("outlet_id").outlet_class.map({"A": 4, "B": 2, "C": 1})
    assert visits.reindex(expected.index).eq(expected).all()
    # stops are numbered 1..n inside every booker-day
    for _, g in jp.groupby(["booker_id", "week", "day"]):
        assert list(g.stop) == list(range(1, len(g) + 1))
    assert (jp.new_outlet == "Yes").sum() > 0


def test_assumptions_round_trip():
    """FR-20"""
    a = DEFAULT.with_(force=DEFAULT.force.__class__(strike_rate=0.8))
    b = Assumptions.from_dict(json.loads(json.dumps(a.to_dict())))
    assert b == a


def test_cli_end_to_end(tmp_path):
    """FR-21: template, demo data, check and plan from the command line."""
    assert main(["template", str(tmp_path / "t.xlsx")]) == 0
    assert main(["check", str(tmp_path / "t.xlsx")]) == 1          # empty template is rejected
    assert main(["demo-data", str(tmp_path / "demo.xlsx")]) == 0
    assert main(["plan", str(tmp_path / "demo.xlsx"), "--out", str(tmp_path / "plan.xlsx"),
                 "--scenario", "replan"]) == 0
    sheets = pd.read_excel(tmp_path / "plan.xlsx", sheet_name=None)
    assert len(sheets["Journey plan"]) > 1000
