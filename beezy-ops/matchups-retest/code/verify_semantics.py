"""Semantics verification of the RES-36 matchup bank
(~/workspace/beezy/dataset-hunt/nba-matchups/, shufinskiy/nba_data,
stats.nba.com matchup rows) against DUCK-02 / ENGINE-01 banks.

Checks: file census + file-year convention, row identity, possession and
minutes reconciliation, points reconciliation, defender validity
(defender actually played, for the opposing team), named plausibility,
and quirk inventory. Writes outputs/semantics.json.
"""
import io, json, os, tarfile
import numpy as np
import pandas as pd

ROOT = os.path.expanduser("~/workspace/beezy")
BANK = os.path.join(ROOT, "dataset-hunt", "nba-matchups")
OUT = os.path.join(ROOT, "matchups-retest", "outputs")
os.makedirs(OUT, exist_ok=True)

tg = pd.read_parquet(os.path.join(ROOT, "engine-build", "tables", "team_game.parquet"),
                     columns=["game_id", "team_id", "pts", "poss", "season",
                              "season_type", "game_date"])
pg = pd.read_parquet(os.path.join(ROOT, "refit-program", "duck02",
                                  "player_game_repaired.parquet"),
                     columns=["game_id", "person_id", "team_id", "opp_team_id",
                              "season", "season_type", "pts", "seconds_on_floor",
                              "poss_on_floor", "team_poss_on_floor"])
pg = pg[pg.season_type == "regular_season"]
tg_date = tg.drop_duplicates("game_id").set_index("game_id")["game_date"]

res = {}

# ---------------------------------------------------------- 1. census
census = {}
for yr in range(2017, 2026):
    df = pd.read_csv(os.path.join(BANK, f"matchups_{yr}.csv"),
                     usecols=["game_id", "team_id", "person_id",
                              "matchups_person_id", "partial_possessions",
                              "matchup_minutes_sort", "player_points"])
    census[yr] = {
        "rows": int(len(df)),
        "games": int(df.game_id.nunique()),
        "game_id_min": int(df.game_id.min()), "game_id_max": int(df.game_id.max()),
        "ids_not_starting_2": int((~df.game_id.astype(str).str.startswith("2")).sum()),
        "dup_pair_rows": int(df.duplicated(subset=["game_id", "person_id",
                                                   "matchups_person_id"]).sum()),
        "poss_nan": int(df.partial_possessions.isna().sum()),
        "poss_zero": int((df.partial_possessions == 0).sum()),
        "poss_total": float(df.partial_possessions.sum()),
        "off_players": int(df.person_id.nunique()),
        "def_players": int(df.matchups_person_id.nunique()),
    }
res["census_regular"] = census

# ------------------------------------------------- 2. file-year -> dates
yearmap = {}
for yr in (2017, 2021, 2023, 2025):
    gids = pd.read_csv(os.path.join(BANK, f"matchups_{yr}.csv"),
                       usecols=["game_id"]).game_id.unique()
    d = pd.to_datetime(tg_date.reindex(gids).dropna())
    yearmap[yr] = {"games_matched_in_team_game": int(len(d)),
                   "games_in_file": int(len(gids)),
                   "date_min": str(d.min().date()), "date_max": str(d.max().date())}
res["file_year_dates"] = yearmap

# ------------------------------------------------- 3. playoff file
with tarfile.open(os.path.join(BANK, "matchups_po_2023.tar.xz")) as tf:
    f = tf.extractfile(tf.getnames()[0])
    po = pd.read_csv(io.BytesIO(f.read()), usecols=["game_id", "partial_possessions"])
d = pd.to_datetime(tg_date.reindex(po.game_id.unique()).dropna())
res["playoff_2023"] = {
    "rows": int(len(po)), "games": int(po.game_id.nunique()),
    "ids_starting_4": int(po.game_id.astype(str).str.startswith("4").sum()),
    "rows_total": int(len(po)),
    "date_min": str(d.min().date()), "date_max": str(d.max().date())}

# --------------------------------- 4/5/6. reconciliation on 2023 + 2024
def season_checks(yr, season):
    df = pd.read_csv(os.path.join(BANK, f"matchups_{yr}.csv"),
                     usecols=["game_id", "team_id", "person_id",
                              "matchups_person_id", "partial_possessions",
                              "matchup_minutes_sort", "player_points"])
    df = df.rename(columns={"person_id": "off_id", "matchups_person_id": "def_id"})
    out = {}
    # team possessions: sum of partial poss per (game, offensive team)
    tp = df.groupby(["game_id", "team_id"])["partial_possessions"].sum().rename("mu_poss").reset_index()
    m = tp.merge(tg[(tg.season == season) & (tg.season_type == "regular_season")],
                 on=["game_id", "team_id"], how="inner")
    r = m.mu_poss / m.poss
    out["team_poss_ratio"] = {"n_team_games": int(len(m)), "median": float(r.median()),
                              "p10": float(r.quantile(.1)), "p90": float(r.quantile(.9))}
    # per offensive player-game: partial poss vs on-floor possessions
    op = df.groupby(["game_id", "off_id"])["partial_possessions"].sum().rename("mu_poss").reset_index()
    mp = pg[pg.season == season].merge(op, left_on=["game_id", "person_id"],
                                       right_on=["game_id", "off_id"], how="inner")
    for col in ("poss_on_floor", "team_poss_on_floor"):
        rr = mp.mu_poss / mp[col].replace(0, np.nan)
        out[f"player_poss_ratio_vs_{col}"] = {"n": int(rr.notna().sum()),
                                              "median": float(rr.median()),
                                              "p10": float(rr.quantile(.1)),
                                              "p90": float(rr.quantile(.9))}
    # matchup minutes vs seconds on floor
    mm = df.groupby(["game_id", "off_id"])["matchup_minutes_sort"].sum().rename("mu_sec").reset_index()
    mmr = pg[pg.season == season].merge(mm, left_on=["game_id", "person_id"],
                                        right_on=["game_id", "off_id"], how="inner")
    rr = mmr.mu_sec / mmr.seconds_on_floor.replace(0, np.nan)
    out["minutes_ratio"] = {"n": int(rr.notna().sum()), "median": float(rr.median()),
                            "p10": float(rr.quantile(.1)), "p90": float(rr.quantile(.9))}
    # points reconciliation
    tpts = df.groupby(["game_id", "team_id"])["player_points"].sum().rename("mu_pts").reset_index()
    mt = tpts.merge(tg[(tg.season == season) & (tg.season_type == "regular_season")],
                    on=["game_id", "team_id"], how="inner")
    out["team_pts_ratio"] = {"n": int(len(mt)),
                             "median": float((mt.mu_pts / mt.pts).median())}
    ppts = df.groupby(["game_id", "off_id"])["player_points"].sum().rename("mu_pts").reset_index()
    mpp = pg[(pg.season == season) & (pg.pts >= 10)].merge(
        ppts, left_on=["game_id", "person_id"], right_on=["game_id", "off_id"], how="inner")
    out["player_pts_ratio_10plus"] = {"n": int(len(mpp)),
                                      "median": float((mpp.mu_pts / mpp.pts).median()),
                                      "p10": float((mpp.mu_pts / mpp.pts).quantile(.1)),
                                      "p90": float((mpp.mu_pts / mpp.pts).quantile(.9))}
    # team_id semantics: row team == offensive player's DUCK-02 team
    own = pg[pg.season == season][["game_id", "person_id", "team_id", "opp_team_id"]]
    j = df.merge(own, left_on=["game_id", "off_id"], right_on=["game_id", "person_id"],
                 how="inner", suffixes=("_mu", "_duck"))
    out["team_id_is_off_team_share_poss"] = float(
        (j.loc[j.team_id_mu == j.team_id_duck, "partial_possessions"].sum())
        / j.partial_possessions.sum())
    # defender validity: defender's DUCK-02 team in that game
    dmap = pg[pg.season == season].set_index(["game_id", "person_id"])["team_id"]
    j["def_team"] = [dmap.get((g, d), np.nan) for g, d in zip(j.game_id, j.def_id)]
    poss = j.partial_possessions
    out["defender_validity_poss_shares"] = {
        "opp_team": float(j.loc[j.def_team == j.opp_team_id, "partial_possessions"].sum() / poss.sum()),
        "same_team": float(j.loc[j.def_team == j.team_id_duck, "partial_possessions"].sum() / poss.sum()),
        "not_in_game": float(j.loc[j.def_team.isna(), "partial_possessions"].sum() / poss.sum())}
    return out

res["checks_2023-24"] = season_checks(2023, "2023-24")
res["checks_2024-25"] = season_checks(2024, "2024-25")

# ------------------------------------------------- 7. named plausibility
df23 = pd.read_csv(os.path.join(BANK, "matchups_2023.csv"),
                   usecols=["game_id", "person_id", "name_i", "matchups_person_id",
                            "matchups_name_i", "partial_possessions", "player_points"])
def top_defs(off_id, frame, n=5):
    s = frame[frame.person_id == off_id].groupby(
        ["matchups_person_id", "matchups_name_i"])["partial_possessions"].sum()
    return [(nm, float(v)) for (_, nm), v in s.sort_values(ascending=False).head(n).items()]
res["named_checks"] = {
    "game_22300001": {
        "note": "CLE at IND, 2023-10-25 (first game in the 2023 file)",
        "mitchell_top_defs": top_defs(1628378, df23[df23.game_id == 22300001]),
        "haliburton_top_defs": top_defs(1630169, df23[df23.game_id == 22300001])},
    "season_2023-24": {
        "doncic_top_defs": top_defs(1629029, df23),
        "tatum_top_defs": top_defs(1628369, df23),
        "gilgeous_alexander_top_defs": top_defs(1628983, df23)}}

# ------------------------------------------------- 8. quirks
q = pd.read_csv(os.path.join(BANK, "matchups_2023.csv"),
                usecols=["matchup_minutes_sort", "partial_possessions", "switches_on",
                         "percentage_defender_total_time", "comment"])
res["quirks_2023"] = {
    "rows_minutes0_poss_pos": int(((q.matchup_minutes_sort == 0) & (q.partial_possessions > 0)).sum()),
    "rows_switches_pos_share": float((q.switches_on > 0).mean()),
    "pct_def_time_max": float(q.percentage_defender_total_time.max()),
    "comment_nonempty": int(q.comment.notna().sum())}

with open(os.path.join(OUT, "semantics.json"), "w") as fh:
    json.dump(res, fh, indent=1, default=float)
print(json.dumps(res, indent=1, default=float))
