#!/usr/bin/env python3
"""OPS-20 lane 3 (A): bayesratings witness feed, passive mode.

Each run:
  1. Executes `bayesratings daily --leagues nfl,nba,nhl` in the upstream clone
     as a SEPARATE PROCESS (AGPL hygiene: no bayesratings code is imported or
     copied; this runner only reads the package's output DB and files).
  2. Reads the freshest upcoming_forecasts per league from the package DB
     (read-only sqlite connection).
  3. Snapshots Kalshi game-market mids (KXNFLGAME / KXNBAGAME / KXNHLGAME) at
     the same run via the beezy repo's production READ-ONLY client
     (~/workspace/mlb-betting-combined/mlb/execution/kalshi/client.py),
     credentials handled exactly as the repo's own probes do: key id from
     GCP Secret Manager (never printed), private key from the local pem file.
  4. Appends one row per game to the banked witness table (witness.db next to
     this script). Zero gate weight: purely observational forward-window
     evidence per RUL-20261127c Q2 (timestamp-matched witness vs market).

Exit code 0 on success (at least one league banked). Nonzero + the string
WITNESS_RUN_FAILED on stderr if the daily fit or the banking fails outright.
"""
from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

CLONE = Path("/home/hatch/workspace/bayesratings-models")
PKG_DB = CLONE / "data" / "bayesratings.db"
HERE = Path(__file__).resolve().parent
WITNESS_DB = HERE / "witness.db"
COMBINED = Path("/home/hatch/workspace/mlb-betting-combined")
PEM = Path("/home/hatch/workspace/kalshi-fill-test-secrets/kalshi-prod-private-key.pem")
GCLOUD = "/home/hatch/google-cloud-sdk/bin/gcloud"
LEAGUES = ("nfl", "nba", "nhl")
SERIES = {"nfl": "KXNFLGAME", "nba": "KXNBAGAME", "nhl": "KXNHLGAME"}

# ESPN abbreviation -> candidate Kalshi abbreviations (identity plus aliases).
# Aliases are explicit per the lane spec; a candidate only counts when the
# Kalshi event's two market suffixes match the candidate pair exactly.
ALIASES: dict[str, dict[str, tuple[str, ...]]] = {
    "nfl": {"WSH": ("WAS", "WSH"), "JAX": ("JAX", "JAC"), "GB": ("GB", "GNB"),
            "KC": ("KC", "KAN"), "NE": ("NE", "NEP"), "NO": ("NO", "NOR"),
            "SF": ("SF", "SFO"), "TB": ("TB", "TAM"), "LV": ("LV", "LVR"),
            "LAR": ("LAR", "LA")},
    "nba": {"WSH": ("WAS", "WSH"), "GS": ("GSW", "GS"), "NO": ("NOP", "NO"),
            "NY": ("NYK", "NY"), "SA": ("SAS", "SA"), "PHX": ("PHX", "PHO"),
            "UTA": ("UTA", "UTH"), "UTAH": ("UTA", "UTAH"),
            "CHA": ("CHA", "CHR")},
    "nhl": {"WSH": ("WAS", "WSH"), "NJ": ("NJD", "NJ"), "SJ": ("SJS", "SJ"),
            "TB": ("TBL", "TB"), "LA": ("LA", "LAK"), "UTA": ("UTA", "UTH"),
            "UTAH": ("UTA", "UTAH")},
}


def candidates(league: str, abbr: str) -> tuple[str, ...]:
    return ALIASES.get(league, {}).get(abbr, (abbr,))


def run_daily() -> tuple[int, str]:
    proc = subprocess.run(
        [str(CLONE / ".venv/bin/bayesratings"), "daily", "--leagues", ",".join(LEAGUES)],
        cwd=CLONE, capture_output=True, text=True, timeout=1800)
    tail = (proc.stdout + proc.stderr).strip().splitlines()
    return proc.returncode, "\n".join(tail[-6:])


def read_forecasts() -> list[dict]:
    db = sqlite3.connect(f"file:{PKG_DB}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    out = []
    for lg in LEAGUES:
        snap = db.execute(
            "SELECT MAX(snapshot_date) FROM upcoming_forecasts WHERE league=?",
            (lg,)).fetchone()[0]
        if snap is None:
            continue
        rows = db.execute(
            """SELECT u.*, ht.abbreviation AS home_abbr, ht.name AS home_name,
                      ht.location AS home_loc,
                      at.abbreviation AS away_abbr, at.name AS away_name,
                      at.location AS away_loc, g.start_time_utc AS start_utc
               FROM upcoming_forecasts u
               JOIN teams ht ON ht.team_id = u.home_team_id
               JOIN teams at ON at.team_id = u.away_team_id
               LEFT JOIN games g ON g.espn_event_id = u.espn_event_id
               WHERE u.league=? AND u.snapshot_date=?
               ORDER BY u.game_date""", (lg, snap)).fetchall()
        src_col = {"nfl": "nfl_model_src", "nba": "nba_model_src",
                   "nhl": "nhl_model_src"}[lg]
        seen = set()
        for r in rows:
            d = dict(r)
            d["model_src"] = d.get(src_col)
            seen.add(d["espn_event_id"])
            out.append(d)
        # Supplement: the daily fit prunes same-day games from
        # upcoming_forecasts once they enter the start window; their frozen
        # pre-game forecasts survive in forecast_snapshots. Merge any of
        # today's snapshot rows not already present so same-day games bank.
        frows = db.execute(
            """SELECT u.*, ht.abbreviation AS home_abbr, ht.name AS home_name,
                      ht.location AS home_loc,
                      at.abbreviation AS away_abbr, at.name AS away_name,
                      at.location AS away_loc, g.start_time_utc AS start_utc
               FROM forecast_snapshots u
               JOIN teams ht ON ht.team_id = u.home_team_id
               JOIN teams at ON at.team_id = u.away_team_id
               LEFT JOIN games g ON g.espn_event_id = u.espn_event_id
               WHERE u.league=? AND u.snapshot_date=?
               ORDER BY u.game_date""", (lg, snap)).fetchall()
        for r in frows:
            if r["espn_event_id"] in seen:
                continue
            d = dict(r)
            d["model_src"] = d.get(src_col)
            out.append(d)
    db.close()
    return out


def kalshi_client():
    sys.path.insert(0, str(COMBINED))
    from mlb.execution.kalshi.client import KalshiClient, PROD_READONLY_ENV
    key_id = subprocess.run(
        [GCLOUD, "secrets", "versions", "access", "latest",
         "--secret=kalshi-prod-api-key-id", "--project=concrete-crow-445205-m4"],
        capture_output=True, text=True, check=True).stdout.strip()
    return KalshiClient(PROD_READONLY_ENV, key_id, PEM.read_bytes())


def kalshi_index(client) -> dict[str, dict]:
    """series -> {(date_str, away, home): {team_abbr: (bid, ask, ticker)}}"""
    idx: dict[str, dict] = {}
    for lg, series in SERIES.items():
        events: dict[str, dict[str, tuple]] = {}
        for m in client.get_markets(series, status="open"):
            ev = m.get("event_ticker", "")
            suffix = m.get("ticker", "").rsplit("-", 1)[-1]
            try:
                bid = float(m["yes_bid_dollars"]) if m.get("yes_bid_dollars") else None
                ask = float(m["yes_ask_dollars"]) if m.get("yes_ask_dollars") else None
            except (TypeError, ValueError):
                bid = ask = None
            events.setdefault(ev, {})[suffix] = (bid, ask, m.get("ticker"))
        parsed = {}
        for ev, teams in events.items():
            # KXSERIES-YYMMMDD<AWAY><HOME>; date is 7 chars after the last '-'
            rest = ev.rsplit("-", 1)[-1]
            date_str, pair = rest[:7], rest[7:]
            for away in list(teams):
                if pair.startswith(away) and pair[len(away):] in teams:
                    parsed[(date_str, away, pair[len(away):])] = teams
                    break
        idx[series] = parsed
    return idx


def kalshi_dates(game_date: str, start_utc: str | None) -> list[str]:
    dates = []
    base = datetime.strptime(game_date, "%Y-%m-%d").date()
    cands = {base, base - timedelta(days=1), base + timedelta(days=1)}
    if start_utc:
        try:
            cands.add(datetime.fromisoformat(
                start_utc.replace("Z", "+00:00")).date())
        except ValueError:
            pass
    for d in sorted(cands):
        dates.append(d.strftime("%y%b%d").upper())
    return dates


def match_kalshi(lg: str, fc: dict, idx: dict) -> dict:
    series = SERIES[lg]
    events = idx.get(series, {})
    home_c = candidates(lg, fc["home_abbr"])
    away_c = candidates(lg, fc["away_abbr"])
    hits = []
    for ds in kalshi_dates(fc["game_date"], fc.get("start_utc")):
        for a in away_c:
            for h in home_c:
                teams = events.get((ds, a, h))
                if teams is not None and set(teams) == {a, h}:
                    hits.append((ds, a, h, teams))
    res = {"kalshi_event_ticker": None, "kalshi_market_ticker": None,
           "kalshi_yes_bid": None, "kalshi_yes_ask": None,
           "kalshi_mid": None, "kalshi_match": None}
    if not hits:
        res["kalshi_match"] = "no_kalshi_market"
        return res
    if len(hits) > 1:
        res["kalshi_match"] = "ambiguous_match"
        return res
    ds, a, h, teams = hits[0]
    bid, ask, ticker = teams[h]
    res["kalshi_event_ticker"] = f"{series}-{ds}{a}{h}"
    res["kalshi_market_ticker"] = ticker
    res["kalshi_yes_bid"], res["kalshi_yes_ask"] = bid, ask
    if bid is not None and ask is not None:
        res["kalshi_mid"] = round((bid + ask) / 2.0, 4)
        res["kalshi_match"] = "matched"
    else:
        res["kalshi_match"] = "matched_no_two_sided_book"
    return res


SCHEMA = """
CREATE TABLE IF NOT EXISTS witness_runs (
  run_id TEXT PRIMARY KEY, run_ts_utc TEXT NOT NULL,
  daily_exit INTEGER, daily_tail TEXT, summary TEXT);
CREATE TABLE IF NOT EXISTS witness_rows (
  row_id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT NOT NULL, run_ts_utc TEXT NOT NULL,
  league TEXT NOT NULL, espn_event_id INTEGER NOT NULL,
  game_date TEXT, start_time_utc TEXT,
  home_team TEXT, away_team TEXT, home_abbr TEXT, away_abbr TEXT,
  witness_home_prob REAL, witness_home_spread REAL, witness_total REAL,
  model_version TEXT, model_src TEXT,
  kalshi_event_ticker TEXT, kalshi_market_ticker TEXT,
  kalshi_yes_bid REAL, kalshi_yes_ask REAL, kalshi_mid REAL,
  kalshi_match TEXT, kalshi_snapshot_ts_utc TEXT);
CREATE INDEX IF NOT EXISTS idx_witness_event ON witness_rows(espn_event_id);
"""


def main() -> int:
    run_ts = datetime.now(timezone.utc)
    run_id = run_ts.strftime("%Y%m%dT%H%M%SZ")
    skip_daily = "--no-daily" in sys.argv
    daily_exit, daily_tail = (0, "skipped (--no-daily)") if skip_daily else run_daily()
    if daily_exit != 0:
        print(f"WITNESS_RUN_FAILED daily exit={daily_exit}\n{daily_tail}",
              file=sys.stderr)
        return 2
    forecasts = read_forecasts()
    if not forecasts:
        print("WITNESS_RUN_FAILED no forecasts read", file=sys.stderr)
        return 3
    client = kalshi_client()
    idx = kalshi_index(client)
    snap_ts = datetime.now(timezone.utc).isoformat()
    db = sqlite3.connect(WITNESS_DB)
    db.executescript(SCHEMA)
    summary: dict[str, dict] = {}
    for fc in forecasts:
        lg = fc["league"]
        km = match_kalshi(lg, fc, idx)
        db.execute(
            """INSERT INTO witness_rows (run_id, run_ts_utc, league,
               espn_event_id, game_date, start_time_utc, home_team, away_team,
               home_abbr, away_abbr, witness_home_prob, witness_home_spread,
               witness_total, model_version, model_src, kalshi_event_ticker,
               kalshi_market_ticker, kalshi_yes_bid, kalshi_yes_ask,
               kalshi_mid, kalshi_match, kalshi_snapshot_ts_utc)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (run_id, run_ts.isoformat(), lg, fc["espn_event_id"],
             fc["game_date"], fc.get("start_utc"),
             f"{fc['home_loc']} {fc['home_name']}".strip(),
             f"{fc['away_loc']} {fc['away_name']}".strip(),
             fc["home_abbr"], fc["away_abbr"], fc["home_prob"],
             fc["home_spread"], fc["total_pred"], fc["model_version"],
             fc["model_src"], km["kalshi_event_ticker"],
             km["kalshi_market_ticker"], km["kalshi_yes_bid"],
             km["kalshi_yes_ask"], km["kalshi_mid"], km["kalshi_match"],
             snap_ts))
        s = summary.setdefault(lg, {"forecasts": 0, "matched": 0, "reasons": {}})
        s["forecasts"] += 1
        if km["kalshi_mid"] is not None:
            s["matched"] += 1
        else:
            r = km["kalshi_match"]
            s["reasons"][r] = s["reasons"].get(r, 0) + 1
    db.execute("INSERT INTO witness_runs VALUES (?,?,?,?,?)",
               (run_id, run_ts.isoformat(), daily_exit, daily_tail,
                json.dumps(summary)))
    db.commit()
    db.close()
    print(f"witness run {run_id} banked to {WITNESS_DB}")
    for lg in LEAGUES:
        s = summary.get(lg, {"forecasts": 0, "matched": 0, "reasons": {}})
        print(f"  {lg}: forecasts={s['forecasts']} kalshi_matched={s['matched']} "
              f"unmatched={json.dumps(s['reasons'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
