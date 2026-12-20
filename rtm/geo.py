"""Small geometry helpers. Straight-line distances are scaled by a road factor."""
from __future__ import annotations

import numpy as np

EARTH_KM = 6371.0088


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    return 2 * EARTH_KM * np.arcsin(np.sqrt(a))


def distance_matrix_km(lat, lon, road_factor: float = 1.0) -> np.ndarray:
    lat = np.asarray(lat, dtype=float)
    lon = np.asarray(lon, dtype=float)
    d = haversine_km(lat[:, None], lon[:, None], lat[None, :], lon[None, :])
    return d * road_factor


def grid_cell(lat, lon, size_deg: float):
    """Return a string id for the square grid cell a point falls in."""
    gy = np.floor(np.asarray(lat) / size_deg).astype(int)
    gx = np.floor(np.asarray(lon) / size_deg).astype(int)
    return np.char.add(np.char.add(gy.astype(str), "_"), gx.astype(str))


def cell_center(cell_id: str, size_deg: float) -> tuple[float, float]:
    gy, gx = (int(v) for v in cell_id.split("_"))
    return (gy + 0.5) * size_deg, (gx + 0.5) * size_deg


def to_local_km(lat, lon, lat0: float, lon0: float):
    """Equirectangular projection to km, good enough inside one city."""
    lat = np.asarray(lat, dtype=float)
    lon = np.asarray(lon, dtype=float)
    x = np.radians(lon - lon0) * EARTH_KM * np.cos(np.radians(lat0))
    y = np.radians(lat - lat0) * EARTH_KM
    return x, y
