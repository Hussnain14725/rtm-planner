"""Industry profiles.

The planner's method is the same for any company whose field team visits
retailers or dealers who are supplied by distributors or depots. What changes
by industry is the vocabulary, how often a customer is visited, how long a
visit takes, how the rep travels and what the goods cost. A profile bundles
those defaults; every value stays editable.

    fmcg        beverages, food, personal care: shops, order bookers, daily beats, cases
    fertilizer  fertilizer and agri inputs: dealers, sales officers, weekly to monthly visits, bags
    generic     any other distributor or dealer network (cement, paint, pharma, tobacco ...): neutral words
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from .config import DEFAULT, Assumptions, CoverageModel, DistributorEconomics, FieldForce, VisitPolicy


@dataclass(frozen=True)
class Terms:
    outlet: str          # one customer the field team visits
    outlets: str
    rep: str             # the person who visits
    reps: str
    unit: str            # what is sold
    units: str
    distributor: str     # who stocks and delivers
    distributors: str
    beat: str            # one day's route
    plan_name: str       # what the company calls the visit plan

    def cap(self, word: str) -> str:
        w = getattr(self, word)
        return w[:1].upper() + w[1:]


@dataclass(frozen=True)
class Profile:
    key: str
    name: str
    description: str
    terms: Terms
    assumptions: Assumptions
    demo_name: str
    has_brief_example: bool = False


FMCG = Profile(
    key="fmcg",
    name="Beverages and FMCG",
    description="Shops visited by order bookers on daily beats; distributors deliver cases.",
    terms=Terms("outlet", "outlets", "order booker", "order bookers", "case", "cases",
                "distributor", "distributors", "beat", "permanent journey plan (PJP)"),
    assumptions=DEFAULT,
    demo_name="Beverage and FMCG city (Lahore-style, synthetic)",
    has_brief_example=True,
)

# Fertilizer: dealers are visited weekly to monthly by company sales officers who drive between towns.
# Prices: urea about Rs 4,500-4,750 a bag (FFC, June 2026), DAP about Rs 13,400 (Jan 2026); the blended
# Rs 6,000 assumes most volume is urea. Every other number is an assumption to replace with company data.
FERTILIZER = Profile(
    key="fertilizer",
    name="Fertilizer and agri inputs",
    description="Dealers visited by sales officers on weekly to monthly tours; distributors or depots deliver bags.",
    terms=Terms("dealer", "dealers", "sales officer", "sales officers", "bag", "bags",
                "distributor", "distributors", "tour", "tour plan"),
    assumptions=Assumptions(
        visit=VisitPolicy(visits_per_week={"A": 1.0, "B": 0.5, "C": 0.25},
                          service_min={"A": 45.0, "B": 30.0, "C": 20.0}),
        force=replace(FieldForce(), fixed_minutes=45.0, max_calls_per_day=8, bike_speed_kmh=35.0,
                      road_factor=1.3, booker_salary_pm=150_000.0, bike_km_per_litre=14.0, strike_rate=0.60),
        econ=replace(DistributorEconomics(), case_price_rs=6_000.0, distributor_margin=0.02, company_incentive=0.01,
                     van_cost_pm=250_000.0, cases_per_van_day=300.0, warehouse_cost_pm=400_000.0,
                     overhead_share=0.005, company_subsidy_share=1.0, cash_float_days=3.0),
        coverage=replace(CoverageModel(), grid_deg=0.05, win_share=0.5, new_distributor_km=25.0,
                         min_numeric_distribution=0.40, max_outlet_km=90.0,
                         class_potential_rs={"A": 250_000.0, "B": 80_000.0, "C": 30_000.0}),
    ),
    demo_name="Fertilizer district (Sahiwal-style, synthetic)",
)

GENERIC = Profile(
    key="generic",
    name="Other distributor or dealer network",
    description="Neutral words and middle-of-the-road defaults for cement, paint, pharma, tobacco and others.",
    terms=Terms("customer", "customers", "sales rep", "sales reps", "unit", "units",
                "distributor", "distributors", "route", "visit plan"),
    assumptions=Assumptions(
        visit=VisitPolicy(visits_per_week={"A": 1.0, "B": 1.0, "C": 0.5},
                          service_min={"A": 25.0, "B": 15.0, "C": 10.0}),
        force=replace(FieldForce(), max_calls_per_day=15, bike_speed_kmh=22.0, booker_salary_pm=70_000.0),
        econ=DistributorEconomics(),
        coverage=replace(CoverageModel(), grid_deg=0.01),
    ),
    demo_name="Beverage and FMCG city with neutral words (synthetic)",
)

PROFILES = {p.key: p for p in (FMCG, FERTILIZER, GENERIC)}


def get(key: str) -> Profile:
    if key not in PROFILES:
        raise ValueError(f"Unknown industry '{key}'. Choose one of: {', '.join(PROFILES)}")
    return PROFILES[key]


VISIT_LABELS = {2.0: "twice a week", 1.0: "weekly", 0.5: "fortnightly", 0.25: "every four weeks"}


def visit_label(v: float) -> str:
    return VISIT_LABELS.get(float(v), f"{v:g} a week")


def visit_policy_text(a: Assumptions) -> str:
    """'A twice a week, B weekly, C fortnightly'."""
    return ", ".join(f"{c} {visit_label(a.visit.visits_per_week[c])}" for c in ("A", "B", "C"))


def cycle_text(a: Assumptions) -> str:
    """How the weeks of the plan repeat, for notes and sheet titles."""
    from .sizing import cycle_weeks
    w = cycle_weeks(a)
    if w == 1:
        return "Every week is the same."
    return f"The plan repeats every {w} weeks; anyone visited less than weekly is due in set weeks of the cycle."
