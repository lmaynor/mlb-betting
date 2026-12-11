"""CBB fundamental model v1 (MOD-06, Phase 2).

Bottom-up from the possession layer only: opponent-adjusted team efficiency
(off/def points per 100 possessions), adjusted tempo, home-court advantage,
iterated to consistency with recency weighting and a prior-season prior.
From ratings + tempo: expected points for/against -> margin and total
means; normal marginals with walk-forward-empirical SDs give win
probability, spread-cover probability, and total over probability.

NO market data is read anywhere in this file. Odds appear only in
grade.py, as the benchmark.

Fixed a priori (not tuned on any holdout):
- recency half-life 60 days
- prior-season regression: off/def x0.65, tempo x0.75, prior weight = 5 games
- cold-start SDs (first 200 graded games only): margin 11.0, total 15.0
- 40 adjustment sweeps per fit
"""
import os

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")

HALF_LIFE_DAYS = 60.0
PRIOR_REG_OFFDEF = 0.65
PRIOR_REG_TEMPO = 0.75
PRIOR_GAMES = 5.0
COLD_MARGIN_SD = 11.0
COLD_TOTAL_SD = 15.0
SWEEPS = 40


def fit_ratings(rows, team_index, prior_off, prior_def, prior_tempo,
                prior_w_offdef, prior_w_tempo):
    """rows: team-game arrays (see walk_forward). Returns off, def, tempo, hca, avg_ppp, avg_tempo.
    Ratings are per-100-possession deviations (off/def), possession deviations (tempo).
    Prior weights are block-specific because the off/def block is
    possession-weighted (~70 units/game) and the tempo block is
    game-weighted (~1 unit/game)."""
    n = len(team_index)
    ti = rows["team_idx"]
    oi = rows["opp_idx"]
    ppp = rows["ppp100"]
    poss = rows["poss"]
    w = rows["weight"] * poss  # possession-weighted, recency-weighted
    hca_sign = rows["hca_sign"]  # +1 home, -1 away, 0 neutral (per team-game row)
    if len(ppp) == 0:
        # no games yet this season: ratings are the priors, league constants
        # are the documented cold-start values (CBB-wide ~101 ppp, ~68 poss)
        return prior_off.copy(), prior_def.copy(), prior_tempo.copy(), 3.2, 101.0, 68.0
    avg_ppp = np.average(ppp, weights=w)
    off = prior_off.copy()
    deff = prior_def.copy()
    # game-level tempo arrays
    gi = rows["g_team_idx"]
    gj = rows["g_opp_idx"]
    gposs = rows["g_poss"]
    gw = rows["g_weight"]
    avg_tempo = np.average(gposs, weights=gw)
    tempo = prior_tempo.copy()
    hca = 3.0  # ppp units, iterated below
    wsum_t = np.bincount(ti, weights=w, minlength=n)
    wsum_o = np.bincount(oi, weights=w, minlength=n)
    for _ in range(SWEEPS):
        # offense update: off_i explains ppp_i - avg - def_opp - hca_term
        resid_off = ppp - avg_ppp - deff[oi] - hca_sign * hca
        num = np.bincount(ti, weights=w * resid_off, minlength=n) + prior_w_offdef * prior_off
        off_new = num / (wsum_t + prior_w_offdef)
        # defense update: def_j explains ppp_i - avg - off_i - hca_term
        resid_def = ppp - avg_ppp - off_new[ti] - hca_sign * hca
        numd = np.bincount(oi, weights=w * resid_def, minlength=n) + prior_w_offdef * prior_def
        def_new = numd / (wsum_o + prior_w_offdef)
        # hca update (direct weighted LS given off/def)
        base = ppp - avg_ppp - off_new[ti] - def_new[oi]
        denom = np.sum(w * hca_sign * hca_sign)
        hca = float(np.sum(w * hca_sign * base) / denom) if denom > 0 else 0.0
        # tempo update
        resid_t = gposs - avg_tempo - tempo[gj]
        numt = np.bincount(gi, weights=gw * resid_t, minlength=n) + prior_w_tempo * prior_tempo
        den_t = np.bincount(gi, weights=gw, minlength=n) + prior_w_tempo
        tempo_new = numt / den_t
        # center for identifiability (weighted by total weight)
        tw = wsum_t + wsum_o + prior_w_offdef
        off_new = off_new - np.average(off_new, weights=tw)
        def_new = def_new - np.average(def_new, weights=tw)
        tempo_new = tempo_new - np.average(tempo_new, weights=np.bincount(gi, weights=gw, minlength=n) + np.bincount(gj, weights=gw, minlength=n) + prior_w_tempo)
        off, deff, tempo = off_new, def_new, tempo_new
    return off, deff, tempo, hca, avg_ppp, avg_tempo


def prepare_season(logs, season):
    lg = logs[logs["season"] == season].copy()
    lg["game_date"] = pd.to_datetime(lg["game_date"])
    return lg


def rows_from_logs(lg, team_index, asof):
    """Build fit arrays from team-game logs with game_date < asof."""
    sub = lg[lg["game_date"] < asof]
    age_days = (asof - sub["game_date"]).dt.days.to_numpy(dtype=float)
    recency = 0.5 ** (age_days / HALF_LIFE_DAYS)
    home = (sub["home_away"] == "home").to_numpy()
    neutral = sub["neutral_site"].fillna(False).to_numpy()
    hca_sign = np.where(neutral, 0.0, np.where(home, 1.0, -1.0))
    rows = {
        "team_idx": sub["team_id"].map(team_index).to_numpy(),
        "opp_idx": sub["opp_id"].map(team_index).to_numpy(),
        "ppp100": (sub["points"] / sub["poss"] * 100).to_numpy(),
        "poss": sub["poss"].to_numpy(dtype=float),
        "weight": recency,
        "hca_sign": hca_sign,
    }
    games = sub[home].copy()  # one row per game (home team's row)
    age_g = (asof - games["game_date"]).dt.days.to_numpy(dtype=float)
    rows["g_team_idx"] = games["team_id"].map(team_index).to_numpy()
    rows["g_opp_idx"] = games["opp_id"].map(team_index).to_numpy()
    # game possessions = mean of the two teams' possession counts
    opp_poss = sub[~home].set_index("game_id")["poss"]
    g_poss = (games["poss"].to_numpy() + games["game_id"].map(opp_poss).to_numpy()) / 2.0
    rows["g_poss"] = g_poss
    rows["g_weight"] = 0.5 ** (age_g / HALF_LIFE_DAYS)
    return rows


def prior_from_final_fit(logs_prev, team_index, season_prev_end):
    """Full prior-season fit -> regressed priors for the next season."""
    lg = logs_prev
    rows = rows_from_logs(lg, team_index, season_prev_end + pd.Timedelta(days=1))
    n = len(team_index)
    zeros = np.zeros(n)
    off, deff, tempo, hca, avg_ppp, avg_tempo = fit_ratings(
        rows, team_index, zeros, zeros, zeros, prior_w_offdef=70.0, prior_w_tempo=1.0)
    return off * PRIOR_REG_OFFDEF, deff * PRIOR_REG_OFFDEF, tempo * PRIOR_REG_TEMPO


def _sd_coeffs(resid_list, x_list):
    """Var(resid) = alpha + beta*x, fit on accumulated residuals. None if cold."""
    if len(resid_list) < 500:
        return None
    r = np.asarray(resid_list)
    x = np.asarray(x_list)
    beta, alpha = np.polyfit(x, r ** 2, 1)
    return alpha, beta


def _sd_eval(coeffs, x_new, cold, floor, cap):
    if coeffs is None:
        return cold
    alpha, beta = coeffs
    return float(np.clip(np.sqrt(max(alpha + beta * x_new, floor ** 2)), floor, cap))


def walk_forward_season(logs, season, team_index, prior_off, prior_def, prior_tempo,
                        resid_state, prior_games=PRIOR_GAMES):
    """Predict every game of `season` using only games before its date.
    resid_state: dict with running lists 'margin'/'total' of past residuals
    plus 'margin_x' (abs predicted margin) / 'total_x' (predicted total) for
    the conditional-SD fits (shared across seasons, updated in place)."""
    lg = prepare_season(logs, season)
    games = lg[lg["home_away"] == "home"].copy()
    games = games.sort_values("game_date")
    prior_w_offdef = prior_games * 70.0  # ~prior_games of possession weight
    prior_w_tempo = prior_games * 1.0    # ~prior_games of game weight
    preds = []
    for date, day_games in games.groupby("game_date"):
        rows = rows_from_logs(lg, team_index, date)
        off, deff, tempo, hca, avg_ppp, avg_tempo = fit_ratings(
            rows, team_index, prior_off, prior_def, prior_tempo,
            prior_w_offdef, prior_w_tempo)
        m_coeffs = _sd_coeffs(resid_state["margin"], resid_state["margin_x"])
        t_coeffs = _sd_coeffs(resid_state["total"], resid_state["total_x"])
        for _, g in day_games.iterrows():
            hi, ai = team_index[g["team_id"]], team_index[g["opp_id"]]
            h = 0.0 if g["neutral_site"] else hca
            eppp_h = avg_ppp + off[hi] + deff[ai] + h
            eppp_a = avg_ppp + off[ai] + deff[hi] - h
            eposs = np.clip(avg_tempo + tempo[hi] + tempo[ai], 55, 90)
            epts_h = np.clip(eppp_h, 70, 140) / 100 * eposs
            epts_a = np.clip(eppp_a, 70, 140) / 100 * eposs
            margin_mean = epts_h - epts_a
            total_mean = epts_h + epts_a
            m_sd = _sd_eval(m_coeffs, abs(margin_mean), COLD_MARGIN_SD, 8.0, 25.0)
            t_sd = _sd_eval(t_coeffs, total_mean, COLD_TOTAL_SD, 10.0, 28.0)
            act_margin = g["points"] - g["opp_points"]
            act_total = g["points"] + g["opp_points"]
            preds.append({
                "game_id": g["game_id"], "season": season,
                "game_date": date.date().isoformat(),
                "home_id": g["team_id"], "away_id": g["opp_id"],
                "neutral_site": bool(g["neutral_site"]),
                "margin_mean": margin_mean, "total_mean": total_mean,
                "margin_sd": m_sd, "total_sd": t_sd,
                "p_home_win": float(norm.cdf(margin_mean / m_sd)),
                "act_margin": act_margin, "act_total": act_total,
                "home_win": bool(act_margin > 0),
            })
            resid_state["margin"].append(act_margin - margin_mean)
            resid_state["total"].append(act_total - total_mean)
            resid_state["margin_x"].append(abs(margin_mean))
            resid_state["total_x"].append(total_mean)
    return pd.DataFrame(preds)


def main(seasons):
    logs = pd.read_parquet(os.path.join(DATA, "team_game_logs.parquet"))
    logs["game_date"] = pd.to_datetime(logs["game_date"])
    teams = sorted(set(logs["team_id"].unique()) | set(logs["opp_id"].unique()))
    team_index = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    resid_state = {"margin": [], "total": [], "margin_x": [], "total_x": []}
    prior_off = np.zeros(n)
    prior_def = np.zeros(n)
    prior_tempo = np.zeros(n)
    prior_games = float(os.environ.get("CBB_PRIOR_GAMES", PRIOR_GAMES))
    os.makedirs(os.path.join(HERE, "predictions"), exist_ok=True)
    suffix = os.environ.get("CBB_PRED_SUFFIX", "")
    for season in seasons:
        print(f"walk-forward season {season}...", flush=True)
        preds = walk_forward_season(logs, season, team_index,
                                    prior_off, prior_def, prior_tempo, resid_state,
                                    prior_games=prior_games)
        preds.to_parquet(os.path.join(HERE, "predictions", f"preds_{season}{suffix}.parquet"), index=False)
        print(f"  {len(preds)} games predicted", flush=True)
        # build next season's prior from this season's full fit
        lg = prepare_season(logs, season)
        end = lg["game_date"].max()
        prior_off, prior_def, prior_tempo = prior_from_final_fit(lg, team_index, end)
    # bank final residual SDs
    print("final residual SDs: margin", float(np.std(resid_state["margin"])),
          "total", float(np.std(resid_state["total"])),
          "n residuals", len(resid_state["margin"]))


if __name__ == "__main__":
    import sys
    seasons = [int(x) for x in sys.argv[1:]] or [2022, 2023, 2024, 2025]
    main(seasons)
