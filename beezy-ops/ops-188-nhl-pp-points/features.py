"""OPS-188 causal features from the NHL masters (PREREG / ruling Q3).

Every feature for a player-game on date D is computed from games strictly
before D (feature-freeze rule). No market data is read anywhere in this
module. The team game-script layer follows the OPS-186 construction
(shared conventions, extended with PP-environment terms) — OPS-188
coordinates with OPS-186 rather than forking it: same masters, same
causal EWM machinery, same fundamentals-only script vector, plus the PP
legs (team PP goals environment, opponent penalty-taking / PK).
"""
import numpy as np
import pandas as pd

EWM_SPANS = (8, 25, 60)


def _ewm_prior(s: pd.Series, span: int) -> pd.Series:
    """EWM mean of strictly prior values within each group (index level 0)."""
    return s.groupby(level=0).transform(
        lambda x: x.shift(1).ewm(span=span, min_periods=1).mean())


def build_player_features(skater: pd.DataFrame,
                          pp_shots: pd.DataFrame | None = None) -> pd.DataFrame:
    """skater: skater_boxscores_master rows. 2019-20/2020-21 excluded by
    the caller (config.EXCLUDED_SEASONS; PPP column unpopulated there)."""
    df = skater.sort_values(["player_id", "date", "game_id"]).copy()
    # team power-play goals per game (for share-of-team-PPG), causal below
    team_ppg = (df.groupby(["game_id", "team_id"])["power_play_goals"]
                .transform("sum"))
    df["team_ppg_game"] = team_ppg
    df = df.set_index("player_id")
    played = df["played"].astype(bool) & (df["toi_sec"] > 0)
    df["ppp_pg"] = np.where(played, df["power_play_points"], np.nan)
    df["ppg_pg"] = np.where(played, df["power_play_goals"], np.nan)
    df["ppa_pg"] = np.where(played, df["power_play_assists"], np.nan)
    df["toi_min"] = np.where(played, df["toi_sec"] / 60.0, np.nan)
    df["ppp_share_team_ppg"] = np.where(
        played & (df["team_ppg_game"] > 0),
        df["power_play_points"] / np.maximum(df["team_ppg_game"], 1), np.nan)
    out = pd.DataFrame(index=df.index)
    out["game_id"] = df["game_id"]; out["date"] = df["date"]
    out["team_id"] = df["team_id"]
    out["is_home"] = df["is_home"]; out["position"] = df["position"]
    out["season_year"] = df["season_year"]
    for span in EWM_SPANS:
        out[f"ppp_ewm{span}"] = _ewm_prior(df["ppp_pg"], span)
        out[f"ppg_ewm{span}"] = _ewm_prior(df["ppg_pg"], span)
        out[f"ppa_ewm{span}"] = _ewm_prior(df["ppa_pg"], span)
        out[f"ppp_share_ewm{span}"] = _ewm_prior(df["ppp_share_team_ppg"], span)
        out[f"toi_ewm{span}"] = _ewm_prior(df["toi_min"], span)
    if pp_shots is not None and len(pp_shots):
        ps = pp_shots.sort_values(["player_id", "date"]).set_index("player_id")
        share = ps["pp_shot_share"].reindex(df.index)
        tmp = pd.DataFrame({"v": share.values}, index=df.index)
        for span in (8, 25):
            out[f"pp_shot_share_ewm{span}"] = tmp.groupby(level=0)["v"].transform(
                lambda x: x.shift(1).ewm(span=span, min_periods=1).mean()).values
    else:
        out["pp_shot_share_ewm8"] = np.nan
        out["pp_shot_share_ewm25"] = np.nan
    out["position_group"] = np.where(df["position"] == "D", "D", "F")
    out["actual_ppp"] = df["power_play_points"]
    out["actual_toi_sec"] = df["toi_sec"]
    out["played"] = played.values
    return out.reset_index()


def build_pp_shot_share(shots: pd.DataFrame) -> pd.DataFrame:
    """Causal PP shot share per player-game from the shots files.

    A shot is a PP shot for the shooter's team when skaters_for >
    skaters_against. Share = player PP shots / team PP shots that game.
    Returns player_id, game_id, date, pp_shot_share (same-game value; the
    causality shift happens in build_player_features via _ewm_prior-style
    lagging — callers must pass it through there, never use it raw).
    """
    pp = shots[shots["skaters_for"] > shots["skaters_against"]]
    per_player = (pp.groupby(["player_id", "game_id", "team_id"]).size()
                  .rename("pp_shots").reset_index())
    per_team = (pp.groupby(["game_id", "team_id"]).size()
                .rename("team_pp_shots").reset_index())
    m = per_player.merge(per_team, on=["game_id", "team_id"], how="left")
    m["pp_shot_share"] = m["pp_shots"] / m["team_pp_shots"].clip(lower=1)
    return m[["player_id", "game_id", "pp_shot_share"]]


def build_team_pp_environment(team: pd.DataFrame) -> pd.DataFrame:
    """Pre-game causal PP environment per (game_id, team_id), from the
    team boxscores master (power_play_goals, pim). Fundamentals only;
    extends the OPS-186 script conventions with the PP legs:
    team PP goals/game (EWM), opponent PIM/game drawn proxy (own PIM is
    penalties TAKEN; opponent's PIM in our games proxies chances drawn),
    opponent PK weakness = PP goals the opponent concedes (EWM)."""
    t = team.sort_values(["team_id", "date", "game_id"]).copy()
    t = t.set_index("team_id")
    t["ppg_game"] = t["power_play_goals"]
    out = pd.DataFrame(index=t.index)
    out["game_id"] = t["game_id"]; out["date"] = t["date"]
    out["opp_id"] = t["opp_id"]; out["is_home"] = t["is_home"]
    for span in (10, 25):
        out[f"team_ppg_ewm{span}"] = _ewm_prior(t["ppg_game"], span)
        out[f"team_pim_ewm{span}"] = _ewm_prior(t["pim"], span)
    out = out.reset_index()
    # opponent legs: merge each team's own causal rates as the opponent's
    opp = out[["game_id", "team_id", "team_ppg_ewm10", "team_ppg_ewm25",
               "team_pim_ewm10", "team_pim_ewm25"]].rename(columns={
        "team_id": "opp_id", "team_ppg_ewm10": "opp_ppga_ewm10",
        "team_ppg_ewm25": "opp_ppga_ewm25", "team_pim_ewm10": "opp_pim_ewm10",
        "team_pim_ewm25": "opp_pim_ewm25"})
    out = out.merge(opp, on=["game_id", "opp_id"], how="left")
    return out


def add_shard_columns(feat: pd.DataFrame, team: pd.DataFrame) -> pd.DataFrame:
    """Attach the causal situation shard columns the panel stores:
    pp_unit_proxy_tier, opponent_pk_tier (fixed frozen bands on the
    causal opp PPGA EWM), game_total_env_band (fundamentals-derived
    expected total from causal team goals-for EWMs — never market O/U;
    frozen bands: <5.6 low, 5.6-6.4 mid, >6.4 high)."""
    f = feat.copy()
    f["pp_unit_proxy_tier"] = pp_unit_proxy_tier(f)
    ppga = f["opp_ppga_ewm25"].fillna(0.62)
    f["opponent_pk_tier"] = np.where(ppga >= 0.70, "weak",
                                     np.where(ppga < 0.50, "strong", "avg"))
    t = team.sort_values(["team_id", "date"]).copy()
    t = t.set_index("team_id")
    gf = _ewm_prior(t["goals"], 25)
    gf_map = {(gid, tid): v for (tid, gid), v in
              zip(zip(t.index, t["game_id"]), gf.values)}
    opp_map = {(gid, oid): v for (tid, gid, oid), v in
               zip(zip(t.index, t["game_id"], t["opp_id"]), gf.values)}
    etot = []
    for _, r in f.iterrows():
        a = gf_map.get((r["game_id"], r["team_id"]), np.nan)
        b = opp_map.get((r["game_id"], r["team_id"]), np.nan)
        etot.append((a or 3.1) + (b or 3.1) if not (np.isnan(a) and np.isnan(b))
                    else 6.2)
    f["etotal_env"] = etot
    f["game_total_env_band"] = np.where(f["etotal_env"] < 5.6, "low",
                                        np.where(f["etotal_env"] > 6.4, "high", "mid"))
    return f


def pp_unit_proxy_tier(feat_hist: pd.DataFrame) -> pd.Series:
    """Strictly causal PP-unit proxy tier (ruling Q3) from already-lagged
    features on the row: composite of ppp_share_ewm8 and
    pp_shot_share_ewm8 ranked within (team, date). Top-5 -> PP1_proxy,
    6-10 -> PP2_proxy, else Low/None. Input features must be the lagged
    EWM columns from build_player_features (never same-game values)."""
    score = (feat_hist["ppp_share_ewm8"].fillna(0) * 2.0
             + feat_hist["pp_shot_share_ewm8"].fillna(0))
    tmp = pd.DataFrame({"score": score.values,
                        "team_id": feat_hist["team_id"].values,
                        "date": feat_hist["date"].values})
    rank = tmp.groupby(["team_id", "date"])["score"].rank(
        ascending=False, method="first")
    return pd.Series(np.where(rank <= 5, "PP1_proxy",
                              np.where(rank <= 10, "PP2_proxy", "Low/None")),
                     index=feat_hist.index)
