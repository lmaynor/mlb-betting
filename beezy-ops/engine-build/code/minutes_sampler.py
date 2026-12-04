"""Shared minutes-draw sampler for downstream Monte Carlo consumers
(MOD-03e contract).

Input: the T2 mixture rows for ONE game (both teams), as a DataFrame
with the t2_minutes_mixture columns. Output: an (n_draws, n_players)
minutes matrix plus the per-draw macro regime and OT-period count.

Contract for consumers:
  * The macro regime (competitive / blowout / overtime) is drawn ONCE
    per draw for the whole game (RUL-20261202(c) factorization: team
    macro regime composed with independent player-level foul
    truncation).
  * Team minutes in every draw sum EXACTLY to the regime total:
    240 in regulation regimes, 240 + 25 * ot_periods in OT draws.
  * Every counting stat for a player in draw d MUST be generated from
    minutes[d, player] (the shared minutes draw), and points must be
    built from components (2PM, 3PM, FTM) so PTS >= 3 * 3PM holds by
    construction: PTS = 2*2PM + 3*3PM + FTM.
"""
import numpy as np


def draw_minutes_game(t2_game, n_draws, rng):
    """t2_game: DataFrame of t2 rows for one game (both teams)."""
    df = t2_game.reset_index(drop=True)
    w = np.array([df["w_competitive"].iloc[0], df["w_blowout"].iloc[0],
                  df["w_ot"].iloc[0]], dtype=float)
    w = w / w.sum()
    regime = rng.choice(3, size=n_draws, p=w)  # 0 comp, 1 blow, 2 OT
    p2 = float(df["p_2ot_given_ot"].iloc[0]) if "p_2ot_given_ot" in df \
        else 0.124
    ot_periods = np.where(regime == 2,
                          1 + (rng.random(n_draws) < p2).astype(int), 0)
    mu_cols = ["mu_comp", "mu_blow", "mu_ot"]
    sd_cols = ["sd_comp", "sd_blow", "sd_ot"]
    n_players = len(df)
    minutes = np.zeros((n_draws, n_players), dtype=np.float32)
    for r in range(3):
        idx = regime == r
        if not idx.any():
            continue
        mu = df[mu_cols[r]].to_numpy(dtype=float)
        sd = df[sd_cols[r]].to_numpy(dtype=float)
        draws = rng.normal(mu, sd, size=(int(idx.sum()), n_players))
        # independent player-level foul truncation (factorized component)
        pf = df["p_foul"].to_numpy(dtype=float)
        foul = rng.random((int(idx.sum()), n_players)) < pf
        if foul.any():
            fd = rng.normal(df["mu_foul"].to_numpy(dtype=float),
                            df["sd_foul"].to_numpy(dtype=float),
                            size=(int(idx.sum()), n_players))
            draws = np.where(foul, fd, draws)
        minutes[idx] = np.maximum(draws, 0.0)
    # exact regime-conditional team sums per draw
    totals = np.where(regime == 2, 240.0 + 25.0 * ot_periods, 240.0)
    teams = df["team_id"].to_numpy()
    for t in np.unique(teams):
        cols = teams == t
        s = minutes[:, cols].sum(axis=1)
        target = totals
        scale = np.where(s > 0, target / np.maximum(s, 1e-9), 0.0)
        minutes[:, cols] = minutes[:, cols] * scale[:, None]
        zero = s <= 0
        if zero.any():  # degenerate draw: fall back to mean proportions
            mu_share = df.loc[cols, "exp_minutes"].to_numpy(dtype=float)
            mu_share = mu_share / max(mu_share.sum(), 1e-9)
            minutes[np.ix_(zero, np.where(cols)[0])] = \
                (target[zero, None] * mu_share[None, :]).astype(np.float32)
    return minutes, regime, ot_periods
