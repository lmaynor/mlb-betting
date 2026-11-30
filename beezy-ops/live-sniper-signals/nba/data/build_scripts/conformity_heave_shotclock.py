#!/usr/bin/env python3
"""RUL-20261129 non-blocking items: materialize is_heave and
shot_clock_rem.

EVENTS gains:
  - is_heave (bool): the event is an end-of-period desperation heave.
    Detection = validator C-04's feed-native markers (description
    contains 'Heave', or event_subtype == 'Team Field Goal Attempt')
    OR the ruling's equivalence rule for pre-2025-26 feeds
    (FG attempt with clock_seconds <= 3 in the period and
    shot_distance_ft >= 40).
  - shot_clock_rem (float, seconds): deterministic shot clock remaining
    ENTERING the event, reconstructed from the event stream with the
    ruling's reset rules: 24s on a new possession (period start, made
    FG, defensive rebound, attributed turnover, completed FT trip that
    changes possession), 14s on an offensive rebound, and a reset to
    14s on a non-shooting defensive foul when the running clock is
    below 14s. Between resets the clock runs down with the game clock
    (elapsed = reset_clock - event_clock within the period, floored
    at 0). Whole-second source clocks make this a deterministic
    approximation, not a feed measurement.

POSSESSIONS gains:
  - is_heave (bool): the possession contains at least one heave event.

Idempotent: columns are recomputed and overwritten on re-run.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
SEASONS = ["2022-23", "2023-24", "2024-25", "2025-26"]
TYPES = ["regular_season", "playoffs"]
FG = ("FG_MAKE_2PT", "FG_MAKE_3PT", "FG_MISS_2PT", "FG_MISS_3PT")
FG_MAKE = ("FG_MAKE_2PT", "FG_MAKE_3PT")
NON_SHOOTING_FOULS = {"personal", "loose_ball", "inbound", "take",
                      "offensive", "double_personal", "technical"}


def heave_mask(ev):
    m = ev["description"].fillna("").str.contains("Heave") \
        | (ev["event_subtype"] == "Team Field Goal Attempt")
    equiv = ev["event_type"].isin(FG) \
        & (ev["clock_seconds"] <= 3.0) \
        & (ev["shot_distance_ft"].fillna(0) >= 40.0)
    return (m | equiv).fillna(False)


def shot_clock_series(ev_g):
    """ev_g: one game's events sorted by event_seq. Returns the
    entering shot_clock_rem per row."""
    out = np.full(len(ev_g), np.nan)
    period = None
    anchor_clock = None   # game clock (sec rem) at last reset
    anchor_val = 24.0     # shot clock value at the anchor
    rows = ev_g.to_dict("records")
    for i, r in enumerate(rows):
        per = int(r["period"])
        clk = float(r["clock_seconds"])
        if per != period:
            period = per
            anchor_clock = 720.0 if per <= 4 else 300.0
            anchor_val = 24.0
        # clamp: the feed clock is non-monotonic on ~0.6% of rows and
        # stream order jumbles periods, so raw elapsed can go negative;
        # a shot clock can never leave [0, 24].
        rem = anchor_val - max(0.0, anchor_clock - clk)
        out[i] = min(24.0, max(0.0, rem))
        et = r["event_type"]
        team = int(r["team_id"])
        if et in FG_MAKE:
            anchor_clock, anchor_val = clk, 24.0
        elif et == "REBOUND":
            if pd.notna(r["reb_offensive"]):
                anchor_clock = clk
                anchor_val = 14.0 if bool(r["reb_offensive"]) else 24.0
        elif et == "TURNOVER" and team > 0:
            anchor_clock, anchor_val = clk, 24.0
        elif et == "FREE_THROW":
            k, n_ = r.get("ft_k"), r.get("ft_n")
            if pd.notna(k) and pd.notna(n_) and int(k) >= int(n_) \
                    and r.get("ft_kind") not in ("technical", "flagrant",
                                                 "clear_path"):
                # trip complete: made -> new possession (24); missed ->
                # the following rebound anchors the reset instead.
                if pd.notna(r["ft_made"]) and bool(r["ft_made"]):
                    anchor_clock, anchor_val = clk, 24.0
        elif et == "FOUL":
            fk = r.get("foul_kind")
            cur = min(24.0, max(0.0, anchor_val
                                - max(0.0, anchor_clock - clk)))
            if fk in NON_SHOOTING_FOULS and cur < 14.0:
                anchor_clock, anchor_val = clk, 14.0
    return out


def process(season, stype):
    ep = BASE / "events" / f"season={season}" / f"season_type={stype}" / "data.parquet"
    pp = BASE / "possessions" / f"season={season}" / f"season_type={stype}" / "data.parquet"
    ev = pd.read_parquet(ep)
    ev["_orig"] = np.arange(len(ev))
    ev = ev.sort_values(["game_id", "event_seq"], kind="mergesort")
    ev["is_heave"] = heave_mask(ev)
    sc = np.full(len(ev), np.nan)
    pos = 0
    for g, grp in ev.groupby("game_id", sort=True):
        sc[pos:pos + len(grp)] = shot_clock_series(grp)
        pos += len(grp)
    ev["shot_clock_rem"] = sc
    n_heave = int(ev["is_heave"].sum())
    ev = ev.sort_values("_orig", kind="mergesort").drop(columns=["_orig"])
    ev.to_parquet(ep, index=False)

    po = pd.read_parquet(pp)
    heave_poss = set(ev.loc[ev["is_heave"] & ev["possession_id"].notna(),
                            "possession_id"].astype(np.int64))
    po["is_heave"] = po["possession_id"].astype(np.int64).isin(heave_poss)
    po.to_parquet(pp, index=False)
    return {"heave_events": n_heave,
            "heave_possessions": int(po["is_heave"].sum()),
            "shot_clock_nan": int(ev["shot_clock_rem"].isna().sum()),
            "shot_clock_min": float(np.nanmin(ev["shot_clock_rem"])),
            "shot_clock_max": float(np.nanmax(ev["shot_clock_rem"]))}


if __name__ == "__main__":
    out = {}
    for s in SEASONS:
        for t in TYPES:
            out[f"{s}/{t}"] = process(s, t)
            print(out[f"{s}/{t}"], s, t, flush=True)
    import json
    (BASE / "raw" / "conformity_heave_shotclock_counts.json").write_text(
        json.dumps(out, indent=1, default=str))
    print("wrote raw/conformity_heave_shotclock_counts.json")
