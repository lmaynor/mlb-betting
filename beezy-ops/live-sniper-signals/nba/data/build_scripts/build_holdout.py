#!/usr/bin/env python3
"""2026-27 YTD live-regime holdout from the ESPN API (site.api.espn.com).

The stats.nba.com v3 dataset is not yet published for 2026-27, so the
holdout is assembled from ESPN game summaries (the same feed hoopR
parses). Events are mapped onto the core event taxonomy and stitched
with the same possession engine (build_core.stitch_game) so the
holdout is mechanically comparable. Differences vs the core set:
  - game_id is the ESPN game id (401xxxxxx namespace), flagged by
    source='espn_api' everywhere it appears.
  - person_id holds ESPN athlete ids (different namespace from NBA
    person ids in the core set).
  - clock precision is whole seconds (ESPN displayValue), except some
    final-seconds plays that carry tenths.
  - This partition is a HOLDOUT: assembled and counted for
    verification only; no aggregates beyond counts were computed from
    it during this build. Pre-tip fundamentals for holdout games are
    computed strictly from prior games (2025-26 tail + earlier 2026-27
    games), never from the game's own outcomes.

Regular-season boundary: games before 2026-10-20 are preseason and are
listed in the games table as season_type='preseason' without PBP.
"""
import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

import build_core as bc

BASE = Path("/home/hatch/workspace/beezy/live-sniper-signals/nba/data")
SUM_DIR = BASE / "raw" / "espn_summaries"
SUM_DIR.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "beezy-research/0.1"}
REG_START = pd.Timestamp("2026-10-20")

# teamId -> tricode, empirical map derived from the source CSVs
TEAM_TRI = {int(k): v for k, v in json.loads(
    (Path(__file__).parent / "team_id_map.json").read_text()).items()}
TRI_TO_ID = {v: k for k, v in TEAM_TRI.items()}
ESPN_ABBR = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "UTAH": "UTA",
             "NO": "NOP", "WSH": "WAS"}


def espn_index():
    rows = []
    team_map = {}  # espn team id -> NBA team id
    for line in (BASE / "raw" / "espn_scoreboard_days.jsonl").open():
        rec = json.loads(line)
        if rec["season"] != "2026-27":
            continue
        for ev in rec.get("events", []):
            if not ev.get("completed"):
                continue
            h, a = ev.get("home") or {}, ev.get("away") or {}
            for side in (h, a):
                tri = ESPN_ABBR.get(side.get("abbr"), side.get("abbr"))
                if tri in TRI_TO_ID:
                    team_map[str(side.get("espn_team_id"))] = TRI_TO_ID[tri]
            rows.append({
                "espn_game_id": str(ev["espn_game_id"]),
                "date": pd.Timestamp(ev["date"]),
                "home_tri": ESPN_ABBR.get(h.get("abbr"), h.get("abbr")),
                "away_tri": ESPN_ABBR.get(a.get("abbr"), a.get("abbr")),
                "espn_home_score": int(h["score"]),
                "espn_away_score": int(a["score"]),
            })
    df = pd.DataFrame(rows)
    df["game_date"] = df["date"].dt.tz_convert("America/New_York").dt.date
    return df, team_map


def fetch_summary(gid):
    path = SUM_DIR / f"{gid}.json"
    if path.exists():
        return gid, path
    url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={gid}"
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            path.write_bytes(r.read())
        return gid, path
    except Exception as e:  # noqa: BLE001
        return gid, f"ERROR {e}"


def parse_clock(s):
    if not s:
        return np.nan
    parts = str(s).split(":")
    try:
        if len(parts) == 2:
            return float(parts[0]) * 60 + float(parts[1])
        return float(parts[0])
    except ValueError:
        return np.nan


FT_RE = re.compile(r"(\d+)\s*of\s*(\d+)")


def map_event_type(p):
    """Returns (event_type, subtype fields dict)."""
    t = " ".join(str(p.get("type", {}).get("text", "")).split())
    tl = t.lower()
    text = p.get("text", "")
    scoring = bool(p.get("scoringPlay"))
    pts_att = int(p.get("pointsAttempted") or 0)
    if tl == "substitution":
        return "SUBSTITUTION", {}
    if tl.startswith("free throw"):
        m = FT_RE.search(tl)
        kind = "standard"
        if "technical" in tl:
            kind = "technical"
        elif "flagrant" in tl:
            kind = "flagrant"
        elif "clear path" in tl:
            kind = "clear_path"
        k = int(m.group(1)) if m else 1
        n = int(m.group(2)) if m else 1
        if kind == "standard" and n == 1:
            kind = "and1_or_single"
        return "FREE_THROW", {"ft_k": k, "ft_n": n, "ft_kind": kind,
                              "ft_made": scoring}
    if "rebound" in tl:
        return "REBOUND", {"reb_offensive": "offensive" in tl}
    if "turnover" in tl:
        live = ("steal" in text.lower()) or tl.startswith(
            ("bad pass", "lost ball"))
        return "TURNOVER", {"turnover_live_ball": bool(live)}
    if "foul" in tl and "turnover" not in tl:
        kind = "other"
        for key, val in [("shooting", "shooting"), ("personal", "personal"),
                         ("technical", "technical"), ("flagrant", "flagrant_1"),
                         ("offensive", "offensive"), ("loose ball", "loose_ball"),
                         ("clear path", "clear_path"), ("take", "take")]:
            if key in tl:
                kind = val
                break
        return "FOUL", {"foul_kind": kind}
    if "timeout" in tl:
        return "TIMEOUT", {}
    if "jump ball" in tl or "jumpball" in tl:
        return "JUMP_BALL", {}
    if tl == "end period":
        return "PERIOD_END", {}
    if tl == "start period":
        return "PERIOD_START", {}
    if bool(p.get("shootingPlay")):
        if scoring:
            return ("FG_MAKE_3PT" if pts_att == 3 else "FG_MAKE_2PT"), {}
        return ("FG_MISS_3PT" if pts_att == 3 else "FG_MISS_2PT"), {}
    if "block" in tl:
        return "BLOCK", {}
    if "steal" in tl:
        return "STEAL", {}
    if "violation" in tl:
        return "VIOLATION", {}
    if "ejection" in tl:
        return "EJECTION", {}
    return "OTHER", {}


def convert_game(gid, payload, meta, team_map):
    plays = payload.get("plays", [])
    home_id = TRI_TO_ID[meta["home_tri"]]
    away_id = TRI_TO_ID[meta["away_tri"]]
    rows = []
    for p in plays:
        et, extra = map_event_type(p)
        espn_team = str((p.get("team") or {}).get("id", ""))
        team_id = team_map.get(espn_team, 0)
        parts = p.get("participants") or []
        athlete = None
        if parts:
            athlete = parts[0].get("athlete", {}).get("id")
        clock = parse_clock((p.get("clock") or {}).get("displayValue"))
        row = {
            "game_id": np.int64(gid), "season": "2026-27",
            "season_type": "regular_season", "split": "holdout",
            "source": "espn_api",
            "event_seq": int(p.get("sequenceNumber") or 0),
            "action_number": int(p.get("sequenceNumber") or 0),
            "action_id": int(p.get("sequenceNumber") or 0),
            "period": int((p.get("period") or {}).get("number") or 0),
            "clock_seconds": np.float32(clock),
            "clock_tenths": int(round(clock * 10)) if clock == clock else 0,
            "team_id": np.int32(team_id),
            "team_tricode": TEAM_TRI.get(team_id, ""),
            "person_id": np.int32(int(athlete)) if athlete else np.int32(0),
            "player_name": "",
            "event_type": et,
            "event_subtype": " ".join(
                str(p.get("type", {}).get("text", "")).split()),
            "is_annotation": et in ("BLOCK", "STEAL"),
            "points_scored": np.int8(int(p.get("scoreValue") or 0)),
            "score_home": int(p.get("homeScore") or 0),
            "score_away": int(p.get("awayScore") or 0),
            "description": p.get("text", ""),
            "foul_kind": extra.get("foul_kind"),
            "ft_k": extra.get("ft_k"), "ft_n": extra.get("ft_n"),
            "ft_kind": extra.get("ft_kind"), "ft_made": extra.get("ft_made"),
            "reb_offensive": extra.get("reb_offensive"),
            "reb_is_team": False,
            "turnover_live_ball": extra.get("turnover_live_ball"),
            "timeout_team_id": np.int32(team_id) if et == "TIMEOUT" else np.int32(0),
            "sub_in_person_id": pd.NA, "sub_out_person_id": pd.NA,
            "possession_id": pd.NA,
            "_home_id": np.int32(home_id),
            "_sub_parts": [int(x.get("athlete", {}).get("id") or 0)
                           for x in parts] if et == "SUBSTITUTION" else None,
        }
        if et == "SUBSTITUTION" and row["_sub_parts"]:
            row["sub_in_person_id"] = row["_sub_parts"][0]
            row["sub_out_person_id"] = row["_sub_parts"][-1]
            row["person_id"] = np.int32(row["_sub_parts"][-1])
        rows.append(row)
    df = pd.DataFrame(rows)
    df = df.sort_values("event_seq", kind="mergesort").reset_index(drop=True)
    df["event_seq"] = np.arange(len(df), dtype=np.int32)
    for c in ["ft_k", "ft_n"]:
        df[c] = pd.array(df[c], dtype="Int8")
    for c in ["ft_made", "reb_offensive", "turnover_live_ball"]:
        df[c] = pd.array(df[c], dtype="boolean")
    for c in ["sub_in_person_id", "sub_out_person_id"]:
        df[c] = pd.array(df[c], dtype="Int32")
    df["possession_id"] = pd.array(df["possession_id"], dtype="Int64")
    return df, home_id, away_id


def espn_lineups(df, home_id):
    """Per-period starter inference with exact participant ids."""
    n = len(df)
    on_h = [()] * n
    on_a = [()] * n
    teams = [int(t) for t in pd.unique(df["team_id"]) if t > 0]
    away_id = next((t for t in teams if t != home_id), None)
    game_starters = {}
    person = df["person_id"].values
    teamv = df["team_id"].values
    etv = df["event_type"].values
    periods = df["period"].values
    clocks = df["clock_seconds"].values.astype(float)
    sub_in = df["sub_in_person_id"].values
    sub_out = df["sub_out_person_id"].values
    unresolved = 0
    actor_off = 0
    for p in sorted(pd.unique(periods)):
        pidx = [i for i in range(n) if periods[i] == p]
        psubs = [i for i in pidx if etv[i] == "SUBSTITUTION"]
        first_in, first_out = {}, {}
        for s in psubs:
            ii, oo = sub_in[s], sub_out[s]
            if pd.notna(ii) and int(ii) not in first_in:
                first_in[int(ii)] = s
            if pd.notna(oo) and int(oo) not in first_out:
                first_out[int(oo)] = s
        starters_p = {}
        for t in teams:
            first_play = {}
            for i in pidx:
                pid = int(person[i])
                if teamv[i] == t and pid > 0 and etv[i] != "SUBSTITUTION" \
                        and pid not in first_play:
                    first_play[pid] = i
            cand = []
            for pid in set(first_play) | set(first_out) | set(first_in):
                presence = min(first_play.get(pid, 10**9),
                               first_out.get(pid, 10**9))
                entry = first_in.get(pid, 10**9)
                if presence < entry:
                    cand.append((presence, pid))
            cand.sort()
            starters_p[t] = [pid for _, pid in cand[:5]]
        if p == min(periods):
            game_starters = {t: list(v) for t, v in starters_p.items()}
        on_court = {t: set(starters_p.get(t, [])) for t in teams}
        applied = set()

        def apply_sub(i):
            t = int(teamv[i])
            ii, oo = sub_in[i], sub_out[i]
            if pd.notna(oo):
                on_court[t].discard(int(oo))
            if pd.notna(ii):
                on_court[t].add(int(ii))
            applied.add(i)

        for i in pidx:
            for s in psubs:
                if s != i and s not in applied and clocks[s] > clocks[i]:
                    apply_sub(s)
            if etv[i] == "SUBSTITUTION" and i not in applied:
                apply_sub(i)
            if etv[i] != "SUBSTITUTION":
                pid = int(person[i]); t = int(teamv[i])
                if pid > 0 and t in on_court and pid not in on_court[t] \
                        and etv[i] not in ("PERIOD_START", "PERIOD_END"):
                    actor_off += 1
            on_h[i] = tuple(sorted(on_court.get(home_id, ())))
            on_a[i] = tuple(sorted(on_court.get(away_id, ()))) \
                if away_id is not None else ()
    gqc = {"starters": game_starters, "home_id": home_id,
           "unresolved_subs": unresolved, "actor_off_court_events": actor_off}
    return on_h, on_a, gqc


def main():
    idx, team_map = espn_index()
    reg = idx[pd.to_datetime(idx["game_date"]) >= REG_START].copy()
    pre = idx[pd.to_datetime(idx["game_date"]) < REG_START].copy()
    print(f"2026-27 ESPN games: reg-season {len(reg)}, preseason {len(pre)}")
    gids = reg["espn_game_id"].tolist()
    results = {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        for gid, res in ex.map(fetch_summary, gids):
            results[gid] = res
    ok = [g for g, r in results.items() if isinstance(r, Path)]
    bad = {g: r for g, r in results.items() if not isinstance(r, Path)}
    print(f"summaries fetched: {len(ok)} ok, {len(bad)} failed")

    meta_by_gid = {r["espn_game_id"]: r for _, r in reg.iterrows()}
    all_ev, all_poss, game_rows, qc = [], [], [], {}
    for gid in ok:
        payload = json.loads(Path(results[gid]).read_text())
        meta = meta_by_gid[gid]
        df, home_id, away_id = convert_game(gid, payload, meta, team_map)
        if df.empty:
            bad[gid] = "no plays"
            continue
        df["_pos"] = np.arange(len(df))
        on_h, on_a, gqc = espn_lineups(df, home_id)
        plist, ev_poss, orphan = bc.stitch_game(df, on_h, on_a, gqc)
        base = int(gid) * 1000
        for k, rec in enumerate(plist):
            rec["possession_id"] = base + k + 1
            rec["poss_seq"] = k
            rec["game_id"] = int(gid)
            rec["season"] = "2026-27"
            rec["season_type"] = "regular_season"
            rec["split"] = "holdout"
            rec["defense_team_id"] = int(next(
                t for t in gqc["starters"] if t != rec["offense_team_id"]))
        for local_i, prec in ev_poss.items():
            gi = df["_pos"].values[local_i]
            df.at[df.index[gi], "possession_id"] = np.int64(prec["possession_id"])
        all_ev.append(df.drop(columns=["_pos", "_home_id", "_sub_parts"]))
        all_poss.append(pd.DataFrame(plist))
        qc[int(gid)] = {"n_possessions": len(plist),
                        "orphan_points": {int(k): int(v)
                                          for k, v in orphan.items()},
                        "actor_off_court_events": gqc["actor_off_court_events"]}
        game_rows.append({
            "game_id": int(gid), "season": "2026-27",
            "season_type": "regular_season", "split": "holdout",
            "home_team_id": home_id, "away_team_id": away_id,
            "home_tricode": meta["home_tri"], "away_tricode": meta["away_tri"],
            "final_home_score": int(df["score_home"].iloc[-1]),
            "final_away_score": int(df["score_away"].iloc[-1]),
            "game_date": meta["game_date"], "espn_game_id": str(gid),
            "espn_final_home": meta["espn_home_score"],
            "espn_final_away": meta["espn_away_score"],
            "score_match": bool(
                int(df["score_home"].iloc[-1]) == meta["espn_home_score"]
                and int(df["score_away"].iloc[-1]) == meta["espn_away_score"]),
            "n_events": int(len(df)), "n_possessions": int(len(plist)),
            "n_periods": int(df["period"].max()), "source": "espn_api",
        })
    for _, r in pre.iterrows():
        game_rows.append({
            "game_id": int(r["espn_game_id"]), "season": "2026-27",
            "season_type": "preseason", "split": "holdout",
            "home_team_id": TRI_TO_ID[r["home_tri"]],
            "away_team_id": TRI_TO_ID[r["away_tri"]],
            "home_tricode": r["home_tri"], "away_tricode": r["away_tri"],
            "final_home_score": r["espn_home_score"],
            "final_away_score": r["espn_away_score"],
            "game_date": r["game_date"], "espn_game_id": str(r["espn_game_id"]),
            "espn_final_home": r["espn_home_score"],
            "espn_final_away": r["espn_away_score"], "score_match": True,
            "n_events": 0, "n_possessions": 0, "n_periods": 0,
            "source": "espn_api",
        })
    ev = pd.concat(all_ev, ignore_index=True)
    poss = pd.concat(all_poss, ignore_index=True)
    for df_, name in [(ev, "events"), (poss, "possessions")]:
        outdir = BASE / name / "season=2026-27" / "season_type=regular_season"
        outdir.mkdir(parents=True, exist_ok=True)
        df_.to_parquet(outdir / "data.parquet", index=False)
    games_h = pd.DataFrame(game_rows)
    # merge into games.parquet if the core one exists
    gpath = BASE / "games.parquet"
    if gpath.exists():
        core = pd.read_parquet(gpath)
        core = core[core["season"] != "2026-27"]
        games_h = pd.concat([core, games_h], ignore_index=True)
    games_h.to_parquet(gpath, index=False)
    report = {"holdout_reg_games": int(len(ok)), "fetch_failures": bad,
              "holdout_events": int(len(ev)), "holdout_possessions": int(len(poss)),
              "preseason_games_listed": int(len(pre)),
              "per_game_qc": qc}
    (BASE / "qc_holdout.json").write_text(json.dumps(report, default=str))
    print(f"holdout: games={len(ok)} events={len(ev)} poss={len(poss)}")


if __name__ == "__main__":
    main()
