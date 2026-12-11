"""Prop witness weights study (Nov 29, 2026).

Per-book open-price quality on the BettingPros NBA prop bank, walk-forward
blend-weight derivation, and a head-to-head of Downs' published prop weights
vs derived weights / equal weights / best single book / Kalshi alone.

Odds here are benchmark/witness only. Nothing here feeds a model.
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
from modeling.build1.datasets import _shin_fair_over_vec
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

# Downs' published prop weights (mining memo section d). Mapped by parent book name.
DOWNS_PROP_WEIGHTS = {
    "Novig": 7.0, "Kalshi": 7.0, "DraftKings": 1.4, "ProphetX": 1.4, "Pinnacle": 1.4,
    "FanDuel": 1.0, "Caesars": 0.5, "Fliff": 0.5, "Sleeper": 0.5, "bet365": 0.3, "Hard Rock": 0.1,
    # PropBuilder 0.5, Rebet 0.5, Shuffle 0.5: not carried by BettingPros; noted as absent.
}

MIN_BOOK_OPENS = 300  # modal-line opens for a book to enter the blend universe


def logloss(p: np.ndarray, y: np.ndarray) -> float:
    p = np.clip(p, EPS, 1 - EPS)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def two_way(df: pd.DataFrame, ts_mode: str) -> pd.DataFrame:
    """Pair over/under rows into Shin-fair two-way quotes per (event, player, parent, line)."""
    d = df.copy()
    d["side"] = d["side"].astype(str).str.strip().str.lower()
    d = d[d["side"].isin(["over", "under"])]
    if len(d) == 0:
        return d
    d = d.sort_values("upd_utc", kind="mergesort")
    keep = "first" if ts_mode == "first" else "last"
    d = d.drop_duplicates(["event_id", "player_id", "parent_book_name", "line", "side"], keep=keep)
    piv = d.pivot_table(
        index=["event_id", "player_id", "parent_book_name", "line"],
        columns="side", values="odds", aggfunc="first",
    ).reset_index()
    ts = d.groupby(["event_id", "player_id", "parent_book_name", "line"], sort=False)["upd_utc"].max().reset_index()
    piv = piv.merge(ts, on=["event_id", "player_id", "parent_book_name", "line"], how="left")
    piv = piv.dropna(subset=["over", "under"])
    if len(piv) == 0:
        return piv
    fair, hold = _shin_fair_over_vec(piv["over"], piv["under"])
    piv["p"] = fair
    piv["hold"] = hold
    ok = (piv["hold"] <= MAX_TWO_WAY_HOLD) & (piv["hold"] >= -0.05) & piv["p"].notna()
    return piv[ok].copy()


def build_family(family: str, series: str) -> dict:
    cols = ["date", "event_id", "scheduled", "season_type", "player_id", "line", "side",
            "book_id", "book", "book_kind", "odds", "is_open", "updated"]
    raw = load_series(series, columns=cols)
    raw = raw[raw["season_type"].astype(str).str.upper() == "REG"].copy()
    raw["odds"] = pd.to_numeric(raw["odds"], errors="coerce")
    raw["line"] = pd.to_numeric(raw["line"], errors="coerce")
    valid = raw["odds"].notna() & raw["line"].notna() & (raw["odds"].abs() >= 100) \
        & (raw["odds"] > PLACEHOLDER_LOW) & (raw["odds"] < PLACEHOLDER_HIGH)
    raw = raw[valid].copy()
    raw = apply_parent_book_map(raw, DEDUP)
    raw["sched_utc"] = pd.to_datetime(raw["scheduled"], utc=True, errors="coerce", format="mixed")
    raw["upd_utc"] = pd.to_datetime(raw["updated"], utc=True, errors="coerce", format="mixed")
    raw["is_open"] = raw["is_open"].fillna(False).astype(bool)

    # Outcomes + house consensus close from the Build 1 joined panel.
    joined = pd.read_parquet(
        CACHE / f"joined_imp_nba_props_{family}.parquet",
        columns=["event_id", "bp_player_id", "season", "actual", "p_close_modal", "close_modal_line"],
    ).drop_duplicates(["event_id", "bp_player_id"])
    joined = joined.rename(columns={"bp_player_id": "player_id"})

    # --- per-book opens: choose lowest-hold two-way line per (event, player, parent)
    opens = two_way(raw[raw["is_open"]], "first")
    opens = opens.sort_values(["event_id", "player_id", "parent_book_name", "hold"], kind="mergesort")
    opens = opens.drop_duplicates(["event_id", "player_id", "parent_book_name"], keep="first")
    opens = opens.rename(columns={"line": "open_line", "p": "p_open", "upd_utc": "open_upd_utc"})
    sched = raw.groupby("event_id", sort=False)["sched_utc"].first().reset_index()
    opens = opens.merge(sched, on="event_id", how="left")
    opens["open_lead_h"] = (opens["sched_utc"] - opens["open_upd_utc"]).dt.total_seconds() / 3600.0

    # --- per-book closes (last quote at or before tip + 30 min grace)
    cl = raw[(~raw["is_open"]) & raw["book_kind"].isin(["book", "exchange"])].copy()
    cl = cl[cl["upd_utc"].notna() & cl["sched_utc"].notna()
            & ((cl["upd_utc"] - cl["sched_utc"]).dt.total_seconds() <= 1800)]
    closes = two_way(cl, "last")
    closes = closes.rename(columns={"line": "close_line", "p": "p_close_book"})
    del raw, cl
    gc.collect()

    op = opens.merge(joined, on=["event_id", "player_id"], how="inner")
    op = op[op["actual"].notna()].copy()
    modal = op[op["open_line"] == op["close_modal_line"]].copy()
    modal = modal[modal["actual"] != modal["close_modal_line"]]  # drop pushes
    modal["y"] = (modal["actual"] > modal["close_modal_line"]).astype(float)
    own = op[op["actual"] != op["open_line"]].copy()
    own["y_own"] = (own["actual"] > own["open_line"]).astype(float)

    # ---------- Leg 1: per-book open quality
    book_rows = []
    for book, g in modal.groupby("parent_book_name"):
        book_rows.append({
            "book": book, "n_modal_opens": int(len(g)),
            "mae_vs_cons_close": float(np.mean(np.abs(g["p_open"] - g["p_close_modal"]))),
            "bias_vs_cons_close": float(np.mean(g["p_open"] - g["p_close_modal"])),
            "ll_open_vs_outcome": logloss(g["p_open"].to_numpy(), g["y"].to_numpy()),
            "ll_cons_close_same_rows": logloss(g["p_close_modal"].to_numpy(), g["y"].to_numpy()),
            "median_open_lead_h": float(np.clip(g["open_lead_h"], 0, 96).median()),
        })
    own_ll = own.groupby("parent_book_name").apply(
        lambda g: pd.Series({"n_own_line": len(g), "ll_open_own_line": logloss(g["p_open"].to_numpy(), g["y_own"].to_numpy())}),
        include_groups=False,
    ).reset_index().rename(columns={"parent_book_name": "book"})
    book_rows = pd.DataFrame(book_rows).merge(own_ll, on="book", how="left")

    # line disagreement: share of a book's opens NOT at the eventual modal close line
    dis = op.groupby("parent_book_name").apply(
        lambda g: float(np.mean(g["open_line"] != g["close_modal_line"])), include_groups=False
    ).rename("line_disagree_rate").reset_index().rename(columns={"parent_book_name": "book"})
    book_rows = book_rows.merge(dis, on="book", how="left")

    # ---------- Leg 2: Downs-style follow share from open -> close
    wide = modal.pivot_table(index=["event_id", "player_id"], columns="parent_book_name", values="p_open", aggfunc="first")
    meta = modal.drop_duplicates(["event_id", "player_id"]).set_index(["event_id", "player_id"])[["p_close_modal", "season", "y"]]
    follow_rows = []
    for book in wide.columns:
        sub = wide[[book]].join(meta, how="inner")
        others = wide.drop(columns=[book])
        cons_others = others.median(axis=1, skipna=True)
        sub = sub.join(cons_others.rename("cons_others"), how="inner").dropna(subset=[book, "cons_others"])
        sub = sub.assign(d=sub[book] - sub["cons_others"], move=sub["p_close_modal"] - sub["cons_others"])
        for thr in (0.01, 0.02):
            s2 = sub[np.abs(sub["d"]) >= thr]
            if len(s2) >= 100 and np.sum(s2["d"] ** 2) > 0:
                follow_rows.append({
                    "book": book, "thr": thr, "n": int(len(s2)),
                    "follow_share": float(np.sum(s2["d"] * s2["move"]) / np.sum(s2["d"] ** 2)),
                    "mean_abs_dev": float(np.mean(np.abs(s2["d"]))),
                })
    follow = pd.DataFrame(follow_rows)

    # ---------- Legs 3+4: walk-forward blend bake-off
    counts = modal.groupby("parent_book_name").size()
    universe = sorted(counts[counts >= MIN_BOOK_OPENS].index.tolist())
    P = wide.reindex(columns=universe)
    M = P.join(meta, how="inner")
    seasons = sorted(M["season"].unique().tolist())
    y_all = M["y"].to_numpy()
    Pmat = M[universe].to_numpy(dtype=float)
    present = ~np.isnan(Pmat)
    Pfill = np.where(present, Pmat, 0.0)
    downs_w = np.array([DOWNS_PROP_WEIGHTS.get(b, 0.0) for b in universe])

    def blend_pred(w: np.ndarray, mask_rows: np.ndarray) -> np.ndarray:
        W = np.where(present[mask_rows], w[None, :], 0.0)
        denom = W.sum(axis=1)
        num = (W * Pfill[mask_rows]).sum(axis=1)
        out = np.full(mask_rows.sum(), np.nan)
        ok = denom > 0
        out[ok] = num[ok] / denom[ok]
        return out

    def fit_weights(train_mask: np.ndarray, support: np.ndarray) -> np.ndarray:
        idx = np.where(support)[0]
        rows = train_mask & (present[:, idx].sum(axis=1) >= 2)
        if rows.sum() < 200 or len(idx) == 0:
            return np.zeros(len(universe))
        Ptr = Pfill[rows][:, idx]
        Pres = present[rows][:, idx]
        ytr = y_all[rows]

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
        w = np.zeros(len(universe))
        w[idx] = np.clip(res.x, 0, None)
        return w

    support_all = np.array([b in DOWNS_PROP_WEIGHTS or counts.get(b, 0) >= MIN_BOOK_OPENS for b in universe])
    support_nokalshi = support_all & (np.array(universe) != "Kalshi")
    test_seasons = [s for s in seasons if s > seasons[0]]

    season_arr = M["season"].to_numpy()
    results = {"family": family, "universe": universe, "seasons": seasons,
               "n_modal_rows": int(len(modal)), "book_rows": book_rows.to_dict("records"),
               "follow": follow.to_dict("records"), "walk_forward": [], "stability": {}}

    # stability: single-season in-sample fits (no-Kalshi support; Kalshi too thin in early seasons)
    for s in seasons:
        w = fit_weights(season_arr == s, support_nokalshi)
        results["stability"][str(s)] = {b: round(float(w[i]), 4) for i, b in enumerate(universe) if w[i] > 0.005}

    pooled = {}
    for s in test_seasons:
        train = season_arr < s
        test = season_arr == s
        w_ours = fit_weights(train, support_nokalshi)
        # best single book by train modal-line log loss
        train_ll = {}
        for i, b in enumerate(universe):
            m = train & present[:, i]
            if m.sum() >= 200:
                train_ll[b] = logloss(Pmat[m, i], y_all[m])
        best_book = min(train_ll, key=train_ll.get) if train_ll else None
        schemes = {
            "downs": downs_w * support_nokalshi,
            "equal": support_nokalshi.astype(float),
            "ours": w_ours,
        }
        row_out = {"test_season": int(s), "best_single_book": best_book, "schemes": {}}
        for name, w in schemes.items():
            pred = blend_pred(w, test)
            ok = ~np.isnan(pred)
            row_out["schemes"][name] = {"n": int(ok.sum()), "ll": logloss(pred[ok], y_all[test][ok]) if ok.sum() else None}
        if best_book is not None:
            i = universe.index(best_book)
            m = test & present[:, i]
            row_out["schemes"]["best_single"] = {"n": int(m.sum()), "ll": logloss(Pmat[m, i], y_all[m]) if m.sum() else None,
                                                 "book": best_book}
        m = test
        row_out["schemes"]["cons_close"] = {"n": int(m.sum()), "ll": logloss(M["p_close_modal"].to_numpy()[m], y_all[m])}
        row_out["ours_weights"] = {b: round(float(w_ours[i]), 4) for i, b in enumerate(universe) if w_ours[i] > 0.005}
        results["walk_forward"].append(row_out)
        for name, v in row_out["schemes"].items():
            if v.get("ll") is not None:
                pooled.setdefault(name, []).append((v["ll"], v["n"]))
    results["pooled_oos"] = {k: {"ll": float(np.average([a for a, _ in v], weights=[n for _, n in v])),
                                 "n": int(sum(n for _, n in v))} for k, v in pooled.items()}

    # ---------- Kalshi subset (rows where Kalshi quoted the modal line at open)
    if "Kalshi" in universe:
        ki = universe.index("Kalshi")
        k_rows = present[:, ki]
        results["kalshi_coverage"] = {"n_rows_kalshi_open_modal": int(k_rows.sum()),
                                      "seasons": sorted(M.loc[k_rows, "season"].unique().astype(int).tolist())}
        k_out = {}
        latest_train = season_arr < seasons[-1]
        w_k = fit_weights(latest_train & k_rows, support_all)
        for label, mask in (("train_lt_last", latest_train), ("last_season", season_arr == seasons[-1])):
            m = mask & k_rows
            if m.sum() >= 50:
                k_out[label] = {
                    "n": int(m.sum()),
                    "kalshi_alone_ll": logloss(Pmat[m, ki], y_all[m]),
                    "downs_ll": logloss(blend_pred(downs_w * support_all, m)[~np.isnan(blend_pred(downs_w * support_all, m))],
                                        y_all[m][~np.isnan(blend_pred(downs_w * support_all, m))]) if label == "last_season" else None,
                    "cons_close_ll": logloss(M["p_close_modal"].to_numpy()[m], y_all[m]),
                }
        results["kalshi_subset"] = k_out
        results["kalshi_subset_weights_fit"] = {b: round(float(w_k[i]), 4) for i, b in enumerate(universe) if w_k[i] > 0.005}
    else:
        results["kalshi_coverage"] = {"n_rows_kalshi_open_modal": 0, "seasons": []}

    # full-history derived weights (all seasons, no-Kalshi support) as the headline candidate
    w_full = fit_weights(np.ones(len(M), dtype=bool), support_nokalshi)
    results["derived_weights_full_history"] = {b: round(float(w_full[i]), 4) for i, b in enumerate(universe) if w_full[i] > 0.001}
    results["downs_weights_on_universe"] = {b: float(DOWNS_PROP_WEIGHTS.get(b, 0.0)) for b in universe}
    return results


def main():
    all_res = {}
    for fam, series in FAMILIES.items():
        print(f"=== {fam} ===", flush=True)
        all_res[fam] = build_family(fam, series)
        (OUT / f"results_{fam}.json").write_text(json.dumps(all_res[fam], indent=1, default=str))
        print(f"done {fam}: pooled {all_res[fam]['pooled_oos']}", flush=True)
        gc.collect()
    (OUT / "results_all.json").write_text(json.dumps(all_res, indent=1, default=str))
    print("ALL DONE")


if __name__ == "__main__":
    main()
