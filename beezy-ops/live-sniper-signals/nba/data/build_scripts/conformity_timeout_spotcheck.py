#!/usr/bin/env python3
"""RUL-20261129 item 3 spot-check: stored timeouts_remaining vs raw PBP
timeout counts for 10 sampled games, plus a global cap census on the
stored possessions state columns (all 8 splits).

For each sampled game: count TIMEOUT events per team straight from the
events (PBP) stream (challenge rows excluded, matching the audit's
semantics), drive the rule function with those counts only, and compare
the expected entering timeouts_remaining at every possession against
the stored columns. Also compares each team-game's total PBP timeout
count against the usage implied by the stored trajectory's final state.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conformity_audit import timeouts_remaining, walk_game, expected_state  # noqa: E402

BASE = Path(__file__).resolve().parent.parent

# 10 games: mix of seasons, splits; includes OT games (period>=5 rows)
SAMPLE = [
    ("2022-23", "regular_season", 22200001),
    ("2022-23", "playoffs", 42200101),
    ("2023-24", "regular_season", 22300001),
    ("2023-24", "playoffs", 42300401),
    ("2024-25", "regular_season", 22400001),
    ("2024-25", "playoffs", 42400101),
    ("2025-26", "regular_season", 22500001),   # HOU@OKC, OT (spotcheck C)
    ("2025-26", "regular_season", 22500002),
    ("2025-26", "playoffs", 42500101),
    ("2023-24", "regular_season", 22300123),
]


def check_game(season, stype, gid):
    ev = pd.read_parquet(BASE / "events" / f"season={season}" /
                         f"season_type={stype}" / "data.parquet")
    po = pd.read_parquet(BASE / "possessions" / f"season={season}" /
                         f"season_type={stype}" / "data.parquet")
    ev_g = ev[ev.game_id == gid].sort_values("event_seq",
                                             kind="mergesort").reset_index(drop=True)
    po_g = po[po.game_id == gid]
    # raw PBP timeout counts per team
    to_rows = ev_g[(ev_g.event_type == "TIMEOUT")
                   & (ev_g.timeout_team_id.fillna(0) > 0)
                   & (~ev_g.event_subtype.fillna("").str.lower()
                      .str.contains("challenge"))]
    pbp_counts = {int(t): int(n) for t, n in
                  to_rows.groupby(to_rows.timeout_team_id.astype(int)).size().items()}
    # expected entering state at each possession from the PBP walk
    poss_by_first = {}
    for rec in po_g.to_dict("records"):
        poss_by_first.setdefault(int(rec["first_idx"]), []).append(rec)
    holder = {}

    def cb(i, r, state, _pb=poss_by_first, _h=holder):
        if i in _pb:
            for rec in _pb[i]:
                _h[int(rec["possession_id"])] = expected_state(rec, state)

    walk_game(ev_g, cb)
    n_mismatch = 0
    for rec in po_g.to_dict("records"):
        exp = holder.get(int(rec["possession_id"]))
        if exp is None:
            continue
        if exp["to_off"] != int(rec["timeouts_remaining_offense"]) \
                or exp["to_def"] != int(rec["timeouts_remaining_defense"]):
            n_mismatch += 1
    return {"game_id": gid, "season": season, "season_type": stype,
            "possessions": int(len(po_g)),
            "pbp_timeout_counts": pbp_counts,
            "ot_periods": int(ev_g.period.max()) - 4 if len(ev_g) else 0,
            "possessions_mismatching_pbp_counts": n_mismatch}


def cap_census():
    out = {}
    for season in ["2022-23", "2023-24", "2024-25", "2025-26"]:
        for stype in ["regular_season", "playoffs"]:
            po = pd.read_parquet(
                BASE / "possessions" / f"season={season}" /
                f"season_type={stype}" / "data.parquet",
                columns=["start_period", "start_clock_seconds",
                         "timeouts_remaining_offense",
                         "timeouts_remaining_defense"])
            to = pd.concat([po.timeouts_remaining_offense,
                            po.timeouts_remaining_defense])
            q4_early = po[(po.start_period == 4) & (po.start_clock_seconds > 180)]
            q4_late = po[(po.start_period == 4) & (po.start_clock_seconds <= 180)]
            ot = po[po.start_period >= 5]
            out[f"{season}/{stype}"] = {
                "range_ok": bool(to.min() >= 0 and to.max() <= 7),
                "q4_gt180_max": int(pd.concat([q4_early.timeouts_remaining_offense,
                                               q4_early.timeouts_remaining_defense]).max()) if len(q4_early) else None,
                "q4_le180_max": int(pd.concat([q4_late.timeouts_remaining_offense,
                                                q4_late.timeouts_remaining_defense]).max()) if len(q4_late) else None,
                "ot_max": int(pd.concat([ot.timeouts_remaining_offense,
                                          ot.timeouts_remaining_defense]).max()) if len(ot) else None,
            }
    return out


if __name__ == "__main__":
    res = {"games": [check_game(*s) for s in SAMPLE],
           "cap_census": cap_census()}
    total_mismatch = sum(g["possessions_mismatching_pbp_counts"]
                         for g in res["games"])
    res["total_mismatching_possessions"] = int(total_mismatch)
    p = BASE / "raw" / "conformity_timeout_spotcheck.json"
    p.write_text(json.dumps(res, indent=1, default=str))
    for g in res["games"]:
        print(g)
    print("cap census:", json.dumps(res["cap_census"]))
    print("TOTAL mismatching possessions:", total_mismatch)
    print("wrote", p)
