"""Price witness for MOD-PER-v2 (not a bar): model cover probability at the
consensus closing line vs the devigged BettingPros market, for v1ref and v2
on the same matched 2024-25 games. Reuses v1's consensus()/devig code.

Two cover formulas are reported for totals: "v1 formula" (always line + 0.5,
as in v1's witness.py; reproduces v1's published witness for v1ref) and
"half-aware" (line + 0.5 only for integer lines; half lines use the line
itself, since an integer total over x.5 means total >= x + 1).
"""
import importlib.util
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "outputs"
SCR = Path(os.environ.get("PERV2_DATA", "/private/tmp/claude-501/s/162721301004/scratchpad/perv2/data"))
PRICES = Path(os.environ.get("PERV2_PRICES", str(SCR.parent / "prices")))
WORK = Path(os.environ.get("PERV2_WORK", str(SCR.parent / "v2work")))
spec = importlib.util.spec_from_file_location("v1witness", HERE.parent.parent / "mod-per-v1/code/witness.py")
w1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w1)
EPS = 1e-12


def main():
    g = pd.read_parquet(OUT / "graded_rows_v2.parquet")
    g = g[g.set == "holdout"]
    tg = pd.read_parquet(SCR / "team_game.parquet",
                         columns=["game_id", "game_date", "is_home", "home_team_id", "pts", "opp_pts"])
    ps = pd.read_parquet(WORK / "data/period_scores_v2.parquet").rename(
        columns={"game_id": "espn_game_id"})
    ab = pd.read_parquet(SCR / "play_by_play_2025.parquet",
                         columns=["game_id", "home_team_abbrev", "away_team_abbrev"]
                         ).drop_duplicates("game_id").rename(columns={"game_id": "espn_game_id"})
    ps = ps.merge(ab, on="espn_game_id", how="left")
    ps["game_date"] = pd.to_datetime(ps.game_date_pbp).dt.normalize()
    home = tg[tg.is_home][["game_id", "game_date", "pts", "opp_pts"]].copy()
    home["game_date"] = pd.to_datetime(home.game_date).dt.normalize()
    xw = home.merge(ps, on="game_date")
    xw = xw[(xw.final_home == xw.pts) & (xw.final_away == xw.opp_pts)]
    xw = xw.groupby("game_id").filter(lambda x: len(x) == 1)
    gmap = {(r.game_date.date(), r.home_team_abbrev, r.away_team_abbrev): r.game_id
            for r in xw.itertuples() if pd.notna(r.home_team_abbrev)}
    results = {}
    for fname, sl, kind in (("q1-spread", "q1", "spread"), ("q1-over-under", "q1", "total"),
                            ("first-half-spread", "h1", "spread"),
                            ("first-half-over-under", "h1", "total")):
        cdf = pd.read_parquet(PRICES / f"{fname}.parquet")
        cons = w1.consensus(cdf, kind)
        key = f"{sl}_{kind}"
        if cons.empty:
            results[key] = {"matched": 0, "note": "UNGRADEABLE-ON-PRICE: consensus() found no event with both "
                            "home and away sides (single-sided feed, inconsistent line signs); "
                            "same defect as v1. No spread price was fabricated."}
            continue
        cons["game_id"] = [gmap.get((pd.to_datetime(r.date).date(), r.home, r.away)) for r in cons.itertuples()]
        cons = cons.dropna(subset=["game_id"])
        cons["game_id"] = cons.game_id.astype(int)
        gr = g[g.slice == sl]
        m = cons.merge(gr, on="game_id", how="inner")
        if kind == "spread" or m.empty:
            results[key] = {"matched": int(len(m))}
            continue
        y = (m.slice_total.values > m.line.values).astype(float)
        push = m.slice_total.values == m.line.values
        keep = ~push
        pk = m.market_p.values[keep]
        y = y[keep]

        def ll(p):
            p = np.clip(p, EPS, 1 - EPS)
            return -(y * np.log(p) + (1 - y) * np.log(1 - p))

        res = {"matched_games": int(keep.sum()), "pushes_dropped": int(push.sum()),
               "market_LL_devigged": float(ll(pk).mean())}
        line = m.line.values[keep]
        half = np.isclose(line % 1.0, 0.5)
        for tag, mu, sd in (("v1ref", m.v1ref_mu_total.values[keep], m.v1ref_sd_total.values[keep]),
                            ("v2", m.model_mu_total.values[keep], m.model_sd_total.values[keep])):
            p_v1 = 1 - stats.norm.cdf((line + 0.5 - mu) / sd)
            p_ha = 1 - stats.norm.cdf((np.where(half, line, line + 0.5) - mu) / sd)
            for lab, p in (("v1_formula", p_v1), ("half_aware", p_ha)):
                res[f"{tag}_{lab}_LL"] = float(ll(p).mean())
                res[f"{tag}_{lab}_minus_market"] = float(ll(p).mean() - ll(pk).mean())
        # paired: v2 minus v1ref (half-aware), per game, bootstrap CI
        rng = np.random.default_rng(11)
        p2 = 1 - stats.norm.cdf((np.where(half, line, line + 0.5) - m.model_mu_total.values[keep]) / m.model_sd_total.values[keep])
        p1 = 1 - stats.norm.cdf((np.where(half, line, line + 0.5) - m.v1ref_mu_total.values[keep]) / m.v1ref_sd_total.values[keep])
        d = (-(y * np.log(np.clip(p2, EPS, 1)) + (1 - y) * np.log(np.clip(1 - p2, EPS, 1)))
             - (-(y * np.log(np.clip(p1, EPS, 1)) + (1 - y) * np.log(np.clip(1 - p1, EPS, 1)))))
        bs = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(2000)]
        res["v2_minus_v1ref_LL_half_aware"] = float(d.mean())
        res["v2_minus_v1ref_CI95"] = [float(np.quantile(bs, .025)), float(np.quantile(bs, .975))]
        results[key] = res
        print(key, json.dumps(res, indent=1), flush=True)
    (OUT / "price_witness.json").write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
