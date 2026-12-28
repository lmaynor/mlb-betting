"""
Tests for nba.odds.snapshot's BestBook provider path (the default since
the OPS-21 cutover; The Odds API remains selectable as --provider
theoddsapi). Offline: BestBookApiClient is monkeypatched with a fake
serving a REAL captured API payload (tests/fixtures/
bestbook_nba_lines_bos_dal.json, captured live 2026-11-30, trimmed),
storage is the local MLB_BASE_DATA backend.
"""

import json
from pathlib import Path

import pytest

from mlb_core import storage
from nba.config import ODDS_LATEST
from nba.odds import snapshot as snap

FIXTURE = (Path(__file__).parent / "fixtures"
           / "bestbook_nba_lines_bos_dal.json")


class _FakeBestBook:
    def __init__(self, *a, **k):
        pass

    def events(self, league):
        assert league == "nba"
        return [{"id": "nba:2026-11-30-BOS-DAL", "league": "nba",
                 "date": "2026-11-30", "start": "2026-12-01T01:10:00Z",
                 "away": {"id": "BOS", "name": "Boston Celtics"},
                 "home": {"id": "DAL", "name": "Dallas Mavericks"}}]

    def event_lines(self, event_id, types=None):
        return json.loads(FIXTURE.read_text())


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.delenv("MLB_GCS_BUCKET", raising=False)
    monkeypatch.delenv("GCS_BUCKET", raising=False)
    monkeypatch.delenv("NBA_ODDS_PROVIDER", raising=False)
    monkeypatch.setenv("MLB_BASE_DATA", str(tmp_path))
    monkeypatch.setattr("mlb_core.odds.bestbook_api.BestBookApiClient",
                        _FakeBestBook)


def test_provider_resolution_defaults_to_bestbook(env):
    assert snap._resolve_provider() == "bestbook"
    assert snap._resolve_provider("theoddsapi") == "theoddsapi"
    # an explicitly-passed legacy client always means the legacy path
    assert snap._resolve_provider(None, client=object()) == "theoddsapi"


def test_bestbook_game_lines_snapshot(env):
    result = snap.snapshot_game_lines()
    assert result["provider"] == "bestbook"
    assert result["events"] == 1
    assert result["rows"] > 0
    assert result["credits_remaining"] is None     # flat subscription, no pool
    latest = json.loads(storage.read_bytes(ODDS_LATEST))
    assert latest["kind"] == "game_lines" and latest["provider"] == "bestbook"


def test_bestbook_props_snapshot(env):
    result = snap.snapshot_props()
    assert result["provider"] == "bestbook"
    assert result["events_priced"] == 1
    # Pritchard 14.5 and Washington 11.5 are two-sided at multiple books
    assert result["prop_rows"] >= 2
    assert result["best_book_rows"] >= 2
    assert result["credits_remaining"] is None
