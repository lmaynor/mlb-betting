"""MOD-TPS-v1: Top Point Scorer head on MOD-03e joint game simulations.

Reuses MOD-03e's published architecture verbatim (priors v2 rates + T3
absence reallocation + M3 teamfit + hard renormalization to the T1 team
total; shared T2 minutes-mixture draws per game; per-draw team total
drawn around T1; points built from 2PM/3PM/FTM Poisson-lognormal
components). The ONLY change vs MOD-03e step2 is the consumer: instead
of per-line-player marginal CDFs, every active player in the game is
drawn on the SAME paths (shared minutes matrix, shared per-team total
draws), and p_TPS is the tie-split empirical frequency of leading the
game. Tie rule (RUL-20261201-C Market 16): a draw where m players tie
at the max credits 1/m to each tied player.

Walk-forward (<s asserted): scored seasons and their fit seasons —
  2023-24 fit on [2022-23]            -> temperature-scaling FIT FOLD
  2024-25 fit on [2022-23, 2023-24]   -> holdout
  2025-26 fit on [2022-23..2024-25]   -> holdout
Temperature fitted on the 2023-24 fold ONLY; holdout = games >=
2024-10-01. Quarantined games (ENGINE-01 manifest) excluded.
N = 4,000 draws per game (spec). Game-by-game; nothing season-wide held.
"""
import json, os, sys, resource
import numpy as np
import pandas as pd

ROOT = os.path.expanduser("~/workspace/beezy")
sys.path.insert(0, os.path.join(ROOT, "mod03e", "code"))
sys.path.insert(0, os.path.join(ROOT, "engine-build", "code"))
import step2_core_model as m3e  # noqa: E402  (module-level base build)
from minutes_sampler import draw_minutes_game  # noqa: E402

LANE = os.path.join(ROOT, "mod-tps-v1")
OUT = os.path.join(LANE, "outputs")
os.makedirs(OUT, exist_ok=True)
N_DRAWS = 4000
TOTAL_SIGMA = m3e.TOTAL_SIGMA
SEASON_ORDER = ["2022-23", "2023-24", "2024-25", "2025-26"]
FOLD_FIT = {"2023-24": ["2022-23"],
            "2024-25": ["2022-23", "2023-24"],
            "2025-26": ["2022-23", "2023-24", "2024-25"]}
SMOOTH = 0.5  # Dirichlet add-alpha on tie-split win credits (declared)

base, t2 = m3e.base, m3e.t2
quar = pd.read_parquet(os.path.join(
    ROOT, "engine-build", "tables", "quarantine_manifest.parquet"))
QUAR_GAMES = set(quar.game_id.astype(int))
print("quarantined games excluded:", len(QUAR_GAMES), flush=True)


def simulate_season(season, P, m3_ab):
    d = m3e.apply_means(base[base.season == season], P)
    a3, b3 = m3_ab
    grp_tot = d.groupby(["game_id", "team_id"])["lambda_raw"].transform("sum")
    d["m3_factor"] = np.exp(a3 + b3 * np.log(grp_tot / d.usual)).clip(0.8, 1.25)
    d["lambda_adj"] = d.lambda_raw * d.m3_factor
    tot = d.groupby(["game_id", "team_id"])["lambda_adj"].transform("sum")
    d["lambda_final"] = d.lambda_adj * (d.t1_pts / tot)
    d = d[np.isfinite(d.lambda_final) & (d.exp_minutes.fillna(0) > 0)]
    t2_by_game = {gid: g for gid, g in t2[t2.season == season].groupby("game_id")}
    games = {gid: g for gid, g in d.groupby("game_id")}
    Lc = np.linalg.cholesky(P["corr_comp"] + 1e-9 * np.eye(3))
    sig = P["sigma"]
    rows = []
    for gid in sorted(games):
        if int(gid) in QUAR_GAMES:
            continue
        t2g = t2_by_game.get(gid)
        if t2g is None:
            continue
        dg = games[gid].set_index("person_id")
        rng = np.random.default_rng(
            (int(gid) * 1000003 + SEASON_ORDER.index(season) * 7919) % (2 ** 31))
        minutes, regime, ot = draw_minutes_game(t2g, N_DRAWS, rng)
        t2g = t2g.reset_index(drop=True)
        pids = t2g.person_id.to_numpy()
        lam = dg.reindex(pids)
        ok = np.isfinite(lam.lambda_final.to_numpy())
        if ok.sum() < 4:
            continue
        pids, minutes = pids[ok], minutes[:, ok]
        lam = lam[ok]
        lamf = lam.lambda_final.to_numpy()
        expm = np.maximum(lam.exp_minutes.to_numpy(), 1e-9)
        base_draw = lamf[None, :] * (minutes / expm[None, :])
        teams = t2g.team_id.to_numpy()[ok]
        for tid in np.unique(teams):
            cols = teams == tid
            trow = lam[lam.team_id == tid].iloc[0]
            T_draw = rng.normal(trow.t1_pts, TOTAL_SIGMA, N_DRAWS).clip(40, None)
            s = base_draw[:, cols].sum(axis=1)
            base_draw[:, cols] *= (T_draw / np.maximum(s, 1e-9))[:, None]
        # component draws for ALL players on the shared paths
        z_ind = rng.standard_normal((N_DRAWS, len(pids), 3))
        z_comp = z_ind @ Lc.T
        z_pts = rng.standard_normal((N_DRAWS, len(pids)))
        z_c = np.sqrt(0.5) * z_pts[:, :, None] + np.sqrt(0.5) * z_comp
        s2 = lam.s2.to_numpy(); s3 = lam.s3.to_numpy(); sf = lam.sf.to_numpy()
        lam2 = base_draw * (s2 / 2.0)[None, :]
        lam3 = base_draw * (s3 / 3.0)[None, :]
        lamf_ = base_draw * sf[None, :]
        c2 = rng.poisson(np.maximum(lam2 * np.exp(sig["c2"] * z_c[:, :, 0] - sig["c2"] ** 2 / 2), 1e-9))
        c3 = rng.poisson(np.maximum(lam3 * np.exp(sig["c3"] * z_c[:, :, 1] - sig["c3"] ** 2 / 2), 1e-9))
        cf = rng.poisson(np.maximum(lamf_ * np.exp(sig["ft"] * z_c[:, :, 2] - sig["ft"] ** 2 / 2), 1e-9))
        pts = 2 * c2 + 3 * c3 + cf  # (N, K)
        mx = pts.max(axis=1, keepdims=True)
        tied = (pts == mx)
        credit = tied / tied.sum(axis=1, keepdims=True)
        wins = credit.sum(axis=0)  # tie-split win credits
        K = len(pids)
        p_tps = (wins + SMOOTH) / (N_DRAWS + SMOOTH * K)
        p_tps = p_tps / p_tps.sum()
        actual = lam.pts.to_numpy()
        amax = actual.max()
        y = (actual == amax) / (actual == amax).sum()
        share = lamf / lamf.sum()
        gdate = lam.game_date.iloc[0]
        for j, p in enumerate(pids):
            rows.append({"game_id": int(gid), "person_id": int(p),
                         "season": season, "game_date": gdate,
                         "team_id": int(teams[j]),
                         "lambda_final": float(lamf[j]),
                         "mean_pts_sim": float(pts[:, j].mean()),
                         "actual_pts": float(actual[j]),
                         "p_tps_raw": float(p_tps[j]),
                         "p_base_share": float(share[j]),
                         "y_tie": float(y[j]),
                         "is_top": bool(y[j] > 0)})
        if len(rows) % 5000 < K:
            print(season, gid, "rows", len(rows),
                  "rss MB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024,
                  flush=True)
    res = pd.DataFrame(rows)
    res.to_parquet(os.path.join(OUT, f"tps_rows_{season}.parquet"), index=False)
    print("season done", season, res.shape, flush=True)
    return res


def main():
    prev_frames = []
    frames = {}
    for season in ["2023-24", "2024-25", "2025-26"]:
        fit_seasons = FOLD_FIT[season]
        assert all(SEASON_ORDER.index(s) < SEASON_ORDER.index(season)
                   for s in fit_seasons), "<s rule violated"
        # M3 frames: previous seasons under their own fold params
        P = m3e.fit_params(fit_seasons)
        m3_ab = m3e.fit_m3(prev_frames) if prev_frames else (0.0, 0.0)
        frames[season] = simulate_season(season, P, m3_ab)
        prev_frames.append(m3e.apply_means(base[base.season == season], P))
        with open(os.path.join(OUT, f"params_{season}.json"), "w") as fh:
            json.dump({"fit_seasons": fit_seasons, "m3_ab": m3_ab,
                       "sigma": P["sigma"], "t3_b": P["t3_b"]}, fh, indent=1)
    print("ALL SIMS DONE", flush=True)


if __name__ == "__main__":
    main()
