"""ParlayAPI fallback anchor/reference source for S2 (OPS-226).

Data hierarchy: BestBook tape primary, ParlayAPI second.
Provides:
  - prop_anchor(): main-line de-vigged market probability for player props
  - game_leg_price(): de-vigged reference probability for game legs at a demanded line

Probed Dec 29, 2026:
  Base URL: https://parlay-api.com
  Game odds: GET /v1/sports/basketball_nba/odds?regions=us&markets=h2h,spreads,totals&oddsFormat=decimal (cost 3)
  Event props: GET /v1/sports/basketball_nba/events/{event_id}/odds?regions=us&markets=player_points,player_rebounds,player_assists,player_threes&oddsFormat=decimal (cost 4)
  Auth header: X-API-Key (never in URL, never logged).

Fail-closed: all public methods return None on any error (network, HTTP != 200,
malformed payload, missing key, credit cap reached). Never raise into callers.
"""

from __future__ import annotations

import json
import math
import os
import statistics
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from typing import Any, Callable

from consensus_tape import EXCLUDED_BOOKS
import prop_pricing
import secrets_loader

BASE_URL = "https://parlay-api.com"
USER_AGENT = "Beezy Research (beezy.fyi; research@beezy.fyi)"
DEFAULT_TIMEOUT_S = 10.0
GAME_ODDS_DEFAULT_COST = 3
PROP_ODDS_DEFAULT_COST = 4

TEAM_NAME_TO_CODE: dict[str, str] = {
    "Atlanta Hawks": "ATL",
    "Boston Celtics": "BOS",
    "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA",
    "Chicago Bulls": "CHI",
    "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL",
    "Denver Nuggets": "DEN",
    "Detroit Pistons": "DET",
    "Golden State Warriors": "GSW",
    "Houston Rockets": "HOU",
    "Indiana Pacers": "IND",
    "LA Clippers": "LAC",
    "Los Angeles Lakers": "LAL",
    "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA",
    "Milwaukee Bucks": "MIL",
    "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NOP",
    "New York Knicks": "NYK",
    "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL",
    "Philadelphia 76ers": "PHI",
    "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR",
    "Sacramento Kings": "SAC",
    "San Antonio Spurs": "SAS",
    "Toronto Raptors": "TOR",
    "Utah Jazz": "UTA",
    "Washington Wizards": "WAS",
}

CODE_TO_TEAM_NAME: dict[str, str] = {code: name for name, code in TEAM_NAME_TO_CODE.items()}

_TEAM_NAME_ALIASES: dict[str, str] = {
    "los angeles clippers": "LAC",
}
_LOWER_TEAM_NAME_TO_CODE: dict[str, str] = {
    **{k.lower(): v for k, v in TEAM_NAME_TO_CODE.items()},
    **_TEAM_NAME_ALIASES,
}

_GAME_MARKET_MAP: dict[str, str] = {
    "total": "totals",
    "totals": "totals",
    "spread": "spreads",
    "spreads": "spreads",
    "winner": "h2h",
    "moneyline": "h2h",
    "h2h": "h2h",
}


def _team_code_for_name(name: str | None) -> str | None:
    if not name:
        return None
    return _LOWER_TEAM_NAME_TO_CODE.get(str(name).strip().lower())


def _parse_iso_epoch(raw: str | None) -> float | None:
    if not raw or not isinstance(raw, str):
        return None
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return float(dt.timestamp())


def _parse_bb_event(bb_event: str) -> tuple[date, str, str] | None:
    parsed = prop_pricing._parse_bb_event(bb_event)
    if parsed is None:
        return None
    date_str, away, home = parsed
    try:
        d = date.fromisoformat(date_str)
    except ValueError:
        return None
    return d, away, home


def _header_get(headers: dict[str, Any] | None, key: str) -> str | None:
    if not isinstance(headers, dict):
        return None
    target = key.lower()
    for k, v in headers.items():
        if str(k).lower() == target:
            return None if v is None else str(v)
    return None


def _default_transport(url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], Any]:
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=DEFAULT_TIMEOUT_S) as resp:
            status = int(getattr(resp, "status", 200))
            hdrs = {k: v for k, v in resp.headers.items()}
            body = resp.read().decode("utf-8")
            return status, hdrs, json.loads(body)
    except urllib.error.HTTPError as exc:
        hdrs = {k: v for k, v in (exc.headers.items() if exc.headers else [])}
        return int(exc.code), hdrs, None


def _parse_over_under(name: str | None) -> str | None:
    """Return 'over', 'under', or None.

    Accepts exact 'Over'/'Under' as well as live ParlayAPI names such as
    'Over Josh Giddey' or 'Under Caleb Wilson (CHI)'.
    """
    if not name:
        return None
    low = str(name).strip().lower()
    if low == "over" or low.startswith("over "):
        return "over"
    if low == "under" or low.startswith("under "):
        return "under"
    return None


def _devig_decimal_pair(p_dec: float, other_dec: float) -> float | None:
    if not (math.isfinite(p_dec) and math.isfinite(other_dec)):
        return None
    if p_dec <= 1.0 or other_dec <= 1.0:
        return None
    inv_a = 1.0 / p_dec
    inv_b = 1.0 / other_dec
    denom = inv_a + inv_b
    if denom <= 0.0 or not math.isfinite(denom):
        return None
    return float(inv_a / denom)


def _max_epoch(values: list[float]) -> float | None:
    return float(max(values)) if values else None


class ParlayAnchorClient:
    """Cached, credit-capped client for ParlayAPI fallback anchors/references."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        cache_ttl_s: float = 600.0,
        daily_credit_cap: int = 6000,
        clock: Callable[[], float] = time.time,
        transport: Callable[[str, dict[str, str]], tuple[int, dict[str, str], Any]] | None = None,
    ):
        self._api_key = api_key
        self.cache_ttl_s = float(cache_ttl_s)
        self.daily_credit_cap = int(daily_credit_cap)
        self._clock = clock
        self._transport = _default_transport if transport is None else transport

        self._usage_day: str | None = None
        self.credits_used_today: int = 0
        self.last_credits_remaining: int | None = None

        # (fetch_ts, events_list)
        self._game_cache: tuple[float, list[dict[str, Any]]] | None = None
        # event_id -> (fetch_ts, payload_dict)
        self._prop_cache: dict[str, tuple[float, dict[str, Any]]] = {}

    def _roll_usage_day(self, now: float) -> None:
        day_str = datetime.fromtimestamp(now, timezone.utc).date().isoformat()
        if self._usage_day != day_str:
            self._usage_day = day_str
            self.credits_used_today = 0

    def _fetch_json(self, path: str, *, default_cost: int) -> tuple[Any, float] | None:
        if not self._api_key:
            return None
        try:
            now = float(self._clock())
            self._roll_usage_day(now)
            if self.credits_used_today + int(default_cost) > self.daily_credit_cap:
                return None
            url = f"{BASE_URL}{path}"
            headers = {
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
                "X-API-Key": str(self._api_key),
            }
            status, resp_headers, payload = self._transport(url, headers)
            if status != 200 or payload is None:
                return None
            raw_last = _header_get(resp_headers, "x-requests-last")
            try:
                cost = int(raw_last) if raw_last is not None else int(default_cost)
            except (TypeError, ValueError):
                cost = int(default_cost)
            if cost < 0:
                cost = int(default_cost)
            self.credits_used_today += cost
            raw_rem = _header_get(resp_headers, "x-requests-remaining")
            if raw_rem is not None:
                try:
                    self.last_credits_remaining = int(raw_rem)
                except (TypeError, ValueError):
                    pass
            return payload, float(self._clock())
        except Exception:  # noqa: BLE001 -- fail closed, never raise or leak key
            return None

    def _get_game_odds(self) -> tuple[list[dict[str, Any]], float] | None:
        try:
            now = float(self._clock())
            if self._game_cache is not None:
                ts, payload = self._game_cache
                if 0.0 <= (now - ts) <= self.cache_ttl_s:
                    return payload, ts
            res = self._fetch_json(
                "/v1/sports/basketball_nba/odds?regions=us&markets=h2h,spreads,totals&oddsFormat=decimal",
                default_cost=GAME_ODDS_DEFAULT_COST,
            )
            if res is None:
                return None
            payload, fetch_ts = res
            if not isinstance(payload, list):
                return None
            self._game_cache = (fetch_ts, payload)
            return payload, fetch_ts
        except Exception:  # noqa: BLE001
            return None

    def _get_event_props(self, event_id: str) -> tuple[dict[str, Any], float] | None:
        try:
            now = float(self._clock())
            cached = self._prop_cache.get(event_id)
            if cached is not None:
                ts, payload = cached
                if 0.0 <= (now - ts) <= self.cache_ttl_s:
                    return payload, ts
            path = (
                f"/v1/sports/basketball_nba/events/{event_id}/odds"
                "?regions=us&markets=player_points,player_rebounds,player_assists,player_threes"
                "&oddsFormat=decimal"
            )
            res = self._fetch_json(path, default_cost=PROP_ODDS_DEFAULT_COST)
            if res is None:
                return None
            payload, fetch_ts = res
            if not isinstance(payload, dict):
                return None
            self._prop_cache[event_id] = (fetch_ts, payload)
            return payload, fetch_ts
        except Exception:  # noqa: BLE001
            return None

    def warm(self) -> bool:
        """Warm the game-odds cache on demand. Returns True on success."""
        try:
            return self._get_game_odds() is not None
        except Exception:  # noqa: BLE001
            return False

    def _find_event(
        self,
        events: list[dict[str, Any]],
        bb_event: str,
    ) -> dict[str, Any] | None:
        parsed = _parse_bb_event(bb_event)
        if parsed is None:
            return None
        ev_date, away_code, home_code = parsed
        exact_matches: list[dict[str, Any]] = []
        near_matches: list[dict[str, Any]] = []
        for ev in events:
            if not isinstance(ev, dict):
                continue
            ev_away = _team_code_for_name(ev.get("away_team"))
            ev_home = _team_code_for_name(ev.get("home_team"))
            if ev_away != away_code or ev_home != home_code:
                continue
            commence_ts = _parse_iso_epoch(ev.get("commence_time"))
            if commence_ts is None:
                continue
            c_date = datetime.fromtimestamp(commence_ts, timezone.utc).date()
            delta_days = abs((c_date - ev_date).days)
            if delta_days == 0:
                exact_matches.append(ev)
            elif delta_days == 1:
                near_matches.append(ev)
        if len(exact_matches) == 1:
            return exact_matches[0]
        if len(exact_matches) == 0 and len(near_matches) == 1:
            return near_matches[0]
        return None

    def prop_anchor(
        self,
        bb_event: str,
        market: str,
        player_surname_norm: str,
        player_full: str | None = None,
    ) -> dict[str, Any] | None:
        """Return main-line de-vigged prop anchor dict or None on any failure/ambiguity."""
        try:
            target_surname = prop_pricing.surname_of(player_surname_norm)
            if not target_surname:
                return None
            game_res = self._get_game_odds()
            if game_res is None:
                return None
            events, _game_ts = game_res
            ev = self._find_event(events, bb_event)
            if ev is None:
                return None
            event_id = ev.get("id")
            if not event_id:
                return None
            prop_res = self._get_event_props(str(event_id))
            if prop_res is None:
                return None
            payload, fetch_ts = prop_res
            bookmakers = payload.get("bookmakers")
            if not isinstance(bookmakers, list):
                return None

            full_norm = str(player_full).strip().lower() if player_full else None

            # Collect de-vigged pairs per bookmaker:
            # exact_by_line[line] -> list[(p_over, bm_last_update_ts_or_None)]
            # surname_by_line[line] -> list[(p_over, bm_last_update_ts_or_None)]
            matched_desc_lower: set[str] = set()
            exact_by_line: dict[float, list[tuple[float, float | None]]] = {}
            surname_by_line: dict[float, list[tuple[float, float | None]]] = {}

            for bm in bookmakers:
                if not isinstance(bm, dict):
                    continue
                bm_key = str(bm.get("key") or "").strip().lower()
                if not bm_key or bm_key in EXCLUDED_BOOKS:
                    continue
                bm_update = _parse_iso_epoch(bm.get("last_update"))
                markets = bm.get("markets")
                if not isinstance(markets, list):
                    continue
                for mkt in markets:
                    if not isinstance(mkt, dict) or mkt.get("key") != market:
                        continue
                    outcomes = mkt.get("outcomes")
                    if not isinstance(outcomes, list):
                        continue
                    # Group outcomes by (description, point_rounded)
                    groups: dict[tuple[str, float], dict[str, float]] = {}
                    for o in outcomes:
                        if not isinstance(o, dict):
                            continue
                        side = _parse_over_under(o.get("name"))
                        if side is None:
                            continue
                        desc = str(o.get("description") or "").strip()
                        if not desc:
                            continue
                        if prop_pricing.surname_of(desc) != target_surname:
                            continue
                        raw_pt = o.get("point")
                        raw_price = o.get("price")
                        if raw_pt is None or raw_price is None:
                            continue
                        try:
                            pt = round(float(raw_pt), 2)
                            price = float(raw_price)
                        except (TypeError, ValueError):
                            continue
                        if not (math.isfinite(pt) and math.isfinite(price) and price > 1.0):
                            continue
                        slot = groups.setdefault((desc, pt), {})
                        slot[side] = price

                    # Emit at most one observation per (player, line) per book
                    for (desc, pt), sides in groups.items():
                        if "over" not in sides or "under" not in sides:
                            continue
                        p_over = _devig_decimal_pair(sides["over"], sides["under"])
                        if p_over is None:
                            continue
                        desc_low = desc.lower()
                        matched_desc_lower.add(desc_low)
                        surname_by_line.setdefault(pt, []).append((p_over, bm_update))
                        if full_norm is not None and desc_low == full_norm:
                            exact_by_line.setdefault(pt, []).append((p_over, bm_update))

            if full_norm is not None and exact_by_line:
                chosen_by_line = exact_by_line
            else:
                if len(matched_desc_lower) > 1:
                    return None
                chosen_by_line = surname_by_line

            if not chosen_by_line:
                return None

            main_line, obs = max(
                chosen_by_line.items(),
                key=lambda item: (len(item[1]), -abs(item[0])),
            )
            probs = [p for p, _ts in obs]
            updates = [ts for _p, ts in obs if ts is not None]
            return {
                "line": float(main_line),
                "p": float(statistics.median(probs)),
                "n_books": len(obs),
                "fetch_ts": float(fetch_ts),
                "books_last_update_max": _max_epoch(updates),
                "source": "parlayapi",
            }
        except Exception:  # noqa: BLE001
            return None

    def game_leg_price(
        self,
        bb_event: str,
        market: str,
        subject: str,
        line: float,
    ) -> dict[str, Any] | None:
        """Return de-vigged reference price for a game leg at the demanded line, or None."""
        try:
            mkt_key = _GAME_MARKET_MAP.get(str(market or "").strip().lower())
            if mkt_key is None:
                return None
            game_res = self._get_game_odds()
            if game_res is None:
                return None
            events, fetch_ts = game_res
            ev = self._find_event(events, bb_event)
            if ev is None:
                return None
            bookmakers = ev.get("bookmakers")
            if not isinstance(bookmakers, list):
                return None

            target_line = round(float(line), 2) if mkt_key in ("totals", "spreads") else None
            subj_code = prop_pricing.canon_team(subject) if mkt_key in ("spreads", "h2h") else ""
            if mkt_key in ("spreads", "h2h") and subj_code not in CODE_TO_TEAM_NAME:
                return None

            obs: list[tuple[float, float | None]] = []
            for bm in bookmakers:
                if not isinstance(bm, dict):
                    continue
                bm_key = str(bm.get("key") or "").strip().lower()
                if not bm_key or bm_key in EXCLUDED_BOOKS:
                    continue
                bm_update = _parse_iso_epoch(bm.get("last_update"))
                markets = bm.get("markets")
                if not isinstance(markets, list):
                    continue
                bm_p: float | None = None
                for mkt in markets:
                    if not isinstance(mkt, dict) or mkt.get("key") != mkt_key:
                        continue
                    outcomes = mkt.get("outcomes")
                    if not isinstance(outcomes, list):
                        continue
                    if mkt_key == "totals":
                        over_p: float | None = None
                        under_p: float | None = None
                        for o in outcomes:
                            if not isinstance(o, dict):
                                continue
                            raw_pt = o.get("point")
                            raw_pr = o.get("price")
                            if raw_pt is None or raw_pr is None:
                                continue
                            try:
                                pt = round(float(raw_pt), 2)
                                pr = float(raw_pr)
                            except (TypeError, ValueError):
                                continue
                            if pt != target_line or not (math.isfinite(pr) and pr > 1.0):
                                continue
                            side = _parse_over_under(o.get("name"))
                            if side == "over":
                                over_p = pr
                            elif side == "under":
                                under_p = pr
                        if over_p is not None and under_p is not None:
                            bm_p = _devig_decimal_pair(over_p, under_p)
                    elif mkt_key == "spreads":
                        yes_p: float | None = None
                        opp_p: float | None = None
                        for o in outcomes:
                            if not isinstance(o, dict):
                                continue
                            raw_pt = o.get("point")
                            raw_pr = o.get("price")
                            if raw_pt is None or raw_pr is None:
                                continue
                            try:
                                pt = round(float(raw_pt), 2)
                                pr = float(raw_pr)
                            except (TypeError, ValueError):
                                continue
                            if not (math.isfinite(pr) and pr > 1.0):
                                continue
                            code = _team_code_for_name(o.get("name"))
                            if code is None:
                                continue
                            code = prop_pricing.canon_team(code)
                            if code == subj_code and pt == target_line:
                                yes_p = pr
                            elif code != subj_code and pt == round(-float(target_line), 2):
                                opp_p = pr
                        if yes_p is not None and opp_p is not None:
                            bm_p = _devig_decimal_pair(yes_p, opp_p)
                    else:  # h2h
                        yes_p = None
                        opp_p = None
                        for o in outcomes:
                            if not isinstance(o, dict):
                                continue
                            raw_pr = o.get("price")
                            if raw_pr is None:
                                continue
                            try:
                                pr = float(raw_pr)
                            except (TypeError, ValueError):
                                continue
                            if not (math.isfinite(pr) and pr > 1.0):
                                continue
                            code = _team_code_for_name(o.get("name"))
                            if code is None:
                                continue
                            code = prop_pricing.canon_team(code)
                            if code == subj_code:
                                yes_p = pr
                            else:
                                opp_p = pr
                        if yes_p is not None and opp_p is not None:
                            bm_p = _devig_decimal_pair(yes_p, opp_p)
                    if bm_p is not None:
                        break
                if bm_p is not None:
                    obs.append((bm_p, bm_update))

            if len(obs) < 2:
                return None
            probs = [p for p, _ts in obs]
            updates = [ts for _p, ts in obs if ts is not None]
            return {
                "p": float(statistics.median(probs)),
                "n_books": len(obs),
                "fetch_ts": float(fetch_ts),
                "books_last_update_max": _max_epoch(updates),
                "source": "parlayapi",
            }
        except Exception:  # noqa: BLE001
            return None


def load_default_client() -> ParlayAnchorClient | None:
    """Return a configured ParlayAnchorClient from env or Secret Manager, or None."""
    key = os.environ.get("PARLAY_API_KEY", "").strip()
    if not key:
        try:
            key = secrets_loader.load_secret("parlay-api-key").strip()
        except Exception:  # noqa: BLE001
            return None
    if not key:
        return None
    return ParlayAnchorClient(api_key=key)
