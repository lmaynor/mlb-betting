#!/usr/bin/env python3
"""OPS-59 settlement-outcome resolver.

Banks one settlement row per forward desk fire (desk VERIFIED tickers,
family FIRE rows, NHL goals fires) into
~/workspace/beezy/settlement-bank/<date>/settlements.jsonl plus a rebuilt
index.jsonl, resolving the player's actual stat from official box-score
sources. No existing file is read-write; the desk, verification layer and
CLV grader are untouched. No orders, no money.

Resolution order per NBA row (spec): (1) the sportsleader game-logs
parquet for the dates it covers (frozen at 2026-12-01); (2) the
GCS-refreshed NBA box-score master in novig-offset-ladder/data (this
script runs refresh_boxscores.sh first unless --no-refresh/--pass1).
NHL rows resolve from the skater box-score master by player_id.

No-guess rules (mirroring novig-offset-ladder/boxscore_resolvers.py):
a player with no box-score row is UNRESOLVED/PLAYER_NOT_IN_GAME, never a
loss; a game absent from the source is UNRESOLVED with a named reason;
an ambiguous identity is UNRESOLVED/AMBIGUOUS_MATCH. Did-not-play rows
stay UNRESOLVED/DID_NOT_PLAY_UNVERIFIED: Kalshi's BASKETBALLENTITYSTAT
terms settle a withdrawn player's markets at a fair price set by the
exchange, not a void at the entry price, so the settlement value is
unobservable from box scores (the MAK-01 precedent). See the OPS-59
build report for the cited rules text.

Idempotency: the bank merges by (date, ticker, side, population tag).
A row resolved to WIN/LOSS/PUSH_VOID is never overwritten; UNRESOLVED
rows are retried on later runs for 7 days from their first banked row,
then frozen. Corrections are manual, logged re-resolves only.
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BEEZY = Path("/home/hatch/workspace/beezy")
BANK = BEEZY / "settlement-bank"
DESK_DIR = BEEZY / "live-sniper-signals/nba/props_taker_desk"
SHADOW = DESK_DIR / "shadow_decisions.jsonl"
FAMILY = DESK_DIR / "family_shadow_decisions.jsonl"
AUDIT = DESK_DIR / "verification_audit.jsonl"
NHL_BANK = BEEZY / "nhl-wave3/shadow_bank"
SPORTSLEADER = (BEEZY / "dataset-hunt/sportsleader/"
                "nba_player_game_logs_2027.parquet")
NBA_MASTER = BEEZY / "novig-offset-ladder/data/nba_player_boxscores_master.csv"
GAMES_MASTER = BEEZY / "novig-offset-ladder/data/games_master.csv"
SKATER_MASTER = BEEZY / "res07-work/data/nhlroot/NHL/skater_boxscores_master.csv"
REFRESH_SH = BEEZY / "novig-offset-ladder/refresh_boxscores.sh"

# The build must never read the stale local NBA masters (spec). Asserted
# at startup against every source path this script can open.
FORBIDDEN_SOURCES = {
    str(BEEZY / "res07-work/data/player_boxscores_master.csv"),
    str(BEEZY / "nba05-work/player_boxscores_master.csv"),
    str(BEEZY / "p8-screen-cache/masters/player_boxscores_master.csv"),
}
SOURCES = [str(p) for p in (SPORTSLEADER, NBA_MASTER, GAMES_MASTER,
                            SKATER_MASTER)]
assert not (set(SOURCES) & FORBIDDEN_SOURCES), "stale master in source list"

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")
from ev.props import norm_name  # noqa: E402  (spec-mandated normalizer)

# Desk (Kalshi) abbreviations -> modeling-master abbreviations; the
# complete measured set from boxscore_resolvers.py, plus two desk-only
# spellings measured in the fire population Dec 5, 2026: the desk codes
# Washington WSH in game codes (master: WAS) and Utah UTAH (master:
# UTA); both game codes failed to split before this fix.
ABBR_TO_MASTER = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "PHX": "PHO",
                  "SAS": "SA", "WSH": "WAS", "UTAH": "UTA"}
NBA_ABBRS = {
    "ATL", "BOS", "BKN", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GS",
    "GSW", "HOU", "IND", "LAC", "LAL", "MEM", "MIA", "MIL", "MIN", "NO",
    "NOP", "NY", "NYK", "OKC", "ORL", "PHI", "PHX", "PHO", "POR", "SA",
    "SAS", "SAC", "TOR", "UTA", "UTAH", "WAS", "WSH",
}
RESOLVED_STATES = ("WIN", "LOSS", "PUSH_VOID")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def to_master(abbr: str) -> str:
    return ABBR_TO_MASTER.get(abbr, abbr)


def split_game_code(game: str) -> list[tuple[str, str]]:
    """All (away, home) splits of a desk game code whose parts are both
    known NBA abbreviations."""
    g = (game or "").upper()
    out = []
    for i in range(2, len(g) - 1):
        a, h = g[:i], g[i:]
        if a in NBA_ABBRS and h in NBA_ABBRS:
            out.append((a, h))
    return out


def team_from_ticker(ticker: str, game: str) -> str | None:
    """The fire player's team: the ticker's player segment starts with
    the team abbreviation (mirrors reb_row_builder.team_from_ticker)."""
    parts = str(ticker).split("-")
    if len(parts) < 3:
        return None
    seg = parts[-2].upper()
    teams = set()
    for a, h in split_game_code(game):
        teams.add(a)
        teams.add(h)
    for ab in sorted(teams, key=len, reverse=True):
        if seg.startswith(ab):
            return ab
    return None


def settle(actual: float, strike: float, side: str) -> str:
    if actual == strike:
        return "PUSH_VOID"
    over_hit = actual > strike
    won = over_hit if side == "yes" else not over_hit
    return "WIN" if won else "LOSS"


# ---------------------------------------------------------------- fires
def desk_fires(date: str) -> list[dict]:
    """Unique (ticker, side) with verification.outcome == VERIFIED in
    shadow_decisions.jsonl for the date; the latest row wins (OPS-58
    precedent)."""
    seen: dict[tuple[str, str], dict] = {}
    with open(SHADOW) as f:
        for line in f:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("date") != date:
                continue
            v = d.get("verification") or {}
            if v.get("outcome") != "VERIFIED":
                continue
            seen[(d["ticker"], d["side"])] = d
    out = []
    for (ticker, side), d in seen.items():
        v = d["verification"]
        out.append({
            "ticker": ticker, "family": "KXNBAREB", "game": d.get("game"),
            "player": d.get("player"), "player_id": None,
            "strike": d.get("strike"), "side": side,
            "decision_ts": d.get("ts"),
            "verified_ask": v.get("verified_ask"),
            "fee_per_contract": d.get("fee_per_contract"),
            "stat_name": "rebounds", "pop_tag": "",
        })
    return out


def family_fires(date: str) -> list[dict]:
    """Family shadow rows with reason == FIRE (they carry no
    verification dict; the spec takes them on FIRE alone)."""
    seen: dict[tuple[str, str], dict] = {}
    with open(FAMILY) as f:
        for line in f:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("date") != date or d.get("reason") != "FIRE":
                continue
            seen[(d["ticker"], d["side"])] = d
    out = []
    for (ticker, side), d in seen.items():
        fam = d.get("family")
        out.append({
            "ticker": ticker, "family": fam, "game": d.get("game"),
            "player": d.get("player"), "player_id": None,
            "strike": d.get("strike"), "side": side,
            "decision_ts": d.get("ts"),
            "verified_ask": d.get("ask_side"),
            "fee_per_contract": d.get("fee_per_contract"),
            "stat_name": "steals" if fam == "KXNBASTL" else "blocks",
            "pop_tag": "",
        })
    return out


def nhl_fires(date: str) -> list[dict]:
    """NHL goals fires: any *_fire_hard / *_fire_soft / *_fire_unmatched
    flag set on a side (the unmatched arm is the fire population the
    shadow's own summaries grade: 1 / 3 / 10 / 3 for Nov 30 - Dec 4)."""
    path = NHL_BANK / f"{date}.jsonl"
    if not path.exists():
        return []
    out = []
    with open(path) as f:
        for line in f:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            for side in ("yes", "no"):
                if any(d.get(f"{side}_fire_{k}")
                       for k in ("hard", "soft", "unmatched")):
                    out.append({
                        "ticker": d["ticker"], "family": "KXNHLGOAL",
                        "game": d.get("game_code"),
                        "player": d.get("player"),
                        "player_id": d.get("player_id"),
                        "strike": d.get("strike"), "side": side,
                        "decision_ts": d.get("ts"),
                        "verified_ask": d.get(f"{side}_ask"),
                        "fee_per_contract": d.get(f"{side}_fee_per"),
                        "stat_name": "goals", "pop_tag": "",
                    })
    return out


def audit_crosscheck_count(date: str) -> int:
    """VERIFIED unique (ticker, side) in verification_audit.jsonl for
    the date (cross-check only; the bank's desk population is the
    shadow file's)."""
    seen = set()
    if not AUDIT.exists():
        return 0
    with open(AUDIT) as f:
        for line in f:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("outcome") == "VERIFIED" and d.get("date") == date:
                seen.add((d["ticker"], d["side"]))
    return len(seen)


# ------------------------------------------------------------- NBA: logs
class Sportsleader:
    """Frozen game-logs parquet; covers slates through 2026-12-01."""

    def __init__(self):
        import pandas as pd
        df = pd.read_parquet(
            SPORTSLEADER,
            columns=["game_date", "player_name", "team_abbr",
                     "did_not_play", "rebounds", "steals", "blocks"])
        df["game_date"] = df["game_date"].astype(str).str[:10]
        self.max_date = df["game_date"].max()
        self.by_day: dict[str, dict[tuple[str, str], dict]] = {}
        for r in df.itertuples(index=False):
            self.by_day.setdefault(r.game_date, {})[
                (norm_name(r.player_name), str(r.team_abbr).upper())] = {
                    "rebounds": r.rebounds, "steals": r.steals,
                    "blocks": r.blocks,
                    "did_not_play": bool(r.did_not_play is True),
                }

    def covers(self, date: str) -> bool:
        return date <= self.max_date and date in self.by_day

    # Kalshi codes Washington WAS; the logs use WSH (observed in the
    # banked file). Only observed alias; add more only on evidence.
    ALIASES = {"WAS": "WSH"}

    def lookup(self, date: str, player: str, team: str | None):
        day = self.by_day.get(date)
        if not day or team is None:
            return None
        hit = day.get((norm_name(player), team.upper()))
        if hit is None and team.upper() in self.ALIASES:
            hit = day.get((norm_name(player), self.ALIASES[team.upper()]))
        return hit


# ----------------------------------------------------------- NBA: master
class NbaMaster:
    """The GCS-refreshed box-score master + games master. Games are
    looked up on the slate date and slate date + 1 (the measured
    provider date convention: evening tips carry game day + 1)."""

    def __init__(self):
        self.games: dict[tuple[str, str, str], dict] = {}
        self.max_date = ""
        with open(GAMES_MASTER, newline="") as f:
            for r in csv.DictReader(f):
                self.games[(r["date"], r["away_abbr"], r["home_abbr"])] = r
                self.max_date = max(self.max_date, r["date"])
        self._player_rows: dict[str, list[dict]] = {}

    def find_games(self, date: str, game_code: str) -> list[dict]:
        nxt = (datetime.fromisoformat(date) + timedelta(days=1)).date()
        found, seen_ids = [], set()
        for a, h in split_game_code(game_code):
            for pd_ in (date, nxt.isoformat()):
                g = self.games.get((pd_, to_master(a), to_master(h)))
                if g and g["game_id"] not in seen_ids:
                    seen_ids.add(g["game_id"])
                    found.append(g)
        return found

    def player_rows(self, game_ids: set[str]) -> dict[str, list[dict]]:
        missing = game_ids - set(self._player_rows)
        if missing:
            with open(NBA_MASTER, newline="") as f:
                for r in csv.DictReader(f):
                    if r["game_id"] in missing:
                        self._player_rows.setdefault(
                            r["game_id"], []).append(r)
            for gid in missing:
                self._player_rows.setdefault(gid, [])
        return self._player_rows


# ------------------------------------------------------------------ NHL
class SkaterMaster:
    def __init__(self):
        self.max_date = ""
        self._by_day: dict[str, list[dict]] = {}

    def day_rows(self, date: str) -> list[dict]:
        if date not in self._by_day:
            rows = []
            with open(SKATER_MASTER, newline="") as f:
                for r in csv.DictReader(f):
                    self.max_date = max(self.max_date, r["date"])
                    if r["date"] == date:
                        rows.append(r)
            self._by_day[date] = rows
        return self._by_day[date]


# ------------------------------------------------------------- resolving
def dnp_row(fire: dict, source: str, note: str) -> dict:
    return {"actual_stat": None, "did_not_play": True,
            "outcome": "UNRESOLVED",
            "unresolved_reason": "DID_NOT_PLAY_UNVERIFIED",
            "resolver_source": source, "settlement_ts_utc": None,
            "notes": note}


def unresolved(fire: dict, reason: str, source: str,
               note: str | None = None) -> dict:
    return {"actual_stat": None, "did_not_play": False,
            "outcome": "UNRESOLVED", "unresolved_reason": reason,
            "resolver_source": source, "settlement_ts_utc": None,
            "notes": note}


def resolved(fire: dict, actual: float, source: str,
             note: str | None = None) -> dict:
    return {"actual_stat": float(actual), "did_not_play": False,
            "outcome": settle(float(actual), float(fire["strike"]),
                              fire["side"]),
            "unresolved_reason": None, "resolver_source": source,
            "settlement_ts_utc": None, "notes": note}


def resolve_nba(fire: dict, date: str, logs: Sportsleader | None,
                master: NbaMaster | None,
                sources: tuple[str, ...]) -> dict:
    team = team_from_ticker(fire["ticker"], fire["game"] or "")
    if "sportsleader" in sources and logs is not None and logs.covers(date):
        row = logs.lookup(date, fire["player"], team)
        if row is not None:
            src = SPORTSLEADER.name
            if row["did_not_play"]:
                return dnp_row(fire, src,
                               "sportsleader did_not_play row; Kalshi "
                               "settles DNP at an exchange-set fair "
                               "price, unobservable from box scores")
            val = row[fire["stat_name"]]
            if val is not None and val == val:  # not NaN
                return resolved(fire, float(val), src)
            return unresolved(fire, "PLAYER_NOT_IN_GAME", src,
                              "log row carries no stat value")
    if "master" in sources and master is not None:
        games = master.find_games(date, fire["game"] or "")
        if not games:
            nxt = (datetime.fromisoformat(date)
                   + timedelta(days=1)).date().isoformat()
            if master.max_date < nxt:
                return unresolved(fire, "SOURCE_STALE", NBA_MASTER.name,
                                  f"games master max date "
                                  f"{master.max_date} < provider date "
                                  f"{nxt}; game not yet banked")
            return unresolved(fire, "GAME_NOT_IN_SOURCE",
                              NBA_MASTER.name)
        rows_by_game = master.player_rows({g["game_id"] for g in games})
        pname = norm_name(fire["player"])
        team_master = to_master(team) if team else None
        matches = []
        for g in games:
            for r in rows_by_game.get(g["game_id"], []):
                if norm_name(r["name"]) != pname:
                    continue
                if team_master and r["team_abbr"] != team_master:
                    continue
                matches.append((g, r))
        if not matches:
            return unresolved(fire, "PLAYER_NOT_IN_GAME",
                              NBA_MASTER.name)
        player_ids = {r["player_id"] for _, r in matches}
        if len(matches) > 1 and len(player_ids) > 1:
            return unresolved(fire, "AMBIGUOUS_MATCH", NBA_MASTER.name,
                              "name matches two players for this game")
        game_ids = {g["game_id"] for g, _ in matches}
        if len(game_ids) > 1:
            vals = {r[fire["stat_name"]] for _, r in matches}
            if len(vals) > 1:
                return unresolved(
                    fire, "AMBIGUOUS_MATCH", NBA_MASTER.name,
                    "same matchup banked on both provider dates with "
                    "different stats; cannot assign the game")
        g, r = matches[0]
        note = None
        if g["date"] != date:
            note = (f"provider date convention: game banked on "
                    f"{g['date']} for slate {date}")
        if str(r["played"]).lower() != "true":
            return dnp_row(fire, NBA_MASTER.name,
                           "master row played=False; Kalshi settles "
                           "DNP at an exchange-set fair price, "
                           "unobservable from box scores")
        val = r[fire["stat_name"]]
        if val in (None, ""):
            return unresolved(fire, "PLAYER_NOT_IN_GAME",
                              NBA_MASTER.name, "row carries no stat")
        return resolved(fire, float(val), NBA_MASTER.name, note)
    return unresolved(fire, "GAME_NOT_IN_SOURCE", "none",
                      "no source available for this date in this run")


def resolve_nhl(fire: dict, date: str, skaters: SkaterMaster) -> dict:
    rows = skaters.day_rows(date)
    if not rows:
        if skaters.max_date and skaters.max_date < date:
            return unresolved(fire, "SOURCE_STALE", SKATER_MASTER.name,
                              f"skater master max date "
                              f"{skaters.max_date}; slate not yet banked")
        return unresolved(fire, "GAME_NOT_IN_SOURCE", SKATER_MASTER.name)
    match = None
    if fire.get("player_id") is not None:
        cands = [r for r in rows
                 if str(r["player_id"]) == str(fire["player_id"])]
        if len(cands) == 1:
            match = cands[0]
        elif len(cands) > 1:
            return unresolved(fire, "AMBIGUOUS_MATCH",
                              SKATER_MASTER.name,
                              "player_id matches multiple rows")
    if match is None:
        cands = [r for r in rows
                 if norm_name(r["name"]) == norm_name(fire["player"])]
        if len(cands) == 1:
            match = cands[0]
        elif len(cands) > 1:
            return unresolved(fire, "AMBIGUOUS_MATCH",
                              SKATER_MASTER.name,
                              "name matches multiple rows on the date")
    if match is None:
        return unresolved(fire, "PLAYER_NOT_IN_GAME", SKATER_MASTER.name)
    if str(match["played"]).lower() != "true":
        return dnp_row(fire, SKATER_MASTER.name,
                       "master row played=False; Kalshi settles DNP "
                       "at an exchange-set fair price, unobservable "
                       "from box scores")
    return resolved(fire, float(match["goals"]), SKATER_MASTER.name)


# ------------------------------------------------------------------ bank
def pop_tag_of(row: dict) -> str:
    for part in (row.get("notes") or "").split(";"):
        part = part.strip()
        if part.startswith("seed_population="):
            return part.split("=", 1)[1]
    return row.get("pop_tag", "") or ""


def bank_key(row: dict) -> tuple[str, str, str]:
    return (row["ticker"], row["side"], pop_tag_of(row))


def load_bank_date(date: str) -> list[dict]:
    path = BANK / date / "settlements.jsonl"
    if not path.exists():
        return []
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def latest_states(rows: list[dict]) -> dict[tuple[str, str, str], dict]:
    latest: dict[tuple[str, str, str], dict] = {}
    for r in rows:
        latest[bank_key(r)] = r
    return latest


def append_bank_rows(date: str, new_rows: list[dict]) -> None:
    if not new_rows:
        return
    day_dir = BANK / date
    day_dir.mkdir(parents=True, exist_ok=True)
    with open(day_dir / "settlements.jsonl", "a") as f:
        for r in new_rows:
            f.write(json.dumps(r) + "\n")


def rebuild_index() -> int:
    all_rows = []
    if BANK.exists():
        for day_dir in sorted(BANK.iterdir()):
            if not day_dir.is_dir():
                continue
            rows = load_bank_date(day_dir.name)
            for r in latest_states(rows).values():
                all_rows.append(r)
    all_rows.sort(key=lambda r: (r["date"], r["ticker"], r["side"]))
    with open(BANK / "index.jsonl", "w") as f:
        for r in all_rows:
            f.write(json.dumps(r) + "\n")
    return len(all_rows)


def make_bank_row(fire: dict, date: str, res: dict) -> dict:
    notes = res.get("notes")
    if fire.get("pop_tag"):
        tag = f"seed_population={fire['pop_tag']}"
        notes = f"{tag}; {notes}" if notes else tag
    return {
        "date": date, "ticker": fire["ticker"],
        "family": fire["family"], "game": fire["game"],
        "player": fire["player"], "player_id": fire.get("player_id"),
        "strike": fire["strike"], "side": fire["side"],
        "decision_ts": fire.get("decision_ts"),
        "verified_ask": fire.get("verified_ask"),
        "fee_per_contract": fire.get("fee_per_contract"),
        "stat_name": fire["stat_name"],
        "actual_stat": res["actual_stat"],
        "did_not_play": res["did_not_play"],
        "outcome": res["outcome"], "settled_price": None,
        "resolver_source": res["resolver_source"],
        "settlement_ts_utc": res["settlement_ts_utc"],
        "resolved_ts_utc": now_iso(),
        "unresolved_reason": res["unresolved_reason"],
        "notes": notes,
    }


def resolve_date(date: str, families: tuple[str, ...] = ("desk", "family",
                                                        "nhl"),
                 sources: tuple[str, ...] = ("sportsleader", "master",
                                             "nhl"),
                 refresh: bool = False,
                 logs: Sportsleader | None = None,
                 master: NbaMaster | None = None,
                 skaters: SkaterMaster | None = None) -> dict:
    """Resolve one slate date into the bank. Returns a run summary."""
    if refresh:
        subprocess.run(["bash", str(REFRESH_SH)], check=True,
                       capture_output=True, text=True)
    fires: list[dict] = []
    if "desk" in families:
        fires += desk_fires(date)
    if "family" in families:
        fires += family_fires(date)
    if "nhl" in families:
        fires += nhl_fires(date)

    existing_rows = load_bank_date(date)
    latest = latest_states(existing_rows)
    earliest_unresolved: dict[tuple[str, str, str], str] = {}
    for r in existing_rows:
        if r["outcome"] == "UNRESOLVED":
            k = bank_key(r)
            if k not in earliest_unresolved:
                earliest_unresolved[k] = r["resolved_ts_utc"]

    need_logs = (logs is None and "sportsleader" in sources
                 and any(f["family"] != "KXNHLGOAL" for f in fires))
    if need_logs:
        logs = Sportsleader()
    need_master = (master is None and "master" in sources
                   and any(f["family"] != "KXNHLGOAL" for f in fires))
    if need_master:
        master = NbaMaster()
    need_skaters = (skaters is None and "nhl" in sources
                    and any(f["family"] == "KXNHLGOAL" for f in fires))
    if need_skaters:
        skaters = SkaterMaster()

    today = datetime.now(timezone.utc).date().isoformat()
    new_rows, counts = [], {"fires": len(fires), "appended": 0,
                            "already_resolved": 0, "resolved": 0,
                            "unresolved": 0, "frozen": 0, "skipped": 0}
    for fire in fires:
        key = (fire["ticker"], fire["side"], fire.get("pop_tag", ""))
        cur = latest.get(key)
        if cur is not None and cur["outcome"] in RESOLVED_STATES:
            counts["already_resolved"] += 1
            continue
        if cur is not None and cur["outcome"] == "UNRESOLVED":
            first = earliest_unresolved.get(key, cur["resolved_ts_utc"])
            age = (datetime.now(timezone.utc)
                   - datetime.fromisoformat(first)).days
            if age > 7:
                counts["frozen"] += 1
                continue
        if fire["family"] == "KXNHLGOAL":
            res = resolve_nhl(fire, date, skaters)
        else:
            res = resolve_nba(fire, date, logs, master, sources)
        row = make_bank_row(fire, date, res)
        if cur is not None and cur["outcome"] == "UNRESOLVED":
            same = (cur["outcome"] == row["outcome"]
                    and cur["unresolved_reason"]
                    == row["unresolved_reason"]
                    and cur["actual_stat"] == row["actual_stat"])
            if same and cur["resolved_ts_utc"][:10] == today:
                counts["skipped"] += 1
                continue
        new_rows.append(row)
        latest[key] = row
        counts["appended"] += 1
        if row["outcome"] == "UNRESOLVED":
            counts["unresolved"] += 1
        else:
            counts["resolved"] += 1
    append_bank_rows(date, new_rows)
    counts["audit_verified_crosscheck"] = audit_crosscheck_count(date)
    counts["index_rows"] = rebuild_index()
    return counts


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--date", required=True)
    ap.add_argument("--families", default="desk,family,nhl",
                    help="comma list subset of desk,family,nhl")
    ap.add_argument("--sources", default="sportsleader,master,nhl",
                    help="comma list subset of sportsleader,master,nhl")
    ap.add_argument("--no-refresh", action="store_true",
                    help="do not run refresh_boxscores.sh first")
    ap.add_argument("--pass1", action="store_true",
                    help="backfill pass 1: banked data only (no "
                         "refresh, no NBA master)")
    args = ap.parse_args()
    families = tuple(s.strip() for s in args.families.split(",") if s.strip())
    sources = tuple(s.strip() for s in args.sources.split(",") if s.strip())
    refresh = not args.no_refresh and not args.pass1
    if args.pass1:
        sources = tuple(s for s in sources if s != "master")
    summary = resolve_date(args.date, families=families, sources=sources,
                           refresh=refresh)
    print(json.dumps({"date": args.date, **summary}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
