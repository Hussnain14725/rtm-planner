"""Synthetic city generator.

Builds a Lahore-like city: real neighbourhood names and rough centres, but every
outlet, distributor and sale is made up. Five distributors are planted with
known profiles so we can check whether the scorecard catches them:

    D01 Ravi Traders           healthy benchmark
    D02 Canal Distributors     stock loader: primary runs well ahead of secondary
    D03 Johar Enterprises      under-covers its territory, too few bookers
    D04 Model Town Agencies    poor service: low fill rate
    D05 Cantt Supply Co        spread-out, low-density territory: high cost per case

Shahdara has no distributor at all: it is the white space the coverage module
should find.

Run:  python -m rtm.generate  (writes CSVs to data/)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from .config import DEFAULT, Assumptions

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# name, lat, lon, spread (km, 1 sd), outlets, income tier, distributor
AREAS = [
    ("Walled City",  31.5790, 74.3150, 0.9, 1100, "low",  "D01"),
    ("Samanabad",    31.5370, 74.2980, 1.0,  650, "mid",  "D01"),
    ("Shadman",      31.5390, 74.3290, 0.8,  420, "mid",  "D01"),
    ("Gulberg",      31.5140, 74.3480, 1.3,  620, "high", "D02"),
    ("Garhi Shahu",  31.5600, 74.3420, 0.8,  560, "low",  "D02"),
    ("Mughalpura",   31.5700, 74.3720, 1.1,  640, "low",  "D02"),
    ("Johar Town",   31.4690, 74.2780, 1.4,  900, "mid",  "D03"),
    ("Iqbal Town",   31.5100, 74.2880, 1.1,  700, "mid",  "D03"),
    ("Model Town",   31.4830, 74.3260, 1.1,  520, "high", "D04"),
    ("Township",     31.4500, 74.3080, 1.2,  760, "low",  "D04"),
    ("Green Town",   31.4300, 74.3150, 1.0,  480, "low",  "D04"),
    ("Cantt",        31.5160, 74.3900, 1.6,  380, "high", "D05"),
    ("DHA",          31.4790, 74.4050, 1.9,  520, "high", "D05"),
    ("Shahdara",     31.6250, 74.2900, 1.2,  850, "low",  None),
]

# id, name, warehouse lat, lon, current bookers, coverage factor, fill rate, primary loading, profile
DISTRIBUTORS = [
    ("D01", "Ravi Traders",        31.5560, 74.3130, 11, 1.00, 0.95, 0.02, "healthy"),
    ("D02", "Canal Distributors",  31.5420, 74.3560, 10, 0.95, 0.93, 0.28, "stock loader"),
    ("D03", "Johar Enterprises",   31.4880, 74.2830,  7, 0.62, 0.94, 0.03, "under-covering"),
    ("D04", "Model Town Agencies", 31.4580, 74.3170, 11, 0.92, 0.79, 0.02, "poor service"),
    ("D05", "Cantt Supply Co",     31.5050, 74.3950,  6, 0.90, 0.95, 0.03, "low density"),
]

OUTLET_TYPES = ["Kiryana", "Wholesale", "Superette", "Bakery", "Pharmacy", "Paan shop"]
TYPE_MIX = {  # share of outlets by income tier
    "low":  [0.64, 0.05, 0.02, 0.07, 0.06, 0.16],
    "mid":  [0.60, 0.03, 0.06, 0.09, 0.08, 0.14],
    "high": [0.50, 0.01, 0.14, 0.12, 0.11, 0.12],
}
# median weekly purchase from one company's portfolio, Rs (assumption)
TYPE_POTENTIAL = {"Kiryana": 3500, "Wholesale": 26000, "Superette": 9000,
                  "Bakery": 2600, "Pharmacy": 1500, "Paan shop": 1200}
INCOME_MULT = {"low": 0.85, "mid": 1.0, "high": 1.3}
COVER_PROB = {"A": 0.95, "B": 0.80, "C": 0.55}

# 2026 seasonality: Ramadan mid Feb to mid Mar, Eid ul Fitr ~20 Mar, summer peak
SEASON = [0.92, 1.00, 1.12, 0.95, 1.05, 1.10, 1.08, 1.02, 0.98, 0.97, 0.95, 1.00]
MONTHS = pd.period_range("2026-01", "2026-12", freq="M")


def _km_to_deg(km: float, lat: float) -> tuple[float, float]:
    return km / 111.0, km / (111.0 * np.cos(np.radians(lat)))


def make_outlets(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for area, lat, lon, spread, n, tier, dist in AREAS:
        dlat, dlon = _km_to_deg(spread, lat)
        # a few dense bazaars inside each area plus scattered shops
        n_bazaar = max(2, n // 250)
        hubs = np.column_stack([rng.normal(lat, dlat * 0.7, n_bazaar), rng.normal(lon, dlon * 0.7, n_bazaar)])
        in_bazaar = rng.random(n) < 0.45
        hub_idx = rng.integers(0, n_bazaar, n)
        olat = np.where(in_bazaar, rng.normal(hubs[hub_idx, 0], dlat * 0.15), rng.normal(lat, dlat, n))
        olon = np.where(in_bazaar, rng.normal(hubs[hub_idx, 1], dlon * 0.15), rng.normal(lon, dlon, n))
        types = rng.choice(OUTLET_TYPES, size=n, p=TYPE_MIX[tier])
        median = np.array([TYPE_POTENTIAL[t] for t in types]) * INCOME_MULT[tier]
        potential = median * rng.lognormal(0.0, 0.55, n)
        potential = np.where(in_bazaar, potential * 1.25, potential)
        for i in range(n):
            rows.append((area, tier, dist, olat[i], olon[i], types[i], round(potential[i], -1)))
    df = pd.DataFrame(rows, columns=["area", "income_tier", "territory_distributor", "lat", "lon",
                                     "outlet_type", "weekly_potential_rs"])
    df.insert(0, "outlet_id", [f"O{i:05d}" for i in range(1, len(df) + 1)])
    q85, q50 = df.weekly_potential_rs.quantile([0.85, 0.50])
    df["outlet_class"] = np.where(df.weekly_potential_rs >= q85, "A",
                                  np.where(df.weekly_potential_rs >= q50, "B", "C"))
    return df


def assign_current_coverage(outlets: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    df = outlets.copy()
    dist = pd.DataFrame(DISTRIBUTORS, columns=["distributor_id", "name", "wh_lat", "wh_lon", "bookers",
                                               "coverage_factor", "fill_rate", "loading", "profile"])
    dmap = dist.set_index("distributor_id")
    covered = np.zeros(len(df), dtype=bool)
    serving = np.array([None] * len(df), dtype=object)
    for i, r in enumerate(df.itertuples()):
        d = r.territory_distributor
        if d is None or (isinstance(d, float) and np.isnan(d)):
            # D01 serves a few Shahdara shops near the river bridge on the way
            if r.outlet_class == "A" and rng.random() < 0.12:
                covered[i], serving[i] = True, "D01"
            continue
        p = COVER_PROB[r.outlet_class] * dmap.loc[d, "coverage_factor"]
        # coverage thins out with distance from the warehouse
        km = np.hypot((r.lat - dmap.loc[d, "wh_lat"]) * 111, (r.lon - dmap.loc[d, "wh_lon"]) * 95)
        p *= np.clip(1.15 - 0.06 * km, 0.35, 1.0)
        if rng.random() < p:
            covered[i], serving[i] = True, d
    df["covered"] = covered
    df["distributor_id"] = serving
    return df


def assign_current_beats(outlets: pd.DataFrame, rng: np.random.Generator, a: Assumptions) -> pd.DataFrame:
    """Beats 'drawn from experience': roughly geographic, but overlapping and unbalanced."""
    df = outlets.copy()
    df["booker_id"] = None
    df["beat_day"] = np.nan
    bookers = {d[0]: d[4] for d in DISTRIBUTORS}
    days = a.force.working_days_per_week
    for d, n_bookers in bookers.items():
        idx = df.index[df.distributor_id == d]
        if len(idx) == 0:
            continue
        n_beats = n_bookers * days
        # noisy coordinates make beats overlap like hand-drawn ones do
        noise = rng.normal(0, 0.005, (len(idx), 2))
        X = df.loc[idx, ["lat", "lon"]].to_numpy() + noise
        km = KMeans(n_clusters=min(n_beats, len(idx)), n_init=3, random_state=int(rng.integers(1e6)))
        beat = km.fit_predict(X)
        # some outlets were added to whichever beat had a free slot when they opened
        moved = rng.random(len(idx)) < 0.10
        beat = np.where(moved, rng.integers(0, n_beats, len(idx)), beat)
        # beats are handed to bookers in no geographic order
        perm = rng.permutation(n_beats)
        beat = perm[beat]
        df.loc[idx, "booker_id"] = [f"{d}-B{b // days + 1:02d}" for b in beat]
        df.loc[idx, "beat_day"] = beat % days + 1
    return df


def make_monthly(outlets: pd.DataFrame, rng: np.random.Generator, a: Assumptions) -> pd.DataFrame:
    rows = []
    e, f = a.econ, a.force
    for d_id, _name, _lat, _lon, n_bookers, _cf, fill, loading, profile in DISTRIBUTORS:
        cov = outlets[outlets.distributor_id == d_id]
        weekly_value = (cov.weekly_potential_rs * f.strike_rate).sum()
        stock = weekly_value * 4.33 / e.case_price_rs * 0.5  # opening stock, about two weeks
        for m, period in enumerate(MONTHS):
            demand_cases = weekly_value * 4.33 * SEASON[m] * rng.normal(1.0, 0.03) / e.case_price_rs
            booked = demand_cases
            delivered = booked * np.clip(rng.normal(fill, 0.015), 0.6, 1.0)
            daily_next = delivered * SEASON[(m + 1) % 12] / SEASON[m] / f.working_days_per_month
            # a normal distributor re-orders to hold about 12 days of stock
            primary = delivered + 0.5 * (12 * daily_next - stock)
            if profile == "stock loader":
                # month-end target pressure pushes extra stock, growing through the year,
                # and the distributor barely corrects for it
                primary = delivered + 0.1 * (12 * daily_next - stock) + delivered * loading * (0.4 + m / 11)
            elif profile == "poor service":
                # under-orders from the company, so shelves run dry
                primary = delivered + 0.5 * (5 * daily_next - stock)
            primary = max(primary * rng.normal(1.0, 0.02), 0.0)
            closing = max(stock + primary - delivered, 0.0)
            vans = int(np.ceil(delivered / f.working_days_per_month / e.cases_per_van_day))
            rows.append(dict(
                distributor_id=d_id, month=str(period), bookers=n_bookers, vans=vans,
                booked_cases=round(booked), delivered_cases=round(delivered), primary_cases=round(primary),
                opening_stock_cases=round(stock), closing_stock_cases=round(closing),
                secondary_value_rs=round(delivered * e.case_price_rs),
                primary_value_rs=round(primary * e.case_price_rs),
                active_outlets=int(len(cov) * np.clip(rng.normal(0.93, 0.02), 0.8, 1.0)),
            ))
            stock = closing
    return pd.DataFrame(rows)


def generate(seed: int = 7, a: Assumptions = DEFAULT) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    outlets = make_outlets(rng)
    outlets = assign_current_coverage(outlets, rng)
    outlets = assign_current_beats(outlets, rng, a)
    areas = pd.DataFrame(AREAS, columns=["area", "lat", "lon", "spread_km", "outlets", "income_tier", "distributor_id"])
    distributors = pd.DataFrame(DISTRIBUTORS, columns=["distributor_id", "name", "wh_lat", "wh_lon", "bookers",
                                                       "coverage_factor", "fill_rate", "loading", "profile"])
    distributors = distributors[["distributor_id", "name", "wh_lat", "wh_lon", "bookers", "profile"]]
    monthly = make_monthly(outlets, rng, a)
    return {"areas": areas, "distributors": distributors, "outlets": outlets, "monthly": monthly}


def save(data: dict[str, pd.DataFrame], out: Path = DATA_DIR) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for k, df in data.items():
        df.to_csv(out / f"{k}.csv", index=False)


def load(path: Path = DATA_DIR, seed: int = 7) -> dict[str, pd.DataFrame]:
    """Load the CSVs, generating them first if missing."""
    names = ["areas", "distributors", "outlets", "monthly"]
    if not all((path / f"{n}.csv").exists() for n in names):
        save(generate(seed), path)
    data = {n: pd.read_csv(path / f"{n}.csv") for n in names}
    o = data["outlets"]
    o["distributor_id"] = o["distributor_id"].where(o["distributor_id"].notna(), None)
    o["territory_distributor"] = o["territory_distributor"].where(o["territory_distributor"].notna(), None)
    data["areas"]["distributor_id"] = data["areas"]["distributor_id"].where(data["areas"]["distributor_id"].notna(), None)
    return data


if __name__ == "__main__":
    d = generate()
    save(d)
    o = d["outlets"]
    print(f"{len(o)} outlets, {o.covered.mean():.0%} covered; wrote {DATA_DIR}")
    print(o.groupby("distributor_id", dropna=False).size())


def to_input_tables(data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """The synthetic city in the same shape a company would upload (see rtm/schema.py)."""
    o = data["outlets"]
    outlets = o[["outlet_id", "lat", "lon", "area", "outlet_type", "weekly_potential_rs", "outlet_class",
                 "distributor_id", "territory_distributor", "booker_id", "beat_day"]].copy()
    outlets["beat_day"] = outlets.beat_day.astype("Int64")
    distributors = data["distributors"][["distributor_id", "name", "wh_lat", "wh_lon", "bookers"]].copy()
    monthly = data["monthly"][["distributor_id", "month", "booked_cases", "delivered_cases", "primary_cases",
                               "opening_stock_cases", "closing_stock_cases", "secondary_value_rs", "bookers",
                               "vans"]].copy()
    return {"outlets": outlets, "distributors": distributors, "monthly": monthly}


def demo(seed: int = 7):
    """Synthetic city passed through the same import checks as a company's own data."""
    from .ingest import prepare
    return prepare(to_input_tables(generate(seed)))
