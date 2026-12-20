"""Dashboard smoke test. Verifies FR-14, NFR-01."""
import time
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "app" / "streamlit_app.py"


@pytest.mark.slow
def test_app_runs_without_errors():
    t = time.time()
    at = AppTest.from_file(str(APP), default_timeout=300).run()
    assert not at.exception
    assert len(at.tabs) == 7
    labels = [m.label for m in at.metric]
    assert "Numeric distribution" in labels
    assert time.time() - t < 120
