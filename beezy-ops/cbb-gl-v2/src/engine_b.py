#!/usr/bin/env python3
"""Engine B: state-space within-season ratings (RUL-20261202-F Top-Tier #2).

Per season, per date batch, a weighted ridge solve over team off/def
efficiency ratings (pts/100):
  minimize  sum_games w_g * (off_i + def_j - y_ij)^2
          + wp * sum_i [(off_i - prior_off_i)^2 + (def_i - prior_def_i)^2]
          + lam * sum_i [(off_i - lg)^2 + (def_i - lg)^2]
with row weight w_g = poss_g * 0.5^(lag_g / half_life), lag_g the average of
the two teams' game-count lags, and prior weight wp = k_prior * lg_pace, so
the prior's share for a team is k_prior / (k_prior + n_eff) by construction
(dynamic prior weight, replacing v1's fixed G0 blend). All state is causal:
the solve for a date uses only games on strictly earlier dates.

Targets y (points per 100 poss, per side), built from team box scores only:
  base  = realized points, optionally Huber-damped through the game margin
          (margin influence damped beyond +/-20, slope sd beyond the knot;
          total points preserved)
  xPPP  = 2*FG2M + 3*FG3A*pct3_used + FTA*lg_FT%, where pct3_used shrinks
          the scoring team's game 3P% toward its trailing expectation by
          s3 in [0.70, 0.85] (3P%-defense luck strip) and the realized FTM
          is replaced by FTA x league FT% (opponent-FT% luck strip)
  y     = (1 - alpha) * base + alpha * xPPP        (per side, per 100 poss)

Tempo state: decay-weighted team pace with the same prior weight/decay;
T_game = w_slow * min(T_h, T_a) + (1 - w_slow) * max(T_h, T_a).
Predictions are EX-HCA (HCA layered on by the stage script).
"""
import numpy as np
import pandas as pd


def _season_arrays(games_s, priors_s, lg_s):
    team_ids = sorted(set(games_s.home_id) | set(games_s.away_id))
    tix = {t: i for i, t in enumerate(team_ids)}
    T = len(team_ids)
    prior_off = np.array([priors_s.get(t, (lg_s["eff"], lg_s["eff"], lg_s["pace"]))[0] for t in team_ids])
    prior_def = np.array([priors_s.get(t, (lg_s["eff"], lg_s["eff"], lg_s["pace"]))[1] for t in team_ids])
    prior_pace = np.array([priors_s.get(t, (lg_s["eff"], lg_s["eff"], lg_s["pace"]))[2] for t in team_ids])
    hi = np.array([tix[t] for t in games_s.home_id])
    ai = np.array([tix[t] for t in games_s.away_id])
    dates = games_s.date.values.astype("datetime64[D]").astype(np.int64)
    uniq_dates, date_idx = np.unique(dates, return_inverse=True)
    # team game index before each game (date-based) and team counts before each date
    gh = np.zeros(len(games_s), dtype=int)
    ga = np.zeros(len(games_s), dtype=int)
    cnt_before = np.zeros((len(uniq_dates), T), dtype=int)
    running = np.zeros(T, dtype=int)
    order = np.argsort(date_idx, kind="stable")
    di_sorted = date_idx[order]
    for k, d in enumerate(uniq_dates):
        cnt_before[k] = running
        rows = order[di_sorted == k]
        for r in rows:
            gh[r] = running[hi[r]]
            ga[r] = running[ai[r]]
        for r in rows:
            running[hi[r]] += 1
            running[ai[r]] += 1
    # trailing 3P% expectation per side (in-season, strictly earlier dates)
    exp3_h = np.full(len(games_s), lg_s["p3"])
    exp3_a = np.full(len(games_s), lg_s["p3"])
    cum_m = np.zeros(T)
    cum_a = np.zeros(T)
    fg3m_h = games_s.fg3m_h.values.astype(float)
    fg3a_h = games_s.fg3a_h.values.astype(float)
    fg3m_a = games_s.fg3m_a.values.astype(float)
    fg3a_a = games_s.fg3a_a.values.astype(float)
    for k, d in enumerate(uniq_dates):
        rows = order[di_sorted == k]
        for r in rows:
            exp3_h[r] = (cum_m[hi[r]] + 30 * lg_s["p3"]) / (cum_a[hi[r]] + 30)
            exp3_a[r] = (cum_m[ai[r]] + 30 * lg_s["p3"]) / (cum_a[ai[r]] + 30)
        for r in rows:
            cum_m[hi[r]] += fg3m_h[r]
            cum_a[hi[r]] += fg3a_h[r]
            cum_m[ai[r]] += fg3m_a[r]
            cum_a[ai[r]] += fg3a_a[r]
    return {"T": T, "hi": hi, "ai": ai, "dates": dates, "uniq_dates": uniq_dates,
            "date_idx": date_idx, "gh": gh, "ga": ga, "cnt_before": cnt_before,
            "prior_off": prior_off, "prior_def": prior_def, "prior_pace": prior_pace,
            "exp3_h": exp3_h, "exp3_a": exp3_a}


def _targets(games_s, A, lg_s, sd, alpha, s3):
    """Per-side scoring targets in points (before /poss*100)."""
    pts_h = games_s.home_score.values.astype(float)
    pts_a = games_s.away_score.values.astype(float)
    if sd is None:
        base_h, base_a = pts_h, pts_a
    else:
        m = games_s.margin.values.astype(float)
        tot = games_s.total.values.astype(float)
        am = np.abs(m)
        md = np.sign(m) * np.where(am <= 20, am, 20 + sd * (am - 20))
        base_h = (tot + md) / 2.0
        base_a = (tot - md) / 2.0
    if alpha == 0:
        return base_h, base_a
    fgm_h = games_s.fgm_h.values.astype(float)
    fg3m_h = games_s.fg3m_h.values.astype(float)
    fg3a_h = games_s.fg3a_h.values.astype(float)
    fta_h = games_s.fta_h.values.astype(float)
    fgm_a = games_s.fgm_a.values.astype(float)
    fg3m_a = games_s.fg3m_a.values.astype(float)
    fg3a_a = games_s.fg3a_a.values.astype(float)
    fta_a = games_s.fta_a.values.astype(float)
    pct3_h = np.where(fg3a_h > 0, fg3m_h / np.maximum(fg3a_h, 1), 0.0)
    pct3_a = np.where(fg3a_a > 0, fg3m_a / np.maximum(fg3a_a, 1), 0.0)
    used_h = (1 - s3) * pct3_h + s3 * A["exp3_h"]
    used_a = (1 - s3) * pct3_a + s3 * A["exp3_a"]
    xp_h = 2 * (fgm_h - fg3m_h) + 3 * fg3a_h * used_h + fta_h * lg_s["ft"]
    xp_a = 2 * (fgm_a - fg3m_a) + 3 * fg3a_a * used_a + fta_a * lg_s["ft"]
    return (1 - alpha) * base_h + alpha * xp_h, (1 - alpha) * base_a + alpha * xp_a


def _cg_solve(ii, jj, ww, yy, shift, rhs_extra, x0, dim, tol=1e-10, maxiter=300):
    """Solve (G + shift*I) x = A^T(w*yy) + rhs_extra by conjugate gradient,
    where G is the Gram of rows e_ii + e_jj with weights ww. The dense
    LAPACK solve in this venv costs ~2 s per batch; CG with a warm start
    costs milliseconds and the shift keeps the system well conditioned."""
    rhs = (np.bincount(ii, weights=ww * yy, minlength=dim)
           + np.bincount(jj, weights=ww * yy, minlength=dim) + rhs_extra)

    def mv(p):
        s = p[ii] + p[jj]
        return (np.bincount(ii, weights=ww * s, minlength=dim)
                + np.bincount(jj, weights=ww * s, minlength=dim) + shift * p)

    x = x0.copy()
    r = rhs - mv(x)
    p = r.copy()
    rs = float(r @ r)
    rhs_norm = max(float(np.sqrt(rhs @ rhs)), 1.0)
    if np.sqrt(rs) <= tol * rhs_norm:
        return x
    for _ in range(maxiter):
        Ap = mv(p)
        alpha_cg = rs / max(float(p @ Ap), 1e-300)
        x = x + alpha_cg * p
        r = r - alpha_cg * Ap
        rs_new = float(r @ r)
        if np.sqrt(rs_new) <= tol * rhs_norm:
            return x
        p = r + (rs_new / rs) * p
        rs = rs_new
    return x


def walkforward_b(games, priors, lg, cfg):
    """cfg: k_prior, half_life, lam, sd (None=off), alpha, s3, w_slow.
    Returns games with pred_margin_raw / pred_total_raw (ex-HCA), gp_h/gp_a."""
    games = games.copy()
    n = len(games)
    pred_margin = np.full(n, np.nan)
    pred_total = np.full(n, np.nan)
    gp_h = np.zeros(n, dtype=int)
    gp_a = np.zeros(n, dtype=int)
    k_prior, hl, lam = cfg["k_prior"], cfg["half_life"], cfg["lam"]
    sd, alpha, s3, w_slow = cfg.get("sd"), cfg.get("alpha", 0.0), cfg.get("s3", 0.78), cfg.get("w_slow", 0.5)

    for season, sg in games.groupby("season", sort=True):
        lg_s = lg[season]
        A = _season_arrays(sg, priors.get(season - 1, {}), lg_s)
        T = A["T"]
        pos = np.where(games.season.values == season)[0]
        poss = sg.poss.values.astype(float)
        t_h, t_a = _targets(sg, A, lg_s, sd, alpha, s3)
        y_h = t_h / poss * 100.0
        y_a = t_a / poss * 100.0
        wp = k_prior * lg_s["pace"]
        prior_vec = np.concatenate([A["prior_off"], A["prior_def"]])
        x_prev = prior_vec.copy()
        for k, d in enumerate(A["uniq_dates"]):
            rows_today = np.where(A["date_idx"] == k)[0]
            past = np.where(A["date_idx"] < k)[0]
            if len(past) == 0:
                off, deff, pace = A["prior_off"].copy(), A["prior_def"].copy(), A["prior_pace"].copy()
            else:
                hi_p, ai_p = A["hi"][past], A["ai"][past]
                cnt = A["cnt_before"][k]
                lag_h = cnt[hi_p] - A["gh"][past] - 1
                lag_a = cnt[ai_p] - A["ga"][past] - 1
                decay = 0.5 ** ((lag_h + lag_a) / 2.0 / hl)
                w = poss[past] * decay
                # rows: off[hi]+def[ai]=y_h ; off[ai]+def[hi]=y_a
                ii = np.concatenate([hi_p, ai_p])          # off indices
                jj = np.concatenate([ai_p + T, hi_p + T])  # def indices (offset)
                ww = np.concatenate([w, w])
                # ratings are FULL efficiencies (prior off/def both ~lg), so
                # the regression target is y + lg: off_i + def_j ~= y + lg,
                # and predictions subtract lg once. Fitting raw y against
                # full-efficiency priors biases pair sums toward lg/2 and
                # destroys totals.
                yy = np.concatenate([y_h[past], y_a[past]]) + lg_s["eff"]
                x = _cg_solve(ii, jj, ww, yy, wp + lam,
                              wp * prior_vec + lam * lg_s["eff"],
                              x_prev, 2 * T)
                x_prev = x
                off, deff = x[:T], x[T:]
                # pace state: per-side decay weights
                dec_h = 0.5 ** (lag_h / hl)
                dec_a = 0.5 ** (lag_a / hl)
                num = np.bincount(np.concatenate([hi_p, ai_p]),
                                  weights=np.concatenate([dec_h * poss[past], dec_a * poss[past]]),
                                  minlength=T)
                den = np.bincount(np.concatenate([hi_p, ai_p]),
                                  weights=np.concatenate([dec_h, dec_a]), minlength=T)
                pace = (num + k_prior * A["prior_pace"]) / (den + k_prior)
            hi_t, ai_t = A["hi"][rows_today], A["ai"][rows_today]
            eff_h = off[hi_t] + deff[ai_t] - lg_s["eff"]
            eff_a = off[ai_t] + deff[hi_t] - lg_s["eff"]
            tg = w_slow * np.minimum(pace[hi_t], pace[ai_t]) + (1 - w_slow) * np.maximum(pace[hi_t], pace[ai_t])
            idx = pos[rows_today]
            pred_margin[idx] = (eff_h - eff_a) * tg / 100.0
            pred_total[idx] = (eff_h + eff_a) * tg / 100.0
            gp_h[idx] = A["cnt_before"][k][hi_t]
            gp_a[idx] = A["cnt_before"][k][ai_t]
    games["pred_margin_raw"] = pred_margin
    games["pred_total_raw"] = pred_total
    games["gp_h"] = gp_h
    games["gp_a"] = gp_a
    return games
