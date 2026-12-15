"""
mlb_core.odds.bestbook_api -- BestBook API (api.bestbook.app) REST client.

This is the PAID API Luc subscribed to on 2026-11-29 ($22/mo, one plan),
NOT the bestbook.app web product wrapped by mlb_core.odds.bestbook (that
client rides the site's browser-cookie SSE; the two share only the brand).
The beezy ops stack already runs this API as the standing price layer
(~/workspace/beezy/bestbook-eval/, OPS-21); this module is the repo-side
client for the snapshot runners.

Auth: the API key as a Bearer token (an X-API-Key header also works).
The key is read from the BESTBOOK_API_KEY env var (BESTBOOK_KEY accepted
as a fallback, matching the beezy query layer's name). In production it
lives in Secret Manager as `bestbook-api-key` (project
concrete-crow-445205-m4) and must be wired onto the Cloud Run service
before the "bestbook" provider can run there. The key value is never
logged.

Billing model: flat subscription -- there is NO credit pool, no per-call
metering, and nothing analogous to the ParlayAPI credit guard applies.
REST limits are 300 requests in a burst refilling at 5/s (docs,
2026-11-30); a snapshot run costs 1 + n_events requests.

Catalog (verified live 2026-11-30 against /v1/leagues and the public
docs at bestbook.app/api): exactly five leagues -- cbb, cfb, nba, nfl,
nhl -- and 46 market types, all for those leagues. THERE IS NO MLB
LEAGUE: `GET /v1/events?league=mlb` answers
{"error": "league: no such value \\"mlb\\""} (HTTP 400). The league enum
is the catalog; an unknown league is an error, never an empty list.
That is why mlb.runners.snapshot_odds keeps ODDS_PRIMARY defaulted to
"parlay": this client is the ready path for the day BestBook adds a
baseball league, and its events() call then surfaces the catalog error
so the runner fails closed (leaves latest.json untouched) instead of
banking an empty slate.
"""

from __future__ import annotations

import logging
import os

import requests

logger = logging.getLogger(__name__)

BASE = "https://api.bestbook.app"


class BestBookApiError(RuntimeError):
    """BestBook API failure: transport, HTTP status, or an {"error": ...}
    body (the API answers every error that way, e.g. the unknown-league
    400). `status` carries the HTTP status when there is one."""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class BestBookApiClient:
    """Thin REST wrapper. One client per run; no state worth keeping."""

    def __init__(self, api_key: str = None, timeout: float = 30.0, session=None):
        self._key = (api_key or os.environ.get("BESTBOOK_API_KEY")
                     or os.environ.get("BESTBOOK_KEY"))
        self._timeout = timeout
        self._session = session or requests.Session()

    def _get(self, path: str, params: dict = None):
        if not self._key:
            raise BestBookApiError(
                "BESTBOOK_API_KEY env var is not set (Secret Manager "
                "`bestbook-api-key`); the bestbook provider cannot run")
        try:
            r = self._session.get(
                f"{BASE}{path}", params=params or None, timeout=self._timeout,
                headers={"Authorization": f"Bearer {self._key}",
                         "User-Agent": "beezy-bestbook-api/1.0"})
        except requests.RequestException as e:
            raise BestBookApiError(f"GET {path}: transport error: {e}") from e
        try:
            data = r.json()
        except ValueError:
            data = None
        if isinstance(data, dict) and data.get("error"):
            raise BestBookApiError(f"GET {path}: {data['error']}",
                                   status=r.status_code)
        if r.status_code >= 400 or data is None:
            raise BestBookApiError(f"GET {path}: HTTP {r.status_code}",
                                   status=r.status_code)
        return data

    def leagues(self) -> list:
        """The catalog: [{id, name, events}] for every league on the board."""
        return self._get("/v1/leagues").get("leagues", [])

    def events(self, league: str) -> list:
        """Current board for one league: [{id, league, date, start,
        away: {id, name}, home: {id, name}, lines}]. Raises
        BestBookApiError for an unknown league (the catalog check)."""
        return self._get("/v1/events", {"league": league}).get("events", [])

    def event_lines(self, event_id: str, types: list = None) -> dict:
        """One event's lines payload: {seq, live, event, lines}. `types`
        narrows by market type (comma-joined per the API docs)."""
        params = {"types": ",".join(types)} if types else None
        return self._get(f"/v1/events/{event_id}/lines", params)
