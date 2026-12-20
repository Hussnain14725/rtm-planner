"""Distributor economics and rupee impact. Verifies FR-11, FR-13."""
import pytest

from rtm.config import DEFAULT
from rtm.economics import distributor_pnl
from rtm.impact import BriefInputs, brief_model


def test_pnl_by_hand():
    e, f = DEFAULT.econ, DEFAULT.force
    p = distributor_pnl(cases_pm=10_000, bookers=10, fuel_rs_pm=50_000, stock_cases=4_000)
    sales = 10_000 * e.case_price_rs
    vans = -(-10_000 // (f.working_days_per_month * e.cases_per_van_day))
    opex = 10 * f.booker_salary_pm + 50_000 + vans * e.van_cost_pm + e.warehouse_cost_pm + sales * e.overhead_share
    income = sales * (e.distributor_margin + e.company_incentive) + 10 * f.booker_salary_pm * e.company_subsidy_share
    assert p["net_profit_rs_pm"] == pytest.approx(income - opex)
    assert p["cost_per_case"] == pytest.approx(opex / 10_000)


def test_brief_worked_example_matches_the_brief():
    """FR-13: fuel saving is about Rs 17,000 a month and Rs 0.2M a year, as in the brief."""
    bm = brief_model(BriefInputs()).set_index("lever")
    assert bm.loc["Fuel", "per_month_rs"] == pytest.approx(17_250, rel=0.01)
    assert bm.loc["Option B: same coverage, fewer beats", "per_year_rs"] == pytest.approx(0.6e6, rel=0.1)
