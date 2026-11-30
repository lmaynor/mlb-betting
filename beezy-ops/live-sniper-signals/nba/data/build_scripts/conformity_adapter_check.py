#!/usr/bin/env python3
"""Item 7 (RUL-20261129): validate the ramirobentes dialect adapter on
2025-26 BEFORE the 2026-27 holdout is trusted.

Aligns ramirobentes possessions to our shufinskiy-v3 possessions per
team-game (only team-games whose possession counts match exactly, in
sequence order) and measures agreement on:
  - possession points (pts_poss vs poss_points_exact)
  - start score, both sides (score_team_start/score_opp_start vs our
    offense/defense start scores)
  - duration (their start_time-end_time clock span vs duration_seconds)
  - bonus state: their entering penalty counters are rebuilt from
    THEIR pbp foul stream (msg_type 6) using a foul-kind mapping
    learned empirically by aligning their foul rows to our FOUL
    events; in_bonus is then derived with the spec logic and compared
    to our (post-fix) offense_in_bonus.
Bar: >= 99.0% agreement per field. Writes
raw/conformity_adapter_check.json.
"""
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
RAW = BASE / "raw" / "ramirobentes"
PENALTY = {"shooting", "personal", "take", "loose_ball", "clear_path",
           "flagrant_1", "flagrant_2", "away_from_play", "inbound"}


def parse_clock(s):
    if not isinstance(s, str):
        return float(s)
    m, sec = s.split(":")
    return int(m) * 60 + float(sec)


def main():
    games = pd.read_parquet(BASE / "games.parquet", columns=[
        "game_id", "home_team_id", "away_team_id", "home_tricode",
        "away_tricode"])
    games = games[games.season == "2025-26"] if "season" in games else games
    ours = pd.read_parquet(
        BASE / "possessions/season=2025-26/season_type=regular_season/data.parquet")
    theirs = pd.read_parquet(RAW / "possessions_regular_2026.parquet")
    theirs["game_id_int"] = theirs["game_id"].astype(np.int64)
    tri2id = {}
    home_of = {}
    for r in games.itertuples():
        tri2id[(r.game_id, r.home_tricode)] = r.home_team_id
        tri2id[(r.game_id, r.away_tricode)] = r.away_team_id
        home_of[r.game_id] = r.home_team_id

    # ---- align team-games with equal counts
    # ---- align team-games by ANCHOR (period, start clock, team).
    # Recovery-lane fix #2 (2026-11-29): the original ordinal zip
    # (their poss_num_team sequence vs our poss_seq sequence) is
    # fragile: any local segmentation difference (period-boundary
    # split, team-rebound closure, FT-trip grouping) shifts every
    # later pair in the team-game until another difference shifts it
    # back, so the zip measures pairing drift, not dialect agreement.
    # Anchor alignment pairs possessions that start at the same game
    # clock for the same team in the same period; coverage and
    # agreement are reported separately.
    aligned = []  # (our_rec, their_rec)
    team_games_used = 0
    team_games_total = 0
    n_theirs = 0
    for g, og in ours.groupby("game_id"):
        tg = theirs[theirs.game_id_int == g]
        if not len(tg):
            continue
        for team_id, sub_o in og.groupby("offense_team_id"):
            team_games_total += 1
            sub_t = tg[tg.team_poss.map(
                lambda t: tri2id.get((g, t))) == team_id] \
                .sort_values(["period", "poss_num_team"], kind="mergesort")
            if len(sub_o) == 0 or len(sub_t) == 0:
                continue
            team_games_used += 1
            ours_by_key = {}
            for _, o in sub_o.iterrows():
                key = (int(o["start_period"]),
                       round(float(o["start_clock_seconds"])))
                ours_by_key.setdefault(key, o)
            used = set()
            for _, t in sub_t.iterrows():
                n_theirs += 1
                key = (int(float(t["period"])),
                       round(parse_clock(t["start_time"])))
                o = ours_by_key.get(key)
                if o is None or int(o["possession_id"]) in used:
                    continue
                used.add(int(o["possession_id"]))
                aligned.append((o, t, g, team_id))
    print(f"anchor-aligned possessions: {len(aligned)} of {n_theirs} "
          f"theirs (team-games {team_games_used}/{team_games_total})")

    agree = Counter()
    n = Counter()
    dur_exact = 0
    dur_within1 = 0
    for o, t, g, team_id in aligned:
        n["points"] += 1
        agree["points"] += int(float(t["pts_poss"]) == int(o["poss_points_exact"]))
        off_home = team_id == home_of[g]
        our_off_score = o["score_home_start"] if off_home else o["score_away_start"]
        our_def_score = o["score_away_start"] if off_home else o["score_home_start"]
        n["score"] += 1
        agree["score"] += int(float(t["score_team_start"]) == our_off_score
                              and float(t["score_opp_start"]) == our_def_score)
        dur_t = parse_clock(t["start_time"]) - parse_clock(t["end_time"])
        n["duration"] += 1
        d = abs(dur_t - float(o["duration_seconds"]))
        dur_exact += int(d < 0.011)
        dur_within1 += int(d <= 1.0)
        agree["duration"] += int(d <= 0.5)
    res = {"aligned_possessions": len(aligned),
           "alignment_method": "anchor (period, start_clock_rounded, team); "
                               "ordinal zip replaced 2026-11-29 (see code comments)",
           "theirs_possessions_in_shared_games": n_theirs,
           "anchor_coverage": (len(aligned) / n_theirs) if n_theirs else None,
           "team_games_used": team_games_used,
           "team_games_total": team_games_total,
           "points_agreement": agree["points"] / n["points"],
           "score_agreement": agree["score"] / n["score"],
           "duration_agreement_le0.5s": agree["duration"] / n["duration"],
           "duration_exact": dur_exact / n["duration"],
           "duration_within_1s": dur_within1 / n["duration"]}

    # ---- learn their foul-kind mapping on aligned foul streams
    pbp = pd.read_parquet(RAW / "pbp_regular_2026.parquet")
    pbp["game_id_int"] = pbp["game_id"].astype(np.int64)
    ev = pd.read_parquet(
        BASE / "events/season=2025-26/season_type=regular_season/data.parquet",
        columns=["game_id", "event_seq", "event_type", "foul_kind",
                 "team_id", "period", "clock_seconds"])
    our_fouls = ev[ev.event_type == "FOUL"]
    combo = defaultdict(Counter)
    games_mapped = 0
    for g, fg in our_fouls.groupby("game_id"):
        tf = pbp[(pbp.game_id_int == g) & (pbp.msg_type == 6.0)] \
            .sort_values("order", kind="mergesort")
        fo = fg.sort_values("event_seq", kind="mergesort")
        if len(tf) != len(fo) or len(fo) == 0:
            continue
        games_mapped += 1
        for (_, a), (_, b) in zip(fo.iterrows(), tf.iterrows()):
            combo[(str(b["sub_type"]), str(b["descriptor"]),
                   float(b["act_type"]))][a["foul_kind"]] += 1
    mapping = {}
    for k, c in sorted(combo.items()):
        tot = sum(c.values())
        top, topn = c.most_common(1)[0]
        mapping[str(k)] = {"n": tot, "top_kind": top,
                           "top_share": round(topn / tot, 3),
                           "is_penalty": bool(top in PENALTY and topn / tot >= 0.9)}
    res["foul_mapping_games"] = games_mapped
    res["foul_mapping"] = mapping
    penalty_combos = {eval(k) for k, v in mapping.items() if v["is_penalty"]}

    # ---- derive their in_bonus at their possession starts
    tri_of_game = {}
    for (g, tri), tid in tri2id.items():
        tri_of_game.setdefault(g, {})[tri] = tid
    bonus_cmp = 0
    bonus_agree = 0
    unlocated = 0
    theirs_by_game = {g: t.sort_values("poss_num_team", kind="mergesort")
                      for g, t in theirs.groupby("game_id_int")}
    # chronological order per game: period asc, start clock desc, file order
    aligned_by_game = defaultdict(list)
    for o, t, g, team_id in aligned:
        aligned_by_game[g].append((o, t))
    for g, pairs in aligned_by_game.items():
        pbp_g = pbp[pbp.game_id_int == g].sort_values(
            "order", kind="mergesort").reset_index(drop=True)
        pbp_rows = pbp_g.to_dict("records")
        foul_rows = [(i, r) for i, r in enumerate(pbp_rows)
                     if r["msg_type"] == 6.0]
        # chronological possession order: period asc, start desc, stable
        pairs_sorted = sorted(
            pairs, key=lambda pt: (float(pt[1]["period"]),
                                   -parse_clock(pt[1]["start_time"])))
        ptr = 0
        pen = {}
        pen2 = {}
        foul_ptr = 0
        for o, t in pairs_sorted:
            per = int(float(t["period"]))
            start_clk = parse_clock(t["start_time"])
            # locate the possession's first pbp row
            loc = None
            for i in range(ptr, len(pbp_rows)):
                r = pbp_rows[i]
                if int(float(r["period"])) == per \
                        and abs(parse_clock(r["clock"]) - start_clk) < 0.011:
                    loc = i
                    break
            if loc is None:
                unlocated += 1
                continue
            ptr = loc + 1
            # count fouls strictly before loc
            while foul_ptr < len(foul_rows) and foul_rows[foul_ptr][0] < loc:
                _, fr = foul_rows[foul_ptr]
                key3 = (str(fr["sub_type"]), str(fr["descriptor"]),
                        float(fr["act_type"]))
                if key3 in penalty_combos:
                    team_id_f = tri_of_game[g].get(fr["team_abb"])
                    key = (team_id_f, int(float(fr["period"])))
                    pen[key] = pen.get(key, 0) + 1
                    if parse_clock(fr["clock"]) <= 120.0:
                        pen2[key] = pen2.get(key, 0) + 1
                foul_ptr += 1
            deff = int(o["defense_team_id"])
            fd = pen.get((deff, per), 0)
            f2d = pen2.get((deff, per), 0)
            thr = 3 if per >= 5 else 4
            derived = bool(fd >= thr or (start_clk <= 120.0 and f2d >= 1))
            bonus_cmp += 1
            bonus_agree += int(derived == bool(o["offense_in_bonus"]))
    res["bonus_compared"] = bonus_cmp
    res["bonus_unlocated"] = unlocated
    res["bonus_agreement"] = (bonus_agree / bonus_cmp) if bonus_cmp else None
    (BASE / "raw" / "conformity_adapter_check.json").write_text(
        json.dumps(res, indent=1, default=str))
    print(json.dumps({k: v for k, v in res.items() if k != "foul_mapping"},
                     indent=1, default=str))
    print("mapping combos:", len(mapping), "penalty combos:", len(penalty_combos))


if __name__ == "__main__":
    main()
