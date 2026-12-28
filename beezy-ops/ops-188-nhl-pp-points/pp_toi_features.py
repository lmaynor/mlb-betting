"""MOD-42 v2 wiring: causal PP-TOI features from the A1 backfill dataset
(~/workspace/beezy/pp-toi/pp_toi.parquet; builder build_pp_toi.py).
All features are strictly prior-game rolling means keyed on NHL player_id;
a player-game's own PP TOI never enters its own feature row."""
import pandas as pd

def add_pp_toi_features(frame, pp_toi, window=20):
    """frame: player-game rows with player_id (NHL), game_date. pp_toi: backfill
    rows with player_id, game_id, pp_toi_sec, pk_toi_sec, toi_sec, season + game_date."""
    pp = pp_toi.sort_values("game_date").copy()
    pp["pp_share"] = pp["pp_toi_sec"] / pp["toi_sec"].clip(lower=1)
    for col, src in [("pp_toi_t20", "pp_toi_sec"), ("pp_share_t20", "pp_share"), ("pk_toi_t20", "pk_toi_sec")]:
        pp[col] = pp.groupby("player_id")[src].transform(
            lambda s: s.rolling(window, min_periods=1).mean().shift(1))
    keep = pp[["player_id", "game_date", "pp_toi_t20", "pp_share_t20", "pk_toi_t20"]]
    out = frame.merge(keep, on=["player_id", "game_date"], how="left")
    return out
