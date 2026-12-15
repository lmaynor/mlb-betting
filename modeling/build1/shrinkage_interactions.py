"""Change D: Hierarchical player / player-by-book shrinkage and pre-declared interactions.

Pre-declared interaction set (strictly no feature fishing):
  - int_gap_x_side: max(z_form_l10, 0.0) (separates Over vs Under slope on form gap)
  - int_gap_x_cons_dist: z_form_l10 * open_cons_dist (form gap x Change A consensus distance)
  - int_rest_x_form: rest_days * z_form_l10 (rest days x form)

Hierarchical shrinkage:
  Unstandardized 0/1 indicator blocks for player (`native_id`) and player-by-book
  (`native_id x open_parent_book_id`) cells with >= MIN_CELL_OBS_TRAIN observations,
  penalized by L2 (lam_player, lam_pb) so thin cells shrink toward 0 while deep cells
  retain their signal. Shrinkage strength and interaction inclusion are selected strictly
  on inner validation (`<= 2025-07-31`).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse

from modeling.build1.datasets import CLIP, sigmoid_arr
from modeling.build1.models import DesignPreprocessor

INTERACTION_FEATURES = [
    "int_gap_x_side",
    "int_gap_x_cons_dist",
    "int_rest_x_form",
]

MIN_CELL_OBS_TRAIN = 15
SHRINKAGE_GRID = (
    (100.0, 300.0),
    (300.0, 1000.0),
    (1000.0, 3000.0),
    (3000.0, 10000.0),
)


def add_predeclared_interactions(df: pd.DataFrame) -> pd.DataFrame:
    """Attach the three pre-declared interactions: gap x side, gap x cons_dist, rest x form."""
    out = df.copy()
    z10 = pd.to_numeric(out["z_form_l10"], errors="coerce").fillna(0.0).to_numpy(dtype=float)
    cd = (
        pd.to_numeric(out["open_cons_dist"], errors="coerce").fillna(0.0).to_numpy(dtype=float)
        if "open_cons_dist" in out.columns
        else np.zeros(len(out), dtype=float)
    )
    rest = pd.to_numeric(out["rest_days"], errors="coerce").fillna(2.0).to_numpy(dtype=float)

    out["int_gap_x_side"] = np.maximum(z10, 0.0)
    out["int_gap_x_cons_dist"] = z10 * cd
    out["int_rest_x_form"] = rest * z10
    return out


class HierarchicalOffsetGLM:
    """Weighted L2-regularized offset logistic GLM with hierarchical unstandardized cell blocks."""

    def __init__(
        self,
        prep: DesignPreprocessor,
        lam_main: float,
        lam_book: float,
        lam_player: float | None = None,
        lam_pb: float | None = None,
        min_cell_obs: int = MIN_CELL_OBS_TRAIN,
        max_iter: int = 30,
    ):
        self.prep = prep
        self.lam_main = float(lam_main)
        self.lam_book = float(lam_book)
        self.lam_player = None if lam_player is None else float(lam_player)
        self.lam_pb = None if lam_pb is None else float(lam_pb)
        self.min_cell_obs = int(min_cell_obs)
        self.max_iter = int(max_iter)

        self.mu: np.ndarray | None = None
        self.sd: np.ndarray | None = None
        self.p_vocab: dict[int, int] = {}
        self.pb_vocab: dict[tuple[int, int], int] = {}
        self.w: np.ndarray | None = None

    def _build_matrices(self, df: pd.DataFrame, fit: bool) -> tuple[sparse.csr_matrix, np.ndarray]:
        X_dense, is_bk = self.prep.transform_glm(df)
        if fit:
            self.mu = np.mean(X_dense, axis=0)
            self.sd = np.maximum(np.std(X_dense, axis=0), 1e-6)
        X_std = np.column_stack([np.ones(len(df)), (X_dense - self.mu) / self.sd])
        pen_dense = np.concatenate([[1e-2], np.where(is_bk, self.lam_book, self.lam_main)])

        blocks = [sparse.csr_matrix(X_std)]
        pens = [pen_dense]

        if self.lam_player is not None and np.isfinite(self.lam_player):
            if fit:
                p_vc = pd.to_numeric(df["native_id"], errors="coerce").dropna().astype(int).value_counts()
                self.p_vocab = {int(k): i for i, (k, v) in enumerate(p_vc.items()) if int(v) >= self.min_cell_obs}
            n_p = len(self.p_vocab)
            if n_p > 0:
                p_arr = pd.to_numeric(df["native_id"], errors="coerce").fillna(-1).astype(int).to_numpy()
                p_idx = np.array([self.p_vocab.get(int(x), -1) for x in p_arr], dtype=int)
                rows_p = np.where(p_idx >= 0)[0]
                Zp = sparse.csr_matrix((np.ones(len(rows_p)), (rows_p, p_idx[rows_p])), shape=(len(df), n_p))
                blocks.append(Zp)
                pens.append(np.full(n_p, self.lam_player, dtype=float))

        if self.lam_pb is not None and np.isfinite(self.lam_pb):
            if fit:
                nid = pd.to_numeric(df["native_id"], errors="coerce").fillna(-1).astype(int)
                bid = pd.to_numeric(df["open_parent_book_id"], errors="coerce").fillna(-1).astype(int)
                pairs = [(int(a), int(b)) for a, b in zip(nid, bid) if a >= 0 and b >= 0]
                pb_vc = pd.Series(pairs).value_counts() if pairs else pd.Series(dtype=int)
                self.pb_vocab = {k: i for i, (k, v) in enumerate(pb_vc.items()) if int(v) >= self.min_cell_obs}
            n_pb = len(self.pb_vocab)
            if n_pb > 0:
                nid = pd.to_numeric(df["native_id"], errors="coerce").fillna(-1).astype(int).to_numpy()
                bid = pd.to_numeric(df["open_parent_book_id"], errors="coerce").fillna(-1).astype(int).to_numpy()
                pb_idx = np.array([self.pb_vocab.get((int(a), int(b)), -1) for a, b in zip(nid, bid)], dtype=int)
                rows_pb = np.where(pb_idx >= 0)[0]
                Zpb = sparse.csr_matrix((np.ones(len(rows_pb)), (rows_pb, pb_idx[rows_pb])), shape=(len(df), n_pb))
                blocks.append(Zpb)
                pens.append(np.full(n_pb, self.lam_pb, dtype=float))

        X_all = sparse.hstack(blocks, format="csr") if len(blocks) > 1 else blocks[0]
        pen_all = np.concatenate(pens) if len(pens) > 1 else pens[0]
        return X_all, pen_all

    def fit(self, df: pd.DataFrame, target: np.ndarray, weights: np.ndarray) -> "HierarchicalOffsetGLM":
        X_all, pen_all = self._build_matrices(df, fit=True)
        y = np.asarray(target, dtype=float)
        off = df["z_open"].to_numpy(dtype=float)
        sw = np.asarray(weights, dtype=float)
        w = np.zeros(X_all.shape[1], dtype=float)
        P_diag = sparse.diags(pen_all)

        def obj(wv: np.ndarray) -> float:
            eta = off + X_all @ wv
            ll = np.sum(sw * (np.logaddexp(0.0, eta) - y * eta))
            return float(ll + 0.5 * np.sum(pen_all * (wv ** 2)))

        cur = obj(w)
        for _ in range(self.max_iter):
            p = sigmoid_arr(off + X_all @ w)
            grad = X_all.T @ (sw * (y - p)) - pen_all * w
            wt = sw * np.clip(p * (1.0 - p), 1e-8, None)
            H = (X_all.T @ sparse.diags(wt) @ X_all + P_diag).toarray()
            step = np.linalg.solve(H, grad)
            t = 1.0
            new = cur
            while t > 1e-4:
                new = obj(w + t * step)
                if new <= cur + 1e-12:
                    break
                t *= 0.5
            w = w + t * step
            if abs(cur - new) < 1e-9 * max(1.0, abs(cur)):
                break
            cur = new
        self.w = w
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        X_all, _ = self._build_matrices(df, fit=False)
        off = df["z_open"].to_numpy(dtype=float)
        return np.clip(sigmoid_arr(off + X_all @ self.w), *CLIP)
