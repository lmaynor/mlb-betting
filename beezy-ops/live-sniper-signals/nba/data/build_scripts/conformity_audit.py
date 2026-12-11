#!/usr/bin/env python3
"""Conformity audit for RUL-20261129-nba-data-layer-conformity items 2+3.

PART A: empirical bonus-FT rates from the events stream. For every
common defensive foul (foul_kind in {personal, take, loose_ball,
inbound}; shooting fouls always draw FTs and flagrant/clear-path/
away-from-play fouls draw by rule, so they are excluded from the rate
table and counted separately), record the defense's ENTERING penalty
counters (period count, final-2:00 count) and whether the foul drew
non-technical FTs for the offense. Stratified by regulation/OT and by
clock window. This is the ground truth the stored offense_in_bonus
flag must reproduce.

PART B: census of the STORED possessions state columns against an
independent reconstruction from the events stream:
  - team_fouls_period_offense/defense (sanity: must match ~100%)
  - offense_in_bonus vs the SPEC logic:
        (fd >= 4 in regulation, fd >= 3 in OT)
        OR (start_clock <= 120 AND final-2:00 entering count >= 1)
  - timeouts_remaining_offense/defense vs the RULE:
        periods 1-3: 7 - used; Q4: min(7 - used, 4) before 3:00,
        min(7 - used, 2) at/inside 3:00; OT: 2 - used this OT period.
Entering state for a possession = counters after processing every
event with local index < possession.first_idx (the stitcher's own
snapshot semantics). Usage: conformity_audit.py [--out PATH]
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
PENALTY = {"shooting", "personal", "take", "loose_ball", "clear_path",
           "flagrant_1", "flagrant_2", "away_from_play", "inbound"}
COMMON = {"personal", "take", "loose_ball", "inbound"}
SEASONS = ["2022-23", "2023-24", "2024-25", "2025-26"]
TYPES = ["regular_season", "playoffs"]


def timeouts_remaining(used_total, used_period, period, clock):
    if period >= 5:
        return max(0, 2 - used_period)
    rem = 7 - used_total
    if period == 4:
        rem = min(rem, 4 if clock > 180.0 else 2)
    return max(0, rem)


def load(season, stype, kind, cols=None):
    p = BASE / kind / f"season={season}" / f"season_type={stype}" / "data.parquet"
    return pd.read_parquet(p, columns=cols)


def game_state_walk(ev_g):
    """Yield (local_idx, row, pen, pen2, to_used_total, to_used_period)
    snapshots BEFORE processing each row, plus apply updates after.
    Counters are dicts keyed (team, period) / team. Implemented as a
    generator of pre-row counter copies is too slow; instead callers
    use walk_events with a callback."""
    raise NotImplementedError


def walk_game(ev_g, on_row_before):
    """Iterate one game's events in order; call on_row_before(i, row,
    state) BEFORE applying row i's foul/timeout updates. state is a
    dict of live counter dicts (read-only for the callback)."""
    pen, pen2 = {}, {}
    to_tot, to_per = {}, {}
    state = {"pen": pen, "pen2": pen2, "to_tot": to_tot, "to_per": to_per}
    rows = ev_g.to_dict("records")
    for i, r in enumerate(rows):
        on_row_before(i, r, state)
        if r["event_type"] == "FOUL" and r.get("foul_kind") in PENALTY \
                and int(r["team_id"]) > 0:
            key = (int(r["team_id"]), int(r["period"]))
            pen[key] = pen.get(key, 0) + 1
            if float(r["clock_seconds"]) <= 120.0:
                pen2[key] = pen2.get(key, 0) + 1
        if r["event_type"] == "TIMEOUT" \
                and int(r.get("timeout_team_id") or 0) > 0 \
                and "challenge" not in str(r.get("event_subtype") or "").lower():
            t = int(r["timeout_team_id"])
            to_tot[t] = to_tot.get(t, 0) + 1
            key = (t, int(r["period"]))
            to_per[key] = to_per.get(key, 0) + 1
    return state


# ---------------------------------------------------------------- PART A
def part_a():
    rates = {}
    excluded = {"shooting": 0, "flagrant_1": 0, "flagrant_2": 0,
                "clear_path": 0, "away_from_play": 0}
    unattached = 0
    for season in ["2022-23", "2025-26"]:
        ev = load(season, "regular_season", "events")
        po = load(season, "regular_season", "possessions",
                  cols=["possession_id", "offense_team_id"])
        off_of = dict(zip(po.possession_id, po.offense_team_id))
        for g, ev_g in ev.groupby("game_id", sort=True):
            ev_g = ev_g.sort_values("event_seq", kind="mergesort") \
                .reset_index(drop=True)
            rows = ev_g.to_dict("records")
            # forward FT scan helper
            def drew_fts(i, foul_team):
                for j in range(i + 1, len(rows)):
                    rj = rows[j]
                    if rj["event_type"] in ("SUBSTITUTION", "BLOCK",
                                            "STEAL", "ASSIST",
                                            "INSTANT_REPLAY"):
                        continue
                    if rj["event_type"] == "FREE_THROW" \
                            and int(rj["team_id"]) != foul_team \
                            and rj.get("ft_kind") in ("standard",
                                                      "and1_or_single"):
                        return True
                    return False
                return False

            def cb(i, r, state):
                if r["event_type"] != "FOUL":
                    return
                fk = r.get("foul_kind")
                if fk not in PENALTY:
                    return
                if fk not in COMMON:
                    excluded[fk] = excluded.get(fk, 0) + 1
                    return
                pid = r.get("possession_id")
                if pid is None or pd.isna(pid):
                    nonlocal_unattached[0] += 1
                    return
                off = off_of.get(int(pid))
                team = int(r["team_id"])
                if off is None or team == off:
                    return  # offensive foul: never draws FTs
                per = int(r["period"])
                clk = float(r["clock_seconds"])
                key = (team, per)
                pe = state["pen"].get(key, 0)
                p2 = state["pen2"].get(key, 0)
                drew = drew_fts(i, team)
                bucket = ("OT" if per >= 5 else "REG",
                          "le120" if clk <= 120.0 else "gt120",
                          min(pe, 5), min(p2, 2))
                cell = rates.setdefault(bucket, [0, 0])
                cell[0] += int(drew)
                cell[1] += 1

            nonlocal_unattached = [0]
            walk_game(ev_g, cb)
            unattached += nonlocal_unattached[0]
    out = {}
    for (pc, win, pe, p2), (drew, n) in sorted(rates.items()):
        out[f"{pc}|{win}|pen_ent={pe}|pen2_ent={p2}"] = {
            "n": n, "drew": drew, "rate": round(drew / n, 4) if n else None}
    return {"rates": out, "excluded_rule_fouls": excluded,
            "common_fouls_unattached": unattached}


# ---------------------------------------------------------------- PART B
def expected_state(po_row, state):
    per = int(po_row["start_period"])
    clk = float(po_row["start_clock_seconds"])
    off = int(po_row["offense_team_id"])
    deff = int(po_row["defense_team_id"])
    fo = state["pen"].get((off, per), 0)
    fd = state["pen"].get((deff, per), 0)
    f2o = state["pen2"].get((off, per), 0)
    f2d = state["pen2"].get((deff, per), 0)
    thr = 3 if per >= 5 else 4
    bonus = bool(fd >= thr or (clk <= 120.0 and f2d >= 1))
    to_off = timeouts_remaining(state["to_tot"].get(off, 0),
                                 state["to_per"].get((off, per), 0), per, clk)
    to_def = timeouts_remaining(state["to_tot"].get(deff, 0),
                                 state["to_per"].get((deff, per), 0), per, clk)
    return {"fo": fo, "fd": fd, "f2o": f2o, "f2d": f2d, "bonus": bonus,
            "to_off": to_off, "to_def": to_def}


def part_b():
    census = {}
    for season in SEASONS:
        for stype in TYPES:
            ev = load(season, stype, "events")
            po = load(season, stype, "possessions")
            c = {"possessions": int(len(po)), "fouls_mismatch": 0,
                 "bonus_disagree": 0, "bonus_ot_fd3": 0,
                 "bonus_final2_missed": 0, "bonus_other": 0,
                 "timeouts_disagree": 0, "timeouts_max_abs_diff": 0}
            for g, po_g in po.groupby("game_id", sort=True):
                ev_g = ev[ev.game_id == g].sort_values(
                    "event_seq", kind="mergesort").reset_index(drop=True)
                poss_by_first = {}
                for rec in po_g.to_dict("records"):
                    poss_by_first.setdefault(int(rec["first_idx"]), []).append(rec)
                holder = {}

                def cb(i, r, state, _pb=poss_by_first, _h=holder):
                    if i in _pb:
                        for rec in _pb[i]:
                            _h[int(rec["possession_id"])] = expected_state(rec, state)

                walk_game(ev_g, cb)
                for rec in po_g.to_dict("records"):
                    exp = holder.get(int(rec["possession_id"]))
                    if exp is None:
                        continue
                    if exp["fo"] != int(rec["team_fouls_period_offense"]) \
                            or exp["fd"] != int(rec["team_fouls_period_defense"]):
                        c["fouls_mismatch"] += 1
                    if exp["bonus"] != bool(rec["offense_in_bonus"]):
                        c["bonus_disagree"] += 1
                        per = int(rec["start_period"])
                        clk = float(rec["start_clock_seconds"])
                        if per >= 5 and exp["fd"] == 3 and exp["bonus"]:
                            c["bonus_ot_fd3"] += 1
                        elif clk <= 120.0 and exp["f2d"] >= 1 and exp["bonus"]:
                            c["bonus_final2_missed"] += 1
                        else:
                            c["bonus_other"] += 1
                    d1 = abs(exp["to_off"] - int(rec["timeouts_remaining_offense"]))
                    d2 = abs(exp["to_def"] - int(rec["timeouts_remaining_defense"]))
                    if d1 or d2:
                        c["timeouts_disagree"] += 1
                        c["timeouts_max_abs_diff"] = max(
                            c["timeouts_max_abs_diff"], d1, d2)
            census[f"{season}/{stype}"] = c
            print(f"PARTB {season}/{stype}: {c}", flush=True)
    return census


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(BASE / "raw" / "conformity_bonus_audit.json"))
    ap.add_argument("--part", default="both")
    args = ap.parse_args()
    result = {}
    if args.part in ("both", "a"):
        result["part_a_empirical_rates"] = part_a()
        print("PART A done", flush=True)
    if args.part in ("both", "b"):
        result["part_b_stored_census"] = part_b()
    Path(args.out).write_text(json.dumps(result, indent=1, default=str))
    print("wrote", args.out)
