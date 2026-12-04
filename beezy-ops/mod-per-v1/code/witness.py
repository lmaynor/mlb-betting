"""Price witness for MOD-PER-v1: BettingPros Q1/1H lines vs model.

Consensus closing line per event (modal main line across books, latest
non-open snapshot per book/side/line), devigged market cover probability,
model cover probability from the fitted slice distribution at that line.
Graded on the matched holdout subset (2024-25 regular season window of
the price pull). Witness only; the lane bars are vs proportional scaling.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path.home() / "workspace/beezy/mod-per-v1"
TABLES = Path.home() / "workspace/beezy/engine-build/tables"


def devig_pair(odds_h, odds_a):
    def imp(o):
        o = float(o)
        return (-o) / (-o + 100) if o < 0 else 100 / (o + 100)
    ph, pa = imp(odds_h), imp(odds_a)
    return ph / (ph + pa)


def consensus(df, kind):
    df = df[(df.season_type == "REG") & (df.event_status == "closed") &
            (df.is_open == False)].copy()  # noqa: E712
    df["updated"] = pd.to_datetime(df["updated"])
    if kind == "spread":
        # away rows carry the negated line; canonicalize to the home line
        df.loc[df.side == "away", "line"] = -df.loc[df.side == "away", "line"]
    df = df.sort_values("updated").groupby(
        ["event_id", "book", "side", "line"], as_index=False).tail(1)
    out = []
    for (ev, line), g in df.groupby(["event_id", "line"]):
        sides = set(g.side)
        if kind == "spread":
            need = {"home", "away"}
            key_h, key_a = "home", "away"
        else:
            need = {"over", "under"}
            key_h, key_a = "over", "under"
        if not need.issubset(sides):
            continue
        probs = []
        for book, gb in g.groupby("book"):
            r = gb.set_index("side")
            if key_h in r.index and key_a in r.index:
                probs.append(devig_pair(r.loc[key_h, "odds"],
                                        r.loc[key_a, "odds"]))
        if probs:
            meta = g.iloc[0]
            out.append({"event_id": ev, "date": meta["date"],
                        "home": meta["home"], "away": meta["away"],
                        "line": float(line), "market_p": float(np.mean(probs)),
                        "n_books": len(probs)})
    c = pd.DataFrame(out)
    if c.empty:
        return c
    # modal line per event (most books), tie-break median market_p rows
    cnt = c.groupby(["event_id", "line"])["n_books"].sum().reset_index()
    best = cnt.sort_values(["n_books"]).groupby("event_id").tail(1)
    c = c.merge(best[["event_id", "line"]], on=["event_id", "line"])
    return c.groupby(["event_id", "date", "home", "away", "line"],
                     as_index=False).agg(market_p=("market_p", "mean"),
                                         n_books=("n_books", "sum"))


def main():
    graded = pd.read_parquet(ROOT / "outputs/graded_rows.parquet")
    params = json.loads((ROOT / "outputs/fitted_params.json").read_text())
    tg = pd.read_parquet(TABLES / "team_game.parquet",
                         columns=["game_id", "game_date", "is_home",
                                  "home_team_id", "pts", "opp_pts"])
    games = tg[tg.is_home][["game_id", "game_date", "home_team_id"]].copy()
    games["game_date"] = pd.to_datetime(games.game_date).dt.normalize()
    # abbrev crosswalk via PBP (espn ids) matched on date+finals as in build
    ps = pd.read_parquet(ROOT / "data/period_scores.parquet")
    pbp_ab = []
    for yr in (2025,):
        d = pd.read_parquet(
            Path.home() / f"workspace/beezy/mod-tps-v1/data/play_by_play_{yr}.parquet",
            columns=["game_id", "home_team_abbrev", "away_team_abbrev"])
        pbp_ab.append(d.drop_duplicates("game_id"))
    ab = pd.concat(pbp_ab).rename(columns={"game_id": "espn_game_id"})
    ps = ps.rename(columns={"game_id": "espn_game_id"}).merge(
        ab, on="espn_game_id", how="left")
    ps["game_date"] = pd.to_datetime(ps.game_date_pbp).dt.normalize()
    home = tg[tg.is_home][["game_id", "game_date", "pts", "opp_pts"]].copy()
    home["game_date"] = pd.to_datetime(home.game_date).dt.normalize()
    xw = home.merge(ps, on="game_date")
    xw = xw[(xw.final_home == xw.pts) & (xw.final_away == xw.opp_pts)]
    xw = xw.groupby("game_id").filter(lambda x: len(x) == 1)
    games = games.merge(
        xw[["game_id", "home_team_abbrev", "away_team_abbrev"]],
        on="game_id", how="left")
    gmap = {(r.game_date.date(), r.home_team_abbrev, r.away_team_abbrev):
            r.game_id for r in games.itertuples() if pd.notna(r.home_team_abbrev)}

    results = {}
    specs = [("q1-spread", "q1", "spread"), ("q1-over-under", "q1", "total"),
             ("first-half-spread", "h1", "spread"),
             ("first-half-over-under", "h1", "total")]
    covs = {"q1": np.array(params["slice_regressions"]["q1"]["cov"]),
            "h1": np.array(params["h1_cov"])}
    scales = params["total_sd_scales"]
    for fname, sl, kind in specs:
        cdf = pd.read_parquet(ROOT / f"data/prices/{fname}.parquet")
        cons = consensus(cdf, kind)
        if cons.empty:
            results[f"{sl}_{kind}"] = {
                "matched": 0,
                "note": "not gradeable: in the banked BettingPros spread "
                        "feed, events carry a single side and books report "
                        "the line with inconsistent sign conventions "
                        "(the same book pair appears at both +L and -L at "
                        "near-identical odds), so home/away devig pairing "
                        "cannot be reconstructed reliably."}
            continue
        cons["game_id"] = [gmap.get((pd.to_datetime(r.date).date(),
                                      r.home, r.away))
                           for r in cons.itertuples()]
        cons = cons.dropna(subset=["game_id"])
        cons["game_id"] = cons.game_id.astype(int)
        gr = graded[graded.slice == sl][["game_id", "slice_margin",
                                         "slice_total", "model_mu_margin",
                                         "model_mu_total"]]
        m = cons.merge(gr, on="game_id", how="inner")
        if m.empty:
            results[f"{sl}_{kind}"] = {"matched": 0}
            continue
        cov = covs[sl]
        if kind == "spread":
            y = (m.slice_margin.values + m.line.values > 0).astype(float)
            push = (m.slice_margin.values + m.line.values == 0)
            sd = np.sqrt(cov[0, 0])
            pm = 1 - stats.t.cdf((-m.line.values - 0.5 - m.model_mu_margin.values)
                                 / (sd * np.sqrt(28 / 30)), 30) \
                if sl == "q1" else \
                1 - stats.norm.cdf((-m.line.values - 0.5 -
                                     m.model_mu_margin.values) / sd)
            pk = m.market_p.values
        else:
            y = (m.slice_total.values > m.line.values).astype(float)
            push = (m.slice_total.values == m.line.values)
            sd = np.sqrt(cov[1, 1]) * scales[sl]
            pm = 1 - stats.norm.cdf((m.line.values + 0.5 -
                                     m.model_mu_total.values) / sd)
            pk = m.market_p.values
        keep = ~push
        y, pm, pk = y[keep], pm[keep], pk[keep]
        eps = 1e-12
        ll = lambda p: float(-np.mean(y * np.log(np.clip(p, eps, 1 - eps)) +
                                      (1 - y) * np.log(np.clip(1 - p, eps, 1 - eps))))
        results[f"{sl}_{kind}"] = {
            "matched_games": int(keep.sum()), "pushes_dropped": int(push.sum()),
            "model_LL_at_market_line": ll(pm),
            "market_LL_devigged": ll(pk),
            "model_minus_market_LL": ll(pm) - ll(pk),
        }
        print(fname, results[f"{sl}_{kind}"], flush=True)
    (ROOT / "outputs/price_witness.json").write_text(json.dumps(results, indent=1))
    print("witness done")


if __name__ == "__main__":
    main()
