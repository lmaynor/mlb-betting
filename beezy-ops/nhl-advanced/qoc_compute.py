#!/usr/bin/env python3
"""Compute QoC / QoT from banked NHL shiftcharts (BNK-18 fallback lane).

Per game: skater shifts (goalies excluded via the MoneyPuck goalie id list)
are union-merged per player and period, then swept into elementary segments
with a constant on-ice set per team. Segment lengths accumulate into shared
TOI matrices (player x opponent, player x teammate) at two scopes:
  5v5  - segments where both teams have exactly 5 skaters on ice
  all  - every segment (all situations)
Quality flavors banked for both QoC and QoT:
  (a) toi_share - the other player's TOI share of his own team's total skater
      TOI (NST-style proxy), computed from this reconstruction, stint-weighted
      for traded players
  (b) xgf - the other player's on-ice xGF% from the BNK-18 MoneyPuck bank
      (5on5 row for the 5v5 scope, all row for the all scope); players absent
      from the bank are filled with 0.50 and counted
Outputs per season: qoc_partial_<start>.csv rows + qoc_validation_<start>.json.
A final merge step (run with --merge) writes qoc_qot.csv.
"""
import argparse
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

BASE = os.path.expanduser("~/workspace/beezy/nhl-advanced")
SEASON_LABEL = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}


def mmss(s):
    if s is None:
        return None
    p = str(s).split(":")
    return int(p[0]) * 60 + int(p[1]) if len(p) == 2 else None


def load_game_shifts(gid, start):
    """Return skater+goalie shift rows for one game from the JSON bank,
    or None if the game is an empty feed-gap game (handled by HTML fallback)."""
    path = os.path.join(BASE, "raw_shifts", str(start), f"{gid}.json")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        d = json.load(f)
    if not d.get("data"):
        return None
    rows = []
    for r in d["data"]:
        if r["period"] >= 5:  # shootout rows are not TOI
            continue
        st, en = mmss(r["startTime"]), mmss(r["endTime"])
        if st is None or en is None or en <= st:
            continue
        rows.append((r["playerId"], r["teamAbbrev"], r["period"], st, en))
    return rows


def merge_intervals(intervals):
    """Union-merge overlapping [start, end) intervals for one player-period."""
    intervals.sort()
    out = []
    for s, e in intervals:
        if out and s <= out[-1][1]:
            if e > out[-1][1]:
                out[-1][1] = e
        else:
            out.append([s, e])
    return out


def process_season(start, game_ids=None):
    goalies = set(
        pd.read_csv(os.path.join(BASE, "raw", f"mp_goalies_{start}.csv"))["playerId"].astype(int)
    )
    files = sorted(glob.glob(os.path.join(BASE, "raw_shifts", str(start), "*.json")))
    html_path = os.path.join(BASE, f"qoc_shifts_html_{start}.parquet")
    html_games = {}
    if os.path.exists(html_path):
        hdf = pd.read_parquet(html_path)
        for gid, g in hdf.groupby("game_id"):
            html_games[int(gid)] = [
                (int(r.player_id), r.team_abbr, int(r.period), int(r.start_sec), int(r.end_sec))
                for r in g.itertuples()
            ]
    if game_ids is not None:
        want = set(game_ids)
        files = [f for f in files if int(os.path.basename(f)[:-5]) in want]

    # First pass: collect the skater universe and per-game structures.
    games = []  # (gid, {player: [(period, s, e)]}, {player: team})
    universe = set()
    missing_games = []
    for path in files:
        gid = int(os.path.basename(path)[:-5])
        rows = load_game_shifts(gid, start)
        if rows is None:
            if gid in html_games:
                rows = html_games[gid]
            else:
                missing_games.append(gid)
                continue
        per_player = {}
        team_of = {}
        for pid, team, per, s, e in rows:
            if pid in goalies:
                continue
            per_player.setdefault(pid, []).append((per, s, e))
            team_of[pid] = team
            universe.add(pid)
        games.append((gid, per_player, team_of))
    for gid, rows in html_games.items():
        if any(g == gid for g, _, _ in games):
            continue
        per_player, team_of = {}, {}
        for pid, team, per, s, e in rows:
            if pid in goalies:
                continue
            per_player.setdefault(pid, []).append((per, s, e))
            team_of[pid] = team
            universe.add(pid)
        games.append((gid, per_player, team_of))

    idx = {p: i for i, p in enumerate(sorted(universe))}
    n = len(idx)
    opp = {sc: np.zeros((n, n)) for sc in ("5v5", "all")}
    mate = {sc: np.zeros((n, n)) for sc in ("5v5", "all")}
    toi = {sc: np.zeros(n) for sc in ("5v5", "all")}
    stint_toi = {}  # (player, team) -> all-situations seconds
    team_toi = {}  # team -> total skater seconds (all situations)
    coverage = []  # per game: covered seconds vs expected

    for gid, per_player, team_of in games:
        teams = sorted(set(team_of.values()))
        if len(teams) != 2:
            continue
        side = {t: k for k, t in enumerate(teams)}
        # merged intervals per player per period
        merged = {}
        for pid, ivs in per_player.items():
            by_per = {}
            for per, s, e in ivs:
                by_per.setdefault(per, []).append((s, e))
            merged[pid] = {per: merge_intervals(v) for per, v in by_per.items()}
        periods = sorted({per for m in merged.values() for per in m})
        game_covered = 0.0
        game_expected = 0.0
        for per in periods:
            bounds = set()
            plist = []
            for pid, m in merged.items():
                if per in m:
                    plist.append(pid)
                    for s, e in m[per]:
                        bounds.add(s)
                        bounds.add(e)
            if not bounds:
                continue
            b = np.array(sorted(bounds))
            seg_len = np.diff(b).astype(float)
            nseg = len(seg_len)
            active = np.zeros((nseg, len(plist)), dtype=bool)
            for j, pid in enumerate(plist):
                for s, e in merged[pid][per]:
                    lo = np.searchsorted(b, s)
                    hi = np.searchsorted(b, e)
                    active[lo:hi, j] = True
            sides = np.array([side[team_of[p]] for p in plist])
            counts = np.stack(
                [(active[:, sides == k]).sum(axis=1) for k in (0, 1)], axis=1
            )  # nseg x 2 skater counts
            covered = seg_len[(counts[:, 0] > 0) | (counts[:, 1] > 0)].sum()
            game_covered += covered
            game_expected += (1200.0 if per <= 3 else float(b[-1]))
            gidx = np.array([idx[p] for p in plist])
            for scope in ("all", "5v5"):
                if scope == "5v5":
                    mask = (counts[:, 0] == 5) & (counts[:, 1] == 5)
                else:
                    mask = np.ones(nseg, dtype=bool)
                if not mask.any():
                    continue
                L = seg_len * mask
                toi[scope][gidx] += active.T @ L
                a0 = active[:, sides == 0]
                a1 = active[:, sides == 1]
                i0 = gidx[sides == 0]
                i1 = gidx[sides == 1]
                if len(i0) and len(i1):
                    w = a0.T @ (L[:, None] * a1)  # len(i0) x len(i1)
                    opp[scope][np.ix_(i0, i1)] += w
                    opp[scope][np.ix_(i1, i0)] += w.T
                for a, ii in ((a0, i0), (a1, i1)):
                    if len(ii):
                        mate[scope][np.ix_(ii, ii)] += a.T @ (L[:, None] * a)
        coverage.append((gid, game_covered, game_expected))
        # stint / team TOI from all-situations player TOI this game
        # (recompute from merged intervals directly)
        for pid, m in merged.items():
            secs = sum(e - s for ivs in m.values() for s, e in ivs)
            t = team_of[pid]
            stint_toi[(pid, t)] = stint_toi.get((pid, t), 0.0) + secs
            team_toi[t] = team_toi.get(t, 0.0) + secs

    # Quality flavor (a): stint-weighted TOI share
    qa = np.zeros(n)
    for (pid, t), secs in stint_toi.items():
        if team_toi.get(t):
            qa[idx[pid]] += secs * (secs / team_toi[t])
    tot = toi["all"].copy()
    # stint-weighted share must divide by the player's total TOI (use stint sums)
    stint_tot = np.zeros(n)
    for (pid, t), secs in stint_toi.items():
        stint_tot[idx[pid]] += secs
    with np.errstate(invalid="ignore", divide="ignore"):
        qa = np.where(stint_tot > 0, qa / np.where(stint_tot == 0, 1, stint_tot), 0.0)

    # Quality flavor (b): BNK-18 on-ice xGF%
    onice = pd.read_csv(os.path.join(BASE, "player_onice.csv"))
    onice = onice[onice["season_start"] == start]
    qb = {}
    filled = {}
    for scope, sit in (("5v5", "5on5"), ("all", "all")):
        sub = onice[onice["situation"] == sit].set_index("player_id")["xgf_pct"]
        v = np.full(n, 0.50)
        cnt = 0
        for p, i in idx.items():
            if p in sub.index:
                v[i] = float(sub.loc[p])
            else:
                cnt += 1
        qb[scope] = v
        filled[scope] = cnt

    names = {}
    toi_bank = pd.read_csv(os.path.join(BASE, "player_strength_toi.csv"))
    tb = toi_bank[toi_bank["season_start"] == start].set_index("player_id")
    for p in idx:
        if p in tb.index:
            names[p] = tb.loc[p, "name"]

    rows = []
    for scope in ("5v5", "all"):
        denom = toi[scope]
        # QoC/QoT are weighted means over SHARED ice time: the weights are the
        # shared-TOI matrix row sums (about 5x own TOI at 5v5), not own TOI.
        opp_den = opp[scope].sum(axis=1)
        mate_den = mate[scope].sum(axis=1) - denom  # diagonal is own TOI
        with np.errstate(invalid="ignore", divide="ignore"):
            do = np.where(opp_den == 0, 1, opp_den)
            dm = np.where(mate_den == 0, 1, mate_den)
            qoc_a = (opp[scope] @ qa) / do
            qoc_b = (opp[scope] @ qb[scope]) / do
            qot_a = (mate[scope] @ qa - qa * denom) / dm
            qot_b = (mate[scope] @ qb[scope] - qb[scope] * denom) / dm
        for p, i in idx.items():
            if denom[i] <= 0:
                continue
            rows.append(
                {
                    "player_id": p,
                    "player_name": names.get(p, ""),
                    "season": SEASON_LABEL[start],
                    "season_start": start,
                    "scope": scope,
                    "toi_sec": round(float(denom[i]), 1),
                    "opp_toi_sec": round(float(opp_den[i]), 1),
                    "mate_toi_sec": round(float(mate_den[i]), 1),
                    "qoc_toi_share": round(float(qoc_a[i]), 6),
                    "qoc_xgf": round(float(qoc_b[i]), 6),
                    "qot_toi_share": round(float(qot_a[i]), 6),
                    "qot_xgf": round(float(qot_b[i]), 6),
                }
            )
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(BASE, f"qoc_partial_{start}.csv"), index=False)

    # Save matrices for the WOWY pass and flavor correlation checks
    np.savez_compressed(
        os.path.join(BASE, f"qoc_matrices_{start}.npz"),
        player_ids=np.array(sorted(universe)),
        opp_5v5=opp["5v5"], mate_5v5=mate["5v5"],
        opp_all=opp["all"], mate_all=mate["all"],
        toi_5v5=toi["5v5"], toi_all=toi["all"], qa=qa,
        qb_5v5=qb["5v5"], qb_all=qb["all"],
    )

    # Validation
    val = {"season": SEASON_LABEL[start], "games_processed": len(games),
           "games_missing": missing_games, "skaters": n,
           "xgf_filled_league_mean": filled}
    cov = pd.DataFrame(coverage, columns=["game_id", "covered", "expected"])
    cov["shortfall"] = cov["expected"] - cov["covered"]
    val["games_full_coverage_within_5s"] = int((cov["shortfall"] <= 5).sum())
    val["games_total"] = int(len(cov))
    val["worst_shortfall_sec"] = float(cov["shortfall"].max()) if len(cov) else None
    merged_toi = out[out["scope"] == "5v5"][["player_id", "toi_sec"]].merge(
        tb.reset_index()[["player_id", "toi_ev_5on5_sec"]], on="player_id", how="inner"
    )
    m = merged_toi[merged_toi["toi_ev_5on5_sec"] >= 600]
    pct = (m["toi_sec"] - m["toi_ev_5on5_sec"]) / m["toi_ev_5on5_sec"] * 100
    val["toi_recon_n"] = int(len(m))
    val["toi_recon_median_pct_diff"] = float(pct.median())
    val["toi_recon_within_2pct"] = float((pct.abs() <= 2).mean())
    val["toi_recon_within_5pct"] = float((pct.abs() <= 5).mean())
    s5 = out[out["scope"] == "5v5"]
    big = s5[s5["toi_sec"] >= 18000]
    val["qoc_flavor_corr_5v5"] = float(big["qoc_toi_share"].corr(big["qoc_xgf"]))
    val["qot_flavor_corr_5v5"] = float(big["qot_toi_share"].corr(big["qot_xgf"]))
    with open(os.path.join(BASE, f"qoc_validation_{start}.json"), "w") as f:
        json.dump(val, f, indent=1)
    print(json.dumps(val, indent=1))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=None)
    ap.add_argument("--merge", action="store_true")
    args = ap.parse_args()
    if args.merge:
        parts = [pd.read_csv(os.path.join(BASE, f"qoc_partial_{s}.csv")) for s in (2023, 2024, 2025)]
        full = pd.concat(parts, ignore_index=True).sort_values(
            ["season_start", "scope", "player_id"]
        )
        full.to_csv(os.path.join(BASE, "qoc_qot.csv"), index=False)
        print("qoc_qot.csv rows:", len(full))
        return
    seasons = [args.season] if args.season else [2024, 2025, 2023]
    for s in seasons:
        process_season(s)


if __name__ == "__main__":
    main()
