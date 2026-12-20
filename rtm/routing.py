"""Order of visits inside one beat.

A beat starts at the distributor's warehouse (morning briefing) and ends at the
last shop, so it is an open path, not a round trip. OR-Tools solves it; a tiny
2-opt fallback is used for very small beats and when OR-Tools is not wanted.
"""
from __future__ import annotations

import numpy as np
from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from .geo import distance_matrix_km


def _path_length(order: list[int], d: np.ndarray) -> float:
    return float(sum(d[order[i], order[i + 1]] for i in range(len(order) - 1)))


def _two_opt(order: list[int], d: np.ndarray) -> list[int]:
    """Improve an open path that must keep node 0 first."""
    best = order[:]
    improved = True
    while improved:
        improved = False
        for i in range(1, len(best) - 1):
            for j in range(i + 1, len(best)):
                a, b = best[i - 1], best[i]
                c = best[j]
                e = best[j + 1] if j + 1 < len(best) else None
                old = d[a, b] + (d[c, e] if e is not None else 0.0)
                new = d[a, c] + (d[b, e] if e is not None else 0.0)
                if new < old - 1e-9:
                    best[i:j + 1] = best[i:j + 1][::-1]
                    improved = True
    return best


def nearest_neighbour_2opt(d: np.ndarray) -> list[int]:
    n = len(d)
    order, left = [0], set(range(1, n))
    while left:
        last = order[-1]
        nxt = min(left, key=lambda k: d[last, k])
        order.append(nxt)
        left.remove(nxt)
    return _two_opt(order, d)


def solve_open_path(d: np.ndarray, time_limit_ms: int = 0) -> list[int]:
    """Visit order starting at node 0 and ending anywhere.

    time_limit_ms = 0 uses OR-Tools' construction + local search only (fast);
    a positive value adds guided local search for that long.
    """
    n = len(d)
    if n <= 3:
        return list(range(n))
    if n <= 8:
        return nearest_neighbour_2opt(d)
    # dummy end node at index n with zero cost from everywhere = open path
    scale = 1000.0
    m = np.zeros((n + 1, n + 1))
    m[:n, :n] = d
    m = np.rint(m * scale).astype(int)
    manager = pywrapcp.RoutingIndexManager(n + 1, 1, [0], [n])
    routing = pywrapcp.RoutingModel(manager)

    cb = routing.RegisterTransitMatrix(m.tolist())   # no Python callback: much faster
    routing.SetArcCostEvaluatorOfAllVehicles(cb)
    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    if time_limit_ms > 0:
        params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
        params.time_limit.FromMilliseconds(time_limit_ms)
    sol = routing.SolveWithParameters(params)
    if sol is None:
        return nearest_neighbour_2opt(d)
    order, idx = [], routing.Start(0)
    while not routing.IsEnd(idx):
        order.append(manager.IndexToNode(idx))
        idx = sol.Value(routing.NextVar(idx))
    return order


def route_beat(depot: tuple[float, float], lat, lon, road_factor: float,
               time_limit_ms: int = 0) -> tuple[list[int], float]:
    """Return (order of shop indices, path km from the depot through all shops)."""
    lat = np.concatenate([[depot[0]], np.asarray(lat, float)])
    lon = np.concatenate([[depot[1]], np.asarray(lon, float)])
    d = distance_matrix_km(lat, lon, road_factor)
    order = solve_open_path(d, time_limit_ms)
    km = _path_length(order, d)
    return [i - 1 for i in order[1:]], km
