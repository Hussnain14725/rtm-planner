"""Synthetic data. Verifies FR-01, NFR-02, NFR-07."""
import pandas as pd

from rtm.generate import AREAS, generate


def test_same_seed_same_data():
    """FR-01, NFR-02: generation is reproducible."""
    a, b = generate(seed=3), generate(seed=3)
    for k in a:
        pd.testing.assert_frame_equal(a[k], b[k])


def test_city_shape(data):
    """FR-01: every area present, classes split about 15/35/50, Shahdara has no distributor."""
    o = data["outlets"]
    assert set(o.area) == {x[0] for x in AREAS}
    share = o.outlet_class.value_counts(normalize=True)
    assert abs(share["A"] - 0.15) < 0.01 and abs(share["B"] - 0.35) < 0.01
    shahdara = o[o.area == "Shahdara"]
    assert shahdara.territory_distributor.isna().all()
    assert shahdara.covered.mean() < 0.05


def test_no_real_company_names(data):
    """NFR-07: distributor names are invented."""
    banned = {"unilever", "nestle", "pepsico", "coca", "ptc", "punjab beverages"}
    names = " ".join(data["distributors"].name).lower()
    assert not any(b in names for b in banned)


def test_monthly_consistency(data):
    """FR-01: stock balances month to month."""
    m = data["monthly"].sort_values(["distributor_id", "month"])
    for _, g in m.groupby("distributor_id"):
        assert (g.opening_stock_cases.iloc[1:].to_numpy() == g.closing_stock_cases.iloc[:-1].to_numpy()).all()
    assert (m.delivered_cases <= m.booked_cases).all()
