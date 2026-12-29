import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(autouse=True)
def _no_live_parlay_client(monkeypatch):
    """Prevent unit tests from shelling out to gcloud or hitting live ParlayAPI."""
    import parlay_anchor

    monkeypatch.setattr(parlay_anchor, "load_default_client", lambda: None)
