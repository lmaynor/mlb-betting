"""Prop witness weights study v2 — redesigned around the bank's actual structure.

Bank structure (verified Nov 29, 2026): BettingPros stores, per player-game,
exactly ONE designated opening quote (is_open, one book) and ONE final quote
per book. There is no per-book open panel and no intraday path. So:
  A. designated-opener quality by book (the only open that exists);
  B. per-book CLOSE quality (all books coexist at the close);
  C. Downs Test-2b replication on closes (share of a book's disagreement
     with the rest of the close that outcomes sided with);
  D. walk-forward blend-weight derivation ON CLOSES + Downs head-to-head.
Odds are benchmark/witness only. Nothing here feeds a model.
"""
from __future__ import annotations

import gc
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")

from modeling.build1.book_dedup import apply_parent_book_map
from modeling.build1.library_io import MAX_TWO_WAY_HOLD, PLACEHOLDER_HIGH, PLACEHOLDER_LOW, load_series

CACHE = Path("/home/hatch/workspace/beezy/modeling-build1-cache")
DEDUP = pd.read_csv("/home/hatch/workspace/mlb-betting-modeling/docs/analysis/modeling_build1/parent_book_dedup.csv")
OUT = Path("/home/hatch/workspace/beezy/prop-witness-weights")
EPS = 1e-6

FAMILIES = {
    "rebounds": "nba/props/rebounds",
    "points": "nba/props/points",
    "assists": "nba/props/assists",
    "threes": "nba/props/threes",
}
DOWNS_PROP_WEIGHTS = {
    "Novig": 7.0, "Kalshi": 7.0, "DraftKings": 1.4, "ProphetX": 1.4, "Pinnacle": 1.4,
    "FanDuel": 1.0, "Caesars": 0.5, "Fliff": 0.5, "Sleeper": 0.5, "bet365": 0.3, "Hard Rock": 0.1,
}


def logloss(p: np.ndarray, y: np.ndarray) -> float:
    p = np.clip(p, EPS, 1 - EPS)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


from study import two_way  # noqa: E402  (same Shin two-way pairing as v1)


def fit_weights(Pfill, present, y, train_mask, idx, min_rows=200):
    rows = train_mask & (present[:, idx].sum(axis=1) >= 2)
    if rows.sum() < min_rows or len(idx) == 0:
        return None
    Ptr = Pfill[rows][:, idx]
    Pres = present[rows][:, idx]
    ytr = y[rows]

    def obj(w):
        W = np.where(Pres, w[None, :], 0.0)
        den = W.sum(axis=1)
        ok = den > 0
        p = np.where(ok, (W * Ptr).sum(axis=1) / np.where(ok, den, 1.0), 0.5)
        return logloss(p, ytr)

    res = minimize(obj, np.full(len(idx), 1.0 / len(idx)), method="SLSQP",
                   bounds=[(0.0, 1.0)] * len(idx),
                   constraints=[{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}],
                   options={"maxiter": 300, "ftol": 1e-9})
    return np.clip(res.x, 0, None)


def build_family(family: str, series: str) -> dict:
    cols = ["date", "event_id", "scheduled", "season_type", "player_id", "line", "side",
            "book_id", "book", "book_kind", "odds", "is_open", "updated"]
    raw = load_series(series, columns=cols)
    raw = raw[raw["season_type"].astype(str).str.upper() == "REG"].copy()
    raw["odds"] = pd.to_numeric(raw["odds"], errors="coerce")
    raw["line"] = pd.to_numeric(raw["line"], errors="coerce")
    raw = raw[raw["odds"].notna() & raw["line"].notna() & (raw["odds"].abs() >= 100)
              & (raw["odds"] > PLACEHOLDER_LOW) & (raw["odds"] < PLACEHOLDER_HIGH)].copy()
    raw = apply_parent_book_map(raw, DEDUP)
    raw["sched_utc"] = pd.to_datetime(raw["scheduled"], utc=True, errors="coerce", format="mixed")
    raw["upd_utc"] = pd.to_datetime(raw["updated"], utc=True, errors="coerce", format="mixed")
    raw["is_open"] = raw["is_open"].fillna(False).astype(bool)

    joined = pd.read_parquet(
        CACHE / f"joined_imp_nba_props_{family}.parquet",
        columns=["event_id", "bp_player_id", "season", "actual", "p_close_modal", "close_modal_line"],
    ).drop_duplicates(["event_id", "bp_player_id"]).rename(columns={"bp_player_id": "player_id"})
    joined = joined[joined["actual"].notna()].copy()
    joined["y"] = (joined["actual"] > joined["close_modal_line"]).astype(float)
    joined["push"] = (joined["actual"] == joined["close_modal_line"])
    outcomes = joined.set_index(["event_id", "player_id"])

    # ---------- A. designated-opener quality
    opens = two_way(raw[raw["is_open"]], "first")
    opens = opens.sort_values(["event_id", "player_id", "parent_book_name", "hold"], kind="mergesort")
    opens = opens.drop_duplicates(["event_id", "player_id", "parent_book_name"], keep="first")
    opens = opens.rename(columns={"line": "open_line", "p": "p_open", "upd_utc": "open_upd_utc"})
    sched = raw.groupby("event_id", sort=False)["sched_utc"].first().reset_index()
    opens = opens.merge(sched, on="event_id", how="left")
    opens["open_lead_h"] = (opens["sched_utc"] - opens["open_upd_utc"]).dt.total_seconds() / 3600.0
    op = opens.merge(joined, on=["event_id", "player_id"], how="inner")
    opener_rows = []
    for book, g in op.groupby("parent_book_name"):
        gm = g[(g["open_line"] == g["close_modal_line"]) & (~g["push"])]
        go = g[g["actual"] != g["open_line"]]
        opener_rows.append({
            "book": book, "n_designated_opens": int(len(g)),
            "share_of_opens": float(len(g) / max(len(op), 1)),
            "median_open_lead_h": float(np.clip(g["open_lead_h"], 0, 96).median()),
            "n_at_modal_line": int(len(gm)),
            "mae_open_vs_cons_close": float(np.mean(np.abs(gm["p_open"] - gm["p_close_modal"]))) if len(gm) else None,
            "bias_open_vs_cons_close": float(np.mean(gm["p_open"] - gm["p_close_modal"])) if len(gm) else None,
            "ll_open_vs_outcome_modal": logloss(gm["p_open"].to_numpy(), gm["y"].to_numpy()) if len(gm) else None,
            "ll_open_vs_outcome_own_line": logloss(go["p_open"].to_numpy(), (go["actual"] > go["open_line"]).astype(float).to_numpy()) if len(go) else None,
        })

    # ---------- closes at the modal line -> matrix
    cl = raw[(~raw["is_open"]) & raw["book_kind"].isin(["book", "exchange"])].copy()
    cl = cl[cl["upd_utc"].notna() & cl["sched_utc"].notna()
            & ((cl["upd_utc"] - cl["sched_utc"]).dt.total_seconds() <= 1800)]
    closes = two_way(cl, "last").rename(columns={"line": "close_line", "p": "p_close_book"})
    del raw, cl
    gc.collect()
    cm = closes.merge(joined.reset_index()[["event_id", "player_id", "close_modal_line"]],
                      on=["event_id", "player_id"], how="inner")
    cm = cm[cm["close_line"] == cm["close_modal_line"]]
    wide = cm.pivot_table(index=["event_id", "player_id"], columns="parent_book_name", values="p_close_book", aggfunc="first")
    M = wide.join(outcomes[["season", "y", "push", "p_close_modal"]], how="inner")
    M = M[~M["push"]].copy()
    books = list(wide.columns)
    Pmat = M[books].to_numpy(dtype=float)
    present = ~np.isnan(Pmat)
    Pfill = np.where(present, Pmat, 0.0)
    y = M["y"].to_numpy()
    season_arr = M["season"].to_numpy()
    n_games = len(M)
    coverage = {b: int(present[:, i].sum()) for i, b in enumerate(books)}

    # ---------- B. per-book close quality
    loo = np.full_like(Pmat, np.nan)
    for i in range(len(books)):
        others = np.where(np.arange(len(books))[None, :] == i, np.nan, Pmat)
        with np.errstate(all="ignore"):
            loo[:, i] = np.nanmedian(others, axis=1)
    close_rows = []
    for i, b in enumerate(books):
        m = present[:, i] & ~np.isnan(loo[:, i])
        if m.sum() < 50:
            continue
        close_rows.append({
            "book": b, "n_closes_modal": int(present[:, i].sum()),
            "coverage": float(present[:, i].mean()),
            "ll_close_vs_outcome": logloss(Pmat[m, i], y[m]),
            "mae_vs_loo_consensus": float(np.mean(np.abs(Pmat[m, i] - loo[m, i]))),
            "bias_vs_loo_consensus": float(np.mean(Pmat[m, i] - loo[m, i])),
        })

    # ---------- C. share-real (Downs 2b replication, consensus-of-others version)
    share_rows = []
    for i, b in enumerate(books):
        e = Pmat[:, i] - loo[:, i]
        r = y - loo[:, i]
        m = present[:, i] & ~np.isnan(loo[:, i]) & (np.abs(e) >= 0.02)
        if m.sum() >= 100 and np.sum(e[m] ** 2) > 0:
            share_rows.append({"book": b, "n_disagree_2pt": int(m.sum()),
                               "share_real": float(np.sum(e[m] * r[m]) / np.sum(e[m] ** 2)),
                               "mean_abs_dev": float(np.mean(np.abs(e[m])))})

    # ---------- D. walk-forward blends on closes
    support_books = [b for b in books if coverage[b] >= 1000]
    sidx = np.array([books.index(b) for b in support_books])
    downs_full = np.array([DOWNS_PROP_WEIGHTS.get(b, 0.0) for b in books])
    seasons = sorted(M["season"].unique().tolist())
    test_seasons = [s for s in seasons if s > seasons[0]]

    def blend_ll(w_full, mask):
        W = np.where(present[mask], w_full[None, :], 0.0)
        den = W.sum(axis=1)
        ok = den > 0
        if ok.sum() == 0:
            return None, 0
        p = (W[ok] * Pfill[mask][ok]).sum(axis=1) / den[ok]
        return logloss(p, y[mask][ok]), int(ok.sum())

    wf = []
    pooled = {}
    for s in test_seasons:
        train = season_arr < s
        test = season_arr == s
        w_fit = fit_weights(Pfill, present, y, train, sidx)
        w_ours = np.zeros(len(books))
        if w_fit is not None:
            w_ours[sidx] = w_fit
        train_ll = {}
        for i in sidx:
            m = train & present[:, i]
            if m.sum() >= 200:
                train_ll[books[i]] = logloss(Pmat[m, i], y[m])
        best_book = min(train_ll, key=train_ll.get) if train_ll else None
        schemes = {"downs": downs_full, "equal": np.isin(np.arange(len(books)), sidx).astype(float), "ours": w_ours}
        out = {"test_season": int(s), "best_single_book": best_book, "schemes": {}}
        for name, w in schemes.items():
            ll, n = blend_ll(w, test)
            out["schemes"][name] = {"ll": ll, "n": n}
        if best_book is not None:
            i = books.index(best_book)
            m = test & present[:, i]
            out["schemes"]["best_single"] = {"ll": logloss(Pmat[m, i], y[m]) if m.sum() else None, "n": int(m.sum()), "book": best_book}
        if "Kalshi" in books:
            i = books.index("Kalshi")
            m = test & present[:, i]
            out["schemes"]["kalshi_alone"] = {"ll": logloss(Pmat[m, i], y[m]) if m.sum() >= 30 else None, "n": int(m.sum())}
        out["schemes"]["cons_close"] = {"ll": logloss(M["p_close_modal"].to_numpy()[test], y[test]), "n": int(test.sum())}
        out["ours_weights"] = {books[i]: round(float(w_ours[i]), 4) for i in sidx if w_ours[i] > 0.005}
        wf.append(out)
        for name, v in out["schemes"].items():
            if v.get("ll") is not None:
                pooled.setdefault(name, []).append((v["ll"], v["n"]))
    pooled_oos = {k: {"ll": float(np.average([a for a, _ in v], weights=[n for _, n in v])),
                      "n": int(sum(n for _, n in v))} for k, v in pooled.items()}

    # stability: single-season in-sample fits on the support set
    stability = {}
    for s in seasons:
        w_fit = fit_weights(Pfill, present, y, season_arr == s, sidx)
        if w_fit is not None:
            stability[str(s)] = {support_books[j]: round(float(w_fit[j]), 4) for j in range(len(sidx)) if w_fit[j] > 0.005}
    w_full = fit_weights(Pfill, present, y, np.ones(len(M), dtype=bool), sidx)
    derived_full = {support_books[j]: round(float(w_full[j]), 4) for j in range(len(sidx)) if w_full[j] > 0.001} if w_full is not None else {}

    return {
        "family": family, "n_player_games_close_matrix": int(n_games),
        "seasons": [int(s) for s in seasons], "coverage": coverage,
        "opener_rows": opener_rows, "close_rows": close_rows, "share_real": share_rows,
        "support_books": support_books, "walk_forward": wf, "pooled_oos": pooled_oos,
        "stability": stability, "derived_weights_full_history": derived_full,
        "downs_weights_on_books": {b: float(DOWNS_PROP_WEIGHTS.get(b, 0.0)) for b in books},
    }


def main():
    all_res = {}
    for fam, series in FAMILIES.items():
        print(f"=== {fam} ===", flush=True)
        all_res[fam] = build_family(fam, series)
        (OUT / f"results2_{fam}.json").write_text(json.dumps(all_res[fam], indent=1, default=str))
        print(f"done {fam}: pooled {all_res[fam]['pooled_oos']}", flush=True)
        gc.collect()
    (OUT / "results2_all.json").write_text(json.dumps(all_res, indent=1, default=str))
    print("ALL DONE")


if __name__ == "__main__":
    main()
