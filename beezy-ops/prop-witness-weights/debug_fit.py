"""Debug fit_weights on the rebounds matrix + rerun blend legs with fixed fit."""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")
sys.path.insert(0, "/home/hatch/workspace/beezy/prop-witness-weights")

from study import CACHE, DOWNS_PROP_WEIGHTS, MIN_BOOK_OPENS, logloss, two_way
from modeling.build1.book_dedup import apply_parent_book_map
from modeling.build1.library_io import PLACEHOLDER_HIGH, PLACEHOLDER_LOW, load_series
from study import DEDUP

family = "rebounds"
cols = ["date", "event_id", "scheduled", "season_type", "player_id", "line", "side",
        "book_id", "book", "book_kind", "odds", "is_open", "updated"]
raw = load_series("nba/props/rebounds", columns=cols)
raw = raw[raw["season_type"].astype(str).str.upper() == "REG"].copy()
raw["odds"] = pd.to_numeric(raw["odds"], errors="coerce")
raw["line"] = pd.to_numeric(raw["line"], errors="coerce")
raw = raw[raw["odds"].notna() & raw["line"].notna() & (raw["odds"].abs() >= 100)
          & (raw["odds"] > PLACEHOLDER_LOW) & (raw["odds"] < PLACEHOLDER_HIGH)]
raw = apply_parent_book_map(raw, DEDUP)
raw["upd_utc"] = pd.to_datetime(raw["updated"], utc=True, errors="coerce", format="mixed")
raw["is_open"] = raw["is_open"].fillna(False).astype(bool)

joined = pd.read_parquet(CACHE / "joined_imp_nba_props_rebounds.parquet",
                         columns=["event_id", "bp_player_id", "season", "actual", "p_close_modal", "close_modal_line"]
                         ).drop_duplicates(["event_id", "bp_player_id"]).rename(columns={"bp_player_id": "player_id"})

opens = two_way(raw[raw["is_open"]], "first")
opens = opens.sort_values(["event_id", "player_id", "parent_book_name", "hold"], kind="mergesort")
opens = opens.drop_duplicates(["event_id", "player_id", "parent_book_name"], keep="first")
opens = opens.rename(columns={"line": "open_line", "p": "p_open"})
op = opens.merge(joined, on=["event_id", "player_id"], how="inner")
modal = op[(op["open_line"] == op["close_modal_line"]) & (op["actual"].notna()) & (op["actual"] != op["close_modal_line"])].copy()
modal["y"] = (modal["actual"] > modal["close_modal_line"]).astype(float)
print("modal rows:", len(modal))

wide = modal.pivot_table(index=["event_id", "player_id"], columns="parent_book_name", values="p_open", aggfunc="first")
meta = modal.drop_duplicates(["event_id", "player_id"]).set_index(["event_id", "player_id"])[["p_close_modal", "season", "y"]]
counts = modal.groupby("parent_book_name").size()
universe = sorted(counts[counts >= MIN_BOOK_OPENS].index.tolist())
print("universe:", universe)
P = wide.reindex(columns=universe)
M = P.join(meta, how="inner")
y = M["y"].to_numpy()
Pmat = M[universe].to_numpy(dtype=float)
present = ~np.isnan(Pmat)
Pfill = np.where(present, Pmat, 0.0)
season_arr = M["season"].to_numpy()
support = np.array([True] * len(universe))

train = season_arr < 2024
idx = np.where(support)[0]
rows = train & (present[:, idx].sum(axis=1) >= 2)
print("train rows usable:", rows.sum())
Ptr = Pfill[rows][:, idx]
Pres = present[rows][:, idx]
ytr = y[rows]


def obj(w):
    W = np.where(Pres, w[None, :], 0.0)
    den = W.sum(axis=1)
    ok = den > 0
    p = np.where(ok, (W * Ptr).sum(axis=1) / np.where(ok, den, 1.0), 0.5)
    return logloss(p, ytr)


x0 = np.full(len(idx), 1.0 / len(idx))
print("obj(x0) =", obj(x0))
res = minimize(obj, x0, method="SLSQP", bounds=[(0.0, 1.0)] * len(idx),
               constraints=[{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}],
               options={"maxiter": 300, "ftol": 1e-9})
print("success:", res.success, res.message)
print("x:", dict(zip([universe[i] for i in idx], np.round(res.x, 4))))
print("obj(x) =", obj(res.x))
