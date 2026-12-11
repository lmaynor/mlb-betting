#!/usr/bin/env python3
"""Apply the RUL-20261129 conformity fixes to the SHIPPED parquet
(build_core.py is patched in step; this script brings the already
built tables to the same state without a full rebuild).

EVENTS (per partition):
  - reb_offensive recomputed with the corrected miss rule: ANY missed
    FT (technical included) is the most recent miss. (Pre-fix rule
    excluded technicals: rebounds after a missed technical were
    classified against a stale earlier miss, or null when the
    technical was the game's first miss — validator C-12.)
  - Team-0 "Shot Clock" turnovers resolved to the possessing team via
    the bounded lookback (most recent preceding REBOUND, no made FG /
    attributed turnover / trip-completing made FT between), mirroring
    the patched normalize() (validator C-18).

POSSESSIONS (per partition):
  - Entering state recomputed from the events stream, keyed by the
    possession's OWN start_period (the shipped snapshot keyed fouls
    by the previous row's period, wrong on ~0.2% of possessions where
    the feed's stream order jumbles periods):
      team_fouls_period_offense/defense (overwritten),
      penalty_fouls_last_2min_offense/defense (NEW columns),
      offense_in_bonus (spec: fd >= 4 reg / >= 3 OT, or final-2:00
        second-foul trigger),
      timeouts_remaining_offense/defense (2017+ allotment caps:
        Q4 max 4, Q4 final 3:00 max 2, OT 2 per period).
Writes raw/conformity_fix_counts.json with per-column change counts.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conformity_audit import walk_game, expected_state  # noqa: E402

BASE = Path(__file__).resolve().parent.parent
SEASONS = ["2022-23", "2023-24", "2024-25", "2025-26"]
TYPES = ["regular_season", "playoffs"]
FG_MISS = ("FG_MISS_2PT", "FG_MISS_3PT")


def fix_events(season, stype):
    p = BASE / "events" / f"season={season}" / f"season_type={stype}" / "data.parquet"
    ev = pd.read_parquet(p)
    ev["_orig"] = np.arange(len(ev))
    ev = ev.sort_values(["game_id", "event_seq"], kind="mergesort")
    reb_new = pd.Series(pd.NA, index=ev.index, dtype="boolean")
    n_reb_changed = 0
    n_to_resolved = 0
    residual_na = 0
    for g, grp in ev.groupby("game_id", sort=True):
        rows = grp.to_dict("records")
        idxs = grp.index.tolist()
        last_miss = None
        last_reb_pos = None  # position in rows of most recent REBOUND
        blocked = False      # possession changed since that rebound
        for pos, r in enumerate(rows):
            et = r["event_type"]
            team = int(r["team_id"])
            if et in FG_MISS:
                last_miss = team
            elif et == "FREE_THROW" and pd.notna(r["ft_made"]) \
                    and not bool(r["ft_made"]):
                last_miss = team
            if et == "REBOUND":
                if last_miss is None:
                    residual_na += 1
                else:
                    reb_new.at[idxs[pos]] = bool(team == last_miss)
                last_reb_pos = pos
                blocked = False
            elif et in ("FG_MAKE_2PT", "FG_MAKE_3PT"):
                blocked = True
            elif et == "TURNOVER" and team > 0:
                blocked = True
            # team-0 shot-clock turnover resolution
            if et == "TURNOVER" and team == 0 \
                    and "shot clock" in str(r.get("event_subtype") or "").lower():
                if last_reb_pos is not None and not blocked:
                    src = rows[last_reb_pos]
                    ev.at[idxs[pos], "team_id"] = np.int32(src["team_id"])
                    ev.at[idxs[pos], "team_tricode"] = src["team_tricode"]
                    n_to_resolved += 1
            # trip-completing made FT changes possession -> block lookback
            if et == "FREE_THROW" and pd.notna(r["ft_made"]) \
                    and bool(r["ft_made"]):
                k = r["ft_k"]; n_ = r["ft_n"]
                if pd.notna(k) and pd.notna(n_) and int(k) >= int(n_) \
                        and r.get("ft_kind") not in ("technical",):
                    blocked = True
    old = ev["reb_offensive"]
    both = old.notna() & reb_new.notna()
    n_reb_changed = int((old[both] != reb_new[both]).sum()) \
        + int((old.isna() & reb_new.notna()).sum())
    ev["reb_offensive"] = reb_new.where(reb_new.notna(), old)
    # rows that were NA and remain NA (no preceding miss at all)
    ev = ev.sort_values("_orig", kind="mergesort").drop(columns=["_orig"])
    ev.to_parquet(p, index=False)
    return {"reb_offensive_changed": n_reb_changed,
            "reb_residual_na": residual_na,
            "team0_shotclock_to_resolved": n_to_resolved}


def fix_possessions(season, stype):
    ep = BASE / "events" / f"season={season}" / f"season_type={stype}" / "data.parquet"
    pp = BASE / "possessions" / f"season={season}" / f"season_type={stype}" / "data.parquet"
    ev = pd.read_parquet(ep, columns=[
        "game_id", "event_seq", "event_type", "foul_kind", "team_id",
        "clock_seconds", "period", "timeout_team_id", "event_subtype"])
    po = pd.read_parquet(pp)
    snaps = {}
    for g, po_g in po.groupby("game_id", sort=True):
        ev_g = ev[ev.game_id == g].sort_values(
            "event_seq", kind="mergesort").reset_index(drop=True)
        pbf = {}
        for rec in po_g.to_dict("records"):
            pbf.setdefault(int(rec["first_idx"]), []).append(rec)

        def cb(i, r, state, _pb=pbf, _s=snaps):
            if i in _pb:
                for rec in _pb[i]:
                    _s[int(rec["possession_id"])] = expected_state(rec, state)

        walk_game(ev_g, cb)
    assert len(snaps) == len(po), (len(snaps), len(po))
    idx = po["possession_id"].astype(np.int64)
    new = {
        "team_fouls_period_offense": np.array([snaps[int(i)]["fo"] for i in idx]),
        "team_fouls_period_defense": np.array([snaps[int(i)]["fd"] for i in idx]),
        "penalty_fouls_last_2min_offense": np.array(
            [snaps[int(i)]["f2o"] for i in idx], dtype=np.int16),
        "penalty_fouls_last_2min_defense": np.array(
            [snaps[int(i)]["f2d"] for i in idx], dtype=np.int16),
        "offense_in_bonus": np.array([snaps[int(i)]["bonus"] for i in idx]),
        "timeouts_remaining_offense": np.array(
            [snaps[int(i)]["to_off"] for i in idx]),
        "timeouts_remaining_defense": np.array(
            [snaps[int(i)]["to_def"] for i in idx]),
    }
    counts = {}
    for col, vals in new.items():
        if col in po.columns:
            counts[col] = int((po[col].to_numpy() != vals).sum())
        else:
            counts[col] = -1  # new column
        po[col] = vals
    po.to_parquet(pp, index=False)
    return counts


if __name__ == "__main__":
    out = {}
    for season in SEASONS:
        for stype in TYPES:
            out[f"{season}/{stype}"] = {
                "events": fix_events(season, stype),
                "possessions": fix_possessions(season, stype)}
            print(out[f"{season}/{stype}"], flush=True)
    (BASE / "raw" / "conformity_fix_counts.json").write_text(
        json.dumps(out, indent=1, default=str))
    print("wrote raw/conformity_fix_counts.json")
