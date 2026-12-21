"""mlb.execution.prophetx.paper_grader -- Offline/API settlement grader for the MAK-04 paper clock.

Grades simulated game-line fills banked by `scripts/prophetx_paper_clock.py` in
`<clock_home>/fills_ledger.jsonl` and writes normalized settlement rows to
`<clock_home>/settlements.jsonl` (whose `external_id`, `settled`, `won` keys
match `ProphetXQuoter.sweep_settlements`).

Safety:
- Paper only. No ProphetX venue client, no orders, nothing live.
- Fail-closed join and identity discipline: any missing commence, missing/ambiguous
  game match, non-full-game period, or outcome-name/line/team mismatch is
  counted as a miss with an explicit reason and never guessed.

Official score semantics:
- NBA: `games_master.csv` (`status == "Final"`, both scores present; includes OT),
  with UTC start times bridged from `nba_schedule_2027.parquet` on canonical pair
  and ET `game_date` (master date or master date - 1 day, disambiguated by score).
  Never joins on event date alone because the master uses UTC date (`game_day+1`
  for evening ET tips).
- NHL: `https://api-web.nhle.com/v1/score/{YYYY-MM-DD}` (`gameState in {"OFF", "FINAL"}`).
  Grades on the NHL API's official final score (`awayTeam.score`, `homeTeam.score`)
  as-is: includes OT, and a shootout-decided game carries the deciding goal in the
  official final score.
"""

from __future__ import annotations

import csv
import json
import math
import os
import re
import tempfile
import time
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

import pandas as pd

DEFAULT_CLOCK_HOME = Path.home() / "workspace" / "beezy" / "prophetx-paper-clock"
DEFAULT_MAPPING_PATH = Path.home() / "workspace" / "beezy" / "bestbook-eval" / "bestbook_mapping.json"
DEFAULT_NBA_DATA_DIR = Path.home() / "workspace" / "beezy" / "novig-offset-ladder" / "data"

NBA_ABBR_TO_MASTER: dict[str, str] = {
    "GSW": "GS",
    "NOP": "NO",
    "NYK": "NY",
    "PHX": "PHO",
    "SAS": "SA",
    "UTAH": "UTA",
    "WSH": "WAS",
}

NHL_ABBR_TO_API: dict[str, str] = {
    "NJ": "NJD",
    "SJ": "SJS",
    "TB": "TBL",
    "LA": "LAK",
    "WAS": "WSH",
}

GAME_LINE_TYPES = frozenset({"moneyline", "spread", "total"})
SUPPORTED_LEAGUES = frozenset({"nba", "nhl"})
MATCH_WINDOW_H = 6.0
MATCH_WINDOW_S = MATCH_WINDOW_H * 3600.0
FILL_WINDOW_ANCHOR_OFFSET_S = 37.5 * 60.0

NHL_SCORE_URL_TEMPLATE = "https://api-web.nhle.com/v1/score/{date_str}"
NHL_USER_AGENT = "Beezy Research (beezy.fyi; research@beezy.fyi)"
NHL_TIMEOUT_S = 30.0
NHL_FINAL_STATES = frozenset({"OFF", "FINAL"})

ET_TZ = ZoneInfo("America/New_York")

_EVENT_ID_RE = re.compile(r"^([a-z0-9_]+):(\d{4}-\d{2}-\d{2})-([A-Za-z0-9]+)-([A-Za-z0-9]+)$")
_SPREAD_OUTCOME_RE = re.compile(r"^\s*([A-Za-z0-9]+)\s+([+-]?\d+(?:\.\d+)?)\s*$")
_OVER_OUTCOME_RE = re.compile(r"^\s*Over\s+([+-]?\d+(?:\.\d+)?)\s*$", re.IGNORECASE)
_UNDER_OUTCOME_RE = re.compile(r"^\s*Under\s+([+-]?\d+(?:\.\d+)?)\s*$", re.IGNORECASE)

NhlFetcher = Callable[[str], dict[str, Any]]


def utc_iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def _to_finite_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, str):
        val = val.strip()
        if not val:
            return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    return None if not math.isfinite(f) else f


def _clean_score(val: float) -> int | float:
    return int(round(val)) if abs(val - round(val)) < 1e-9 else val


def parse_utc_iso(val: Any) -> float | None:
    """Parse a tz-aware ISO-8601 timestamp into UTC epoch seconds, or None."""
    if val is None:
        return None
    if isinstance(val, datetime):
        if str(val) == "NaT" or val.tzinfo is None or val.utcoffset() is None:
            return None
        return val.timestamp()
    s = str(val).strip()
    if not s or s.lower() in ("nan", "nat", "none"):
        return None
    if s.endswith(("Z", "z")):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None or dt.utcoffset() is None:
        return None
    return dt.astimezone(timezone.utc).timestamp()


def _norm_date_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, float) and math.isnan(val):
        return ""
    if isinstance(val, date):
        if str(val) == "NaT":
            return ""
        return val.strftime("%Y-%m-%d")
    s = str(val).strip()[:10]
    if not s or s.lower() in ("nan", "nat", "none"):
        return ""
    try:
        date.fromisoformat(s)
    except ValueError:
        return ""
    return s


def canon_team(league: str, abbr: Any) -> str:
    s = str(abbr or "").strip().upper()
    lg = str(league or "").strip().lower()
    if lg == "nba":
        return NBA_ABBR_TO_MASTER.get(s, s)
    if lg == "nhl":
        return NHL_ABBR_TO_API.get(s, s)
    return s


def parse_event_id(event_id: Any) -> tuple[str, str, str, str] | None:
    """Parse `{league}:{provider_date}-{AWAY}-{HOME}` into `(league, date, away, home)`."""
    m = _EVENT_ID_RE.match(str(event_id or "").strip())
    if m is None:
        return None
    return m.group(1).lower(), m.group(2), m.group(3), m.group(4)


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _atomic_write_json(path: Path, data: Any) -> None:
    _atomic_write_text(path, json.dumps(data, indent=1, sort_keys=True) + "\n")


def _normalized_side(fill: dict[str, Any]) -> str | None:
    side = fill.get("filled_side")
    if side not in ("yes", "no"):
        return None
    idx = fill.get("outcome_index")
    if idx is not None:
        expected_idx = 0 if side == "yes" else 1
        if isinstance(idx, bool) or idx != expected_idx:
            return None
    return side


def _parse_spread_outcome(text: Any) -> tuple[str, float] | None:
    m = _SPREAD_OUTCOME_RE.match(str(text or ""))
    if m is None:
        return None
    val = _to_finite_float(m.group(2))
    if val is None:
        return None
    return m.group(1), val


def _parse_total_outcome(text: Any, regex: re.Pattern[str]) -> float | None:
    m = regex.match(str(text or ""))
    if m is None:
        return None
    return _to_finite_float(m.group(1))


def verify_fill_identity(
    fill: dict[str, Any],
    away_team: str,
    home_team: str,
) -> tuple[bool, str]:
    """Fail-closed verification of fill proposition fields against matched teams.

    Returns `(True, "")` when valid, or `(False, "identity_unverifiable")`.
    """
    league = str(fill.get("league") or "").lower()
    mtype = str(fill.get("market_type") or "").lower()
    if _normalized_side(fill) is None:
        return False, "identity_unverifiable"

    c_away = canon_team(league, away_team)
    c_home = canon_team(league, home_team)
    if not c_away or not c_home or c_away == c_home:
        return False, "identity_unverifiable"

    outcomes = fill.get("outcome_names")
    if not isinstance(outcomes, dict):
        return False, "identity_unverifiable"
    yes_raw = outcomes.get("yes")
    no_raw = outcomes.get("no")
    if not isinstance(yes_raw, str) or not isinstance(no_raw, str) or not yes_raw.strip() or not no_raw.strip():
        return False, "identity_unverifiable"

    if mtype == "moneyline":
        yes_team = canon_team(league, yes_raw)
        no_team = canon_team(league, no_raw)
        if yes_team == c_away and no_team == c_home:
            return True, ""
        return False, "identity_unverifiable"

    if mtype == "spread":
        line_val = _to_finite_float(fill.get("line_value"))
        team_raw = fill.get("team")
        if line_val is None or not isinstance(team_raw, str) or not team_raw.strip():
            return False, "identity_unverifiable"
        fill_team = canon_team(league, team_raw)
        if fill_team not in (c_away, c_home):
            return False, "identity_unverifiable"
        other_team = c_home if fill_team == c_away else c_away

        yes_parsed = _parse_spread_outcome(yes_raw)
        no_parsed = _parse_spread_outcome(no_raw)
        if yes_parsed is None or no_parsed is None:
            return False, "identity_unverifiable"
        y_team, y_val = yes_parsed
        n_team, n_val = no_parsed
        if canon_team(league, y_team) != fill_team or abs(y_val - line_val) > 1e-9:
            return False, "identity_unverifiable"
        if canon_team(league, n_team) != other_team or abs(n_val - (-line_val)) > 1e-9:
            return False, "identity_unverifiable"
        return True, ""

    if mtype == "total":
        line_val = _to_finite_float(fill.get("line_value"))
        if line_val is None:
            return False, "identity_unverifiable"
        over_val = _parse_total_outcome(yes_raw, _OVER_OUTCOME_RE)
        under_val = _parse_total_outcome(no_raw, _UNDER_OUTCOME_RE)
        if over_val is None or under_val is None:
            return False, "identity_unverifiable"
        if abs(over_val - line_val) > 1e-9 or abs(under_val - line_val) > 1e-9:
            return False, "identity_unverifiable"
        return True, ""

    return False, "identity_unverifiable"


def grade(
    fill: dict[str, Any],
    away_team: str,
    home_team: str,
    away_score: float,
    home_score: float,
) -> bool | None:
    """Grade one verified fill against an official final score (push/tie -> None)."""
    mtype = str(fill.get("market_type") or "").lower()
    side = _normalized_side(fill)
    if side is None:
        raise ValueError(f"invalid filled_side/outcome_index in fill: {fill.get('external_id')!r}")

    a_score = _to_finite_float(away_score)
    h_score = _to_finite_float(home_score)
    if a_score is None or h_score is None:
        raise ValueError("scores must be finite numbers")

    if mtype == "moneyline":
        diff = (a_score - h_score) if side == "yes" else (h_score - a_score)
        if abs(diff) < 1e-9:
            return None
        return diff > 0

    if mtype == "spread":
        league = str(fill.get("league") or "").lower()
        fill_team = canon_team(league, fill.get("team"))
        c_away = canon_team(league, away_team)
        c_home = canon_team(league, home_team)
        if fill_team == c_away:
            team_score, opp_score = a_score, h_score
        elif fill_team == c_home:
            team_score, opp_score = h_score, a_score
        else:
            raise ValueError(f"spread team {fill.get('team')!r} not in ({away_team!r}, {home_team!r})")
        line_val = _to_finite_float(fill.get("line_value"))
        if line_val is None:
            raise ValueError("spread fill missing numeric line_value")
        margin = (team_score + line_val - opp_score) if side == "yes" else (opp_score - line_val - team_score)
        if abs(margin) < 1e-9:
            return None
        return margin > 0

    if mtype == "total":
        line_val = _to_finite_float(fill.get("line_value"))
        if line_val is None:
            raise ValueError("total fill missing numeric line_value")
        diff = (a_score + h_score) - line_val
        if abs(diff) < 1e-9:
            return None
        return (diff > 0) if side == "yes" else (diff < 0)

    raise ValueError(f"unsupported market_type: {mtype!r}")


def _load_mapping_starts(mapping_path: Path) -> tuple[dict[str, str], int]:
    """Load `bb_event_id -> start_iso` from bestbook_mapping.json; never raises on missing file."""
    if not mapping_path.exists():
        return {}, 0
    raw = json.loads(mapping_path.read_text(encoding="utf-8"))
    starts: dict[str, str] = {}
    warnings = 0
    for entry in (raw.get("by_our_code") or {}).values():
        if not isinstance(entry, dict):
            continue
        ev = entry.get("bb_event_id")
        st = entry.get("start")
        if not ev or not st or parse_utc_iso(st) is None:
            continue
        ev_s = str(ev)
        st_s = str(st)
        if ev_s in starts:
            t_old = parse_utc_iso(starts[ev_s])
            t_new = parse_utc_iso(st_s)
            if t_old is None or t_new is None or abs(t_old - t_new) > 1e-6:
                warnings += 1
        else:
            starts[ev_s] = st_s
    return starts, warnings


def maintain_event_starts(
    starts_path: Path,
    mapping_path: Path,
    target_events: set[str],
    *,
    dry_run: bool = False,
) -> tuple[dict[str, str], dict[str, str], int]:
    """Load/maintain `<clock_home>/event_starts.json`.

    Merges starts for `target_events` from `mapping_path` without overwriting
    existing entries; conflicts keep the first value and increment warnings.
    Returns `(pre_existing_snapshot, mapping_starts, warning_count)`.
    """
    existing: dict[str, str] = {}
    if starts_path.exists():
        loaded = json.loads(starts_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            existing = {str(k): str(v) for k, v in loaded.items() if v is not None}

    pre_existing = dict(existing)
    mapping_starts, map_warnings = _load_mapping_starts(mapping_path)
    warnings = map_warnings
    changed = False

    for ev in sorted(target_events):
        mapped_iso = mapping_starts.get(ev)
        if not mapped_iso:
            continue
        if ev in existing:
            t_old = parse_utc_iso(existing[ev])
            t_new = parse_utc_iso(mapped_iso)
            if t_old is None or t_new is None or abs(t_old - t_new) > 1e-6:
                warnings += 1
        else:
            existing[ev] = mapped_iso
            changed = True

    if not dry_run and (changed or (not starts_path.exists() and existing)):
        _atomic_write_json(starts_path, existing)

    return pre_existing, mapping_starts, warnings


def resolve_commence(
    fill: dict[str, Any],
    snapshot_starts: dict[str, str],
    mapping_starts: dict[str, str],
) -> tuple[float | None, str | None]:
    """Resolve commence epoch using snapshot -> live mapping -> fill-window anchor."""
    event_id = str(fill.get("event_id") or "")
    if event_id in snapshot_starts:
        ts = parse_utc_iso(snapshot_starts[event_id])
        if ts is not None:
            return ts, "snapshot"
    if event_id in mapping_starts:
        ts = parse_utc_iso(mapping_starts[event_id])
        if ts is not None:
            return ts, "mapping"
    fill_ts = _to_finite_float(fill.get("ts"))
    if fill_ts is not None:
        return fill_ts + FILL_WINDOW_ANCHOR_OFFSET_S, "fill_window_anchor"
    return None, None


class NbaMasterSource:
    """Offline NBA final-score source backed by games_master.csv + nba_schedule_2027.parquet."""

    SOURCE_NAME = "nba_games_master"

    def __init__(self, data_dir: Path) -> None:
        games_csv = data_dir / "games_master.csv"
        schedule_parquet = data_dir / "nba_schedule_2027.parquet"
        if not games_csv.exists():
            raise FileNotFoundError(f"NBA games master not found: {games_csv}")

        self._all_pairs: set[frozenset[str]] = set()
        self._final_games: list[dict[str, Any]] = []
        master_scores: dict[str, tuple[float, float]] = {}

        with open(games_csv, "r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                away = str(row.get("away_abbr") or "").strip()
                home = str(row.get("home_abbr") or "").strip()
                if away and home:
                    self._all_pairs.add(frozenset((away, home)))
                if str(row.get("status") or "").strip() != "Final":
                    continue
                gid = str(row.get("game_id") or "").strip()
                d_str = _norm_date_str(row.get("date"))
                a_pts = _to_finite_float(row.get("away_points"))
                h_pts = _to_finite_float(row.get("home_points"))
                if not gid or not d_str or not away or not home or a_pts is None or h_pts is None:
                    continue
                game = {
                    "game_id": gid,
                    "date": d_str,
                    "away_team": away,
                    "home_team": home,
                    "away_score": _clean_score(a_pts),
                    "home_score": _clean_score(h_pts),
                    "pair": frozenset((away, home)),
                }
                self._final_games.append(game)
                master_scores[gid] = (a_pts, h_pts)

        self._start_utc: dict[str, float] = {}
        if schedule_parquet.exists():
            self._load_schedule_starts(schedule_parquet, master_scores)

    def _load_schedule_starts(
        self,
        schedule_parquet: Path,
        master_scores: dict[str, tuple[float, float]],
    ) -> None:
        """Bridge hoopR schedule start times onto master games; fail closed on any error."""
        try:
            sc = pd.read_parquet(schedule_parquet)
            sched_idx: dict[
                tuple[frozenset[str], str],
                list[tuple[float | None, float | None, float | None]],
            ] = {}
            for r in sc.itertuples(index=False):
                gd = _norm_date_str(getattr(r, "game_date", None))
                away = canon_team("nba", getattr(r, "away_abbreviation", None))
                home = canon_team("nba", getattr(r, "home_abbreviation", None))
                if not gd or not away or not home:
                    continue
                start_ts = parse_utc_iso(getattr(r, "date", None))
                a_score = _to_finite_float(getattr(r, "away_score", None))
                h_score = _to_finite_float(getattr(r, "home_score", None))
                sched_idx.setdefault((frozenset((away, home)), gd), []).append(
                    (start_ts, a_score, h_score)
                )

            for g in self._final_games:
                try:
                    md = date.fromisoformat(g["date"])
                except ValueError:
                    continue
                prev_d = (md - timedelta(days=1)).isoformat()
                cands = sched_idx.get((g["pair"], g["date"]), []) + sched_idx.get((g["pair"], prev_d), [])
                if len(cands) == 1:
                    if cands[0][0] is not None:
                        self._start_utc[g["game_id"]] = cands[0][0]
                elif len(cands) > 1:
                    m_away, m_home = master_scores[g["game_id"]]
                    hits = [
                        c for c in cands
                        if c[1] is not None and c[2] is not None
                        and abs(c[1] - m_away) < 1e-9 and abs(c[2] - m_home) < 1e-9
                    ]
                    if len(hits) == 1 and hits[0][0] is not None:
                        self._start_utc[g["game_id"]] = hits[0][0]
        except Exception:  # noqa: BLE001 -- fail closed per spec
            self._start_utc = {}

    def find_game(self, away: str, home: str, commence_ts: float) -> tuple[dict[str, Any] | None, str]:
        fill_pair = frozenset((canon_team("nba", away), canon_team("nba", home)))
        if fill_pair not in self._all_pairs:
            return None, "pair_not_in_master"
        cands = [
            g for g in self._final_games
            if g["pair"] == fill_pair
            and g["game_id"] in self._start_utc
            and abs(self._start_utc[g["game_id"]] - commence_ts) <= MATCH_WINDOW_S
        ]
        if len(cands) == 1:
            return cands[0], ""
        if len(cands) > 1:
            return None, "ambiguous_candidates"
        return None, "no_final_in_window"


def fetch_nhl_scoreboard(date_str: str) -> dict[str, Any]:
    """Fetch `https://api-web.nhle.com/v1/score/{YYYY-MM-DD}` with the declared UA.

    Transport is `requests` when available, else urllib, with up to 3 attempts
    and short backoff. Measured Dec 18, 2026 on this VM: bare urllib reads of
    api-web.nhle.com through the egress proxy are truncated (IncompleteRead /
    RemoteDisconnected on 9 of 9 attempts across three dates) while `requests`
    and curl return full payloads on the same dates, so urllib alone cannot
    serve as the transport here.
    """
    url = NHL_SCORE_URL_TEMPLATE.format(date_str=date_str)
    headers = {"User-Agent": NHL_USER_AGENT}
    last_exc: Exception | None = None
    for attempt in range(3):
        if attempt:
            time.sleep(float(attempt))
        try:
            try:
                import requests

                resp = requests.get(url, headers=headers, timeout=NHL_TIMEOUT_S)
                resp.raise_for_status()
                payload = resp.json()
            except ImportError:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=NHL_TIMEOUT_S) as resp2:
                    payload = json.loads(resp2.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 -- retried, then surfaced to the caller
            last_exc = exc
            continue
        if not isinstance(payload, dict):
            raise ValueError(f"NHL scoreboard payload for {date_str} is not a dict")
        return payload
    assert last_exc is not None
    raise last_exc


class NhlScoreSource:
    """Lazy, per-run cached NHL API score source with injectable fetcher."""

    SOURCE_NAME = "nhl_api"

    def __init__(self, fetcher: NhlFetcher | None = None) -> None:
        self._fetcher: NhlFetcher = fetcher or fetch_nhl_scoreboard
        self._cache: dict[str, dict[str, Any] | Exception] = {}

    def _get_date(self, date_str: str) -> dict[str, Any] | None:
        if date_str not in self._cache:
            try:
                res = self._fetcher(date_str)
                if not isinstance(res, dict):
                    raise ValueError(f"invalid NHL response type for {date_str}")
                self._cache[date_str] = res
            except Exception as exc:  # noqa: BLE001 -- fail closed to nhl_fetch_failed
                self._cache[date_str] = exc
        cached = self._cache[date_str]
        return None if isinstance(cached, Exception) else cached

    def find_game(self, away: str, home: str, commence_ts: float) -> tuple[dict[str, Any] | None, str]:
        fill_pair = frozenset((canon_team("nhl", away), canon_team("nhl", home)))
        et_date = datetime.fromtimestamp(commence_ts, timezone.utc).astimezone(ET_TZ).date()
        dates = [
            (et_date - timedelta(days=1)).isoformat(),
            et_date.isoformat(),
            (et_date + timedelta(days=1)).isoformat(),
        ]

        seen_games: dict[str, dict[str, Any]] = {}
        anon_games: list[dict[str, Any]] = []
        for d_str in dates:
            payload = self._get_date(d_str)
            if payload is None:
                return None, "nhl_fetch_failed"
            for g in payload.get("games") or ():
                if not isinstance(g, dict):
                    continue
                gid = g.get("id")
                if gid is not None and str(gid):
                    seen_games[str(gid)] = g
                else:
                    anon_games.append(g)

        all_games = list(seen_games.values()) + anon_games
        pair_seen = False
        cands: list[dict[str, Any]] = []

        for g in all_games:
            away_info = g.get("awayTeam") or {}
            home_info = g.get("homeTeam") or {}
            g_away = canon_team("nhl", away_info.get("abbrev"))
            g_home = canon_team("nhl", home_info.get("abbrev"))
            if not g_away or not g_home:
                continue
            g_pair = frozenset((g_away, g_home))
            if g_pair == fill_pair:
                pair_seen = True
            else:
                continue

            state = str(g.get("gameState") or "").strip().upper()
            if state not in NHL_FINAL_STATES:
                continue
            start_ts = parse_utc_iso(g.get("startTimeUTC"))
            a_score = _to_finite_float(away_info.get("score"))
            h_score = _to_finite_float(home_info.get("score"))
            if start_ts is None or a_score is None or h_score is None:
                continue
            if abs(start_ts - commence_ts) <= MATCH_WINDOW_S:
                cands.append(
                    {
                        "game_id": str(g.get("id") or ""),
                        "away_team": g_away,
                        "home_team": g_home,
                        "away_score": _clean_score(a_score),
                        "home_score": _clean_score(h_score),
                    }
                )

        if len(cands) == 1:
            return cands[0], ""
        if len(cands) > 1:
            return None, "ambiguous_candidates"
        if not pair_seen:
            return None, "pair_not_in_source"
        return None, "no_final_in_window"


def is_follower_alive(clock_home: Path) -> bool:
    """Return True iff `status.json` says state=='running' and its PID is alive."""
    status_path = clock_home / "status.json"
    if not status_path.exists():
        return False
    try:
        status = json.loads(status_path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return False
    if not isinstance(status, dict) or status.get("state") != "running":
        return False
    pid = status.get("pid")
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if s:
                rows.append(json.loads(s))
    return rows


def update_gate_book(
    gate_path: Path,
    ledger_rows: list[dict[str, Any]],
    all_settled_ids: set[str],
    newly_settled_rows: list[dict[str, Any]],
    *,
    dry_run: bool = False,
) -> int:
    """Update settled counts for `status == 'complete'` days in gate.json.

    Returns `gate_pending`: count of newly settled fills on days still `'running'`.
    """
    if not gate_path.exists():
        return 0
    gate_data = json.loads(gate_path.read_text(encoding="utf-8"))
    days = gate_data.get("days")
    if not isinstance(days, list):
        return 0

    day_statuses = {
        str(d.get("slate_date")): str(d.get("status") or "")
        for d in days
        if isinstance(d, dict) and d.get("slate_date") is not None
    }
    gate_pending = sum(
        1 for row in newly_settled_rows
        if day_statuses.get(str(row.get("slate_date") or "")) == "running"
    )

    if not dry_run:
        settled_by_day: Counter[str] = Counter()
        for row in ledger_rows:
            ext_id = row.get("external_id")
            sd = row.get("slate_date")
            if ext_id in all_settled_ids and sd is not None:
                settled_by_day[str(sd)] += 1

        for d in days:
            if isinstance(d, dict) and d.get("status") == "complete":
                sd = str(d.get("slate_date") or "")
                d["settled"] = int(settled_by_day.get(sd, 0))

        gate_data["totals"] = {
            "game_days": len(days),
            "fills": sum(int(d.get("fills") or 0) for d in days if isinstance(d, dict)),
            "settled": sum(int(d.get("settled") or 0) for d in days if isinstance(d, dict)),
        }
        _atomic_write_json(gate_path, gate_data)

    return gate_pending


STAGE1_FILL_LABEL = (
    "stress-scenario proxy output (adverse-cross fill model); NOT execution evidence"
)


def summarize_stage1_decisions(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Stage-1 (opportunity-viability) summary over one slate day's decision log.

    Pure aggregation over the `prophetx_quote_decision` rows banked by the
    paper-clock follower. Reports opportunity metrics only: DECISION_TICK fair
    availability (ticks carrying a non-null `fair_prob0`), the admission
    waterfall (evaluation outcomes keyed by outcome and skip reason), admitted
    executable pairs (markets with QUOTED rows on both outcome indices), and
    proxy fills, which are labeled stress-scenario output, never execution
    evidence (Luc's staged-framework adoption, Dec 18, 2026).
    """
    ticks = 0
    fair_available = 0
    waterfall: Counter[str] = Counter()
    quoted_sides: dict[str, set[int]] = {}
    proxy_fills = 0
    for row in rows:
        if not isinstance(row, dict):
            continue
        event = str(row.get("event") or "")
        outcome = str(row.get("outcome") or "")
        if event == "DECISION_TICK":
            ticks += 1
            if row.get("fair_prob0") is not None:
                fair_available += 1
            continue
        if event in ("SESSION_START", "CANCEL_ALL"):
            continue
        reason = str(row.get("reason") or "")
        waterfall[f"{outcome}:{reason}" if reason else outcome] += 1
        if outcome == "QUOTED":
            market_id = str(row.get("market_id") or "")
            idx = row.get("outcome_index")
            if market_id and isinstance(idx, int):
                quoted_sides.setdefault(market_id, set()).add(idx)
        elif outcome == "FILLED":
            proxy_fills += 1
    pairs = sum(1 for sides in quoted_sides.values() if {0, 1} <= sides)
    return {
        "decision_ticks": ticks,
        "fair_available_ticks": fair_available,
        "fair_available_share": (fair_available / ticks) if ticks else None,
        "admission_waterfall": dict(sorted(waterfall.items())),
        "quotes_admitted_sides": sum(len(s) for s in quoted_sides.values()),
        "executable_pairs_admitted": pairs,
        "proxy_fills": proxy_fills,
        "proxy_fills_label": STAGE1_FILL_LABEL,
    }


def update_gate_stage1(
    gate_path: Path, clock_home: Path, *, dry_run: bool = False
) -> dict[str, Any]:
    """Attach per-day stage-1 summaries to gate.json for days with a decision log."""
    if not gate_path.exists():
        return {}
    gate = json.loads(gate_path.read_text(encoding="utf-8"))
    out: dict[str, Any] = {}
    changed = False
    for day in gate.get("days") or ():
        if not isinstance(day, dict):
            continue
        slate = str(day.get("slate_date") or "")
        if not slate:
            continue
        log_path = clock_home / "logs" / slate / "decisions.jsonl"
        if not log_path.exists():
            continue
        summary = summarize_stage1_decisions(_load_jsonl(log_path))
        summary["slate_date"] = slate
        if day.get("stage1") != summary:
            day["stage1"] = summary
            changed = True
        out[slate] = summary
    if changed and not dry_run:
        _atomic_write_json(gate_path, gate)
    return out


def prune_runner_states(
    clock_home: Path,
    all_settled_ids: set[str],
    *,
    dry_run: bool = False,
) -> int:
    """Remove settled external_ids from every `logs/*/runner_state.json` `filled_unsettled` list."""
    logs_dir = clock_home / "logs"
    if not logs_dir.is_dir():
        return 0
    pruned = 0
    for state_path in sorted(logs_dir.glob("*/runner_state.json")):
        try:
            data = json.loads(state_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if not isinstance(data, dict):
            continue
        filled_list = data.get("filled_unsettled")
        if not isinstance(filled_list, list):
            continue
        kept = []
        removed_here = 0
        for item in filled_list:
            if isinstance(item, dict) and item.get("external_id") in all_settled_ids:
                removed_here += 1
            else:
                kept.append(item)
        if removed_here > 0:
            pruned += removed_here
            if not dry_run:
                data["filled_unsettled"] = kept
                _atomic_write_json(state_path, data)
    return pruned


def _check_pre_source_fill(fill: dict[str, Any]) -> tuple[str | None, tuple[str, str, str, str] | None]:
    """Validate market/league support, full-game line_id, and event_id syntax."""
    ev_parsed = parse_event_id(fill.get("event_id"))
    raw_league = str(fill.get("league") or (ev_parsed[0] if ev_parsed else "")).strip().lower()
    mtype = str(fill.get("market_type") or "").strip().lower()

    if raw_league not in SUPPORTED_LEAGUES or mtype not in GAME_LINE_TYPES:
        return "unsupported_market", None

    line_parts = str(fill.get("line_id") or "").split("/")
    period = line_parts[2] if len(line_parts) >= 3 else ""
    if period != "full":
        return "not_full_game", None
    if len(line_parts) != 5 or ev_parsed is None:
        return "identity_unverifiable", None
    if ev_parsed[0] != raw_league:
        return "identity_unverifiable", None

    # Check fill self-consistency before source lookup so mismatched line/outcomes
    # fail closed as identity_unverifiable even if no game is matched yet.
    ok, reason = verify_fill_identity(fill, ev_parsed[2], ev_parsed[3])
    if not ok:
        return reason, None

    return None, ev_parsed


def _format_summary_line(
    now_ts: float,
    settled_new: int,
    settled_total: int,
    pending_unsettled: int,
    misses: dict[str, int],
) -> str:
    day_str = datetime.fromtimestamp(now_ts, timezone.utc).date().isoformat()
    total_misses = sum(misses.values())
    base = (
        f"ProphetX grader {day_str}: settled {settled_new} new "
        f"({settled_total} total), {pending_unsettled} pending, {total_misses} misses"
    )
    if total_misses == 0:
        return base
    detail = ", ".join(f"{k}:{v}" for k, v in sorted(misses.items()))
    return f"{base} ({detail})"


def grade_paper_clock(
    clock_home: Path | str = DEFAULT_CLOCK_HOME,
    mapping_path: Path | str = DEFAULT_MAPPING_PATH,
    nba_data_dir: Path | str = DEFAULT_NBA_DATA_DIR,
    *,
    dry_run: bool = False,
    now: float | None = None,
    nhl_fetcher: NhlFetcher | None = None,
) -> dict[str, Any]:
    """Run one settlement-grader pass over `<clock_home>/fills_ledger.jsonl`."""
    clock_home = Path(clock_home)
    mapping_path = Path(mapping_path)
    nba_data_dir = Path(nba_data_dir)
    now_ts = float(now) if now is not None else time.time()
    graded_utc = utc_iso(now_ts)

    ledger_path = clock_home / "fills_ledger.jsonl"
    settlements_path = clock_home / "settlements.jsonl"
    starts_path = clock_home / "event_starts.json"
    gate_path = clock_home / "gate.json"
    last_run_path = clock_home / "grader_last_run.json"

    ledger_rows = _load_jsonl(ledger_path)
    prior_settlements = _load_jsonl(settlements_path)
    prior_settled_ids: set[str] = {
        str(r["external_id"])
        for r in prior_settlements
        if isinstance(r, dict) and r.get("external_id") is not None
    }

    target_events: set[str] = set()
    for row in ledger_rows:
        if row.get("event_id"):
            target_events.add(str(row["event_id"]))
    if gate_path.exists():
        gate_raw = json.loads(gate_path.read_text(encoding="utf-8"))
        for d in gate_raw.get("days") or ():
            if isinstance(d, dict):
                for ev in d.get("events") or ():
                    if ev:
                        target_events.add(str(ev))

    snapshot_starts, mapping_starts, starts_warnings = maintain_event_starts(
        starts_path, mapping_path, target_events, dry_run=dry_run
    )

    nba_source: NbaMasterSource | None = None
    nhl_source: NhlScoreSource | None = None

    misses: Counter[str] = Counter()
    new_settlements: list[dict[str, Any]] = []
    seen_pending_ids: set[str] = set()
    pending_after = 0

    for fill in ledger_rows:
        if not isinstance(fill, dict):
            continue
        if fill.get("settlement") != "PENDING_GRADER":
            continue
        ext_id = str(fill.get("external_id") or "")
        if not ext_id or ext_id in prior_settled_ids or ext_id in seen_pending_ids:
            continue
        seen_pending_ids.add(ext_id)

        miss_reason, ev_parsed = _check_pre_source_fill(fill)
        if miss_reason is not None or ev_parsed is None:
            misses[miss_reason or "identity_unverifiable"] += 1
            pending_after += 1
            continue

        league, _, ev_away, ev_home = ev_parsed
        commence_ts, commence_source = resolve_commence(fill, snapshot_starts, mapping_starts)
        if commence_ts is None or commence_source is None:
            misses["no_commence"] += 1
            pending_after += 1
            continue

        if league == "nba":
            if nba_source is None:
                nba_source = NbaMasterSource(nba_data_dir)
            matched_game, join_miss = nba_source.find_game(ev_away, ev_home, commence_ts)
            source_name = nba_source.SOURCE_NAME
        else:
            if nhl_source is None:
                nhl_source = NhlScoreSource(fetcher=nhl_fetcher)
            matched_game, join_miss = nhl_source.find_game(ev_away, ev_home, commence_ts)
            source_name = nhl_source.SOURCE_NAME

        if matched_game is None:
            misses[join_miss] += 1
            pending_after += 1
            continue

        ok, id_miss = verify_fill_identity(fill, matched_game["away_team"], matched_game["home_team"])
        if not ok:
            misses[id_miss] += 1
            pending_after += 1
            continue

        won = grade(
            fill,
            matched_game["away_team"],
            matched_game["home_team"],
            matched_game["away_score"],
            matched_game["home_score"],
        )
        result_str = "void" if won is None else ("won" if won else "lost")
        new_settlements.append(
            {
                "external_id": ext_id,
                "settled": True,
                "won": won,
                "result": result_str,
                "league": league,
                "market_type": str(fill.get("market_type") or "").lower(),
                "event_id": str(fill.get("event_id") or ""),
                "slate_date": fill.get("slate_date"),
                "final_score": {
                    "away_team": matched_game["away_team"],
                    "home_team": matched_game["home_team"],
                    "away": matched_game["away_score"],
                    "home": matched_game["home_score"],
                },
                "source": source_name,
                "source_game_id": matched_game["game_id"],
                "commence_source": commence_source,
                "graded_utc": graded_utc,
            }
        )

    if new_settlements and not dry_run:
        settlements_path.parent.mkdir(parents=True, exist_ok=True)
        with open(settlements_path, "a", encoding="utf-8") as fh:
            for row in new_settlements:
                fh.write(json.dumps(row, sort_keys=True) + "\n")

    all_settled_ids = prior_settled_ids | {r["external_id"] for r in new_settlements}
    settled_new = len(new_settlements)
    settled_total = len(prior_settlements) + settled_new

    gate_pending = update_gate_book(
        gate_path,
        ledger_rows,
        all_settled_ids,
        new_settlements,
        dry_run=dry_run,
    )

    stage1_days = 0
    stage1_error: str | None = None
    try:
        stage1_days = len(update_gate_stage1(gate_path, clock_home, dry_run=dry_run))
    except Exception as exc:  # noqa: BLE001 -- stage-1 reporting never blocks settlement
        stage1_error = str(exc)

    follower_alive = is_follower_alive(clock_home)
    if follower_alive:
        pruned_state_entries = 0
    else:
        pruned_state_entries = prune_runner_states(clock_home, all_settled_ids, dry_run=dry_run)

    misses_dict = dict(sorted(misses.items()))
    line = _format_summary_line(now_ts, settled_new, settled_total, pending_after, misses_dict)

    summary: dict[str, Any] = {
        "ran_utc": graded_utc,
        "settled_new": settled_new,
        "settled_total": settled_total,
        "pending_unsettled": pending_after,
        "gate_pending": gate_pending,
        "stage1_days": stage1_days,
        "stage1_error": stage1_error,
        "follower_alive": follower_alive,
        "pruned_state_entries": pruned_state_entries,
        "misses": misses_dict,
        "event_starts_warnings": starts_warnings,
        "line": line,
    }

    if not dry_run and clock_home.exists():
        _atomic_write_json(last_run_path, summary)

    return summary
