"""Third-reference reconciliation against ramirobentes/nba_data.

1. Possession counts per season/split: ours vs ramirobentes (cdnnba
   is the second reference, covered by validate_possessions C-17 and
   cdnnba_crosscheck.json).
2. 2025-26 regular season: per-game count diffs and a diagnosis of
   the three largest disagreement games.
3. Lineup verification: (a) starting fives (our first-possession
   snapshot vs their first-pbp-row lineups), (b) possession-level
   five agreement on team-games whose per-team possession counts
   align exactly.
Writes reconciliation_ramirobentes.json.
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
RAW = BASE / "raw" / "ramirobentes"
YEARS = {"2022-23": 2023, "2023-24": 2024, "2024-25": 2025, "2025-26": 2026}


def as_set(v):
    if isinstance(v, str):
        return set(json.loads(v))
    return {int(x) for x in v}


def parse_lineup(s):
    if not isinstance(s, str) or not s.strip():
        return set()
    out = set()
    for part in s.split(","):
        m = re.match(r"\s*(\d+)", part)
        if m:
            out.add(int(m.group(1)))
    return out


def main():
    out = {"possession_counts": {}, "per_game_2025-26": {},
           "lineup_verification": {}}
    for label, yr in YEARS.items():
        for st, st_label in [("regular", "regular_season"),
                             ("playoffs", "playoffs")]:
            mine = pd.read_parquet(
                BASE / "possessions" / f"season={label}" /
                f"season_type={st_label}" / "data.parquet",
                columns=["game_id"])
            theirs = pd.read_parquet(RAW / f"possessions_{st}_{yr}.parquet",
                                     columns=["game_id"])
            out["possession_counts"][f"{label}/{st_label}"] = {
                "ours": int(len(mine)), "ramirobentes": int(len(theirs)),
                "diff": int(len(mine) - len(theirs)),
                "games_ours": int(mine["game_id"].nunique()),
                "games_theirs": int(theirs["game_id"].nunique())}

    # Per-game diffs + worst-game diagnosis, 2025-26 regular season
    mine = pd.read_parquet(
        BASE / "possessions/season=2025-26/season_type=regular_season/"
        "data.parquet",
        columns=["game_id", "end_reason"])
    theirs = pd.read_parquet(RAW / "possessions_regular_2026.parquet")
    theirs["game_id_int"] = theirs["game_id"].astype(np.int64)
    mc = mine.groupby("game_id").size()
    tc = theirs.groupby("game_id_int").size()
    diffs = (mc - tc).dropna()
    out["per_game_2025-26"] = {
        "games_compared": int(len(diffs)),
        "mean_abs_diff": float(diffs.abs().mean()),
        "games_exact": int((diffs == 0).sum()),
        "games_within_2": int((diffs.abs() <= 2).sum()),
        "max_abs_diff": int(diffs.abs().max())}
    worst = diffs.abs().sort_values(ascending=False).head(3).index.tolist()
    diag = {}
    ev = pd.read_parquet(
        BASE / "events/season=2025-26/season_type=regular_season/"
        "data.parquet",
        columns=["game_id", "event_type", "period"])
    for g in worst:
        tp = theirs[theirs["game_id_int"] == g]
        mp = mine[mine["game_id"] == g]
        diag[str(g)] = {
            "ours": int(len(mp)), "theirs": int(len(tp)),
            "their_type_end_top": tp["type_end"].fillna("").str.slice(0, 40)
                .value_counts().head(5).to_dict(),
            "our_end_reason": mp["end_reason"].value_counts().to_dict(),
            "n_periods": int(ev[ev["game_id"] == g]["period"].max())}
    out["per_game_2025-26"]["worst_games"] = diag

    # Lineup verification
    for label, yr in [("2025-26", 2026), ("2022-23", 2023)]:
        pbp = pd.read_parquet(RAW / f"pbp_regular_{yr}.parquet",
                              columns=["game_id", "lineup_home",
                                       "lineup_away", "order"])
        pbp["game_id_int"] = pbp["game_id"].astype(np.int64)
        first = pbp.sort_values("order").groupby("game_id_int").first()
        poss = pd.read_parquet(
            BASE / "possessions" / f"season={label}" /
            "season_type=regular_season/data.parquet")
        first_poss = poss.sort_values("poss_seq").groupby("game_id").first()
        agree = tot = 0
        for g, row in first_poss.iterrows():
            if g not in first.index:
                continue
            their_h = parse_lineup(first.loc[g, "lineup_home"])
            their_a = parse_lineup(first.loc[g, "lineup_away"])
            # our snapshots are stored home/away-oriented by construction
            our_h = as_set(row["home_on_court"])
            our_a = as_set(row["away_on_court"])
            tot += 2
            agree += int(our_h == their_h) + int(our_a == their_a)
        # possession-level five agreement on aligned team-games
        their_poss = pd.read_parquet(RAW / f"possessions_regular_{yr}.parquet")
        their_poss["game_id_int"] = their_poss["game_id"].astype(np.int64)
        games_tbl2 = pd.read_parquet(
            BASE / "games.parquet",
            columns=["game_id", "home_tricode", "away_tricode",
                     "home_team_id"])
        tri_of = {r.game_id: (r.home_tricode, r.away_tricode)
                  for r in games_tbl2.itertuples()}
        home_id_of = dict(zip(games_tbl2["game_id"],
                              games_tbl2["home_team_id"]))
        tri2id = {v: int(k) for k, v in json.loads(
            (Path(__file__).parent / "team_id_map.json").read_text()).items()}
        aligned = comp = off_ok = def_ok = 0
        for g, grp in poss.groupby("game_id"):
            tp = their_poss[their_poss["game_id_int"] == g]
            if len(tp) == 0:
                continue
            ht, at = tri_of.get(g, (None, None))
            for tri, is_home in [(ht, True), (at, False)]:
                ours_t = grp[grp["offense_team_id"] == tri2id.get(tri)] \
                    .sort_values("poss_seq")
                theirs_t = tp[tp["team_poss"] == tri] \
                    .sort_values("poss_num_team")
                if len(ours_t) != len(theirs_t) or len(ours_t) == 0:
                    continue
                aligned += 1
                for (_, o), (_, t) in zip(ours_t.iterrows(),
                                          theirs_t.iterrows()):
                    comp += 1
                    off_is_home = o["offense_team_id"] == home_id_of[g]
                    our_off = as_set(o["home_on_court"]) if off_is_home \
                        else as_set(o["away_on_court"])
                    our_def = as_set(o["away_on_court"]) if off_is_home \
                        else as_set(o["home_on_court"])
                    off_ok += int(our_off == parse_lineup(t["lineup_team"]))
                    def_ok += int(our_def == parse_lineup(t["lineup_opp"]))
        out["lineup_verification"][label] = {
            "starting_fives_compared": tot,
            "starting_fives_agree": agree,
            "starting_five_agreement": (agree / tot) if tot else None,
            "aligned_team_games": aligned,
            "possessions_compared": comp,
            "offense_five_agreement": (off_ok / comp) if comp else None,
            "defense_five_agreement": (def_ok / comp) if comp else None}
    (BASE / "reconciliation_ramirobentes.json").write_text(
        json.dumps(out, indent=1, default=str))
    print(json.dumps(out, indent=1, default=str)[:4000])


if __name__ == "__main__":
    main()
