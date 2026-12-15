"""OPS-102 stage models: tip (Bradley-Terry), team-scores-first (two forms),
within-team scorer (conditional logit, three variant couplings)."""
import math
import re

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.sparse import csr_matrix
from sklearn.linear_model import LogisticRegression

_SUF = {"jr", "sr", "ii", "iii", "iv", "v"}


def norm(name):
    """Canonical player key (matches the feature assembler's normalization)."""
    toks = re.sub(r"[^a-z0-9 ]", " ", str(name).lower()).split()
    return " ".join(t for t in toks if t not in _SUF)

# ---------------- Stage 1: tip model ----------------

class TipModel:
    def __init__(self, ratings, home_int, players, h2h, height_coef=0.0,
                 height_mean=79.0, use_h2h=True):
        self.ratings = ratings          # {player_key: rating}
        self.home_int = home_int
        self.players = players
        self.h2h = h2h                  # {(hi, ai): (n, wins_home)}
        self.height_coef = height_coef
        self.height_mean = height_mean
        self.use_h2h = use_h2h

    def predict(self, home_j, away_j, h_home=np.nan, h_away=np.nan,
                career_home=99, career_away=99):
        home_j, away_j = norm(home_j), norm(away_j)
        r = self.ratings.get(home_j, 0.0) - self.ratings.get(away_j, 0.0)
        logit = r + self.home_int
        if self.height_coef and min(career_home, career_away) < 5:
            if not (np.isnan(h_home) or np.isnan(h_away)):
                logit += self.height_coef * (h_home - h_away)
        if self.use_h2h:
            n, w = self.h2h.get((home_j, away_j), (0, 0))
            if n >= 6:
                p_bt = 1.0 / (1.0 + math.exp(-logit))
                p_h2h = (w + 12.0 * p_bt) / (n + 12.0)
                logit += math.log(p_h2h / (1 - p_h2h)) - math.log(p_bt / (1 - p_bt))
        return 1.0 / (1.0 + math.exp(-logit))


def fit_tip(tips, heights, l2=1.0, season_decay=0.85, use_height=False):
    """tips: DataFrame with home_jumper, away_jumper (normalized keys), winner_side,
    season. Returns TipModel. Design: sparse BT indicators + home intercept +
    optional cold-start height column (active when either jumper has <5 career tips
    in the training window)."""
    t = tips[tips.winner_side.isin(["home", "away"])].copy()
    t["home_jumper"] = t.home_jumper.map(norm)
    t["away_jumper"] = t.away_jumper.map(norm)
    players = sorted(set(t.home_jumper) | set(t.away_jumper))
    idx = {p: i for i, p in enumerate(players)}
    career = {}
    for p in list(t.home_jumper) + list(t.away_jumper):
        career[p] = career.get(p, 0) + 1
    max_season = t.season.max()
    rows, cols, data, y, w = [], [], [], [], []
    for i, r in enumerate(t.itertuples()):
        rows += [i, i]; cols += [idx[r.home_jumper], idx[r.away_jumper]]
        data += [1.0, -1.0]
        y.append(1.0 if r.winner_side == "home" else 0.0)
        w.append(season_decay ** (max_season - r.season))
    nfeat = len(players)
    X = csr_matrix((data, (rows, cols)), shape=(len(t), nfeat))
    # home intercept as an unpenalized-ish column appended with tiny penalty via C trick:
    X = np.hstack([X.toarray(), np.ones((len(t), 1))]) if len(t) < 20000 else X
    if use_height:
        hcol = []
        for r in t.itertuples():
            hh, ha = heights.get(r.home_jumper, np.nan), heights.get(r.away_jumper, np.nan)
            cold = min(career[r.home_jumper], career[r.away_jumper]) < 5
            hcol.append((hh - ha) if (cold and not (np.isnan(hh) or np.isnan(ha))) else 0.0)
        X = np.hstack([X, np.array(hcol).reshape(-1, 1)])
    clf = LogisticRegression(C=1.0 / l2, solver="lbfgs", max_iter=500)
    clf.fit(X, y, sample_weight=w)
    coef = clf.coef_[0]
    ratings = {p: float(coef[idx[p]]) for p in players}
    home_int = float(coef[nfeat])
    height_coef = float(coef[nfeat + 1]) if use_height else 0.0
    h2h = {}
    for (hj, aj), grp in t.groupby(["home_jumper", "away_jumper"]):
        h2h[(hj, aj)] = (len(grp), int((grp.winner_side == "home").sum()))
    return TipModel(ratings, home_int, players, h2h, height_coef=height_coef)


# ---------------- Stage 2: team scores first ----------------

def mech_p_home(p_tip, s_h, s_a):
    d = 1.0 - (1.0 - s_h) * (1.0 - s_a)
    return p_tip * s_h / d + (1.0 - p_tip) * (1.0 - s_a) * s_h / d


class TeamStageB:
    """Mechanistic bridge + 2-param Platt recalibration, per variant."""

    def __init__(self):
        self.ab = {}

    def fit(self, df):
        for v in ("pt", "fg"):
            p = mech_p_home(df["p_tip"].values, df[f"s_h_{v}"].values, df[f"s_a_{v}"].values)
            p = np.clip(p, 1e-4, 1 - 1e-4)
            z = np.log(p / (1 - p))
            y = (df[f"team_first_{v}"].values == "home").astype(float)
            clf = LogisticRegression(C=1e6, solver="lbfgs")
            clf.fit(z.reshape(-1, 1), y)
            self.ab[v] = (float(clf.intercept_[0]), float(clf.coef_[0][0]))
        return self

    def predict(self, df, variant):
        p = mech_p_home(df["p_tip"].values, df[f"s_h_{variant}"].values,
                        df[f"s_a_{variant}"].values)
        p = np.clip(p, 1e-4, 1 - 1e-4)
        a, b = self.ab[variant]
        z = a + b * np.log(p / (1 - p))
        return 1.0 / (1.0 + np.exp(-z))


class TeamStageA:
    """Fitted logit anchored on the tip logit (agy form), stacked variants with
    is_pt interactions on intercept / tip anchor / team-FTR differential."""

    FEATS = ["tip_logit", "open_diff", "eff_ts_diff", "eff_tov_diff"]
    INTER = ["const", "tip_logit", "ftr_diff"]

    def _design(self, df, variant):
        is_pt = 1.0 if variant == "pt" else 0.0
        base = np.column_stack([
            np.ones(len(df)), df["tip_logit"].values, df["open_diff"].values,
            df["eff_ts_diff"].values, df["eff_tov_diff"].values])
        inter = np.column_stack([
            np.full(len(df), is_pt), df["tip_logit"].values * is_pt,
            df["ftr_diff"].values * is_pt])
        return np.hstack([base, inter])

    def fit(self, df, l2=1.0):
        Xs, ys, ws = [], [], []
        for v in ("pt", "fg"):
            Xs.append(self._design(df, v))
            ys.append((df[f"team_first_{v}"].values == "home").astype(float))
            ws.append(np.full(len(df), 0.5))
        X = np.vstack(Xs); y = np.concatenate(ys); w = np.concatenate(ws)
        self.clf = LogisticRegression(C=1.0 / l2, solver="lbfgs", max_iter=500)
        self.clf.fit(X, y, sample_weight=w)
        return self

    def predict(self, df, variant):
        return self.clf.predict_proba(self._design(df, variant))[:, 1]


# ---------------- Stage 3: within-team scorer ----------------

FT_FEATS = {"log_ftr", "log_ft_pct", "is_top_ft"}
BASE_FEATS = ["log_early_share", "log_first_share", "log_fg_pct", "log_ftr",
              "log_ft_pct", "log_fga36", "log_pts36", "is_top_ft"]
FAMILIES = {
    "direct": ["log_tfb_pt", "log_tfb_fg"],          # variant-matched at use time
    "stint": ["stint_rate"],
    "concession": ["log_conc", "paint_x"],
    "role": ["is_jumper", "is_spot"],
}


def add_top_ft(pf):
    pf = pf.copy()
    starters = pf[pf.is_bench == 0]
    top = starters.groupby(["game_id", "team"])["log_ft_pct"].transform("max")
    pf["is_top_ft"] = ((pf.log_ft_pct >= top.reindex(pf.index).values - 1e-12)
                       & (pf.is_bench == 0)).astype(float)
    pf.loc[pf.is_bench == 1, "is_top_ft"] = 0.0
    return pf


def make_groups(pf):
    """[(key, row_positions)] for choice sets, computed once per frame."""
    idx = pf.reset_index(drop=True)
    return [(k, np.asarray(v)) for k, v in
            idx.groupby(["game_id", "team"], sort=False).indices.items()]


def choice_frames(pf, feats, variant, groups=None):
    """(Xs, ys) for conditional logit: one choice set per (game, team)."""
    pf = pf.reset_index(drop=True)
    cols = []
    for f in feats:
        if f in ("log_tfb_pt", "log_tfb_fg"):
            cols.append(f"log_tfb_{variant}")
        else:
            cols.append(f)
    label = f"label_team_first_{variant}"
    mat = pf[cols].values.astype(float)
    bench = pf["is_bench"].values.astype(float).reshape(-1, 1)
    lab = pf[label].values
    if groups is None:
        groups = make_groups(pf)
    Xs, ys = [], []
    for _, pos in groups:
        x = np.hstack([mat[pos], bench[pos]])
        lv = lab[pos]
        if lv.sum() <= 0:
            continue
        Xs.append(x)
        ys.append(int(np.argmax(lv)))
    return Xs, ys


def _stack(Xs):
    """Choice sets all have the same alternative count (5 starters + bench)."""
    if len({x.shape[0] for x in Xs}) != 1:
        raise ValueError("ragged choice sets")
    return np.stack(Xs)


def fit_cond_logit(Xs, ys, l2=1.0, anchor=None, lam_shared=0.0, lam_ft=0.0,
                   ft_mask=None):
    """L2 conditional logit (vectorized); optional prior-centered anchor penalty."""
    X = _stack(Xs)                       # (n_sets, n_alt, d)
    y = np.asarray(ys)
    n, _, d = X.shape
    rows = np.arange(n)

    def nll(beta):
        U = X @ beta                     # (n_sets, n_alt)
        U = U - U.max(axis=1, keepdims=True)
        E = np.exp(U)
        P = E / E.sum(axis=1, keepdims=True)
        loss = -float(np.log(np.maximum(P[rows, y], 1e-12)).sum())
        P[rows, y] -= 1.0
        grad = np.einsum("nai,na->i", X, P)
        if anchor is None:
            loss += 0.5 * l2 * float(beta @ beta)
            grad += l2 * beta
        else:
            diff = beta - anchor
            pen = np.where(ft_mask, lam_ft, lam_shared)
            loss += 0.5 * float(pen @ (diff ** 2))
            grad += pen * diff
        return loss, grad

    res = minimize(nll, np.zeros(d), jac=True, method="L-BFGS-B",
                   options={"maxiter": 200})
    return res.x


def predict_cond(Xs, beta):
    X = _stack(Xs)
    U = X @ beta
    U = U - U.max(axis=1, keepdims=True)
    E = np.exp(U)
    P = E / E.sum(axis=1, keepdims=True)
    return [P[i] for i in range(P.shape[0])]


class ScorerStage:
    """Three variant couplings: separate / stacked / anchored."""

    def __init__(self, form, feats, l2=1.0, lam_shared=50.0, lam_ft=5.0):
        self.form = form
        self.feats = feats
        self.l2 = l2
        self.lam_shared = lam_shared
        self.lam_ft = lam_ft

    def _cols(self, variant):
        return [f"log_tfb_{variant}" if f in ("log_tfb_pt", "log_tfb_fg") else f
                for f in self.feats]

    def fit(self, pf, groups=None):
        self.betas = {}
        if self.form == "separate":
            for v in ("pt", "fg"):
                Xs, ys = choice_frames(pf, self.feats, v, groups)
                self.betas[v] = fit_cond_logit(Xs, ys, l2=self.l2)
        elif self.form == "anchored":
            Xs, ys = choice_frames(pf, self.feats, "fg", groups)
            b_fg = fit_cond_logit(Xs, ys, l2=self.l2)
            cols = self._cols("pt")
            ft_mask = np.array([c in FT_FEATS for c in cols] + [False])
            Xs2, ys2 = choice_frames(pf, self.feats, "pt", groups)
            b_pt = fit_cond_logit(Xs2, ys2, anchor=b_fg, lam_shared=self.lam_shared,
                                  lam_ft=self.lam_ft, ft_mask=ft_mask)
            self.betas = {"fg": b_fg, "pt": b_pt}
        elif self.form == "stacked":
            # shared weights + is_pt interactions on FT features only
            Xs_all, ys_all = [], []
            self.stack_cols = {}
            for v in ("fg", "pt"):
                Xs, ys = choice_frames(pf, self.feats, v, groups)
                cols = self._cols(v)
                ft_idx = [i for i, c in enumerate(cols) if c in FT_FEATS]
                for X in Xs:
                    inter = np.zeros((X.shape[0], len(ft_idx) + 1))
                    if v == "pt":
                        inter[:, 0] = 1.0
                        for j, ci in enumerate(ft_idx):
                            inter[:, j + 1] = X[:, ci]
                    Xs_all.append(np.hstack([X, inter]))
                ys_all.extend(ys)
                self.stack_cols[v] = ft_idx
            beta = fit_cond_logit(Xs_all, ys_all, l2=self.l2)
            self.betas["stacked"] = beta
        return self

    def predict_sets(self, pf, variant, groups=None):
        """{(game_id, team): (players list, probs)} for one variant."""
        pf = pf.reset_index(drop=True)
        cols = self._cols(variant)
        mat = pf[cols].values.astype(float)
        bench = pf["is_bench"].values.astype(float).reshape(-1, 1)
        players_col = pf["player"].values
        if groups is None:
            groups = make_groups(pf)
        Xs, keys = [], []
        if self.form == "stacked":
            beta = self.betas["stacked"]
            ft_idx = self.stack_cols[variant]
            for key, pos in groups:
                x = np.hstack([mat[pos], bench[pos]])
                inter = np.zeros((x.shape[0], len(ft_idx) + 1))
                if variant == "pt":
                    inter[:, 0] = 1.0
                    for j, ci in enumerate(ft_idx):
                        inter[:, j + 1] = x[:, ci]
                Xs.append(np.hstack([x, inter]))
                keys.append((key[0], key[1], list(players_col[pos])))
        else:
            beta = self.betas[variant]
            for key, pos in groups:
                Xs.append(np.hstack([mat[pos], bench[pos]]))
                keys.append((key[0], key[1], list(players_col[pos])))
        out = {}
        for k, p in zip(keys, predict_cond(Xs, beta)):
            out[(k[0], k[1])] = (k[2], p)
        return out
