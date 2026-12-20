"""Coverage gaps: where the uncovered outlets are and which are worth serving.

For each uncovered outlet we estimate:
  expected sales  = weekly potential x win share
  added workload  = visits x (service time + ride from the nearest neighbour)
                    + a share of the ride from the warehouse to the area
The priority of an area is expected sales per added booker-minute: the rupees
a booker's time earns there. Cells far from every warehouse are flagged as
needing a new distributor rather than more bookers.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from .config import DEFAULT, Assumptions
from .geo import cell_center, grid_cell, haversine_km

EARTH_KM = 6371.0088


def numeric_distribution(outlets: pd.DataFrame, by: str = "area") -> pd.DataFrame:
    g = outlets.groupby(by, dropna=False)
    out = pd.DataFrame({
        "universe": g.size(),
        "covered": g.covered.sum(),
        "uncovered_potential_rs_wk": g.apply(lambda x: x.loc[~x.covered, "weekly_potential_rs"].sum(),
                                             include_groups=False),
        "covered_A": g.apply(lambda x: (x.covered & (x.outlet_class == "A")).sum(), include_groups=False),
        "universe_A": g.apply(lambda x: (x.outlet_class == "A").sum(), include_groups=False),
    })
    out["numeric_distribution"] = out.covered / out.universe
    out["nd_class_A"] = out.covered_A / out.universe_A.where(out.universe_A > 0)
    return out.reset_index()


def nearest_neighbour_km(lat, lon) -> np.ndarray:
    """Distance from each point to its nearest other point."""
    X = np.radians(np.column_stack([lat, lon]))
    if len(X) < 2:
        return np.full(len(X), np.nan)
    tree = BallTree(X, metric="haversine")
    d, _ = tree.query(X, k=2)
    return d[:, 1] * EARTH_KM


def outlet_opportunities(outlets: pd.DataFrame, distributors: pd.DataFrame,
                         a: Assumptions = DEFAULT) -> pd.DataFrame:
    """One row per uncovered outlet with expected sales, added workload and best distributor."""
    f, v, c = a.force, a.visit, a.coverage
    df = outlets.copy()
    # ride to the nearest shop in the full outlet universe: shops a booker would pass anyway
    df["nn_km"] = nearest_neighbour_km(df.lat.to_numpy(), df.lon.to_numpy())
    unc = df[~df.covered].copy()
    # nearest warehouse
    dlat = distributors.wh_lat.to_numpy()
    dlon = distributors.wh_lon.to_numpy()
    dist_km = haversine_km(unc.lat.to_numpy()[:, None], unc.lon.to_numpy()[:, None], dlat[None, :], dlon[None, :])
    nearest = dist_km.argmin(axis=1)
    unc["nearest_distributor"] = distributors.distributor_id.to_numpy()[nearest]
    unc["warehouse_km"] = dist_km.min(axis=1)
    visits = unc.outlet_class.map(v.visits_per_week)
    service = unc.outlet_class.map(v.service_min)
    ride = unc.nn_km * f.road_factor / f.bike_speed_kmh * 60.0
    # the ride out to the area is shared by a full day of calls
    access = 2 * unc.warehouse_km * f.road_factor / f.bike_speed_kmh * 60.0 / f.max_calls_per_day
    unc["added_min_wk"] = visits * (service + ride + access)
    unc["expected_sales_rs_wk"] = unc.weekly_potential_rs * c.win_share
    unc["rs_per_booker_min"] = unc.expected_sales_rs_wk / unc.added_min_wk
    # which distributor should serve it: its own territory's, unless it has none
    terr = unc.territory_distributor
    unc["suggested_distributor"] = np.where(terr.notna() & (terr.astype(str) != "None"),
                                            terr.astype(str), unc.nearest_distributor)
    unc["needs_new_distributor"] = (terr.isna() | (terr.astype(str) == "None")) & (unc.warehouse_km > c.new_distributor_km)
    return unc


def cell_opportunities(opps: pd.DataFrame, outlets: pd.DataFrame, a: Assumptions = DEFAULT) -> pd.DataFrame:
    """Aggregate opportunities to grid cells for the map and the ranked list."""
    f = a.force
    size = a.coverage.grid_deg
    all_cells = pd.Series(grid_cell(outlets.lat.to_numpy(), outlets.lon.to_numpy(), size), index=outlets.index)
    universe = all_cells.groupby(all_cells).size()
    covered = all_cells[outlets.covered].groupby(all_cells[outlets.covered]).size()
    o = opps.copy()
    o["cell"] = grid_cell(o.lat.to_numpy(), o.lon.to_numpy(), size)
    g = o.groupby("cell")
    cells = pd.DataFrame({
        "uncovered": g.size(),
        "uncovered_A": g.apply(lambda x: (x.outlet_class == "A").sum(), include_groups=False),
        "expected_sales_rs_wk": g.expected_sales_rs_wk.sum(),
        "added_min_wk": g.added_min_wk.sum(),
        "area": g.area.agg(lambda s: s.mode().iat[0]),
        "suggested_distributor": g.suggested_distributor.agg(lambda s: s.mode().iat[0]),
        "needs_new_distributor": g.needs_new_distributor.mean() > 0.5,
        "warehouse_km": g.warehouse_km.mean(),
    })
    cells["universe"] = universe.reindex(cells.index).fillna(0).astype(int)
    cells["covered"] = covered.reindex(cells.index).fillna(0).astype(int)
    cells["numeric_distribution"] = cells.covered / cells.universe
    cells["rs_per_booker_min"] = cells.expected_sales_rs_wk / cells.added_min_wk
    booker_min_wk = (f.day_minutes - f.fixed_minutes) * f.working_days_per_week
    cells["bookers_needed"] = cells.added_min_wk / booker_min_wk
    centres = [cell_center(cid, size) for cid in cells.index]
    cells["lat"] = [p[0] for p in centres]
    cells["lon"] = [p[1] for p in centres]
    cells = cells.sort_values("rs_per_booker_min", ascending=False)
    cells["rank"] = np.arange(1, len(cells) + 1)
    return cells.reset_index(names="cell")


def white_space_summary(cells: pd.DataFrame) -> pd.DataFrame:
    """Areas that need a new distributor, with the size of the prize."""
    ws = cells[cells.needs_new_distributor]
    if ws.empty:
        return pd.DataFrame(columns=["area", "uncovered", "expected_sales_rs_wk", "bookers_needed"])
    return (ws.groupby("area")
              .agg(uncovered=("uncovered", "sum"), uncovered_A=("uncovered_A", "sum"),
                   expected_sales_rs_wk=("expected_sales_rs_wk", "sum"),
                   bookers_needed=("bookers_needed", "sum"))
              .sort_values("expected_sales_rs_wk", ascending=False).reset_index())
