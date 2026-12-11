#!/usr/bin/env python3
"""Exact WOWY attempt splits from shift segments + the res07 PBP shot bank.

Byproduct of the QoC/QoT lane: the segment machinery attributes every shot
attempt (sog + miss + block + goal = Corsi attempts) in the res07-work PBP
bank to the exact on-ice skater sets. For each player and each of his top-3
linemates by shared TOI (from the QoC matrices), bank attempts for/against
with the mate on ice vs without him, at 5v5 and all-situations scopes.
Soundness gate: per-player 5v5 attempt totals are reconciled against the
BNK-18 MoneyPuck on-ice attempt counts; the match rate goes in the report.
"""
import json
import os

import numpy as np
import pandas as pd

BASE = os.path.expanduser("~/workspace/beezy/nhl-advanced")
SHOTS = os.path.expanduser("~/workspace/beezy/res07-work/data/nhlroot/NHL/shots/shots_{s}.csv")
SEASON_LABEL = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
MIN_PAIR_TOI = 600.0


def mmss(s):
    if s is None:
        return None
    p = str(s).split(":")
    return int(p[0]) * 60 + int(p[1]) if len(p) == 2 else None


def merge_intervals(intervals):
    intervals.sort()
    out = []
    for s, e in intervals:
        if out and s <= out[-1][1]:
            if e > out[-1][1]:
                out[-1][1] = e
        else:
            out.append([s, e])
    return out


def season_tid_map(start):
    """NHL teamId -> abbrev, derived from the season's own JSON bank (needed
    to attribute shots in HTML-fallback games, whose shifts carry no ids)."""
    import glob as g

    out = {}
    for path in sorted(g.glob(os.path.join(BASE, "raw_shifts", str(start), "*.json")))[:80]:
        with open(path) as f:
            d = json.load(f)
        for r in d.get("data", []):
            out[r["teamId"]] = r["teamAbbrev"]
        if len(out) >= 32:
            break
    return out


def game_segments(gid, start, goalies, tid_map=None):
    """Return (period -> (starts, active, plist, sides, counts), team_id->side)
    or None if the game has no usable shift data."""
    path = os.path.join(BASE, "raw_shifts", str(start), f"{gid}.json")
    rows = []
    team_side = {}
    if os.path.exists(path):
        with open(path) as f:
            d = json.load(f)
        for r in d.get("data", []):
            if r["period"] >= 5 or r["playerId"] in goalies:
                continue
            st, en = mmss(r["startTime"]), mmss(r["endTime"])
            if st is None or en is None or en <= st:
                continue
            rows.append((r["playerId"], r["teamAbbrev"], r["period"], st, en))
            team_side[r["teamId"]] = r["teamAbbrev"]
    if not rows:
        hp = os.path.join(BASE, f"qoc_shifts_html_{start}.parquet")
        if os.path.exists(hp):
            hdf = pd.read_parquet(hp)
            g = hdf[hdf["game_id"] == gid]
            for r in g.itertuples():
                if int(r.player_id) in goalies:
                    continue
                rows.append((int(r.player_id), r.team_abbr, int(r.period),
                             int(r.start_sec), int(r.end_sec)))
    if not rows:
        return None
    teams = sorted({t for _, t, _, _, _ in rows})
    if len(teams) != 2:
        return None
    side_of_team = {t: k for k, t in enumerate(teams)}
    side_of_tid = {tid: side_of_team[t] for tid, t in team_side.items()}
    if tid_map:
        for tid, abbr in tid_map.items():
            if abbr in side_of_team and tid not in side_of_tid:
                side_of_tid[tid] = side_of_team[abbr]
    per_player = {}
    team_of = {}
    for pid, team, per, s, e in rows:
        per_player.setdefault(pid, {}).setdefault(per, []).append((s, e))
        team_of[pid] = team
    merged = {pid: {per: merge_intervals(v) for per, v in pers.items()}
              for pid, pers in per_player.items()}
    periods = {}
    for per in sorted({p for m in merged.values() for p in m}):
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
        active = np.zeros((len(b) - 1, len(plist)), dtype=bool)
        for j, pid in enumerate(plist):
            for s, e in merged[pid][per]:
                active[np.searchsorted(b, s):np.searchsorted(b, e), j] = True
        sides = np.array([side_of_team[team_of[p]] for p in plist])
        counts = np.stack([(active[:, sides == k]).sum(axis=1) for k in (0, 1)], axis=1)
        periods[per] = (b, active, plist, sides, counts)
    return periods, side_of_tid


def process_season(start):
    goalies = set(pd.read_csv(os.path.join(BASE, "raw", f"mp_goalies_{start}.csv"))["playerId"].astype(int))
    z = np.load(os.path.join(BASE, f"qoc_matrices_{start}.npz"))
    pids = z["player_ids"]
    pos = {int(p): i for i, p in enumerate(pids)}
    top_mates = {}
    for scope, key in (("5v5", "mate_5v5"), ("all", "mate_all")):
        m = z[key].copy()
        np.fill_diagonal(m, 0)
        top = {}
        for i, p in enumerate(pids):
            row = m[i]
            if row.max() <= 0:
                continue
            mates = np.argsort(row)[::-1][:3]
            top[int(p)] = {int(pids[j]): float(row[j]) for j in mates if row[j] > 0}
        top_mates[scope] = top

    tid_map = season_tid_map(start)
    shots = pd.read_csv(SHOTS.format(s=start))
    shots = shots[shots["game_id"].astype(str).str[4:6] == "02"]
    shots = shots[shots["period"] <= 4]
    # totals[p][scope] = [att_for, att_against]; pair[(p, mate, scope)] = [with_for, with_against]
    totals = {}
    pair = {}
    games_used = 0
    for gid, gshots in shots.groupby("game_id"):
        seg = game_segments(int(gid), start, goalies, tid_map)
        if seg is None:
            continue
        periods, side_of_tid = seg
        games_used += 1
        for r in gshots.itertuples():
            per = int(r.period)
            if per not in periods:
                continue
            b, active, plist, sides, counts = periods[per]
            k = int(np.searchsorted(b, int(r.time_sec), side="right") - 1)
            if k < 0 or k >= len(b) - 1:
                continue
            shoot_side = side_of_tid.get(int(r.team_id))
            if shoot_side is None:
                continue
            on_idx = np.where(active[k])[0]
            on = [plist[j] for j in on_idx]
            if not on:
                continue
            on_side = {plist[j]: int(sides[j]) for j in on_idx}
            for scope in ("all", "5v5"):
                if scope == "5v5" and not (counts[k, 0] == 5 and counts[k, 1] == 5):
                    continue
                for pid in on:
                    t = totals.setdefault((pid, scope), [0, 0])
                    mine = on_side[pid] == shoot_side
                    t[0 if mine else 1] += 1
                    mates = top_mates[scope].get(pid)
                    if mates:
                        on_set = set(on)
                        for mate in mates:
                            if mate in on_set:
                                pw = pair.setdefault((pid, mate, scope), [0, 0])
                                pw[0 if mine else 1] += 1
    # assemble output
    names = {}
    tb = pd.read_csv(os.path.join(BASE, "player_strength_toi.csv"))
    tb = tb[tb["season_start"] == start].set_index("player_id")
    for p in tb.index:
        names[int(p)] = tb.loc[p, "name"]
    rows = []
    for (pid, mate, scope), (wf, wa) in pair.items():
        toi_with = top_mates[scope][pid][mate]
        if toi_with < MIN_PAIR_TOI:
            continue
        tf, ta = totals.get((pid, scope), [0, 0])
        wof, woa = tf - wf, ta - wa
        rows.append({
            "player_id": pid, "player_name": names.get(pid, ""),
            "season": SEASON_LABEL[start], "season_start": start, "scope": scope,
            "mate_id": mate, "mate_name": names.get(mate, ""),
            "toi_with_sec": round(toi_with, 1),
            "att_for_with": wf, "att_against_with": wa,
            "cf_pct_with": round(wf / (wf + wa), 4) if wf + wa else None,
            "att_for_without": wof, "att_against_without": woa,
            "cf_pct_without": round(wof / (wof + woa), 4) if wof + woa else None,
        })
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(BASE, f"wowy_partial_{start}.csv"), index=False)
    # soundness: our 5v5 attempt totals vs BNK-18 MoneyPuck on-ice attempts
    onice = pd.read_csv(os.path.join(BASE, "player_onice.csv"))
    onice = onice[(onice["season_start"] == start) & (onice["situation"] == "5on5")].set_index("player_id")
    chk = []
    for (pid, scope), (tf, ta) in totals.items():
        if scope != "5v5" or pid not in onice.index:
            continue
        bf, ba = onice.loc[pid, "shot_attempts_for"], onice.loc[pid, "shot_attempts_against"]
        if bf + ba >= 200:
            chk.append((abs(tf - bf) / bf, abs(ta - ba) / ba))
    chk = np.array(chk)
    stats = {"season": SEASON_LABEL[start], "wowy_rows": int(len(out)),
             "games_used": games_used,
             "att_recon_n": int(len(chk)),
             "att_recon_median_abs_pct_diff": float(np.median(chk)) if len(chk) else None,
             "att_recon_within_5pct": float((chk.max(axis=1) <= 0.05).mean()) if len(chk) else None}
    with open(os.path.join(BASE, f"wowy_validation_{start}.json"), "w") as f:
        json.dump(stats, f, indent=1)
    print(json.dumps(stats, indent=1))
    return out


if __name__ == "__main__":
    import sys
    for s in [int(x) for x in sys.argv[1:]] or [2024, 2025, 2023]:
        process_season(s)
    parts = []
    for s in (2023, 2024, 2025):
        p = os.path.join(BASE, f"wowy_partial_{s}.csv")
        if os.path.exists(p):
            parts.append(pd.read_csv(p))
    if parts:
        full = pd.concat(parts, ignore_index=True).sort_values(
            ["season_start", "scope", "player_id", "toi_with_sec"],
            ascending=[True, True, True, False])
        full.to_csv(os.path.join(BASE, "wowy_splits.csv"), index=False)
        print("wowy_splits.csv rows:", len(full))
