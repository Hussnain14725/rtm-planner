"""Coverage gaps. Verifies FR-02, FR-03."""
from rtm.coverage import numeric_distribution, white_space_summary


def test_numeric_distribution_adds_up(data):
    """FR-02"""
    nd = numeric_distribution(data["outlets"], "area")
    assert nd.universe.sum() == len(data["outlets"])
    assert ((nd.numeric_distribution >= 0) & (nd.numeric_distribution <= 1)).all()


def test_cells_ranked_by_value_per_minute(baseline):
    """FR-03: ranking is by sales per booker-minute, descending."""
    c = baseline.cells
    assert c.rs_per_booker_min.is_monotonic_decreasing
    assert (c.uncovered > 0).all()


def test_white_space_is_shahdara(baseline):
    """FR-03: the planted white space is found, and only there."""
    ws = white_space_summary(baseline.cells)
    assert list(ws.area) == ["Shahdara"]
    assert ws.uncovered.iloc[0] > 700
