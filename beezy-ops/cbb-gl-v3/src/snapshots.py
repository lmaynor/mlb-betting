#!/usr/bin/env python3
"""Causal rating-state snapshots for MOD-CBB-GL-v3.

For every season and every game date, stores the PRE-DATE rating state
(built only from games on strictly earlier dates) for:
  - the surviving v2 spine (engine-A iterative opponent adjustment on
    realized points, exactly as cbb-gl-v2/src/engine_a.py),
  - the Rank 1 four-factor head: the same adjustment run on luck-stripped
    expected points xpts = 2*FG2M + 3*FG3A*pct3_used + FTA*lg_FT%, with
    pct3_used = (1-s3)*game_3P% + s3*trailing_3P%_expectation (the
    program's engine-B strip convention; opponent FT% replaced by the
    league average outright), for s3 in {0.75, 0.80, 0.85},
  - opponent-adjusted factor rates (TOV / ORB / FTR, per 100 of their
    own denominators) for the Rank 3 cross-terms,
  - causal style cumulatives: bench-minute share, 3PA/FGA, and minutes
    continuity (share of team minutes by athletes who logged minutes
    for the same team the prior season), from player game logs.

States are stored UNBLENDED (adjusted rating + games played); the
Torvik-prior blend (fixed G0 for V3_0 / Rank 1, per-team k_prior for
Rank 2) is applied at prediction time in predict.py, so no rebuild is
needed when the blend changes. A prediction at cutoff date c uses the
state row of the first game date >= c, i.e. only games with date < c:
for at-open grading c is the ET date of the opening stamp, which is
strictly stronger than the v1/v2 game-date discipline.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BEEZY = Path.home() / "workspace/beezy"
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "outputs"
sys.path.insert(0, str(BEEZY / "cbb-gl-v2" / "src"))
import common as C  # noqa: E402

S3_GRID = [0.75, 0.80, 0.85]
SEASONS = [2022, 2023, 2024, 2025, 2026]


def xpts_side(fg2m, fg3a, pct3_used, fta, lg_ft):
    return 2.0 * fg2m + 3.0 * fg3a * pct3_used + fta * lg_ft


def build_player_aggs(games):
    """Per (season, team_id, date): bench minutes, total minutes,
    returner minutes (athletes with minutes > 0 for the same team in
    the prior season)."""
    pl = pd.read_parquet(C.DATA / "player_game_logs.parquet", engine="pyarrow",
                         columns=["game_id", "season", "game_date", "team_id",
                                  "athlete_id", "minutes", "starter"])
    pl["minutes"] = pl["minutes"].fillna(0.0)
    pl["game_date"] = pd.to_datetime(pl["game_date"])
    prior_roster = {}
    for (s, t), grp in pl[pl.minutes > 0].groupby(["season", "team_id"]):
        prior_roster[(int(s), int(t))] = set(grp.athlete_id.astype(int))
    pl["is_ret"] = [int(a) in prior_roster.get((int(s) - 1, int(t)), set())
                    for a, s, t in zip(pl.athlete_id, pl.season, pl.team_id)]
    pl["bench_min"] = np.where(pl.starter.fillna(False).astype(bool), 0.0, pl.minutes)
    pl["ret_min"] = np.where(pl.is_ret, pl.minutes, 0.0)
    agg = (pl.groupby(["season", "team_id", "game_date"])[["bench_min", "minutes", "ret_min"]]
             .sum().reset_index())
    return agg


def season_factor_priors(games, season):
    """Prior-season raw factor rates per team (per 100 of denominator),
    plus league levels, from team game logs of season-1."""
    prev = games[games.season == season - 1]
    if len(prev) == 0:
        # earliest banked season: league levels from the season itself
        # (only affects that season's factor-rating prior defaults).
        cur = games[games.season == season]
        tov = float((cur.tov_h.sum() + cur.tov_a.sum()) / (cur.poss_h.sum() + cur.poss_a.sum()) * 100)
        orb = float((cur.orb_h.sum() + cur.orb_a.sum())
                    / (cur.orb_h.sum() + cur.orb_a.sum() + cur.drb_h.sum() + cur.drb_a.sum()) * 100)
        ftr = float((cur.fta_h.sum() + cur.fta_a.sum()) / (cur.fga_h.sum() + cur.fga_a.sum()) * 100)
        return {}, {"tov": tov, "orb": orb, "ftr": ftr}
    parts = []
    for role in ["h", "a"]:
        tid = prev["home_id"].values if role == "h" else prev["away_id"].values
        opp = prev["away_id"].values if role == "h" else prev["home_id"].values
        parts.append(pd.DataFrame({
            "team": tid, "opp": opp,
            "tov": prev[f"tov_{role}"].values, "poss": prev[f"poss_{role}"].values,
            "orb": prev[f"orb_{role}"].values, "drb": prev[f"drb_{role}"].values,
            "fta": prev[f"fta_{role}"].values, "fga": prev[f"fga_{role}"].values,
            "ot_tov": prev[f"tov_{'a' if role == 'h' else 'h'}"].values,
            "ot_orb": prev[f"orb_{'a' if role == 'h' else 'h'}"].values,
            "ot_fta": prev[f"fta_{'a' if role == 'h' else 'h'}"].values,
            "ot_fga": prev[f"fga_{'a' if role == 'h' else 'h'}"].values,
            "opp_drb": prev[f"drb_{'a' if role == 'h' else 'h'}"].values,
            "opp_poss": prev[f"poss_{'a' if role == 'h' else 'h'}"].values,
        }))
    m = pd.concat(parts, ignore_index=True)
    m["orb_opp"] = m["orb"] + m["opp_drb"]
    m["ot_orb_opp"] = m["ot_orb"] + m["drb"]
    g = m.groupby("team").sum(numeric_only=True)
    lg = {
        "tov": float(m.tov.sum() / m.poss.sum() * 100),
        "orb": float(m.orb.sum() / m.orb_opp.sum() * 100),
        "ftr": float(m.fta.sum() / m.fga.sum() * 100),
    }
    priors = {}
    for t, r in g.iterrows():
        priors[int(t)] = {
            "tov_o": r.tov / r.poss * 100, "tov_d": r.ot_tov / r.opp_poss * 100,
            "orb_o": r.orb / r.orb_opp * 100, "orb_d": r.ot_orb / r.ot_orb_opp * 100,
            "ftr_o": r.fta / r.fga * 100, "ftr_d": r.ot_fta / r.ot_fga * 100,
        }
    return priors, lg


def build_season(games_s, priors_s, lg_s, paggs_s, fact_prior, fact_lg, lg_x):
    team_ids = sorted(set(games_s.home_id) | set(games_s.away_id))
    tix = {t: i for i, t in enumerate(team_ids)}
    T = len(team_ids)
    prior_off = np.array([priors_s.get(t, (lg_s["eff"], lg_s["eff"], lg_s["pace"]))[0] for t in team_ids])
    prior_def = np.array([priors_s.get(t, (lg_s["eff"], lg_s["eff"], lg_s["pace"]))[1] for t in team_ids])
    prior_pace = np.array([priors_s.get(t, (lg_s["eff"], lg_s["eff"], lg_s["pace"]))[2] for t in team_ids])
    fp = {k: np.array([fact_prior.get(t, {}).get(k, fact_lg[k.split("_")[0]]) for t in team_ids])
          for k in ["tov_o", "tov_d", "orb_o", "orb_d", "ftr_o", "ftr_d"]}

    hi = np.array([tix[t] for t in games_s.home_id])
    ai = np.array([tix[t] for t in games_s.away_id])
    dates = games_s.date.values.astype("datetime64[D]").astype(np.int64)
    uniq = np.unique(dates)
    poss = games_s.poss.values.astype(float)
    hs = games_s.home_score.values.astype(float)
    as_ = games_s.away_score.values.astype(float)

    def col(name, role):
        return games_s[f"{name}_{role}"].values.astype(float)

    # per-game luck-stripped xpts need trailing 3P expectation per team,
    # updated after each date batch (strictly earlier dates only).
    fg3m_h, fg3a_h, fg3m_a, fg3a_a = col("fg3m", "h"), col("fg3a", "h"), col("fg3m", "a"), col("fg3a", "a")
    fg2m_h = col("fgm", "h") - fg3m_h
    fg2m_a = col("fgm", "a") - fg3m_a
    fta_h, fta_a = col("fta", "h"), col("fta", "a")
    pct3_h = np.where(fg3a_h > 0, fg3m_h / np.maximum(fg3a_h, 1), lg_s["p3"])
    pct3_a = np.where(fg3a_a > 0, fg3m_a / np.maximum(fg3a_a, 1), lg_s["p3"])

    # style cumulatives keyed by (team_idx, date)
    style = {}
    if paggs_s is not None and len(paggs_s):
        for r in paggs_s.itertuples():
            if int(r.team_id) in tix:
                style[(tix[int(r.team_id)], int(pd.Timestamp(r.game_date).to_datetime64().astype("datetime64[D]").astype(np.int64)))] = (
                    float(r.bench_min), float(r.minutes), float(r.ret_min))

    cum = {"team_idx": [], "opp_idx": [], "poss": [], "pts_for": [], "pts_against": []}
    cum_x = {s3: {"team_idx": [], "opp_idx": [], "poss": [], "pts_for": [], "pts_against": []}
             for s3 in S3_GRID}
    cum_f = {k: {"team_idx": [], "opp_idx": [], "poss": [], "pts_for": [], "pts_against": []}
             for k in ["tov", "orb", "ftr"]}
    pace_sum = np.zeros(T)
    gp = np.zeros(T)
    c3m = np.zeros(T)
    c3a = np.zeros(T)
    bench_num = np.zeros(T); bench_den = np.zeros(T)
    cont_num = np.zeros(T); cont_den = np.zeros(T)
    r3_num = np.zeros(T); r3_den = np.zeros(T)

    nD = len(uniq) + 1  # + final full-season state row
    snap_dates = np.concatenate([uniq, [uniq[-1] + 1]])
    S = {k: np.zeros((nD, T)) for k in
         ["adj_off", "adj_def", "pace_sum", "gp", "tov_o", "tov_d", "orb_o", "orb_d",
          "ftr_o", "ftr_d", "bench_num", "bench_den", "cont_num", "cont_den",
          "r3_num", "r3_den"]}
    for s3 in S3_GRID:
        S[f"xoff_{s3}"] = np.zeros((nD, T))
        S[f"xdef_{s3}"] = np.zeros((nD, T))

    def snapshot(row):
        if cum["team_idx"]:
            rows = {k: np.array(v) for k, v in cum.items()}
            off, deff = C.v1.adjusted_ratings(rows, lg_s["eff"], T)
            S["adj_off"][row], S["adj_def"][row] = off, deff
            for s3 in S3_GRID:
                rx = {k: np.array(v) for k, v in cum_x[s3].items()}
                xo, xd = C.v1.adjusted_ratings(rx, lg_x[s3], T)
                S[f"xoff_{s3}"][row], S[f"xdef_{s3}"][row] = xo, xd
            for k, lgk in [("tov", fact_lg["tov"]), ("orb", fact_lg["orb"]), ("ftr", fact_lg["ftr"])]:
                rf = {kk: np.array(v) for kk, v in cum_f[k].items()}
                fo, fd = C.v1.adjusted_ratings(rf, lgk, T)
                S[f"{k}_o"][row], S[f"{k}_d"][row] = fo, fd
        else:
            S["adj_off"][row], S["adj_def"][row] = prior_off, prior_def
            for s3 in S3_GRID:
                S[f"xoff_{s3}"][row] = prior_off - lg_s["eff"] + lg_x[s3]
                S[f"xdef_{s3}"][row] = prior_def - lg_s["eff"] + lg_x[s3]
            for k in ["tov", "orb", "ftr"]:
                S[f"{k}_o"][row], S[f"{k}_d"][row] = fp[f"{k}_o"], fp[f"{k}_d"]
        S["pace_sum"][row] = pace_sum
        S["gp"][row] = gp
        S["bench_num"][row], S["bench_den"][row] = bench_num, bench_den
        S["cont_num"][row], S["cont_den"][row] = cont_num, cont_den
        S["r3_num"][row], S["r3_den"][row] = r3_num, r3_den

    for di, d in enumerate(uniq):
        snapshot(di)
        m = dates == d
        idx = np.where(m)[0]
        hidx, aidx = hi[m], ai[m]
        # trailing 3P expectations before this date
        exp3 = (c3m + 30 * lg_s["p3"]) / (c3a + 30)
        xp = {}
        for s3 in S3_GRID:
            uh = (1 - s3) * pct3_h[m] + s3 * exp3[hidx]
            ua = (1 - s3) * pct3_a[m] + s3 * exp3[aidx]
            xp[s3] = (xpts_side(fg2m_h[m], fg3a_h[m], uh, fta_h[m], lg_s["ft"]),
                      xpts_side(fg2m_a[m], fg3a_a[m], ua, fta_a[m], lg_s["ft"]))
        cum["team_idx"] += list(hidx) + list(aidx)
        cum["opp_idx"] += list(aidx) + list(hidx)
        cum["poss"] += list(poss[idx]) + list(poss[idx])
        cum["pts_for"] += list(hs[idx]) + list(as_[idx])
        cum["pts_against"] += list(as_[idx]) + list(hs[idx])
        for s3 in S3_GRID:
            cum_x[s3]["team_idx"] += list(hidx) + list(aidx)
            cum_x[s3]["opp_idx"] += list(aidx) + list(hidx)
            cum_x[s3]["poss"] += list(poss[idx]) + list(poss[idx])
            cum_x[s3]["pts_for"] += list(xp[s3][0]) + list(xp[s3][1])
            cum_x[s3]["pts_against"] += list(xp[s3][1]) + list(xp[s3][0])
        tov_h, tov_a = col("tov", "h")[m], col("tov", "a")[m]
        orb_h, orb_a = col("orb", "h")[m], col("orb", "a")[m]
        drb_h, drb_a = col("drb", "h")[m], col("drb", "a")[m]
        fga_h, fga_a = col("fga", "h")[m], col("fga", "a")[m]
        for k, pf, pa, dn in [
                ("tov", tov_h, tov_a, poss[idx]),
                ("orb", orb_h, orb_a, orb_h + drb_a),
                ("ftr", fta_h[m], fta_a[m], fga_h)]:
            cum_f[k]["team_idx"] += list(hidx) + list(aidx)
            cum_f[k]["opp_idx"] += list(aidx) + list(hidx)
            cum_f[k]["poss"] += list(dn) + list(dn if k != "orb" else orb_a + drb_h)
            cum_f[k]["pts_for"] += list(pf) + list(pa)
            cum_f[k]["pts_against"] += list(pa) + list(pf)
        pace_sum += np.bincount(np.concatenate([hidx, aidx]),
                                weights=np.concatenate([poss[idx], poss[idx]]), minlength=T)
        gp += np.bincount(np.concatenate([hidx, aidx]), minlength=T)
        c3m += np.bincount(np.concatenate([hidx, aidx]),
                           weights=np.concatenate([fg3m_h[m], fg3m_a[m]]), minlength=T)
        c3a += np.bincount(np.concatenate([hidx, aidx]),
                           weights=np.concatenate([fg3a_h[m], fg3a_a[m]]), minlength=T)
        r3_num += np.bincount(np.concatenate([hidx, aidx]),
                              weights=np.concatenate([fg3a_h[m], fg3a_a[m]]), minlength=T)
        r3_den += np.bincount(np.concatenate([hidx, aidx]),
                              weights=np.concatenate([fga_h, fga_a]), minlength=T)
        for t_idx in np.concatenate([hidx, aidx]):
            st = style.get((int(t_idx), int(d)))
            if st is not None:
                bench_num[t_idx] += st[0]
                bench_den[t_idx] += st[1]
                cont_num[t_idx] += st[2]
                cont_den[t_idx] += st[1]
    snapshot(len(uniq))
    return {"team_ids": np.array(team_ids), "dates": snap_dates, "S": S,
            "prior_off": prior_off, "prior_def": prior_def, "prior_pace": prior_pace,
            "fact_prior": fp, "fact_lg": fact_lg, "lg": lg_s, "lg_x": lg_x}


def main():
    games = C.load_games_x()
    espn_teams = pd.read_parquet(C.DATA / "team_game_logs.parquet",
                                 columns=["team_id", "team_name"], engine="pyarrow")
    priors, _ = C.v1.build_crosswalk(espn_teams)
    lg = C.league_constants()
    paggs = build_player_aggs(games)
    meta = {}
    for s in SEASONS:
        gs = games[games.season == s].copy()
        if len(gs) == 0:
            continue
        fact_prior, fact_lg = season_factor_priors(games, s)
        # FF league level: prior season's xpts per 100 poss at exp3 = lg p3
        prev = games[games.season == s - 1]
        lg_x = {}
        for s3 in S3_GRID:
            if len(prev):
                ph = (prev.fg3m_h / prev.fg3a_h.replace(0, np.nan)).fillna(lg[s]["p3"]).values
                pa = (prev.fg3m_a / prev.fg3a_a.replace(0, np.nan)).fillna(lg[s]["p3"]).values
                uh = (1 - s3) * ph + s3 * lg[s]["p3"]
                ua = (1 - s3) * pa + s3 * lg[s]["p3"]
                xh = xpts_side(prev.fgm_h.values - prev.fg3m_h.values, prev.fg3a_h.values,
                               uh, prev.fta_h.values, lg[s]["ft"])
                xa = xpts_side(prev.fgm_a.values - prev.fg3m_a.values, prev.fg3a_a.values,
                               ua, prev.fta_a.values, lg[s]["ft"])
                lg_x[s3] = float((xh.sum() + xa.sum()) / (prev.poss_h.sum() + prev.poss_a.sum()) * 100)
            else:
                lg_x[s3] = lg[s]["eff"]
        st = build_season(gs, priors.get(s - 1, {}), lg[s],
                          paggs[paggs.season == s], fact_prior, fact_lg, lg_x)
        np.savez_compressed(OUT / f"states_{s}.npz", team_ids=st["team_ids"],
                            dates=st["dates"], prior_off=st["prior_off"],
                            prior_def=st["prior_def"], prior_pace=st["prior_pace"],
                            **st["S"],
                            **{f"fp_{k}": v for k, v in st["fact_prior"].items()})
        meta[s] = {"teams": int(len(st["team_ids"])), "dates": int(len(st["dates"])),
                   "lg": st["lg"], "lg_x": {str(k): v for k, v in lg_x.items()},
                   "fact_lg": fact_lg}
        print(f"season {s}: {len(st['team_ids'])} teams, {len(st['dates'])} state rows, "
              f"lg_x={ {k: round(v, 2) for k, v in lg_x.items()} }", flush=True)
    (OUT / "states_meta.json").write_text(json.dumps(meta, indent=1, default=float))
    print("wrote states_*.npz + states_meta.json")


if __name__ == "__main__":
    main()
