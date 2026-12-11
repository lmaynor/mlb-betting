#!/usr/bin/env python3
"""Engine A: the v1 ratings scaffold, replicated exactly (same iterative
opponent adjustment imported from build_cbb, same G0 prior blend, same
date-batch discipline), with two extra outputs v1 did not save: each team's
games-played count before the game (gp_h / gp_a). Predictions are EX-HCA:
pred_margin_raw / pred_total_raw carry no home-court term; HCA is layered on
by the stage scripts so every HCA variant shares one ratings pass.
"""
import numpy as np
import pandas as pd

import build_cbb as v1


def walkforward_a(games, priors, G0, lg):
    games = games.copy()
    n = len(games)
    pred_margin = np.full(n, np.nan)
    pred_total = np.full(n, np.nan)
    poss_exp = np.full(n, np.nan)
    gp_h = np.zeros(n, dtype=int)
    gp_a = np.zeros(n, dtype=int)
    home_id = games.home_id.values
    away_id = games.away_id.values
    hs = games.home_score.values.astype(float)
    as_ = games.away_score.values.astype(float)
    poss = games.poss.values.astype(float)

    for season, sg in games.groupby("season", sort=True):
        prior = priors.get(season - 1, {})
        lg_eff, lg_pace = lg[season]["eff"], lg[season]["pace"]
        team_ids = sorted(set(sg.home_id) | set(sg.away_id))
        tix = {t: i for i, t in enumerate(team_ids)}
        prior_off = np.array([prior.get(t, (lg_eff, lg_eff, lg_pace))[0] for t in team_ids])
        prior_def = np.array([prior.get(t, (lg_eff, lg_eff, lg_pace))[1] for t in team_ids])
        prior_pace = np.array([prior.get(t, (lg_eff, lg_eff, lg_pace))[2] for t in team_ids])
        pos = np.where(games.season.values == season)[0]
        hi_all = np.array([tix[t] for t in home_id[pos]])
        ai_all = np.array([tix[t] for t in away_id[pos]])
        dord = games.date.values.astype("datetime64[D]").astype(np.int64)[pos]
        cum = {"team_idx": [], "opp_idx": [], "poss": [], "pts_for": [], "pts_against": []}
        pace_sum = np.zeros(len(team_ids))
        games_played = np.zeros(len(team_ids))
        for date in np.unique(dord):
            m = dord == date
            idx = pos[m]
            hi = hi_all[m]
            ai = ai_all[m]
            if cum["team_idx"]:
                off_adj, def_adj = v1.adjusted_ratings(
                    {k: np.array(v) for k, v in cum.items()}, lg_eff, len(team_ids))
                gp = games_played
                off = (gp * off_adj + G0 * prior_off) / (gp + G0)
                deff = (gp * def_adj + G0 * prior_def) / (gp + G0)
                pace = (gp * (pace_sum / np.maximum(gp, 1)) + G0 * prior_pace) / (gp + G0)
            else:
                off, deff, pace = prior_off.copy(), prior_def.copy(), prior_pace.copy()
            pe = pace[hi] * pace[ai] / lg_pace
            eff_h = off[hi] + deff[ai] - lg_eff
            eff_a = off[ai] + deff[hi] - lg_eff
            pred_margin[idx] = (eff_h - eff_a) * pe / 100.0
            pred_total[idx] = (eff_h + eff_a) * pe / 100.0
            poss_exp[idx] = pe
            gp_h[idx] = games_played[hi].astype(int)
            gp_a[idx] = games_played[ai].astype(int)
            cum["team_idx"] += list(hi) + list(ai)
            cum["opp_idx"] += list(ai) + list(hi)
            cum["poss"] += list(poss[idx]) + list(poss[idx])
            cum["pts_for"] += list(hs[idx]) + list(as_[idx])
            cum["pts_against"] += list(as_[idx]) + list(hs[idx])
            pace_sum += np.bincount(np.concatenate([hi, ai]),
                                    weights=np.concatenate([poss[idx], poss[idx]]),
                                    minlength=len(team_ids))
            games_played += np.bincount(np.concatenate([hi, ai]), minlength=len(team_ids))
    games["pred_margin_raw"] = pred_margin
    games["pred_total_raw"] = pred_total
    games["poss_exp"] = poss_exp
    games["gp_h"] = gp_h
    games["gp_a"] = gp_a
    return games
