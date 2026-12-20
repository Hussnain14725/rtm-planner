"""Distributor P&L and ROI, used by both the scorecard (history) and scenarios (model).

ROI here is the distributor's annual net profit over the money it has tied up:
stock at cost plus cash in transit. The ICAP FMCG guideline names distributor ROI
as the basis for negotiating investments with distributors.
"""
from __future__ import annotations

import math

from .config import DEFAULT, Assumptions


def distributor_pnl(cases_pm: float, bookers: float, fuel_rs_pm: float, stock_cases: float,
                    a: Assumptions = DEFAULT, vans: float | None = None) -> dict:
    e, f = a.econ, a.force
    sales = cases_pm * e.case_price_rs
    if vans is None:
        vans = math.ceil(cases_pm / f.working_days_per_month / e.cases_per_van_day) if cases_pm > 0 else 0
    gross = sales * e.distributor_margin
    incentive = sales * e.company_incentive
    booker_pay = bookers * f.booker_salary_pm
    subsidy = booker_pay * e.company_subsidy_share
    van = vans * e.van_cost_pm
    overhead = sales * e.overhead_share
    opex = booker_pay + fuel_rs_pm + van + e.warehouse_cost_pm + overhead
    profit = gross + incentive + subsidy - opex
    stock_value = stock_cases * e.case_price_rs * (1 - e.distributor_margin)
    cash_float = sales / f.working_days_per_month * e.cash_float_days
    investment = stock_value + cash_float + vans * e.vehicle_capex_per_van
    return dict(
        sales_rs_pm=sales,
        gross_margin_rs_pm=gross,
        incentive_rs_pm=incentive,
        booker_subsidy_rs_pm=subsidy,
        opex_rs_pm=opex,
        net_profit_rs_pm=profit,
        investment_rs=investment,
        roi_annual=(profit * 12 / investment) if investment > 0 else float("nan"),
        cost_per_case=(opex / cases_pm) if cases_pm > 0 else float("nan"),
        company_cost_per_case=((incentive + subsidy) / cases_pm) if cases_pm > 0 else float("nan"),
        vans=vans,
    )
