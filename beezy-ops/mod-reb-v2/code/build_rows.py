"""MOD-REB-v2 row assembly.

Builds, for every BettingPros-priced rebounds row in the DUCK-02 era and
every STACK+E fold-2 row (2025-26), the pre-game input set the model
consumes:

  * T2 minutes-mixture row and priors-v2 snapshot (ENGINE-01 tables),
  * T1 game priors (pace),
  * sequential team shooting states (pre-game only, date-sequential),
  * sequential player OREB-share state (pre-game only),
  * baselines: devigged consensus (priced store / fold-2 close-at-open),
    STACK+E p_glm (fold 2 only), realized rebounds and the over outcome.

Identity bridge: priced/fold-2 rows carry (date, team abbreviations,
player full name). Games resolve through team_game (date + home team).
Players resolve within (game, team) by surname, and a match is accepted
only when the archive's realized rebounds equal the priced row's
realized rebounds (identity check, not a model input). Ambiguous or
mismatching rows are dropped and counted.

Discipline: every state below is a function of games strictly before
the row's game date. League reference constants come from the 2022-23
season only (never scored, strictly before every fit/score fold).
"""
import json
import os
import sys
import unicodedata

import numpy as np
import pandas as pd

B = "/home/hatch/workspace/beezy"
OUT = f"{B}/mod-reb-v2/outputs"
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- teams
ABBR2ID = {
    "ATL": 1610612737, "BOS": 1610612738, "BKN": 1610612751, "BRK": 1610612751,
    "CHA": 1610612766, "CHO": 1610612766, "CHI": 1610612741, "CLE": 1610612739,
    "DAL": 1610612742, "DEN": 1610612743, "DET": 1610612765, "GSW": 1610612744,
    "GS": 1610612744, "HOU": 1610612745, "IND": 1610612754, "LAC": 1610612746,
    "LAL": 1610612747, "MEM": 1610612763, "MIA": 1610612748, "MIL": 1610612749,
    "MIN": 1610612750, "NOP": 1610612740, "NO": 1610612740, "NYK": 1610612752,
    "NY": 1610612752, "OKC": 1610612760, "ORL": 1610612753, "PHI": 1610612755,
    "PHX": 1610612756, "PHO": 1610612756, "POR": 1610612757, "SAC": 1610612758,
    "SAS": 1610612759, "SA": 1610612759, "TOR": 1610612761, "UTA": 1610612762,
    "UTAH": 1610612762, "WAS": 1610612764, "WSH": 1610612764,
}
SUFFIX = {"jr", "sr", "ii", "iii", "iv", "v"}


def surname(full: str) -> str:
    s = unicodedata.normalize("NFKD", str(full)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").strip()
    toks = s.split()
    if not toks:
        return ""
    if len(toks) >= 2 and toks[-1] in SUFFIX:
        return " ".join(toks[-2:])
    return toks[-1]


# ---------------------------------------------------------------- archive
pg = pd.read_parquet(f"{B}/refit-program/duck02/player_game_repaired.parquet")
tg = pd.read_parquet(f"{B}/engine-build/tables/team_game.parquet")
t1 = pd.read_parquet(f"{B}/engine-build/tables/t1_game_priors.parquet")
t2 = pd.read_parquet(f"{B}/engine-build/tables/t2_minutes_mixture.parquet")
pri = pd.read_parquet(f"{B}/engine-build/tables/priors_v2_snapshots.parquet")

tg["game_date"] = pd.to_datetime(tg["game_date"])
dates = tg[["game_id", "game_date"]].drop_duplicates()
pg = pg.merge(dates, on="game_id", how="left")
pg["exposure"] = pg["minutes_official"].fillna(pg["minutes"])

# ------------------------------------------------------- league constants
s2223 = pg[pg["season"] == "2022-23"]
LG_OREB_SHARE = float(s2223["oreb"].sum() / max(s2223["reb"].sum(), 1))
print("2022-23 league oreb share of player rebounds:", round(LG_OREB_SHARE, 4))

# ------------------------------------------------------- team game sums
tsum = (pg.groupby(["game_id", "team_id"])
        .agg(fga=("fga", "sum"), fgm=("fgm", "sum"), fta=("fta", "sum"),
             ftm=("ftm", "sum"))
        .reset_index())
tgm = tg[["game_id", "game_date", "team_id", "poss"]].merge(tsum, on=["game_id", "team_id"], how="left")
tgm["fga_poss"] = tgm["fga"] / tgm["poss"]
tgm["fg_pct"] = tgm["fgm"] / tgm["fga"]
tgm = tgm.sort_values(["game_date", "game_id", "team_id"]).reset_index(drop=True)

lg_init = {
    "fga_poss": float(np.average(tgm[tgm["game_date"] < "2023-10-01"]["fga_poss"],
                                 weights=tgm[tgm["game_date"] < "2023-10-01"]["poss"])),
    "fg_pct": float(tgm[tgm["game_date"] < "2023-10-01"]["fgm"].sum()
                    / tgm[tgm["game_date"] < "2023-10-01"]["fga"].sum()),
}
MISS_LG = float(np.mean(tgm[tgm["game_date"] < "2023-10-01"]["fga_poss"]
                        * (1 - tgm[tgm["game_date"] < "2023-10-01"]["fg_pct"])))
print("league init:", lg_init, "miss per poss (2022-23):", round(MISS_LG, 4))

# sequential team states: EWM halflife 25 games, shrunk to the running
# league mean with K = 6 games-equivalent; all games on a date are
# predicted before any of that date's results update state.
HL = 25.0
ALPHA_EWM = 1 - 0.5 ** (1.0 / HL)
team_state = {}   # team_id -> dict(ewm_fga_poss, ewm_fg_num, ewm_fg_den, n)
state_rows = []
for date, day in tgm.groupby("game_date"):
    pending = []
    for rec in day.itertuples(index=False):
        st = team_state.get(rec.team_id)
        if st is None:
            fga_poss_hat, fg_hat = lg_init["fga_poss"], lg_init["fg_pct"]
        else:
            w_shrink = st["n"] / (st["n"] + 6.0)
            fga_poss_hat = w_shrink * st["fga_poss"] + (1 - w_shrink) * lg_init["fga_poss"]
            fg_hat = w_shrink * (st["fgm"] / max(st["fga"], 1)) + (1 - w_shrink) * lg_init["fg_pct"]
        state_rows.append({"game_id": rec.game_id, "team_id": rec.team_id,
                           "fga_poss_hat": fga_poss_hat, "fg_pct_hat": fg_hat})
        pending.append(rec)
    for rec in pending:
        st = team_state.setdefault(rec.team_id,
                                   {"fga_poss": lg_init["fga_poss"], "fgm": 0.0,
                                    "fga": 0.0, "n": 0})
        st["fga_poss"] = (1 - ALPHA_EWM) * st["fga_poss"] + ALPHA_EWM * rec.fga_poss
        st["fgm"] = (1 - ALPHA_EWM) * st["fgm"] + ALPHA_EWM * rec.fgm
        st["fga"] = (1 - ALPHA_EWM) * st["fga"] + ALPHA_EWM * rec.fga
        st["n"] += 1
tstate = pd.DataFrame(state_rows)

# ------------------------------------------------------- player share state
K_SHARE = 60.0
pg_sorted = pg.sort_values(["game_date", "game_id", "person_id"])
cum = {}
share_rows = []
for rec in pg_sorted.itertuples(index=False):
    co, cd = cum.get(rec.person_id, (0.0, 0.0))
    share = (co + K_SHARE * LG_OREB_SHARE) / (co + cd + K_SHARE)
    share_rows.append({"game_id": rec.game_id, "person_id": rec.person_id,
                       "oreb_share_hat": share, "n_prior_reb": co + cd})
    cum[rec.person_id] = (co + float(rec.oreb or 0), cd + float(rec.dreb or 0))
share = pd.DataFrame(share_rows)

# ------------------------------------------------------- game lookup
home = tg[tg["is_home"]][["game_id", "game_date", "team_id"]].rename(
    columns={"team_id": "home_team_id"})
game_by_date_home = {(d.strftime("%Y-%m-%d"), t): g for g, d, t in
                     zip(home["game_id"], home["game_date"], home["home_team_id"])}

pg_key = pg.copy()
pg_key["sname"] = pg_key["player_name"].map(surname)
pg_by_game_team = {k: g for k, g in pg_key.groupby(["game_id", "team_id"])}

t2_key = t2.set_index(["game_id", "person_id"])
pri_key = pri.set_index(["game_id", "person_id"])
t1_key = t1.set_index(["game_id", "team_id"])
ts_key = tstate.set_index(["game_id", "team_id"])
share_key = share.set_index(["game_id", "person_id"])


def bridge(df, date_col, home_col, away_col, name_series, team_is_home,
           actual_col):
    """Resolve priced rows to (game_id, person_id). Returns matched frame
    plus a counts dict. team_is_home: Series of bool (player's team is home)."""
    counts = {"rows": len(df), "no_game": 0, "no_name": 0, "no_surname": 0,
              "reb_mismatch": 0, "ambiguous": 0, "matched": 0}
    keep_idx, gids, pids = [], [], []
    dates_s = pd.to_datetime(df[date_col]).dt.strftime("%Y-%m-%d")
    for i, (idx, row) in enumerate(df.iterrows()):
        home_id = ABBR2ID.get(str(row[home_col]).upper())
        away_id = ABBR2ID.get(str(row[away_col]).upper())
        if home_id is None or away_id is None:
            counts["no_game"] += 1
            continue
        gid = game_by_date_home.get((dates_s.iloc[i], home_id))
        if gid is None:
            counts["no_game"] += 1
            continue
        team_id = home_id if bool(team_is_home.iloc[i]) else away_id
        name = name_series.iloc[i]
        if not isinstance(name, str) or not name:
            counts["no_name"] += 1
            continue
        sn = surname(name)
        cand = pg_by_game_team.get((gid, team_id))
        if cand is None:
            counts["no_surname"] += 1
            continue
        hits = cand[cand["sname"] == sn]
        if len(hits) == 0:
            counts["no_surname"] += 1
            continue
        hits = hits[hits["reb"] == float(row[actual_col])]
        if len(hits) == 0:
            counts["reb_mismatch"] += 1
            continue
        if len(hits) > 1:
            counts["ambiguous"] += 1
            continue
        keep_idx.append(idx)
        gids.append(gid)
        pids.append(int(hits["person_id"].iloc[0]))
        counts["matched"] += 1
    out = df.loc[keep_idx].copy()
    out["game_id"] = gids
    out["person_id"] = pids
    return out, counts


def attach_inputs(m):
    """Join trunk inputs onto matched rows."""
    idx = list(zip(m["game_id"], m["person_id"]))
    t2cols = ["w_competitive", "w_blowout", "w_ot", "mu_comp", "sd_comp",
              "mu_blow", "sd_blow", "mu_ot", "sd_ot", "p_foul", "mu_foul",
              "sd_foul", "exp_minutes", "in_quarantine"]
    for c in t2cols:
        m[c] = [t2_key[c].get(k, np.nan) for k in idx]
    m["reb36_mu"] = [pri_key["reb36_mu"].get(k, np.nan) for k in idx]
    m["oreb_share_hat"] = [share_key["oreb_share_hat"].get(k, np.nan) for k in idx]
    m["n_prior_reb"] = [share_key["n_prior_reb"].get(k, np.nan) for k in idx]
    tidx = list(zip(m["game_id"], m["team_id"]))
    m["pace_g"] = [t1_key["pace_g"].get(k, np.nan) for k in tidx]
    m["fga_poss_hat"] = [ts_key["fga_poss_hat"].get(k, np.nan) for k in tidx]
    m["fg_pct_hat"] = [ts_key["fg_pct_hat"].get(k, np.nan) for k in tidx]
    oidx = list(zip(m["game_id"], m["opp_team_id"]))
    m["opp_fga_poss_hat"] = [ts_key["fga_poss_hat"].get(k, np.nan) for k in oidx]
    m["opp_fg_pct_hat"] = [ts_key["fg_pct_hat"].get(k, np.nan) for k in oidx]
    return m


# ------------------------------------------------------- priced-store rows
priced = pd.read_parquet(f"{B}/res07-work/out/nba/priced.parquet")
priced = priced[(priced["bp_stat"] == "reb") & (priced["pregame"] == True)].copy()
priced["team_id"] = [ABBR2ID.get(str(t).upper(), -1) for t in priced["team_m"]]
priced["opp_team_id"] = [ABBR2ID.get(str(t).upper(), -1) for t in priced["opp_m"]]
home_flags = priced["team_m"].values == priced["home"].values
m_priced, c_priced = bridge(priced, "game_date", "home", "away",
                            priced["player"], pd.Series(home_flags, index=priced.index),
                            "y")
m_priced = attach_inputs(m_priced)
m_priced["source"] = "priced"
m_priced["p_cons"] = m_priced["p_over_cons"]
m_priced["p_stack"] = np.nan
print("priced bridge:", c_priced)

# ------------------------------------------------------- fold-2 rows
f2 = pd.read_parquet(f"{B}/../mlb-betting-modeling/docs/analysis/modeling_build1/"
                     "fold2_preds_clean_nba_props_rebounds.parquet")
xw = pd.read_csv(f"{B}/../mlb-betting-modeling/docs/analysis/modeling_build1/crosswalk_nba.csv")
name_map = dict(zip(xw["bp_player_id"], xw["bp_name"]))
f2["player_full"] = f2["bp_player_id"].map(name_map)
f2["team_id"] = np.where(f2["is_home"] == 1,
                         [ABBR2ID.get(str(h).upper(), -1) for h in f2["home"]],
                         [ABBR2ID.get(str(a).upper(), -1) for a in f2["away"]])
f2["opp_team_id"] = np.where(f2["is_home"] == 1,
                             [ABBR2ID.get(str(a).upper(), -1) for a in f2["away"]],
                             [ABBR2ID.get(str(h).upper(), -1) for h in f2["home"]])
m_f2, c_f2 = bridge(f2, "g_date", "home", "away", f2["player_full"],
                    pd.Series(f2["is_home"].values == 1, index=f2.index), "actual")
m_f2 = attach_inputs(m_f2)
m_f2["source"] = "fold2"
m_f2["line"] = m_f2["open_line"]
m_f2["y"] = m_f2["actual"]
m_f2["p_cons"] = m_f2["p_close_at_open"]
m_f2["p_cons_open"] = m_f2["p_open"]
m_f2["p_stack"] = m_f2["p_glm"]
m_f2["season_start"] = 2025
print("fold2 bridge:", c_f2)

# ------------------------------------------------------- unify + save
cols = ["source", "game_id", "person_id", "team_id", "opp_team_id", "line", "y",
        "p_cons", "p_stack", "reb36_mu", "oreb_share_hat", "n_prior_reb",
        "pace_g", "fga_poss_hat", "fg_pct_hat", "opp_fga_poss_hat",
        "opp_fg_pct_hat", "w_competitive", "w_blowout", "w_ot", "mu_comp",
        "sd_comp", "mu_blow", "sd_blow", "mu_ot", "sd_ot", "p_foul",
        "mu_foul", "sd_foul", "exp_minutes", "in_quarantine"]
mp = m_priced.copy()
mp["season_start"] = mp["season"].astype(int)
mp["game_date"] = pd.to_datetime(mp["game_date"])
mf = m_f2.copy()
mf["game_date"] = pd.to_datetime(mf["g_date"])
for c in cols:
    if c not in mp:
        mp[c] = np.nan
    if c not in mf:
        mf[c] = np.nan
allrows = pd.concat([mp[cols + ["season_start", "game_date"]],
                     mf[cols + ["season_start", "game_date"]]], ignore_index=True)
allrows["over"] = (allrows["y"] > allrows["line"]).astype(float)
allrows.to_parquet(f"{OUT}/rows_all.parquet", index=False)
meta = {"priced_bridge": c_priced, "fold2_bridge": c_f2,
        "lg_oreb_share": LG_OREB_SHARE, "miss_per_poss_lg": MISS_LG,
        "lg_init": lg_init, "n_rows": int(len(allrows))}
json.dump(meta, open(f"{OUT}/bridge_meta.json", "w"), indent=1)
print("saved rows:", len(allrows))
print(allrows.groupby(["source", "season_start"]).size())
