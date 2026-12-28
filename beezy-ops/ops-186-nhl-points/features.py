"""OPS-186 causal features from the NHL masters.

Every feature for a player-game on date D is computed from games strictly
before D (feature-freeze rule, PREREG Q6 diagnostic b). No market data is
read anywhere in this module.
"""
import numpy as np
import pandas as pd

EWM_SPANS = (5, 15, 40)


def _ewm_prior(s: pd.Series, span: int) -> pd.Series:
    """EWM mean of strictly prior values within each player."""
    return s.groupby(level=0).transform(
        lambda x: x.shift(1).ewm(span=span, min_periods=1).mean())


def build_player_features(skater: pd.DataFrame) -> pd.DataFrame:
    """skater: skater_boxscores_master rows (regular season + playoffs)."""
    df = skater.sort_values(["player_id", "date", "game_id"]).copy()
    df = df.set_index("player_id")
    played = df["played"].astype(bool) & (df["toi_sec"] > 0)
    df["pts_pg"] = np.where(played, df["points"], np.nan)
    df["toi_min"] = np.where(played, df["toi_sec"] / 60.0, np.nan)
    for src, dst in [("points", "pts"), ("goals", "goals"),
                     ("assists", "assists"), ("sog", "sog")]:
        df[f"{dst}_per60"] = np.where(
            played & (df["toi_sec"] > 0),
            df[src] / (df["toi_sec"] / 3600.0), np.nan)
    df["pp_share_pts"] = np.where(
        df["points"] > 0, df["power_play_points"] / df["points"], np.nan)
    out = pd.DataFrame(index=df.index)
    out["game_id"] = df["game_id"]; out["date"] = df["date"]
    out["team_id"] = df["team_id"]; out["is_home"] = df["is_home"]
    out["position"] = df["position"]
    for span in EWM_SPANS:
        out[f"toi_ewm{span}"] = _ewm_prior(df["toi_min"], span)
        out[f"pts60_ewm{span}"] = _ewm_prior(df["pts_per60"], span)
        out[f"goal60_ewm{span}"] = _ewm_prior(df["goals_per60"], span)
        out[f"ast60_ewm{span}"] = _ewm_prior(df["assists_per60"], span)
        out[f"sog60_ewm{span}"] = _ewm_prior(df["sog_per60"], span)
        out[f"pp_share_ewm{span}"] = _ewm_prior(df["pp_share_pts"], span)
    # lagged teammate-absence state ONLY (t-1): was a top-2 prior-PPG
    # teammate absent from this team's previous game roster? Computed by
    # the caller-side team frame; here we expose the per-player prior PPG
    # rank input it needs.
    out["pts_pg_ewm15"] = _ewm_prior(df["pts_pg"], 15)
    out["actual_points"] = df["points"]
    out["actual_toi_sec"] = df["toi_sec"]
    out["played"] = played.values
    return out.reset_index()


def build_team_script(games: pd.DataFrame, skater: pd.DataFrame) -> pd.DataFrame:
    """Pre-game fundamentals-only script vector per (game_id, team_id).

    E[GF], E[GA], E[margin], E[total], P(OT) from strictly prior games:
    shrunk rolling team goals for/against (prior 20, shrink 10 league
    games) and a league OT-rate shrunk by expected closeness.
    """
    team_game = (skater.groupby(["game_id", "date", "team_id", "is_home"])
                 .agg(gf=("goals", "sum")).reset_index())
    opp = team_game.rename(columns={"team_id": "opp_id", "gf": "ga",
                                    "is_home": "opp_home"})
    tg = team_game.merge(opp, on=["game_id", "date"], suffixes=("", "_o"))
    tg = tg[tg["team_id"] != tg["opp_id"]].sort_values(["team_id", "date"])
    league_gf = tg["gf"].expanding().mean().shift(1)
    tg["lgf_prior"] = league_gf.values
    g = tg.groupby("team_id")
    tg["egf"] = (g["gf"].transform(lambda x: x.shift(1).rolling(20, min_periods=1).sum())
                 + 10 * tg["lgf_prior"]) / (
                 g["gf"].transform(lambda x: x.shift(1).rolling(20, min_periods=1).count()) + 10)
    tg["ega"] = (g["ga"].transform(lambda x: x.shift(1).rolling(20, min_periods=1).sum())
                 + 10 * tg["lgf_prior"]) / (
                 g["ga"].transform(lambda x: x.shift(1).rolling(20, min_periods=1).count()) + 10)
    tg["emargin"] = tg["egf"] - tg["ega"]
    tg["etotal"] = tg["egf"] + tg["ega"]
    # P(OT): league base rate shrunk toward close-game rate by |emargin|
    tg["p_ot"] = 0.23 - 0.06 * np.tanh(tg["emargin"].abs())
    return tg[["game_id", "team_id", "egf", "ega", "emargin", "etotal", "p_ot"]]
