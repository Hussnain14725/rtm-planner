"""Planning assumptions.

Every number a manager might argue with lives here, with its basis, so a
reviewer can replace it with their company's own figure. Values marked
"assumption" are placeholders, not facts.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace

ALLOWED_VISITS = {2.0, 1.0, 0.5, 0.25}


@dataclass(frozen=True)
class VisitPolicy:
    """How often each outlet class is visited and how long a call takes."""

    # visits per week by class. A twice a week, B weekly, C fortnightly.
    # Allowed values: 2 (twice a week), 1 (weekly), 0.5 (fortnightly), 0.25 (every four weeks).
    visits_per_week: dict = field(default_factory=lambda: {"A": 2.0, "B": 1.0, "C": 0.5})

    def __post_init__(self):
        for cls in ("A", "B", "C"):
            v = self.visits_per_week.get(cls)
            if v not in ALLOWED_VISITS:
                raise ValueError(f"visits_per_week[{cls}] must be one of {sorted(ALLOWED_VISITS)}, not {v}")
    # minutes in the shop per call (order taking, merchandising, cash)
    service_min: dict = field(default_factory=lambda: {"A": 15.0, "B": 10.0, "C": 7.0})


@dataclass(frozen=True)
class FieldForce:
    working_days_per_week: int = 6          # Punjab norm, 26 days a month
    working_days_per_month: int = 26
    day_minutes: float = 480.0              # 8 hour day
    fixed_minutes: float = 60.0             # morning briefing at distributor, cash deposit, travel to beat
    max_calls_per_day: int = 30             # urban general trade benchmark 22 to 30 (Rework)
    bike_speed_kmh: float = 18.0            # city motorbike speed between shops (assumption)
    road_factor: float = 1.35               # road distance / straight-line distance (assumption)
    booker_salary_pm: float = 45_000.0      # ads show Rs 40k to 50k + fuel (Indeed, Dec 2026)
    bike_km_per_litre: float = 45.0
    petrol_rs_per_litre: float = 311.0      # 4 Dec 2026 (Gari.pk)
    strike_rate: float = 0.70               # productive calls / planned calls, urban 65 to 80% (Rework)


@dataclass(frozen=True)
class DistributorEconomics:
    case_price_rs: float = 2_400.0          # average trade price per case (assumption)
    distributor_margin: float = 0.055       # gross margin on secondary sales (assumption)
    company_incentive: float = 0.02         # target-linked incentive (assumption). Margin + incentive = 7.5%;
                                            # Rework's 12-18% benchmark counts all trade spend, not only the distributor's cut
    van_cost_pm: float = 120_000.0          # rented delivery van incl. driver and fuel (assumption)
    cases_per_van_day: float = 80.0         # urban drop sizes are small (assumption)
    warehouse_cost_pm: float = 250_000.0    # rent, storekeeper, accountant, utilities (assumption)
    overhead_share: float = 0.01            # other running costs as a share of sales (assumption)
    company_subsidy_share: float = 0.5      # share of booker salary the company pays (TSO ad mentions DSR subsidies; share is an assumption)
    investment_stock_days: float = 15.0     # stock the distributor funds
    vehicle_capex_per_van: float = 0.0      # vans are rented in this model
    cash_float_days: float = 5.0            # cash in transit between shop collection and deposit
    min_distributor_roi: float = 0.25       # annual ROI below which a distributor is at risk of leaving (assumption)


@dataclass(frozen=True)
class CoverageModel:
    grid_deg: float = 0.006                 # about 600 to 650 m cells in Lahore
    # share of an uncovered outlet's weekly potential the company can win
    win_share: float = 0.6
    # flags used in the distributor scorecard (Rework practitioner thresholds)
    min_fill_rate: float = 0.85
    max_primary_secondary_gap: float = 0.20
    max_stock_days: float = 21.0
    min_numeric_distribution: float = 0.60
    max_cost_per_case_vs_median: float = 1.25
    # a cell further than this from every warehouse needs a new distributor (assumption)
    new_distributor_km: float = 6.0
    # a distributor's outlets further than this from its warehouse look like a data error
    max_outlet_km: float = 40.0
    # weekly potential (Rs) used when a file gives an outlet's class but not its potential (assumption)
    class_potential_rs: dict = field(default_factory=lambda: {"A": 10_000.0, "B": 4_000.0, "C": 1_500.0})


@dataclass(frozen=True)
class Assumptions:
    visit: VisitPolicy = field(default_factory=VisitPolicy)
    force: FieldForce = field(default_factory=FieldForce)
    econ: DistributorEconomics = field(default_factory=DistributorEconomics)
    coverage: CoverageModel = field(default_factory=CoverageModel)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> Assumptions:
        """Rebuild from to_dict() output (e.g. a saved JSON file). Unknown keys are rejected."""
        parts = {"visit": VisitPolicy, "force": FieldForce, "econ": DistributorEconomics, "coverage": CoverageModel}
        unknown = set(d) - set(parts)
        if unknown:
            raise ValueError(f"Unknown assumption groups: {', '.join(sorted(unknown))}")
        return cls(**{k: parts[k](**d[k]) for k in parts if k in d})

    def with_(self, **parts) -> Assumptions:
        """Copy with some parts replaced, e.g. a.with_(force=replace(a.force, strike_rate=0.75))."""
        return replace(self, **parts)


DEFAULT = Assumptions()
