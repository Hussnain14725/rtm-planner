"""Import and checks of a company's own data. Verifies FR-16, FR-17, FR-18."""
import io

import numpy as np
import pandas as pd
import pytest

from rtm import planner
from rtm.generate import generate, to_input_tables
from rtm.ingest import prepare, read_tables
from rtm.templates import tables_workbook, template_workbook


@pytest.fixture(scope="module")
def clean():
    return to_input_tables(generate(seed=11))


def _messy(clean):
    """A realistic export: renamed headers, swapped and missing coordinates, duplicates, blanks, day names."""
    o = clean["outlets"].copy().astype(object)
    o = o.rename(columns={"outlet_id": "Shop ID", "lat": "Latitude", "lon": "Longitude", "outlet_class": "Class"})
    lat, lon = o.loc[0:4, "Latitude"].copy(), o.loc[0:4, "Longitude"].copy()
    o.loc[0:4, "Latitude"], o.loc[0:4, "Longitude"] = lon, lat                                 # swapped
    o.loc[5:7, "Latitude"] = None                                                              # not geocoded
    o.loc[8, "Shop ID"] = o.loc[9, "Shop ID"]                                                  # duplicate
    o.loc[10:400, "Class"] = None                                                              # class from potential
    o.loc[401:420, "weekly_potential_rs"] = None                                               # potential from class
    o.loc[421:425, "distributor_id"] = "D99"                                                   # unknown distributor
    day_names = {1: "Mon", 2: "Tue", 3: "Wed", 4: "Thu", 5: "Fri", 6: "Sat"}
    o["beat_day"] = o["beat_day"].map(lambda d: day_names.get(d, d) if pd.notna(d) else d)
    d05 = o.distributor_id == "D05"
    o.loc[d05, ["booker_id", "beat_day"]] = None                                               # no beats for D05
    d = clean["distributors"].copy()
    d.loc[d.distributor_id == "D05", "bookers"] = None
    return {"outlets": o, "distributors": d}                                                   # no monthly


def test_clean_data_passes_without_warnings(clean):
    """FR-17"""
    data, rep = prepare(clean)
    assert rep.ok and rep.n("warning") == 0
    assert len(data["outlets"]) == len(clean["outlets"])


def test_messy_data_is_repaired_and_reported(clean):
    """FR-17: every problem is reported with its row count; nothing fails silently."""
    data, rep = prepare(_messy(clean))
    assert rep.ok
    df = rep.to_frame()
    msgs = " ".join(df.message)
    assert "swapped" in msgs and "missing or impossible coordinates" in msgs
    assert "Duplicate outlet codes" in msgs and "not in the distributors table" in msgs
    assert "set from potential" in msgs and "Missing potential" in msgs
    assert "No monthly sales table" in msgs
    o = data["outlets"]
    assert o.outlet_id.is_unique
    assert len(o) == len(clean["outlets"]) - 3 - 1                       # 3 without coordinates, 1 duplicate
    assert o.lat.between(31, 32).all() and o.lon.between(74, 75).all()   # swaps repaired
    assert set(o.outlet_class) == {"A", "B", "C"}
    assert set(o.beat_day.dropna()) <= {1, 2, 3, 4, 5, 6}


def test_messy_data_still_plans(clean):
    """FR-18: no monthly data and missing beats still give a full plan."""
    data, _ = prepare(_messy(clean))
    b = planner.run_baseline(data)
    assert "D05" in b.current.summary["rebuilt_today"]
    assert b.monthly_kpi.empty and b.scorecard.fill_rate.isna().all()
    assert (b.scorecard.numeric_distribution > 0).all()
    r = planner.scenario_replan(b)
    assert r.summary["bookers"] > 0


@pytest.mark.parametrize("breakage, expected", [
    (lambda t: t.pop("distributors"), "No 'distributors' table"),
    (lambda t: t.__setitem__("outlets", t["outlets"].drop(columns=["lat"])), "Missing required column(s): lat"),
    (lambda t: t["outlets"].__setitem__("lat", np.nan), "usable"),
    (lambda t: t["outlets"].drop(columns=["outlet_class", "weekly_potential_rs"], inplace=True),
     "needs either an outlet_class or a weekly_potential_rs"),
])
def test_blocking_errors(clean, breakage, expected):
    """FR-17: problems that make a plan impossible stop it with a clear message."""
    t = {k: v.copy() for k, v in clean.items()}
    breakage(t)
    data, rep = prepare(t)
    assert data is None and not rep.ok
    assert expected in " ".join(rep.to_frame().message)


def test_reads_workbook_and_csv(clean, tmp_path):
    """FR-16: one workbook, or a folder of CSVs with loose names."""
    wb = tables_workbook(clean)
    assert set(read_tables({"upload.xlsx": wb})) == {"outlets", "distributors", "monthly"}
    clean["outlets"].to_csv(tmp_path / "Outlet List.csv", index=False)
    clean["distributors"].to_csv(tmp_path / "distributors.csv", index=False)
    clean["monthly"].to_csv(tmp_path / "monthly_sales.csv", index=False)
    raw = read_tables(tmp_path)
    data, rep = prepare(raw)
    assert rep.ok and len(data["outlets"]) == len(clean["outlets"])


def test_template_has_every_column():
    """FR-16"""
    sheets = pd.read_excel(io.BytesIO(template_workbook()), sheet_name=None)
    assert {"Read me", "outlets", "distributors", "monthly"} <= set(sheets)
    assert {"outlet_id", "lat", "lon"} <= set(sheets["outlets"].columns)
    data, rep = prepare(read_tables({"t.xlsx": template_workbook()}))
    assert data is None and "has no rows" in " ".join(rep.to_frame().message)
