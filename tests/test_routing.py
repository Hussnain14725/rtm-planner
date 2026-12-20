"""Beat routing. Verifies FR-07."""
import itertools

import numpy as np

from rtm.geo import distance_matrix_km
from rtm.routing import _path_length, route_beat, solve_open_path


def brute_force(d):
    n = len(d)
    best = min(itertools.permutations(range(1, n)), key=lambda p: _path_length([0, *p], d))
    return _path_length([0, *best], d)


def test_open_path_matches_brute_force():
    """Fast mode (used in sizing) is within 5% of the optimum; guided local search finds it."""
    rng = np.random.default_rng(1)
    for _ in range(5):
        lat = 31.5 + rng.random(9) * 0.02
        lon = 74.3 + rng.random(9) * 0.02
        d = distance_matrix_km(lat, lon)
        best = brute_force(d)
        fast = solve_open_path(d)
        assert fast[0] == 0 and sorted(fast) == list(range(9))
        assert _path_length(fast, d) <= best * 1.05
        assert _path_length(solve_open_path(d, time_limit_ms=200), d) <= best * 1.001


def test_points_on_a_line_are_visited_in_order():
    lat = np.array([31.50, 31.51, 31.52, 31.53, 31.54, 31.55, 31.56, 31.57, 31.58, 31.59])
    lon = np.full(10, 74.3)
    order, km = route_beat((31.49, 74.3), lat[::-1], lon, road_factor=1.0)
    assert order == list(range(9, -1, -1))
    assert abs(km - 11.1) < 0.2
