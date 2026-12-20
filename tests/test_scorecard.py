"""Distributor scorecard. Verifies FR-04, FR-05."""


def _row(baseline, did):
    return baseline.scorecard.set_index("distributor_id").loc[did]


def test_kpis_present(baseline):
    """FR-04"""
    cols = {"numeric_distribution", "fill_rate", "primary_secondary_gap", "stock_days", "cost_per_case",
            "roi_annual", "fill_rate_change", "stock_days_change"}
    assert cols <= set(baseline.scorecard.columns)
    assert len(baseline.scorecard) == 5


def test_planted_profiles_are_caught(baseline):
    """FR-05: each planted problem is flagged, the healthy distributor is not."""
    assert _row(baseline, "D01")["issues"] == ""
    assert "Excess stock" in _row(baseline, "D02")["issues"]
    assert "Low coverage" in _row(baseline, "D03")["issues"]
    assert "Poor fill rate" in _row(baseline, "D04")["issues"]
    assert _row(baseline, "D05").roi_annual < _row(baseline, "D01").roi_annual


def test_every_flag_has_a_reason_and_action(baseline):
    """FR-05"""
    for r in baseline.scorecard.itertuples():
        assert bool(r.issues) == bool(r.reasons)
        assert r.action
