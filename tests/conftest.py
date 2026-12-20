import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rtm import planner  # noqa: E402
from rtm.config import DEFAULT  # noqa: E402
from rtm.generate import generate  # noqa: E402


@pytest.fixture(scope="session")
def data():
    d = generate(seed=7)
    for k in ("outlets",):
        o = d[k]
        o["distributor_id"] = o["distributor_id"].where(o["distributor_id"].notna(), None)
    return d


@pytest.fixture(scope="session")
def baseline(data):
    return planner.run_baseline(data, DEFAULT)


@pytest.fixture(scope="session")
def replan(baseline):
    return planner.scenario_replan(baseline)


@pytest.fixture(scope="session")
def more(baseline):
    return planner.scenario_same_bookers_more_outlets(baseline)
