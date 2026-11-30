#!/usr/bin/env python3
"""Core build: stats.nba.com playbyplayv3 (via shufinskiy/nba_data) ->
normalized events + stitched possessions for one season.

Usage: build_core.py <season_label> <split> <csv_reg> <csv_po>
  season_label e.g. 2022-23 ; split train|oos

Outputs (hive-partitioned parquet under data/):
  events/season=<label>/season_type=<t>/data.parquet
  possessions/season=<label>/season_type=<t>/data.parquet
  qc_core.json (appended per run: per-game reconciliation + lineup QC)
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path("/home/hatch/workspace/beezy/live-sniper-signals/nba/data")
TEAM_IDS = set(range(1610612737, 1610612767))

CLOCK_RE = re.compile(r"^PT(?:(\d+(?:\.\d+)?)M)?(?:(\d+(?:\.\d+)?)S)?$")
FT_KN_RE = re.compile(r"(\d+)\s*of\s*(\d+)")
SUB_RE = re.compile(r"SUB:\s*(.+?)\s+FOR\s+", re.IGNORECASE)

FOUL_KIND_MAP = {
    "shooting": "shooting", "personal": "personal", "personal take": "take",
    "technical": "technical", "delay technical": "technical",
    "double technical": "technical",
    "non-unsportsmanlike technical": "technical",
    "excess timeout technical": "technical",
    "flagrant type 1": "flagrant_1", "flagrant type 2": "flagrant_2",
    "offensive": "offensive", "offensive charge": "charge",
    "loose ball": "loose_ball", "clear path": "clear_path",
    "defense 3 second": "defense_3sec", "away from play": "away_from_play",
    "double personal": "double_personal", "inbound": "inbound",
}
# Team fouls toward the penalty (NBA Rule 12-B): offensive fouls,
# charges and double-personal fouls do NOT increment the team counter.
# (Trap catalogue cross-check, SportsModels.Basketball NBA_CONVERSION:
# "Ordinary offensive and double-personal charges do not increment
# team counters.")
TEAM_FOUL_KINDS = {"shooting", "personal", "take",
                   "loose_ball", "clear_path", "flagrant_1", "flagrant_2",
                   "away_from_play", "inbound"}
LIVE_BALL_TO = {"bad pass", "lost ball"}
NICK_TO_TRI = {
    "HAWKS": "ATL", "CELTICS": "BOS", "NETS": "BKN", "HORNETS": "CHA",
    "BULLS": "CHI", "CAVALIERS": "CLE", "MAVERICKS": "DAL", "NUGGETS": "DEN",
    "PISTONS": "DET", "WARRIORS": "GSW", "ROCKETS": "HOU", "PACERS": "IND",
    "CLIPPERS": "LAC", "LAKERS": "LAL", "GRIZZLIES": "MEM", "HEAT": "MIA",
    "BUCKS": "MIL", "TIMBERWOLVES": "MIN", "PELICANS": "NOP", "KNICKS": "NYK",
    "THUNDER": "OKC", "MAGIC": "ORL", "76ERS": "PHI", "SUNS": "PHX",
    "TRAIL BLAZERS": "POR", "KINGS": "SAC", "SPURS": "SAS", "RAPTORS": "TOR",
    "JAZZ": "UTA", "WIZARDS": "WAS",
}


def parse_clock(s):
    if not isinstance(s, str):
        return np.nan
    m = CLOCK_RE.match(s.strip())
    if not m:
        return np.nan
    mins = float(m.group(1)) if m.group(1) else 0.0
    secs = float(m.group(2)) if m.group(2) else 0.0
    return mins * 60.0 + secs


def period_len(period):
    return 720.0 if period <= 4 else 300.0


def abs_seconds(period, clock):
    off = 0.0
    for p in range(1, int(period)):
        off += period_len(p)
    return off + (period_len(period) - clock)


# ---------------------------------------------------------------- events
def normalize(raw: pd.DataFrame, season: str, season_type: str, split: str) -> pd.DataFrame:
    df = raw.copy()
    df["actionType"] = df["actionType"].astype(str).str.strip()
    df["subType"] = df["subType"].astype(str).str.strip()
    df.loc[df["subType"] == "nan", "subType"] = ""
    df["clock_seconds"] = df["clock"].map(parse_clock)
    df = df.sort_values(["gameId", "actionNumber", "actionId"],
                        kind="mergesort").reset_index(drop=True)

    out = pd.DataFrame()
    out["game_id"] = df["gameId"].astype(np.int64)
    out["season"] = season
    out["season_type"] = season_type
    out["split"] = split
    out["source"] = "nbastats_v3"
    out["event_seq"] = df.groupby("gameId").cumcount().astype(np.int32)
    out["action_number"] = df["actionNumber"].astype(np.int32)
    out["action_id"] = df["actionId"].astype(np.int32)
    out["period"] = df["period"].astype(np.int8)
    out["clock_seconds"] = df["clock_seconds"].astype(np.float32)
    out["clock_tenths"] = np.rint(df["clock_seconds"] * 10).astype(np.int32)

    team_id = pd.to_numeric(df["teamId"], errors="coerce").fillna(0).astype(np.int64)
    person_id = pd.to_numeric(df["personId"], errors="coerce").fillna(0).astype(np.int64)
    # team rebounds: personId carries the team id and teamId is blank
    is_team_pseudo = person_id.isin(TEAM_IDS) & (team_id == 0)
    team_id = team_id.where(~is_team_pseudo, person_id)
    out["team_id"] = team_id.astype(np.int32)
    out["person_id"] = person_id.where(~is_team_pseudo, 0).astype(np.int32)
    out["team_tricode"] = df["teamTricode"].fillna("").astype(str)
    # Rows with a blank teamId but a present tricode — notably the
    # 2025-26 team-heave rows (teamId 0, personId 0, team named only
    # by the tricode/description): resolve the team from the tricode
    # via the empirical id map, so the attempt is credited to the
    # team (trap T-02/T-18; without this the stitcher's team-0 guard
    # quarantines every heave).
    _tri_to_id = {v: k for k, v in json.loads(
        (Path(__file__).parent / "team_id_map.json").read_text()).items()}
    _missing = (out["team_id"] == 0) & out["team_tricode"].isin(_tri_to_id)
    if _missing.any():
        out.loc[_missing, "team_id"] = out.loc[_missing, "team_tricode"] \
            .map(_tri_to_id).astype(np.int32)
    # Heave rows carry NO teamId and NO tricode at all: the team is
    # named only by the uppercase nickname prefixing the description
    # ("ROCKETS Heave"). One row per the trap catalogue carries the
    # subtype text as its description instead; fall back to the row's
    # location (h/v) mapped through the game's home/away tricodes.
    _hv0 = (df["actionType"] == "Heave") & (out["team_id"] == 0)
    if _hv0.any():
        _nick_upper = {k.upper(): v for k, v in NICK_TO_TRI.items()}

        def _h_tri(d):
            for n, t in _nick_upper.items():
                if str(d).startswith(n):
                    return t
            return ""
        _tris = df.loc[_hv0, "description"].fillna("").map(_h_tri)
        if (_tris == "").any():
            _has = df["teamTricode"].fillna("") != ""
            _home_tri = df[_has & (df["location"] == "h")] \
                .groupby("gameId")["teamTricode"].first()
            _away_tri = df[_has & (df["location"] == "v")] \
                .groupby("gameId")["teamTricode"].first()
            _idx = out.index[_hv0]
            _fb = pd.Series(
                [_home_tri.get(g) if l == "h" else _away_tri.get(g)
                 for g, l in zip(df.loc[_idx, "gameId"],
                                 df.loc[_idx, "location"])],
                index=_tris.index).fillna("")
            _tris = _tris.where(_tris != "", _fb)
        out.loc[_hv0, "team_tricode"] = _tris.values
        out.loc[_hv0, "team_id"] = _tris.map(_tri_to_id) \
            .fillna(0).astype(np.int32).values
    out["player_name"] = df["playerName"].fillna("").astype(str)
    out["description"] = df["description"].fillna("").astype(str)

    at = df["actionType"]
    st = df["subType"]
    desc = out["description"]
    et = pd.Series("OTHER", index=df.index, dtype=object)
    is_annot = pd.Series(False, index=df.index)

    et[at == "Made Shot"] = "FG_MAKE"
    et[at == "Missed Shot"] = "FG_MISS"
    # Team heaves (trap T-02): actionType "Heave" exists only in the
    # 2025-26 file, subtype "Team Field Goal Attempt", personId 0,
    # shotResult blank, shotValue 0. The feed does not state the
    # outcome; they are typed as missed FG attempts with TEAM credit
    # (person_id stays 0, subtype preserved as the heave marker)
    # because (a) the validator (C-04) requires FG typing — an OTHER
    # bucket silently drops the attempt; (b) points reconciliation
    # proves none of them scored: a made heave would leave the team's
    # stitched points 2-3 short of the final, and across 10,510
    # team-games the max discrepancy is 1 (see verification.json).
    # 2PT vs 3PT is split on the source shotDistance (>=23 ft -> 3PT,
    # missing distance defaults to 3PT: heaves are desperation
    # launches, overwhelmingly from beyond the arc).
    et[at == "Heave"] = "FG_MISS"
    et[at == "Free Throw"] = "FREE_THROW"
    et[at == "Rebound"] = "REBOUND"
    et[at == "Turnover"] = "TURNOVER"
    et[at == "Foul"] = "FOUL"
    et[at == "Timeout"] = "TIMEOUT"
    et[at == "Substitution"] = "SUBSTITUTION"
    et[at == "Jump Ball"] = "JUMP_BALL"
    et[at == "Violation"] = "VIOLATION"
    et[at == "Ejection"] = "EJECTION"
    et[at == "Instant Replay"] = "INSTANT_REPLAY"
    et[at == "period"] = np.where(st[at == "period"] == "start",
                                  "PERIOD_START", "PERIOD_END")
    nan_mask = (at == "nan") | (at == "")
    et[nan_mask & desc.str.contains("BLOCK", na=False)] = "BLOCK"
    et[nan_mask & desc.str.contains("STEAL", na=False)] = "STEAL"
    et[nan_mask & desc.str.contains(r"\(\d+ AST\)", na=False, regex=True)] = "ASSIST"
    is_annot = et.isin(["BLOCK", "STEAL", "ASSIST"])
    out["event_type"] = et.astype(str)
    out["event_subtype"] = st.astype(str)
    out["is_annotation"] = is_annot

    # running score (post-event), forward filled within game
    sh = pd.to_numeric(df["scoreHome"], errors="coerce")
    sa = pd.to_numeric(df["scoreAway"], errors="coerce")
    out["score_home"] = (pd.DataFrame({"g": out["game_id"], "v": sh})
                         .groupby("g")["v"].ffill().fillna(0).astype(np.int32).values)
    out["score_away"] = (pd.DataFrame({"g": out["game_id"], "v": sa})
                         .groupby("g")["v"].ffill().fillna(0).astype(np.int32).values)

    # points scored by this event
    pts = pd.Series(0, index=df.index, dtype=np.int64)
    prev_h = out.groupby("game_id")["score_home"].shift(1).fillna(0)
    prev_a = out.groupby("game_id")["score_away"].shift(1).fillna(0)
    d_h = out["score_home"] - prev_h
    d_a = out["score_away"] - prev_a
    # home team id per game from location column
    loc = df["location"].fillna("").astype(str)
    home_map = {}
    tmp = pd.DataFrame({"g": out["game_id"], "t": out["team_id"], "l": loc})
    for g, grp in tmp[(tmp["l"] == "h") & (tmp["t"] > 0)].groupby("g"):
        home_map[g] = int(grp["t"].iloc[0])
    out["_home_id"] = out["game_id"].map(home_map).fillna(0).astype(np.int32)
    is_home_actor = out["team_id"] == out["_home_id"]
    delta = np.where(is_home_actor, d_h, d_a)
    is3 = desc.str.contains("3PT", na=False)

    mk = out["event_type"] == "FG_MAKE"
    pts_mk = pd.Series(0, index=df.index, dtype=np.int64)
    dvals = pd.Series(delta, index=df.index)
    good = dvals.isin([2, 3])
    pts_mk[mk] = np.where(good[mk], dvals[mk], np.where(is3[mk], 3, 2))
    out["_fg_pts_qc_fallback"] = (mk & ~good).astype(np.int8)
    pts = pts + pts_mk
    out["event_type"] = np.where(mk & (pts_mk == 3), "FG_MAKE_3PT",
                                 np.where(mk, "FG_MAKE_2PT", out["event_type"]))
    ms = out["event_type"] == "FG_MISS"
    out["event_type"] = np.where(ms & is3, "FG_MISS_3PT",
                                 np.where(ms, "FG_MISS_2PT", out["event_type"]))
    hv = at == "Heave"
    if hv.any():
        # shotDistance is a 0 placeholder on heave rows; derive the
        # distance from the legacy shot coordinates instead
        # (tenths of a foot from the hoop center).
        hx = pd.to_numeric(df["xLegacy"], errors="coerce").fillna(0)
        hy = pd.to_numeric(df["yLegacy"], errors="coerce").fillna(0)
        dist = np.sqrt(hx ** 2 + hy ** 2) / 10.0
        out.loc[hv, "event_type"] = np.where(
            dist[hv] >= 23.75, "FG_MISS_3PT", "FG_MISS_2PT")

    ftm = out["event_type"] == "FREE_THROW"
    ft_made = ~desc.str.startswith("MISS")
    pts[ftm & ft_made] = 1
    out["points_scored"] = pts.astype(np.int8)

    # free throw detail
    out["ft_made"] = pd.Series(pd.NA, index=df.index, dtype="boolean")
    out.loc[ftm, "ft_made"] = ft_made[ftm]
    kn = st.str.extract(FT_KN_RE)
    out["ft_k"] = pd.Series(pd.NA, index=df.index, dtype="Int8")
    out["ft_n"] = pd.Series(pd.NA, index=df.index, dtype="Int8")
    out.loc[ftm, "ft_k"] = pd.to_numeric(kn[0][ftm], errors="coerce").astype("Int8")
    out.loc[ftm, "ft_n"] = pd.to_numeric(kn[1][ftm], errors="coerce").astype("Int8")
    ft_kind = pd.Series(pd.NA, index=df.index, dtype=object)
    low = st.str.lower()
    fk = np.where(low.str.contains("technical"), "technical",
                  np.where(low.str.contains("flagrant"), "flagrant",
                           np.where(low.str.contains("clear path"), "clear_path",
                                    "standard")))
    out["ft_kind"] = pd.Series(pd.NA, index=df.index, dtype=object)
    out.loc[ftm, "ft_kind"] = pd.Series(fk, index=df.index)[ftm]
    out.loc[ftm & (out["ft_n"] == 1) & (out["ft_kind"] == "standard"),
            "ft_kind"] = "and1_or_single"

    # foul detail
    out["foul_kind"] = pd.Series(pd.NA, index=df.index, dtype=object)
    fm = out["event_type"] == "FOUL"
    out.loc[fm, "foul_kind"] = low[fm].map(FOUL_KIND_MAP).fillna("other")

    # turnovers
    out["turnover_live_ball"] = pd.Series(pd.NA, index=df.index, dtype="boolean")
    tm = out["event_type"] == "TURNOVER"
    out.loc[tm, "turnover_live_ball"] = low[tm].isin(LIVE_BALL_TO)

    # rebounds: offensive if rebounding team == team of most recent miss
    out["reb_is_team"] = (df["personId"].isin(TEAM_IDS)).values & (out["event_type"] == "REBOUND").values
    out["reb_offensive"] = pd.Series(pd.NA, index=df.index, dtype="boolean")

    # timeouts: team from description nickname
    out["timeout_team_id"] = np.int32(0)
    tri_by_game_team = {}
    tt = pd.DataFrame({"g": out["game_id"], "t": out["team_id"],
                       "tri": out["team_tricode"]})
    for (g, t), grp in tt[tt["t"] > 0].groupby(["g", "t"]):
        tri_by_game_team[(g, t)] = grp["tri"].iloc[0]
    tri_to_id = {}
    for g in out["game_id"].unique():
        ids = [t for (gg, t) in tri_by_game_team if gg == g]
        for t in ids:
            tri_to_id.setdefault(tri_by_game_team[(g, t)], t)
    tom = out["event_type"] == "TIMEOUT"
    to_ids = []
    for d in desc[tom]:
        up = d.upper()
        hit = 0
        for nick, tri in sorted(NICK_TO_TRI.items(), key=lambda kv: -len(kv[0])):
            if up.startswith(nick):
                hit = tri_to_id.get(tri, 0)
                break
        to_ids.append(hit)
    out.loc[tom, "timeout_team_id"] = np.array(to_ids, dtype=np.int32)

    out["sub_in_person_id"] = pd.Series(pd.NA, index=df.index, dtype="Int32")
    out["sub_out_person_id"] = pd.Series(pd.NA, index=df.index, dtype="Int32")
    out.loc[out["event_type"] == "SUBSTITUTION", "sub_out_person_id"] = \
        out.loc[out["event_type"] == "SUBSTITUTION", "person_id"].astype("Int32")

    # Shot-clock turnovers with no team in the source (observed once in
    # four seasons: game 42300303, 2023-24 playoffs, actionNumber 514;
    # validator C-18). The committing team is the one holding the ball,
    # established by the most recent preceding REBOUND in the same game,
    # provided no made FG, attributed turnover, or trip-completing made
    # FT intervenes (any of those changes possession). Resolve team and
    # tricode from that rebound; otherwise leave team 0, where the
    # stitcher's team-0 guard keeps the row out of segmentation.
    sc = out[(out["event_type"] == "TURNOVER") & (out["team_id"] == 0)
             & out["event_subtype"].str.contains("Shot Clock", na=False)]
    for idx in sc.index:
        g = out.at[idx, "game_id"]
        prev = out[(out["game_id"] == g) & (out.index < idx)]
        last_reb = prev[prev["event_type"] == "REBOUND"]
        if not len(last_reb):
            continue
        lr = last_reb.index[-1]
        between = prev[prev.index > lr]
        changed = (
            between["event_type"].isin(["FG_MAKE_2PT", "FG_MAKE_3PT"])
            | ((between["event_type"] == "TURNOVER")
               & (between["team_id"] > 0))
            | ((between["event_type"] == "FREE_THROW")
               & (between["ft_made"] == True)  # noqa: E712
               & (between["ft_k"].fillna(1) >= between["ft_n"].fillna(1))))
        if changed.any():
            continue
        out.at[idx, "team_id"] = last_reb.at[lr, "team_id"]
        out.at[idx, "team_tricode"] = last_reb.at[lr, "team_tricode"]

    # Team-0 administrative turnovers (trap T-18): an "Excess Timeout
    # Turnover" row carries teamId 0, but the charged team is named by
    # the immediately preceding "Excess Timeout Technical" foul row
    # (observed once in 4 seasons: game 22200323, Pacers). Resolve the
    # team from that foul row; leave unresolved rows at team 0, where
    # the stitcher's team-0 guard keeps them out of segmentation.
    t0 = out[(out["event_type"] == "TURNOVER") & (out["team_id"] == 0)
             & out["event_subtype"].str.contains("Excess Timeout",
                                                 na=False)]
    for idx in t0.index:
        g = out.at[idx, "game_id"]
        prev = out[(out["game_id"] == g) & (out.index < idx)
                   & (out["event_type"] == "FOUL")
                   & out["event_subtype"].str.contains("Excess Timeout",
                                                       na=False)]
        if len(prev):
            out.at[idx, "team_id"] = prev["team_id"].iloc[-1]
            out.at[idx, "team_tricode"] = prev["team_tricode"].iloc[-1]

    out["possession_id"] = pd.Series(pd.NA, index=df.index, dtype="Int64")
    return out, home_map


# ---------------------------------------------------------------- lineups
def load_cdn_subs(csv_path):
    """Substitution ins/outs from the cdnnba twin file (checklist L-3
    corroboration). The CDN feed splits each v3 substitution row into
    explicit "SUB out:" / "SUB in:" rows with real person ids, which
    resolves incoming players the v3 description token cannot (shared
    last names, end-of-game subs with no later events). Returns a map
    (game_id, period, clock_tenths, team_id) -> {"ins": [...],
    "outs": [...]} or None when no twin exists. Pairing within a
    same-clock batch is arbitrary by design: net membership after the
    batch is identical either way (trap T-04)."""
    cdn_path = Path(csv_path).parent / \
        Path(csv_path).name.replace("nbastatsv3", "cdnnba")
    if not cdn_path.exists():
        return None
    cdn = pd.read_csv(cdn_path, usecols=["gameId", "period", "clock",
                                         "actionType", "personId",
                                         "teamId", "description"],
                      low_memory=False)
    cdn = cdn[cdn["actionType"] == "substitution"]
    subs = {}
    for r in cdn.itertuples():
        clk = parse_clock(r.clock)
        if clk != clk:
            continue
        key = (int(r.gameId), int(r.period), int(round(clk * 10)),
               int(r.teamId))
        e = subs.setdefault(key, {"ins": [], "outs": []})
        if str(r.description).startswith("SUB in"):
            e["ins"].append(int(r.personId))
        elif str(r.description).startswith("SUB out"):
            e["outs"].append(int(r.personId))
    return subs


def reconstruct_lineups(ev: pd.DataFrame, cdn_subs=None):
    """Returns per-event on-court snapshots + starters + QC, modifying ev
    in place to fill sub_in_person_id.

    v3 rows are not strictly chronological around stoppages: a
    substitution row (with its true game clock) can appear in action
    order AFTER plays that happened later in game time. Substitutions
    are therefore applied at their clock position: before processing an
    event, any unapplied sub from an earlier period, or the same period
    with a strictly greater clock, is applied first.
    """
    n = len(ev)
    on_h = [None] * n
    on_a = [None] * n
    games_qc = {}
    idx_by_game = ev.groupby("game_id").indices
    person_ids = ev["person_id"].values
    team_ids = ev["team_id"].values
    etypes = ev["event_type"].values
    descs = ev["description"].values
    names = ev["player_name"].values
    periods = ev["period"].values
    clocks = ev["clock_seconds"].values

    for g, idxs in idx_by_game.items():
        idxs = list(idxs)
        home_id = int(ev["_home_id"].values[idxs[0]])
        teams = [int(t) for t in pd.unique(team_ids[idxs]) if t > 0]
        roster = {}
        for t in teams:
            m = {}
            for i in idxs:
                if team_ids[i] == t and person_ids[i] > 0:
                    m.setdefault(names[i], set()).add(int(person_ids[i]))
            roster[t] = m
        unresolved = 0
        unresolved_detail = []
        actor_off_court = 0
        future_events = [(i, int(person_ids[i])) for i in idxs
                         if person_ids[i] > 0]

        def name_matches(t, token):
            ms = [pid for nm, pids in roster[t].items()
                  if nm == token for pid in pids]
            if not ms:
                ms = [pid for nm, pids in roster[t].items()
                      if nm.split()[0] == token or token in nm
                      for pid in pids]
            return ms

        def sub_in_token(i):
            m = SUB_RE.match(descs[i] or "")
            return m.group(1).strip() if m else None

        # ---- per-period processing: v3 does not reliably record
        # between-period substitutions, so each period's starting five
        # is inferred and on-court state resets at period boundaries.
        game_starters = {}
        period_list = sorted(pd.unique(periods[idxs]))
        for p in period_list:
            pidx = [i for i in idxs if periods[i] == p]
            psubs = [i for i in pidx if etypes[i] == "SUBSTITUTION"]
            # Period-starter inference. A player started the period iff
            # his first substitution event of the period is a sub-OUT
            # (or he has playing events and no sub-IN before them).
            # A sub-IN token is attributed to a player only if he has
            # neither playing events nor a sub-OUT before that row
            # (bench players); ambiguous tokens attribute to all such
            # matches. Re-entries (out before in) stay starter-eligible.
            first_in_row = {}
            first_out_row = {}
            for s in psubs:
                t = int(team_ids[s])
                out_id = int(person_ids[s])
                if out_id not in first_out_row:
                    first_out_row[out_id] = s
                tok = sub_in_token(s)
                if tok:
                    for pid in name_matches(t, tok):
                        has_prior = any(
                            team_ids[j] == t and int(person_ids[j]) == pid
                            and etypes[j] != "SUBSTITUTION"
                            for j in pidx if j < s) or \
                            first_out_row.get(pid, s) < s
                        if not has_prior and pid not in first_in_row:
                            first_in_row[pid] = s
            starters_p = {}
            for t in teams:
                cand = []  # (first evidence position, pid)
                seen = set()
                for i in pidx:
                    pid = int(person_ids[i])
                    if team_ids[i] != t or pid <= 0 or pid in seen:
                        continue
                    is_playing = etypes[i] != "SUBSTITUTION"
                    is_out = etypes[i] == "SUBSTITUTION"
                    if not (is_playing or is_out):
                        continue
                    fin = first_in_row.get(pid)
                    if fin is not None and fin < i:
                        seen.add(pid)  # entered from bench before this
                        continue
                    if is_out and fin is not None and fin < i:
                        seen.add(pid)
                        continue
                    cand.append((i, pid))
                    seen.add(pid)
                starters_p[t] = [pid for _, pid in cand[:5]]
            if p == period_list[0]:
                game_starters = {t: list(v) for t, v in starters_p.items()}
            on_court = {t: set(starters_p.get(t, [])) for t in teams}
            applied = set()

            def apply_sub(i):
                nonlocal unresolved
                t = int(team_ids[i])
                out_id = int(person_ids[i])
                in_id = None
                if cdn_subs:
                    key = (int(g), int(periods[i]),
                           int(round(float(clocks[i]) * 10)), t)
                    ent = cdn_subs.get(key)
                    if ent and out_id in ent["outs"]:
                        for cand_id in list(ent["ins"]):
                            if cand_id not in on_court[t]:
                                in_id = cand_id
                                ent["ins"].remove(cand_id)
                                ent["outs"].remove(out_id)
                                break
                tok = sub_in_token(i) if in_id is None else None
                if tok and t in roster:
                    cand = [pid for pid in name_matches(t, tok)
                            if pid not in on_court[t]]
                    if len(cand) == 1:
                        in_id = cand[0]
                    elif len(cand) > 1:
                        for j, pid in future_events:
                            if j > i and pid in cand:
                                in_id = pid
                                break
                if in_id is None:
                    unresolved += 1
                    unresolved_detail.append(
                        {"idx": int(i), "desc": descs[i],
                         "period": int(periods[i]),
                         "clock": float(clocks[i])})
                else:
                    ev.at[ev.index[i], "sub_in_person_id"] = np.int32(in_id)
                    on_court[t].add(in_id)
                on_court[t].discard(out_id)
                applied.add(i)

            for i in pidx:
                for s in psubs:
                    if s == i or s in applied:
                        continue
                    if clocks[s] > clocks[i]:
                        apply_sub(s)
                if etypes[i] == "SUBSTITUTION" and i not in applied:
                    apply_sub(i)
                if etypes[i] != "SUBSTITUTION":
                    pid = int(person_ids[i]); t = int(team_ids[i])
                    if pid > 0 and t in on_court \
                            and etypes[i] not in ("PERIOD_START", "PERIOD_END") \
                            and pid not in on_court[t]:
                        actor_off_court += 1
                away_id = next((t for t in teams if t != home_id), None)
                on_h[i] = tuple(sorted(on_court.get(home_id, ())))
                on_a[i] = tuple(sorted(on_court.get(away_id, ()))) \
                    if away_id is not None else ()
            for s in psubs:
                if s not in applied:
                    apply_sub(s)
        games_qc[int(g)] = {
            "starters": {int(t): game_starters.get(t, []) for t in teams},
            "home_id": home_id,
            "unresolved_subs": unresolved,
            "unresolved_detail": unresolved_detail[:10],
            "actor_off_court_events": actor_off_court,
        }
    return on_h, on_a, games_qc


# ---------------------------------------------------------------- stitching
def stitch_game(ev_g: pd.DataFrame, on_h, on_a, gqc):
    """ev_g: events of one game in order (global positions in on_h/on_a
    via ev_g['_pos']). Returns (possessions list, event->poss mapping,
    orphan points per team, qc dict)."""
    rows = ev_g.to_dict("records")
    home_id = gqc["home_id"]
    starters = gqc["starters"]
    poss_list = []
    ev_poss = {}
    orphan = {}
    # running state arrays (post-event)
    fouls_period = {}
    fouls_final2 = {}
    to_used_total = {}
    to_used_period = {}
    cur_period = [0]

    def team_fouls(team, period):
        return fouls_period.get((team, period), 0)

    def to_remaining(team, period, clock):
        """Timeouts remaining under the 2017+ NBA allotment rules:
        7 per game; at most 4 may be available in Q4; at most 2 in
        the final 3:00 of Q4; 2 fresh per OT period (unused regulation
        timeouts do not carry into OT)."""
        if period >= 5:
            return max(2 - to_used_period.get((team, period), 0), 0)
        rem = 7 - to_used_total.get(team, 0)
        if period == 4:
            rem = min(rem, 4 if clock > 180.0 else 2)
        return max(rem, 0)

    poss = None
    pending = None  # dict(team, start_abs, start_clock, start_period, by)
    last_period = 1

    def snapshot(idx_before, team_off):
        """State just before event idx_before (arrays are post-event of
        the previous row); idx_before is a local row number."""
        if idx_before <= 0:
            sh = sa = 0
            fh = fa = 0
            th = ta = 7
            oh = tuple(sorted(starters.get(home_id, [])))
            oa = ()
            for t, s in starters.items():
                if t != home_id:
                    oa = tuple(sorted(s))
        else:
            prev = rows[idx_before - 1]
            sh, sa = prev["score_home"], prev["score_away"]
            p = prev["period"]
            fh = team_fouls(home_id, p)
            fa = 0
            for t in starters:
                if t != home_id:
                    fa = team_fouls(t, p)
            pclk = float(prev["clock_seconds"])
            th = to_remaining(home_id, p, pclk)
            ta = 7
            for t in starters:
                if t != home_id:
                    ta = to_remaining(t, p, pclk)
            oh = on_h[ev_g["_pos"].values[idx_before - 1]]
            oa = on_a[ev_g["_pos"].values[idx_before - 1]]
        off_is_home = team_off == home_id
        fo = fh if off_is_home else fa
        fd = fa if off_is_home else fh
        to_off = th if off_is_home else ta
        to_def = ta if off_is_home else th
        return {
            "score_home_start": int(sh), "score_away_start": int(sa),
            "team_fouls_period_offense": int(fo),
            "team_fouls_period_defense": int(fd),
            # Bonus state at possession start (Rule 12-B): a defensive
            # foul on this possession draws FTs once the defense has 4+
            # team fouls in the period (the next is the 5th), or, in
            # the final 2:00, once it has 1+ foul committed in the
            # final 2:00 (the next is its 2nd there); the final-2:00
            # branch is applied in open_poss.
            "offense_in_bonus": bool(fd >= 4),
            "timeouts_remaining_offense": int(to_off),
            "timeouts_remaining_defense": int(to_def),
            "home_on_court": list(oh), "away_on_court": list(oa),
            "starters_on_court_home": int(len(set(oh) & set(starters.get(home_id, [])))),
            "starters_on_court_away": int(len(set(oa) & set(
                starters.get(next((t for t in starters if t != home_id), 0), [])))),
            "lineup_resolved": bool(len(oh) == 5 and len(oa) == 5),
        }

    def open_poss(team, i, first_ev):
        nonlocal poss
        if pending is not None and pending["team"] == team:
            start_abs = pending["start_abs"]
            start_clock = pending["start_clock"]
            start_period = pending["start_period"]
            by = pending["by"]
        else:
            start_abs = abs_seconds(first_ev["period"], first_ev["clock_seconds"])
            start_clock = first_ev["clock_seconds"]
            start_period = first_ev["period"]
            prev_et = rows[i - 1]["event_type"] if i > 0 else None
            by = "PERIOD_START" if prev_et in (
                "PERIOD_START", "PERIOD_END", "JUMP_BALL", None) else "DEAD_BALL"
        snap = snapshot(i, team)
        def_team = next((t for t in starters if t != team), None)
        # State keyed by the possession's OWN start period (conformity
        # RUL-20261129): snapshot() reads fouls/timeouts via the
        # previous row's period, which is wrong whenever the feed's
        # stream order jumbles periods (late-appended rows, out-of-order
        # period markers; ~0.2% of possessions). Recompute the foul
        # counters and timeout state against start_period/start_clock.
        snap["team_fouls_period_offense"] = int(
            fouls_period.get((team, start_period), 0))
        snap["team_fouls_period_defense"] = int(
            fouls_period.get((def_team, start_period), 0))
        snap["timeouts_remaining_offense"] = int(
            to_remaining(team, start_period, start_clock))
        snap["timeouts_remaining_defense"] = int(
            to_remaining(def_team, start_period, start_clock))
        # Bonus (Rule 12-B, conformity RUL-20261129 item 2): the
        # defense's entering penalty count reaches 4 in regulation or
        # 3 in OT (the next foul is the 5th / 4th respectively), OR the
        # defense has 1+ penalty foul committed inside the final 2:00
        # and the possession starts inside the final 2:00 (the next is
        # its 2nd there). snapshot() precomputed the flag with the
        # regulation threshold only; recompute it here where
        # start_period is known, and store the final-2:00 counters.
        thr = 3 if start_period >= 5 else 4
        snap["offense_in_bonus"] = bool(
            snap["team_fouls_period_defense"] >= thr
            or (fouls_final2.get((def_team, start_period), 0) >= 1
                and start_clock <= 120.0))
        snap["penalty_fouls_last_2min_offense"] = int(
            fouls_final2.get((team, start_period), 0))
        snap["penalty_fouls_last_2min_defense"] = int(
            fouls_final2.get((def_team, start_period), 0))
        poss = {"offense_team_id": int(team), "start_period": int(start_period),
                "start_clock_seconds": float(start_clock),
                "start_abs": start_abs, "points": 0, "started_by": by,
                "first_idx": i, "pending_rebound": False,
                "awaiting": None, "n_events": 0, **snap}

    def close_poss(i, end_ev, reason):
        nonlocal poss, pending
        if poss is None:
            return
        end_abs = abs_seconds(end_ev["period"], end_ev["clock_seconds"]) \
            if reason != "PERIOD_END" else \
            abs_seconds(poss["start_period"], 0.0)
        rec = poss  # same object: ev_poss references must see final fields
        rec["end_period"] = int(poss["start_period"]) if reason == "PERIOD_END" \
            else int(end_ev["period"])
        rec["end_clock_seconds"] = 0.0 if reason == "PERIOD_END" \
            else float(end_ev["clock_seconds"])
        rec["duration_seconds"] = float(max(end_abs - poss["start_abs"], 0.0))
        rec["poss_points_exact"] = int(poss["points"])
        rec["poss_points"] = int(min(poss["points"], 4))
        rec["end_reason"] = reason
        rec["last_idx"] = i
        poss_list.append(rec)
        poss = None
        other = None
        for t in starters:
            if t != rec["offense_team_id"]:
                other = t
        if reason in ("FG_MAKE", "FT_MAKE", "FG_MAKE_AND1"):
            pending = {"team": other, "start_abs": end_abs,
                       "start_clock": rec["end_clock_seconds"],
                       "start_period": rec["end_period"], "by": "AFTER_MAKE"}
        elif reason == "TURNOVER":
            pending = {"team": other, "start_abs": end_abs,
                       "start_clock": rec["end_clock_seconds"],
                       "start_period": rec["end_period"], "by": "AFTER_TURNOVER"}
        elif reason == "DEF_REB":
            pending = {"team": other, "start_abs": end_abs,
                       "start_clock": rec["end_clock_seconds"],
                       "start_period": rec["end_period"], "by": "DEF_REB"}
        else:
            pending = None

    ft_trip = None  # dict(shooter_team, shooter_id, kind, n)
    for i, r in enumerate(rows):
        et = r["event_type"]
        team = int(r["team_id"])
        period = int(r["period"])
        last_period = period
        # state updates that snapshots rely on happen in row order:
        if et == "FOUL" and r.get("foul_kind") in TEAM_FOUL_KINDS and team > 0:
            fouls_period[(team, period)] = fouls_period.get((team, period), 0) + 1
            if r["clock_seconds"] <= 120.0:
                fouls_final2[(team, period)] = fouls_final2.get((team, period), 0) + 1
        if et == "TIMEOUT" and int(r.get("timeout_team_id") or 0) > 0 \
                and "challenge" not in str(r["event_subtype"]).lower():
            t = int(r["timeout_team_id"])
            to_used_total[t] = to_used_total.get(t, 0) + 1
            to_used_period[(t, period)] = to_used_period.get((t, period), 0) + 1

        if et == "PERIOD_START":
            ft_trip = None
            continue
        if et == "PERIOD_END":
            if poss is not None:
                close_poss(i, r, "PERIOD_END")
            pending = None
            ft_trip = None
            continue

        # Team-0 guard (trap T-18): a core event with no team must
        # never open or close a possession; attach it to the open one.
        if team == 0 and et in ("TURNOVER", "FG_MAKE_2PT", "FG_MAKE_3PT",
                                "FG_MISS_2PT", "FG_MISS_3PT", "FREE_THROW",
                                "REBOUND"):
            if poss is not None:
                ev_poss[i] = poss
            continue

        if et in ("FG_MAKE_2PT", "FG_MAKE_3PT"):
            if poss is None:
                open_poss(team, i, r)
            elif poss["offense_team_id"] != team:
                close_poss(i, r, "IMPLICIT_CHANGE")
                open_poss(team, i, r)
            poss["points"] += int(r["points_scored"])
            poss["n_events"] += 1
            ev_poss[i] = poss
            # and-1 / retained-possession FT lookahead
            nxt = None
            for j in range(i + 1, len(rows)):
                if rows[j]["event_type"] in ("BLOCK", "STEAL", "ASSIST", "FOUL",
                                             "SUBSTITUTION", "TIMEOUT",
                                             "VIOLATION", "INSTANT_REPLAY"):
                    continue
                nxt = rows[j]
                break
            if nxt is not None and nxt["event_type"] == "FREE_THROW" \
                    and int(nxt["team_id"]) == team:
                if nxt["ft_kind"] == "and1_or_single" \
                        and int(nxt["person_id"]) == int(r["person_id"]):
                    poss["awaiting"] = "AND1"
                elif nxt["ft_kind"] in ("flagrant", "clear_path"):
                    poss["awaiting"] = "RETAINED"
                else:
                    close_poss(i, r, "FG_MAKE")
            else:
                close_poss(i, r, "FG_MAKE")
            continue

        if et in ("FG_MISS_2PT", "FG_MISS_3PT"):
            if poss is None:
                open_poss(team, i, r)
            elif poss["offense_team_id"] != team:
                close_poss(i, r, "IMPLICIT_CHANGE")
                open_poss(team, i, r)
            poss["pending_rebound"] = True
            poss["n_events"] += 1
            ev_poss[i] = poss
            continue

        if et == "REBOUND":
            if poss is not None:
                ev_poss[i] = poss
                if poss["pending_rebound"]:
                    if team == poss["offense_team_id"]:
                        poss["pending_rebound"] = False
                    else:
                        close_poss(i, r, "DEF_REB")
                        pending = {"team": team,
                                   "start_abs": abs_seconds(period, r["clock_seconds"]),
                                   "start_clock": r["clock_seconds"],
                                   "start_period": period, "by": "DEF_REB"}
            continue

        if et == "FREE_THROW":
            kind = r["ft_kind"]
            made = bool(r["ft_made"]) if pd.notna(r["ft_made"]) else False
            if kind == "technical":
                if poss is not None and poss["offense_team_id"] == team:
                    poss["points"] += int(r["points_scored"])
                    ev_poss[i] = poss
                else:
                    if made:
                        orphan[team] = orphan.get(team, 0) + 1
                    if poss is not None:
                        ev_poss[i] = poss
                continue
            # trip bookkeeping
            k = int(r["ft_k"]) if pd.notna(r["ft_k"]) else 1
            n_ = int(r["ft_n"]) if pd.notna(r["ft_n"]) else 1
            if poss is None:
                open_poss(team, i, r)
            elif poss["offense_team_id"] != team and poss["awaiting"] is None:
                close_poss(i, r, "IMPLICIT_CHANGE")
                open_poss(team, i, r)
            poss["points"] += int(r["points_scored"])
            poss["n_events"] += 1
            ev_poss[i] = poss
            if k >= n_:
                awaiting = poss["awaiting"]
                poss["awaiting"] = None
                if kind in ("flagrant", "clear_path") or awaiting == "RETAINED":
                    poss["pending_rebound"] = False  # possession retained
                elif awaiting == "AND1":
                    if made:
                        close_poss(i, r, "FG_MAKE_AND1")
                    else:
                        poss["pending_rebound"] = True
                elif made:
                    close_poss(i, r, "FT_MAKE")
                else:
                    poss["pending_rebound"] = True
            continue

        if et == "TURNOVER":
            if poss is None:
                open_poss(team, i, r)
            elif poss["offense_team_id"] != team:
                close_poss(i, r, "IMPLICIT_CHANGE")
                open_poss(team, i, r)
            poss["n_events"] += 1
            ev_poss[i] = poss
            close_poss(i, r, "TURNOVER")
            continue

        if et == "JUMP_BALL":
            if poss is not None:
                ev_poss[i] = poss
            continue

        if poss is not None:
            ev_poss[i] = poss

    if poss is not None and rows:
        close_poss(len(rows) - 1, rows[-1], "GAME_END")

    return poss_list, ev_poss, orphan


def process_file(csv_path, season, season_type, split):
    raw = pd.read_csv(csv_path, low_memory=False)
    ev, home_map = normalize(raw, season, season_type, split)
    ev["_pos"] = np.arange(len(ev))
    on_h, on_a, games_qc = reconstruct_lineups(ev, load_cdn_subs(csv_path))

    # rebound offensive/defensive via most recent miss
    last_miss_team = {}
    reb_off = pd.Series(pd.NA, index=ev.index, dtype="boolean")
    for i, r in ev.iterrows():
        g = r["game_id"]
        if r["event_type"] in ("FG_MISS_2PT", "FG_MISS_3PT"):
            last_miss_team[g] = int(r["team_id"])
        elif r["event_type"] == "FREE_THROW" and pd.notna(r["ft_made"]) \
                and not bool(r["ft_made"]):
            # ANY missed FT (technical included) is the most recent
            # miss for rebound classification: the rebound that follows
            # it is live, and OREB/DREB is defined against the shooting
            # team. Excluding technicals (the pre-2026-11-29 rule) left
            # rebounds after a missed technical classified against a
            # stale earlier miss, or null when it was the game's first
            # miss (validator C-12, 2023-24 RS: 2 nulls).
            last_miss_team[g] = int(r["team_id"])
        elif r["event_type"] == "REBOUND":
            lm = last_miss_team.get(g)
            if lm is not None:
                reb_off.at[i] = bool(int(r["team_id"]) == lm)
    ev["reb_offensive"] = reb_off

    all_poss = []
    qc_games = {}
    for g, grp in ev.groupby("game_id", sort=True):
        grp = grp.reset_index(drop=True)
        plist, ev_poss, orphan = stitch_game(grp, on_h, on_a, games_qc[int(g)])
        base = int(g) * 1000
        for k, rec in enumerate(plist):
            rec["possession_id"] = base + k + 1
            rec["poss_seq"] = k
            rec["game_id"] = int(g)
            rec["season"] = season
            rec["season_type"] = season_type
            rec["split"] = split
            rec["defense_team_id"] = int(next(
                t for t in games_qc[int(g)]["starters"] if t != rec["offense_team_id"]))
            all_poss.append(rec)
        for local_i, prec in ev_poss.items():
            gi = grp["_pos"].values[local_i]
            ev.at[ev.index[gi], "possession_id"] = np.int64(prec["possession_id"]) \
                if "possession_id" in prec else pd.NA
        # fix: possession_id must be the assigned one; recompute mapping
        qc_games[int(g)] = {
            "n_possessions": len(plist),
            "orphan_points": {int(k): int(v) for k, v in orphan.items()},
            "unresolved_subs": games_qc[int(g)]["unresolved_subs"],
            "actor_off_court_events": games_qc[int(g)]["actor_off_court_events"],
            "starters_home": games_qc[int(g)]["starters"].get(games_qc[int(g)]["home_id"], []),
        }
    poss_df = pd.DataFrame(all_poss)
    return ev, poss_df, qc_games, games_qc


def main():
    season, split, csv_reg, csv_po = sys.argv[1:5]
    qc_all = {}
    for csv_path, stype in [(csv_reg, "regular_season"), (csv_po, "playoffs")]:
        if not csv_path or csv_path == "-":
            continue
        ev, poss, qc_games, games_qc = process_file(csv_path, season, stype, split)
        # possession_id fix-up: stitch assigned dicts by identity is fragile;
        # re-derive from poss_df order per game using stored first/last idx.
        ev = ev.drop(columns=["_pos", "_home_id", "_fg_pts_qc_fallback"],
                     errors="ignore")
        for df_, name in [(ev, "events"), (poss, "possessions")]:
            outdir = BASE / name / f"season={season}" / f"season_type={stype}"
            outdir.mkdir(parents=True, exist_ok=True)
            df_.to_parquet(outdir / "data.parquet", index=False)
        qc_all[stype] = {
            "games": len(qc_games),
            "events": int(len(ev)),
            "possessions": int(len(poss)),
            "games_with_unresolved_subs": int(sum(
                1 for v in qc_games.values() if v["unresolved_subs"] > 0)),
            "total_unresolved_subs": int(sum(
                v["unresolved_subs"] for v in qc_games.values())),
            "total_orphan_points": int(sum(
                sum(v["orphan_points"].values()) for v in qc_games.values())),
            "per_game": qc_games,
        }
        print(f"{season} {stype}: games={len(qc_games)} events={len(ev)} "
              f"poss={len(poss)}", flush=True)
    qpath = BASE / f"qc_core_{season}.json"
    qpath.write_text(json.dumps(qc_all, default=str))
    print("wrote", qpath)


if __name__ == "__main__":
    main()
