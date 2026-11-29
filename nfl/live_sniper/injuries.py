"""Injury handling for the live NFL sniper (MAK-05, Luc Nov 29: "We do
need to be careful with injuries."). Three binding pieces:

1. PREGAME: the preview is built on the confirmed active roster, not
   the nominal depth chart. Availability comes from the MOD-05 injury
   archiver's parsed captures (league reports + T-85m core rosters
   whose didNotPlay flags are the official inactive list). A ruled-out
   starting QB edits the preview's team strength before kickoff; QB
   identity is a first-class preview input.

2. IN-GAME, SUPPRESSION FIRST: a suspected injury FREEZES firing in
   that game until it resolves (InjuryGuard). The dangerous direction
   is our own fair going stale: if Kalshi reprices on injury news our
   state has not absorbed, the detector must not read Kalshi's correct
   new price as a deviation. No firing on unconfirmed injury
   information, in either direction.

3. CONFIRMED EXIT = PREVIEW EDIT, THEN RESUME: when an exit is
   confirmed (backup takes a snap / player ruled out), the preview's
   team-strength components are edited by a measured position delta
   and only then does firing resume. A return restores the prior
   preview value.

Measured deltas (artifacts/injury_deltas.json, fit from banked
nflverse PBP 2021-2025 by measure_deltas()):
  QB   : primary-vs-backup passer EPA/play gap on pass plays, applied
         to team off_epa scaled by the team's pass rate.
  RB1 / WR1 : pooled with/without team-game offensive EPA/play for the
         team-season's top rusher / top receiver (absence games vs
         played games), applied to off_epa when that player is a
         confirmed inactive. Smaller than QB by measurement, and only
         applied to the identified top player, never to depth pieces.
All other positions: logged as inactive starters, no numeric delta in
v1 (documented limit, not a silent zero in reports: the preview lists
them under unpriced_inactives).

DEFENSE ONLY (Luc, Nov 29: "It's usually priced in."): in v1 an injury
repricing NEVER triggers a snipe, not even a confirmed QB exit. The
working assumption is the market has moved on injury news before our
feed prints it. Injury events therefore appear in this module only as
freeze / preview-edit signals; the detector's trigger whitelist
excludes them (INJURY_TRIGGER_ENABLED = False). Gate A scores the
assumption on tonight's tape (already-repriced share + any stale
window surviving to T_feed+2.5s at real depth); a surviving exception
is evidence to bring back to Luc, and until then the Dec 6/13 shadow
also fires nothing on injuries.
"""
from __future__ import annotations

import glob
import json
import os
import numpy as np
import pandas as pd

INJURY_TRIGGER_ENABLED = False  # Luc, Nov 29 2026: defense only in v1.

ARCHIVER_PARSED = "/home/hatch/workspace/beezy/nfl-injury-archiver/parsed"
PBP_DIR = "/home/hatch/workspace/beezy/modeling-build1-cache/NFL/nflverse/pbp"
PS_DIR = "/home/hatch/workspace/beezy/modeling-build1-cache/NFL/nflverse/player_stats"
OUT_STATUSES = {"Out", "Injured Reserve", "Doubtful"}
ESPN_TO_NFLVERSE = {"WSH": "WAS", "JAX": "JAC"}
# League-report rows carry full team names (team_abbr is empty there).
TEAM_FULLNAME = {
    "ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons",
    "BAL": "Baltimore Ravens", "BUF": "Buffalo Bills",
    "CAR": "Carolina Panthers", "CHI": "Chicago Bears",
    "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns",
    "DAL": "Dallas Cowboys", "DEN": "Denver Broncos",
    "DET": "Detroit Lions", "GB": "Green Bay Packers",
    "HOU": "Houston Texans", "IND": "Indianapolis Colts",
    "JAC": "Jacksonville Jaguars", "JAX": "Jacksonville Jaguars",
    "KC": "Kansas City Chiefs", "LV": "Las Vegas Raiders",
    "LAC": "Los Angeles Chargers", "LAR": "Los Angeles Rams",
    "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings",
    "NE": "New England Patriots", "NO": "New Orleans Saints",
    "NYG": "New York Giants", "NYJ": "New York Jets",
    "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers",
    "SF": "San Francisco 49ers", "SEA": "Seattle Seahawks",
    "TB": "Tampa Bay Buccaneers", "TEN": "Tennessee Titans",
    "WAS": "Washington Commanders",
}
_SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


def surname(name: str) -> str:
    """Last name with generational suffixes stripped ('Davis III' -> 'davis')."""
    toks = [t.strip(".,").lower() for t in str(name).split() if t.strip(".,")]
    while toks and toks[-1] in _SUFFIXES:
        toks.pop()
    return toks[-1] if toks else ""


# ---------------- measured deltas ----------------

def measure_deltas(seasons=(2021, 2022, 2023, 2024, 2025)) -> dict:
    """Fit position deltas from banked data. Returns a JSON-safe dict."""
    cols = ["season", "game_id", "posteam", "defteam", "play_type", "epa",
            "passer_player_id", "rusher_player_id", "receiver_player_id"]
    frames = [pd.read_parquet(f"{PBP_DIR}/pbp_{s}.parquet", columns=cols)
              for s in seasons]
    pbp = pd.concat(frames, ignore_index=True)
    scr = pbp[pbp["play_type"].isin(["pass", "run"]) & pbp["epa"].notna()]

    # --- QB: primary vs backup passer EPA on pass plays ---
    pp = pbp[(pbp["play_type"] == "pass") & pbp["epa"].notna()
             & pbp["passer_player_id"].notna()]
    cnt = (pp.groupby(["season", "posteam", "passer_player_id"], as_index=False)
             .size().rename(columns={"size": "att"}))
    primary = (cnt.sort_values("att", ascending=False)
                  .drop_duplicates(["season", "posteam"])
                  .rename(columns={"passer_player_id": "primary_qb"})
                  [["season", "posteam", "primary_qb"]])
    pp = pp.merge(primary, on=["season", "posteam"], how="left")
    pp["is_primary"] = (pp["passer_player_id"] == pp["primary_qb"]).astype(int)
    team_seasons = []
    for (season, team), g in pp.groupby(["season", "posteam"]):
        b = g[g["is_primary"] == 0]
        if len(b) >= 40:
            team_seasons.append({
                "season": season, "team": team, "n_backup_att": len(b),
                "epa_primary": float(g[g["is_primary"] == 1]["epa"].mean()),
                "epa_backup": float(b["epa"].mean())})
    ts = pd.DataFrame(team_seasons)
    qb_gap = float(np.average(ts["epa_primary"] - ts["epa_backup"],
                              weights=ts["n_backup_att"]))
    pass_rate = float((scr["play_type"] == "pass").mean())

    # --- RB1 / WR1 with/without team-game offensive EPA ---
    def absence_delta(kind: str) -> dict:
        stat_frames = []
        for s in seasons:
            ps = pd.read_parquet(
                f"{PS_DIR}/player_stats_{s}.parquet",
                columns=["player_id", "player_display_name", "position",
                         "team", "season", "week", "carries",
                         "targets"])
            stat_frames.append(ps)
        ps = pd.concat(stat_frames, ignore_index=True)
        vol = "carries" if kind == "RB" else "targets"
        ps = ps[ps["position"] == kind]
        top = (ps.groupby(["season", "team", "player_id"], as_index=False)[vol]
                 .sum().sort_values(vol, ascending=False)
                 .drop_duplicates(["season", "team"])
                 .rename(columns={"player_id": "top_id"}))
        played = ps.merge(top, on=["season", "team"], how="inner")
        played = played[played["player_id"] == played["top_id"]]
        played_games = set(zip(played["season"], played["team"], played["week"]))
        tg = (scr.groupby(["season", "game_id", "posteam"], as_index=False)
                 .agg(off_epa=("epa", "mean")))
        meta = []
        for s in seasons:
            m = pd.read_parquet(f"{PBP_DIR}/pbp_{s}.parquet",
                                columns=["game_id", "season", "week"])
            meta.append(m.drop_duplicates("game_id"))
        meta = pd.concat(meta, ignore_index=True)
        tg = tg.merge(meta, on=["game_id", "season"], how="left")
        top_map = {(r.season, r.team) for r in top.itertuples()}
        rows = []
        for r in tg.itertuples():
            if (r.season, r.posteam) not in top_map:
                continue
            rows.append({"season": r.season, "team": r.posteam,
                         "present": (r.season, r.posteam, r.week) in played_games,
                         "off_epa": r.off_epa})
        d = pd.DataFrame(rows)
        means = d.groupby(["season", "team", "present"])["off_epa"].mean().unstack()
        counts = d.groupby(["season", "team", "present"]).size().unstack(fill_value=0)
        if True not in means.columns or False not in means.columns:
            return {"delta_off_epa": None, "n_team_seasons": 0}
        ok = (counts[False] >= 3) & means[True].notna() & means[False].notna()
        diffs = (means[True] - means[False])[ok]
        if len(diffs) == 0:
            return {"delta_off_epa": None, "n_team_seasons": 0}
        return {"delta_off_epa": round(float(diffs.mean()), 4),
                "n_team_seasons": int(len(diffs))}

    return {
        "qb_pass_epa_gap_primary_minus_backup": round(qb_gap, 4),
        "qb_n_team_seasons_with_backup_sample": int(len(ts)),
        "league_pass_rate_scrimmage": round(pass_rate, 4),
        "qb_off_epa_delta_starter_out": round(qb_gap * pass_rate, 4),
        "rb1_absence": absence_delta("RB"),
        "wr1_absence": absence_delta("WR"),
        "fit_seasons": list(seasons),
        "note": ("QB delta applied to off_epa when the listed starting QB is a "
                 "confirmed inactive. RB1/WR1 deltas applied only when the "
                 "identified team-season top rusher/receiver is a confirmed "
                 "inactive. All other positions: no numeric delta in v1."),
    }


# ---------------- archiver availability ----------------

def _latest_capture_files(date_str: str, kind: str) -> list[str]:
    return sorted(glob.glob(f"{ARCHIVER_PARSED}/{date_str}/rows_{kind}_*.jsonl"))


def load_availability(date_str: str) -> pd.DataFrame:
    """All parsed archiver rows for a date (latest capture per source file
    family wins by captured_at_utc)."""
    frames = []
    for kind in ("core_roster", "league_injuries", "game_summary"):
        files = _latest_capture_files(date_str, kind)
        by_key: dict[str, str] = {}
        for f in files:
            # file family key: strip the trailing timestamp chunk
            key = f.rsplit("_", 1)[0]
            by_key[key] = f  # sorted glob -> last is latest capture
        for f in by_key.values():
            frames.append(pd.read_json(f, lines=True))
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def confirmed_inactives(avail: pd.DataFrame, event_id: str) -> pd.DataFrame:
    """Official inactive list for one game from the T-85m core roster."""
    if avail.empty:
        return avail
    cr = avail[(avail["kind"] == "core_roster")
               & (avail["event_id"].astype(str) == str(event_id))]
    return cr[cr["status"] == "Inactive (didNotPlay)"]


def report_outs(avail: pd.DataFrame, team_abbr: str) -> pd.DataFrame:
    """League-report ruled-out players for a team (latest league capture).
    League rows key teams by full name, not abbreviation."""
    if avail.empty:
        return avail
    li = avail[avail["kind"] == "league_injuries"]
    if li.empty:
        return li
    latest = li["captured_at_utc"].max()
    li = li[li["captured_at_utc"] == latest]
    full = TEAM_FULLNAME.get(team_abbr)
    if full is None:
        return li.iloc[0:0]
    return li[(li["team"] == full) & (li["status"].isin(OUT_STATUSES))]


def qb_ruled_out(avail: pd.DataFrame, event_id: str, team_abbr: str,
                 starting_qb_name: str | None, roster_valid: bool = True) -> bool:
    """True when the listed starting QB is a confirmed inactive for the
    game (core roster didNotPlay at T-85m) or Out on the league report.

    Roster rows carry last names only; league rows carry full names.
    Matching is surname + first initial, which separates same-surname
    players (Justin vs Khalil Herbert).

    roster_valid must be False when the core-roster capture is not a
    genuine T-85m capture for this game: pre-T-85 roster pulls show
    partial didNotPlay sets (already-ruled-out players only, plus
    stale flags) and produced false QB-out flags in testing (Darnold,
    Uiagalelei, both Active on the report). The league-report path is
    valid at any pregame time."""
    if not starting_qb_name:
        return False
    last = surname(starting_qb_name)
    first_initial = starting_qb_name.strip()[0].lower()
    team = ESPN_TO_NFLVERSE.get(team_abbr, team_abbr)
    ina = confirmed_inactives(avail, str(event_id)) if roster_valid \
        else pd.DataFrame()
    if not ina.empty:
        hit = ina[(ina["team_abbr"] == team)
                  & (ina["player"].map(surname) == last)]
        if len(hit):
            return True
    outs = report_outs(avail, team_abbr)
    if not outs.empty:
        hit = outs[(outs["player"].map(surname) == last)
                   & (outs["player"].str.lower().str[0] == first_initial)]
        if len(hit):
            return True
    return False


# ---------------- in-game guard ----------------

class InjuryGuard:
    """Per-game injury state machine. Suppression first: any suspected
    injury freezes firing in that game until the suspicion resolves.

    States per game: NORMAL -> FROZEN (on suspect) -> NORMAL (on clear,
    or on confirmed exit AFTER the caller applies the preview edit and
    calls resume_after_edit). Confirmed exits are recorded so grading
    can tag injury-adjacent triggers as their own class.
    """

    def __init__(self):
        self.state: dict[str, str] = {}
        self.suspects: dict[str, dict] = {}
        self.exits: dict[str, list] = {}
        self.freeze_windows: dict[str, list] = {}

    def firing_allowed(self, game: str) -> bool:
        return self.state.get(game, "NORMAL") == "NORMAL"

    def on_suspected(self, game: str, player: str, t: float, source: str):
        if self.state.get(game) != "FROZEN":
            self.state[game] = "FROZEN"
            self.freeze_windows.setdefault(game, []).append({"from": t, "to": None})
        self.suspects[game] = {"player": player, "t": t, "source": source}

    def on_cleared(self, game: str, t: float):
        """Suspicion resolved with no exit (player returned / false alarm)."""
        self._unfreeze(game, t)
        self.suspects.pop(game, None)

    def on_confirmed_exit(self, game: str, player: str, t: float,
                          position: str, delta_off_epa: float):
        """Record the exit. The caller must apply the preview edit with
        this delta and then call resume_after_edit(); firing stays
        frozen until then."""
        self.exits.setdefault(game, []).append(
            {"player": player, "position": position, "t": t,
             "delta_off_epa": delta_off_epa, "returned": False})

    def resume_after_edit(self, game: str, t: float):
        self._unfreeze(game, t)
        self.suspects.pop(game, None)

    def on_returned(self, game: str, player: str, t: float):
        """Player back in: caller restores the prior preview value, then
        resumes via resume_after_edit()."""
        for ex in self.exits.get(game, []):
            if ex["player"] == player and not ex["returned"]:
                ex["returned"] = True
                ex["returned_t"] = t

    def _unfreeze(self, game: str, t: float):
        self.state[game] = "NORMAL"
        wins = self.freeze_windows.get(game, [])
        if wins and wins[-1]["to"] is None:
            wins[-1]["to"] = t

    def is_injury_adjacent(self, game: str, t: float, pad_s: float = 120.0) -> bool:
        """Grading tag: a trigger at time t is injury-adjacent if it
        falls inside a freeze window (padded) or within pad_s after a
        confirmed exit."""
        for w in self.freeze_windows.get(game, []):
            end = w["to"] if w["to"] is not None else float("inf")
            if w["from"] - 0.0 <= t <= end + pad_s:
                return True
        for ex in self.exits.get(game, []):
            if 0 <= t - ex["t"] <= pad_s:
                return True
        return False
