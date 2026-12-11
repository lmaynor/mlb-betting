#!/usr/bin/env python
"""Build the two data extracts for the RES-14 pc-fit-package.

Run HERE (coordinator machine) only; the shipped package contains the CSVs this
produces. Sources:

  data/board_panel.csv
    Population: exactly the RES-12 Run 2 census population (EVSweep board
    archives, game days <= 2026-11-17, rows with has_line, a line, a production
    p_over_model and a best_over_odds), re-extracted from
    gs://concrete-crow-445205-m4-mlb-data/EVSweep/{nba,nhl,nfl}_props/archive/
    with the price / peer / sharp / commence fields the census dropped, merged
    back to the census per-row routing (run2/per_row_results.csv), and settled
    against the banked box-score masters in
    ~/workspace/beezy/p8-screen-cache/masters/ (NBA hoopR mirror, NHL
    skater/goalie mirrors, nflverse 2026 + schedules).

  data/screen_panel.csv
    The RES-12 Run 3 input (RES-09 lineage out-of-sample settled panel),
    renamed only: league->sport, p_cons->p_mkt.

Settlement (v3, opponent-verified): the archive day is the CT board day, which
is NOT the master's date convention, so rows are matched on the game's own
date derived from the row's `commence` timestamp (NBA hoopR mirror: the UTC
date of commence; NHL mirror and nflverse: the local/ET game date), with a
+/-1 day fallback. A match settles ONLY if the matched game's teams contain
both the row's team and its opponent (NBA tricodes mapped PHX->PHO, NOP->NOR,
UTA->UTH for the hoopR mirror). If two candidate dates both verify with
different stat lines (same-opponent back-to-backs), the row is left unsettled
as ambiguous. Unverified or missing matches stay unsettled; all cases are
counted in the build log. Outcome = 1 if the player's actual stat value >
line, 0 if <, blank on a push.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
BEEZY = os.path.expanduser("~/workspace/beezy")
CACHE = os.path.join(BEEZY, "p8-screen-cache", "masters")
BUCKET = "gs://concrete-crow-445205-m4-mlb-data"
GCLOUD = os.path.expanduser("~/google-cloud-sdk/bin/gcloud")
DAY_MAX = "2026-11-17"
SPORTS = {"nba": "nba_props", "nhl": "nhl_props", "nfl": "nfl_props"}
CENSUS_CSV = os.path.join(BEEZY, "res12-run-outputs", "run2", "per_row_results.csv")
RUN3_CSV = os.path.join(BEEZY, "res12-run-outputs", "run3", "res12_input.csv")
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}
ET = ZoneInfo("America/New_York")
# archive/board tricode -> hoopR master tricode
NBA_TEAM_FIX = {"PHX": "PHO", "NOP": "NOR", "UTA": "UTH"}


def norm_name(name: str) -> str:
    if not isinstance(name, str):
        return ""
    s = name.lower().replace(".", " ").replace("'", "").replace("-", " ")
    return " ".join(t for t in s.split() if t not in SUFFIXES)


def am_to_dec(o: float) -> float:
    o = float(o)
    return 1.0 + (100.0 / abs(o) if o < 0 else o / 100.0)


def am_to_prob(o: float) -> float:
    o = float(o)
    return (-o) / (-o + 100.0) if o < 0 else 100.0 / (o + 100.0)


def gcloud_ls(prefix: str) -> list[str]:
    r = subprocess.run([GCLOUD, "storage", "ls", prefix], capture_output=True, text=True, timeout=180)
    return [ln.strip() for ln in r.stdout.splitlines() if ln.strip().endswith(".json")]


def commence_dates(commence: str | None) -> tuple[str | None, str | None]:
    """(UTC date, ET date) of an ISO commence timestamp."""
    if not commence:
        return None, None
    try:
        dt = datetime.fromisoformat(str(commence).replace("Z", "+00:00"))
    except ValueError:
        return None, None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.date().isoformat(), dt.astimezone(ET).date().isoformat()


# ---------------------------------------------------------------- masters
def load_nba() -> tuple[pd.DataFrame, dict]:
    box = pd.read_csv(os.path.join(CACHE, "player_boxscores_master.csv"),
                      usecols=["game_id", "date", "team_abbr", "name", "points", "rebounds",
                               "assists", "three_points_made", "steals", "blocks"])
    box["player_norm"] = box["name"].map(norm_name)
    box["pra"] = box["points"] + box["rebounds"] + box["assists"]
    box["pr"] = box["points"] + box["rebounds"]
    box["pa"] = box["points"] + box["assists"]
    box["ra"] = box["rebounds"] + box["assists"]
    box = box.rename(columns={"three_points_made": "threes"})
    games = pd.read_csv(os.path.join(CACHE, "games_master.csv"),
                        usecols=["game_id", "date", "away_abbr", "home_abbr"])
    gmap = {r["game_id"]: (str(r["date"]), r["away_abbr"], r["home_abbr"])
            for r in games.to_dict("records")}
    return box, gmap


def load_nhl() -> tuple[pd.DataFrame, dict]:
    sk = pd.read_csv(os.path.join(CACHE, "skater_boxscores_master.csv"),
                     usecols=["game_id", "date", "team_abbr", "name", "goals", "assists",
                              "points", "sog", "blocked_shots", "power_play_points"])
    sk["player_norm"] = sk["name"].map(norm_name)
    sk = sk.rename(columns={"sog": "shots_on_goal", "power_play_points": "pp_points"})
    sk["saves"] = np.nan
    go = pd.read_csv(os.path.join(CACHE, "goalie_boxscores_master.csv"),
                     usecols=["game_id", "date", "team_abbr", "name", "saves"])
    go["player_norm"] = go["name"].map(norm_name)
    for c in ["goals", "assists", "points", "shots_on_goal", "blocked_shots", "pp_points"]:
        go[c] = np.nan
    cols = ["game_id", "date", "team_abbr", "player_norm", "goals", "assists", "points",
            "shots_on_goal", "blocked_shots", "pp_points", "saves"]
    m = pd.concat([sk[cols], go[cols]], ignore_index=True)
    gmap: dict[str, tuple[str, frozenset]] = {}
    for gid, grp in m.groupby("game_id"):
        gmap[gid] = (str(grp["date"].iloc[0]), frozenset(grp["team_abbr"].unique()))
    return m, gmap


def load_nfl() -> pd.DataFrame:
    ps = pd.read_parquet(os.path.join(CACHE, "player_stats_2026.parquet"))
    sch = pd.read_parquet(os.path.join(CACHE, "schedules.parquet"), columns=["game_id", "gameday"])
    ps = ps.merge(sch, on="game_id", how="left")
    ps["player_norm"] = ps["player_display_name"].map(norm_name)
    out = pd.DataFrame({
        "date": ps["gameday"].astype(str), "team_abbr": ps["team"],
        "opp_abbr": ps["opponent_team"], "player_norm": ps["player_norm"],
        "rec_yds": ps["receiving_yards"], "receptions": ps["receptions"],
        "rush_yds": ps["rushing_yards"], "rush_attempts": ps["carries"],
        "pass_attempts": ps["attempts"], "pass_completions": ps["completions"],
        "pass_yds": ps["passing_yards"], "pass_tds": ps["passing_tds"],
        "interceptions": ps["passing_interceptions"],
        "anytime_td": ((ps["rushing_tds"].fillna(0) + ps["receiving_tds"].fillna(0)) >= 1).astype(float),
    })
    return out


STAT_VALUE_COL = {
    "nba": {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes",
            "pra": "pra", "pr": "pr", "pa": "pa", "ra": "ra", "steals": "steals", "blocks": "blocks"},
    "nhl": {"goals": "goals", "assists": "assists", "points": "points", "sog": "shots_on_goal",
            "shots_on_goal": "shots_on_goal", "blocked_shots": "blocked_shots",
            "pp_points": "pp_points", "saves": "saves"},
    "nfl": {"rec_yds": "rec_yds", "receptions": "receptions", "rush_yds": "rush_yds",
            "rush_attempts": "rush_attempts", "pass_attempts": "pass_attempts",
            "pass_completions": "pass_completions", "pass_yds": "pass_yds",
            "pass_tds": "pass_tds", "interceptions": "interceptions", "anytime_td": "anytime_td"},
}


def settle(panel: pd.DataFrame, nba_box, nba_games, nhl, nhl_games, nfl) -> tuple[pd.DataFrame, dict]:
    stats = Counter()
    # (player_norm, date) -> master record (with game_id + stat values)
    def index(df):
        idx = {}
        for rec in df.to_dict("records"):
            idx.setdefault((rec["player_norm"], str(rec["date"])), []).append(rec)
        return idx
    idx = {"nba": index(nba_box), "nhl": index(nhl), "nfl": index(nfl)}

    def shift(d: str, n: int) -> str:
        return (date.fromisoformat(d) + timedelta(days=n)).isoformat()

    actuals, outcomes, methods = [], [], []
    for r in panel.to_dict("records"):
        sport = r["sport"]
        col = STAT_VALUE_COL.get(sport, {}).get(r["stat_raw"])
        val, outcome, method = np.nan, np.nan, ""
        if col is None:
            stats[f"{sport}_stat_unmapped"] += 1
            actuals.append(val); outcomes.append(outcome); methods.append(method); continue
        utc_d, et_d = r.get("utc_date"), r.get("et_date")
        target = et_d if sport == "nfl" else utc_d
        if not target:
            stats[f"{sport}_no_commence"] += 1
            actuals.append(val); outcomes.append(outcome); methods.append(method); continue
        team_fix = NBA_TEAM_FIX if sport == "nba" else {}
        want_team = team_fix.get(r.get("team"), r.get("team"))
        want_opp = team_fix.get(r.get("opp"), r.get("opp"))
        # Candidate dates in convention order: NBA mirror dates are the UTC date
        # of tip; the NHL mirror and nflverse use the local (ET) game date.
        base = utc_d if sport == "nba" else et_d
        cands = [base, shift(base, -1), shift(base, 1)]
        if sport == "nhl" and utc_d not in cands:
            cands.insert(1, utc_d)
        verified: dict[str, float] = {}
        for cand in cands:
            for rec in idx[sport].get((r["player_norm"], cand), []):
                if sport == "nfl":
                    ok = (rec["team_abbr"] == r.get("team") and rec["opp_abbr"] == r.get("opp"))
                elif sport == "nba":
                    g = nba_games.get(rec["game_id"])
                    ok = bool(g) and want_team in (g[1], g[2]) and want_opp in (g[1], g[2])
                else:
                    g = nhl_games.get(rec["game_id"])
                    ok = bool(g) and want_opp in g[1] and rec["team_abbr"] == r.get("team")
                if not ok:
                    continue
                v = rec.get(col)
                if v is None or (isinstance(v, float) and np.isnan(v)):
                    continue
                verified[cand] = float(v)
        settled = False
        if verified:
            if len(set(verified.values())) > 1:
                # Same-opponent games on adjacent dates verify on 2+ dates with
                # different stat lines: ambiguous, leave unsettled.
                stats[f"{sport}_conflict_dropped"] += 1
            else:
                cand = next(c for c in cands if c in verified)
                val = verified[cand]
                outcome = 1.0 if val > r["line"] else (0.0 if val < r["line"] else np.nan)
                if np.isnan(outcome):
                    stats[f"{sport}_push"] += 1
                method = "target" if cand == base else ("minus1" if cand < base else "plus1")
                stats[f"{sport}_verified_{method}"] += 1
                settled = True
        if not settled:
            stats[f"{sport}_unsettled"] += 1
        actuals.append(val); outcomes.append(outcome); methods.append(method)
    panel = panel.copy()
    panel["actual_value"] = actuals
    panel["outcome"] = outcomes
    panel["settle_method"] = methods
    return panel, dict(stats)


# ---------------------------------------------------------------- panels
def build_board(env) -> tuple[pd.DataFrame, dict]:
    rows = []
    files_used = {}
    with tempfile.TemporaryDirectory() as td:
        for sport, pref in SPORTS.items():
            keys = sorted(gcloud_ls(f"{BUCKET}/EVSweep/{pref}/archive/"))
            days = [k.rsplit("/", 1)[-1][:-5] for k in keys if k.rsplit("/", 1)[-1][:-5] <= DAY_MAX]
            files_used[sport] = days
            for day in days:
                dst = os.path.join(td, f"{sport}_{day}.json")
                subprocess.run([GCLOUD, "storage", "cp", f"{BUCKET}/EVSweep/{pref}/archive/{day}.json", dst],
                               capture_output=True, text=True, timeout=300, env=env, check=True)
                arch = json.load(open(dst))
                for r in (arch.get("rows") or {}).values():
                    if not r.get("has_line") or r.get("line") is None:
                        continue
                    if r.get("p_over_model") is None or r.get("best_over_odds") is None:
                        continue
                    if r.get("p_cons_w_over") is not None:
                        p_peer, n_peer, peer_src = float(r["p_cons_w_over"]), int(r.get("n_cons_w") or 0), "p_cons_w_over"
                    elif r.get("p_over_market") is not None:
                        p_peer, n_peer, peer_src = float(r["p_over_market"]), int(r.get("n_books") or 0), "p_over_market"
                    else:
                        p_peer, n_peer, peer_src = None, 0, None
                    utc_d, et_d = commence_dates(r.get("commence"))
                    rows.append({
                        "sport": sport, "day": day, "player": r.get("player"),
                        "player_norm": r.get("player_norm"), "team": r.get("team"), "opp": r.get("opp"),
                        "game_key": r.get("game_key"), "commence": r.get("commence"),
                        "utc_date": utc_d, "et_date": et_d,
                        "stat_raw": r.get("stat"), "line": float(r["line"]),
                        "p_model": float(r["p_over_model"]),
                        "p_over_market": (float(r["p_over_market"]) if r.get("p_over_market") is not None else np.nan),
                        "p_over_blend": (float(r["p_over_blend"]) if r.get("p_over_blend") is not None else np.nan),
                        "best_over_odds": float(r["best_over_odds"]),
                        "best_over_dec": am_to_dec(r["best_over_odds"]),
                        "q_book": am_to_prob(r["best_over_odds"]),
                        "best_over_book": r.get("best_over_book"),
                        "p_peer_med": p_peer, "peer_src": peer_src, "n_peer_books": n_peer,
                        "has_sharp_peer": bool((r.get("n_sharp") or 0) >= 1),
                        "sharp_ref_book": r.get("p_sharp_ref_book"),
                        "cons_disp": (float(r["cons_disp"]) if r.get("cons_disp") is not None else np.nan),
                        "model_src": r.get("nba_model") or r.get("nhl_model"),
                        "engine": r.get("engine"),
                    })
    panel = pd.DataFrame(rows)
    log = {"archive_files": files_used, "rows_extracted": int(len(panel))}

    cen = pd.read_csv(CENSUS_CSV)
    key = ["sport", "day", "player", "stat_raw"]
    cen["line_key"] = cen["line"].round(2)
    panel["line_key"] = panel["line"].round(2)
    dup_keys = cen.duplicated(subset=key + ["line_key"], keep=False)
    log["census_dup_key_rows_dropped"] = int(dup_keys.sum())
    cen_clean = cen[~dup_keys]
    merged = panel.merge(
        cen_clean[key + ["line_key", "stat", "routing", "reason_code", "stage", "damped", "default_driven"]],
        on=key + ["line_key"], how="left", suffixes=("", "_census"))
    log["census_rows"] = int(len(cen))
    log["census_merge_matched"] = int(merged["stage"].notna().sum())
    merged = merged.drop(columns=["line_key"]).rename(columns={"stat": "stat_census"})
    return merged, log


def build_screen() -> tuple[pd.DataFrame, dict]:
    df = pd.read_csv(RUN3_CSV)
    out = pd.DataFrame({
        "sport": df["league"], "stat": df["stat"], "game_date": df["game_date"],
        "player": df["player"], "line": df["line"], "p_model": df["p_model"],
        "p_mkt": df["p_cons"], "n_books": df["n_books"], "dispersion": df["dispersion"],
        "med_over_dec": df["med_over_dec"], "med_under_dec": df["med_under_dec"],
        "outcome": df["outcome"],
    })
    return out, {"rows": int(len(out)), "dates": [str(out["game_date"].min()), str(out["game_date"].max())]}


def main():
    env = dict(os.environ)
    env.setdefault("GOOGLE_APPLICATION_CREDENTIALS",
                   os.path.expanduser("~/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json"))
    board, log = build_board(env)
    nba_box, nba_games = load_nba()
    nhl, nhl_games = load_nhl()
    nfl = load_nfl()
    board, settle_stats = settle(board, nba_box, nba_games, nhl, nhl_games, nfl)
    log["settlement"] = settle_stats
    log["settled_rows"] = int(board["outcome"].notna().sum())
    board.to_csv(os.path.join(PKG, "data", "board_panel.csv"), index=False)
    screen, slog = build_screen()
    screen.to_csv(os.path.join(PKG, "data", "screen_panel.csv"), index=False)
    log["screen_panel"] = slog
    with open(os.path.join(HERE, "build_log.json"), "w") as f:
        json.dump(log, f, indent=1)
    print(json.dumps({k: v for k, v in log.items() if k != "archive_files"}, indent=1))
    print("board rows:", len(board), "by sport:", board["sport"].value_counts().to_dict())
    print("settled by sport:", board[board["outcome"].notna()]["sport"].value_counts().to_dict())
    s3 = board[board["stage"].isin(["stage3_veto", "stage3_damped_pass"])]
    print("stage3 rows:", len(s3), "settled share by sport:",
          s3.groupby("sport")["outcome"].apply(lambda s: round(float(s.notna().mean()), 3)).to_dict())


if __name__ == "__main__":
    main()
