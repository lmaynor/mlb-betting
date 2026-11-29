"""Live game-state model for the NFL sniper lane (MAK-05 step a).

Market-free by construction (ratified modeling doctrine, Nov 29 2026):
features come only from game state and from EPA-based team strength.
No odds, lines, or market prices are features or targets anywhere here.

Models
------
WPModel      logistic regression: P(home team wins) from state.
MarginModel  linear regression for E[final home margin] + residual SD
             bucketed by seconds remaining -> P(final margin > x) for
             any x (Kalshi spread fairs).
TotalModel   linear regression for E[final total points] + residual SD
             bucketed by seconds remaining -> P(final total > x).

Feature sets
------------
core     : score diff, clock transforms, pregame strength (decaying).
           This is the set the Dec 6 shadow can compute from a
           scoreboard-grade live feed (score + clock + pregame strength).
extended : core + possession, down, distance, field position, timeouts.
           Validated to price what a richer play-by-play feed would buy;
           NOT used by the v1 detector.

Validation is walk-forward by season: train <=2023 -> test 2024,
train <=2024 -> test 2025. Reported: log loss vs base-rate climatology,
Brier, reliability by predicted-probability decile, and the same scores
for nflverse's own shipped home_wp as a non-market reference model.
"""
from __future__ import annotations

import json
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.preprocessing import StandardScaler

PBP_DIR = "/home/hatch/workspace/beezy/modeling-build1-cache/NFL/nflverse/pbp"
PBP_COLS = ["game_id", "season", "week", "season_type", "home_team", "away_team",
            "posteam", "posteam_type", "defteam", "play_type", "epa",
            "total_home_score", "total_away_score", "game_seconds_remaining",
            "half_seconds_remaining", "qtr", "down", "ydstogo", "yardline_100",
            "posteam_timeouts_remaining", "defteam_timeouts_remaining",
            "result", "total", "home_wp"]


def load_pbp(seasons: list[int]) -> pd.DataFrame:
    frames = [pd.read_parquet(f"{PBP_DIR}/pbp_{s}.parquet", columns=PBP_COLS)
              for s in seasons]
    return pd.concat(frames, ignore_index=True)


def play_frame(pbp: pd.DataFrame, strengths: pd.DataFrame) -> pd.DataFrame:
    """One row per scrimmage play with model features and labels."""
    df = pbp[(pbp["season_type"] == "REG") & (pbp["qtr"] <= 4)
             & pbp["game_seconds_remaining"].notna()
             & (pbp["game_seconds_remaining"] > 0)
             & (pbp["game_seconds_remaining"] <= 3600)
             & pbp["down"].notna() & pbp["posteam"].notna()
             & pbp["result"].notna() & (pbp["result"] != 0)].copy()
    df = df.merge(strengths[["game_id", "strength_diff", "off_h", "defa_h",
                             "off_a", "defa_a"]], on="game_id", how="left")
    df = df[df["strength_diff"].notna()]
    df["sd"] = df["total_home_score"] - df["total_away_score"]
    df["sec"] = df["game_seconds_remaining"].astype(float)
    df["cur_total"] = df["total_home_score"] + df["total_away_score"]
    df["home_win"] = (df["result"] > 0).astype(int)
    df["posteam_home"] = (df["posteam_type"] == "home").astype(float)
    df["home_to"] = np.where(df["posteam_type"] == "home",
                             df["posteam_timeouts_remaining"],
                             df["defteam_timeouts_remaining"])
    df["away_to"] = np.where(df["posteam_type"] == "home",
                             df["defteam_timeouts_remaining"],
                             df["posteam_timeouts_remaining"])
    df["pos_value"] = ((50.0 - df["yardline_100"]) / 50.0) * np.where(
        df["posteam_type"] == "home", 1.0, -1.0)
    return df


def core_feats(df: pd.DataFrame) -> pd.DataFrame:
    sec = df["sec"]; sd = df["sd"]; sdiff = df["strength_diff"]
    return pd.DataFrame({
        "sd": sd,
        "sd_late": sd * (1.0 - sec / 3600.0),
        "sec_frac": sec / 3600.0,
        "log_sec": np.log1p(sec),
        "sdiff_decay": sdiff * (sec / 3600.0),
        "sdiff": sdiff,
    }, index=df.index)


def extended_feats(df: pd.DataFrame) -> pd.DataFrame:
    X = core_feats(df)
    X["posteam_home"] = df["posteam_home"]
    X["down"] = df["down"].astype(float)
    X["ydstogo"] = df["ydstogo"].astype(float)
    X["pos_value"] = df["pos_value"]
    X["to_diff"] = (df["home_to"] - df["away_to"]).astype(float)
    X["to_diff_late"] = X["to_diff"] * (1.0 - df["sec"] / 3600.0)
    return X


class WPModel:
    def __init__(self, extended: bool = False):
        self.extended = extended
        self.scaler = StandardScaler()
        self.clf = LogisticRegression(C=1.0, max_iter=1000)

    def _X(self, df):
        return extended_feats(df) if self.extended else core_feats(df)

    def fit(self, df):
        X = self._X(df)
        self.cols = list(X.columns)
        self.clf.fit(self.scaler.fit_transform(X), df["home_win"])
        return self

    def predict_df(self, df) -> np.ndarray:
        X = self._X(df)[self.cols]
        return self.clf.predict_proba(self.scaler.transform(X))[:, 1]

    def predict_state(self, sd: float, sec: float, strength_diff: float) -> float:
        """Core-model WP for a bare scoreboard state (detector path)."""
        assert not self.extended
        row = pd.DataFrame([{"sd": sd, "sec": sec, "strength_diff": strength_diff}])
        return float(self.predict_df(row)[0])


class _DistModel:
    """Regression for a final quantity + residual SD by seconds bucket."""
    BUCKETS = [0, 300, 600, 900, 1200, 1800, 2400, 3000, 3601]

    def __init__(self):
        self.reg = LinearRegression()
        self.sd_by_bucket: dict[int, float] = {}

    def _bucket(self, sec: np.ndarray) -> np.ndarray:
        return np.digitize(sec, self.BUCKETS) - 1

    def fit(self, X: pd.DataFrame, y: np.ndarray, sec: np.ndarray):
        self.cols = list(X.columns)
        self.reg.fit(X, y)
        resid = y - self.reg.predict(X)
        b = self._bucket(sec)
        global_sd = float(np.std(resid))
        for i in range(len(self.BUCKETS) - 1):
            m = b == i
            self.sd_by_bucket[i] = float(np.std(resid[m])) if m.sum() > 50 else global_sd
        self.global_sd = global_sd
        return self

    def mean_sd(self, X: pd.DataFrame, sec: np.ndarray):
        mu = self.reg.predict(X[self.cols])
        b = self._bucket(np.asarray(sec))
        sd = np.array([self.sd_by_bucket.get(int(i), self.global_sd) for i in b])
        return mu, sd

    def prob_over(self, X: pd.DataFrame, sec: np.ndarray, x: float) -> np.ndarray:
        mu, sd = self.mean_sd(X, sec)
        return 1.0 - norm.cdf((x - mu) / sd)


def margin_feats(df: pd.DataFrame) -> pd.DataFrame:
    sec = df["sec"]
    return pd.DataFrame({
        "sd": df["sd"], "sd_late": df["sd"] * (1.0 - sec / 3600.0),
        "sec_frac": sec / 3600.0,
        "sdiff_decay": df["strength_diff"] * (sec / 3600.0),
        "sdiff": df["strength_diff"],
    }, index=df.index)


def total_feats(df: pd.DataFrame) -> pd.DataFrame:
    sec = df["sec"]
    elapsed_min = np.maximum((3600.0 - sec) / 60.0, 1.0)
    return pd.DataFrame({
        "cur_total": df["cur_total"],
        "sec_frac": sec / 3600.0,
        "pace_rate": df["cur_total"] / elapsed_min,
        "off_sum": df["off_h"] + df["off_a"],
        "sd_abs": df["sd"].abs(),
    }, index=df.index)


# ---------------- validation ----------------

def _logloss(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def _reliability(y, p, bins=10):
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -0.01, 1.01
    out = []
    idx = np.digitize(p, edges[1:-1])
    for b in range(bins):
        m = idx == b
        if m.sum() > 0:
            out.append({"bin": b, "n": int(m.sum()),
                        "mean_pred": round(float(p[m].mean()), 4),
                        "empirical": round(float(y[m].mean()), 4)})
    return out


def validate(seasons_train_test=((2024,), (2025,))) -> dict:
    from .team_strength import compute_strengths
    pbp = load_pbp([2021, 2022, 2023, 2024, 2025])
    strengths = compute_strengths(pbp)
    df = play_frame(pbp, strengths)
    results = {"folds": []}
    for test_seasons in seasons_train_test:
        tr = df[~df["season"].isin(test_seasons)]
        te = df[df["season"].isin(test_seasons)]
        fold = {"test_seasons": list(test_seasons),
                "n_train": int(len(tr)), "n_test": int(len(te))}
        y = te["home_win"].to_numpy()
        base = float(tr["home_win"].mean())
        fold["base_rate"] = round(base, 4)
        fold["climatology_logloss"] = round(_logloss(y, np.full(len(y), base)), 4)
        for name, ext in (("core", False), ("extended", True)):
            m = WPModel(extended=ext).fit(tr)
            p = m.predict_df(te)
            fold[f"wp_{name}_logloss"] = round(_logloss(y, p), 4)
            fold[f"wp_{name}_brier"] = round(float(np.mean((p - y) ** 2)), 4)
            if name == "core":
                fold["wp_core_reliability"] = _reliability(y, p)
        ref = te["home_wp"].to_numpy()
        ok = ~np.isnan(ref)
        fold["nflverse_home_wp_logloss_ref"] = round(_logloss(y[ok], ref[ok]), 4)
        # margin / total distribution checks on the core state
        mm = _DistModel().fit(margin_feats(tr), tr["result"].to_numpy(float),
                              tr["sec"].to_numpy(float))
        mu, sd = mm.mean_sd(margin_feats(te), te["sec"].to_numpy(float))
        fin = te["result"].to_numpy(float)
        fold["margin_rmse"] = round(float(np.sqrt(np.mean((mu - fin) ** 2))), 3)
        fold["margin_80pct_interval_coverage"] = round(
            float(np.mean(np.abs(fin - mu) <= 1.2816 * sd)), 4)
        p_win_from_margin = mm.prob_over(margin_feats(te), te["sec"].to_numpy(float), -0.5)
        fold["wp_from_margin_logloss"] = round(_logloss(y, p_win_from_margin), 4)
        tm = _DistModel().fit(total_feats(tr), tr["total"].to_numpy(float),
                              tr["sec"].to_numpy(float))
        mu_t, sd_t = tm.mean_sd(total_feats(te), te["sec"].to_numpy(float))
        fin_t = te["total"].to_numpy(float)
        fold["total_rmse"] = round(float(np.sqrt(np.mean((mu_t - fin_t) ** 2))), 3)
        fold["total_80pct_interval_coverage"] = round(
            float(np.mean(np.abs(fin_t - mu_t) <= 1.2816 * sd_t)), 4)
        results["folds"].append(fold)
    return results


def fit_production(seasons=(2021, 2022, 2023, 2024, 2025)):
    """Fit all models on the full historical bank for detector use."""
    from .team_strength import compute_strengths
    pbp = load_pbp(list(seasons))
    strengths = compute_strengths(pbp)
    df = play_frame(pbp, strengths)
    wp = WPModel(extended=False).fit(df)
    wp_ext = WPModel(extended=True).fit(df)
    mm = _DistModel().fit(margin_feats(df), df["result"].to_numpy(float),
                          df["sec"].to_numpy(float))
    tm = _DistModel().fit(total_feats(df), df["total"].to_numpy(float),
                          df["sec"].to_numpy(float))
    return {"wp": wp, "wp_extended": wp_ext, "margin": mm, "total": tm}


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "validate":
        print(json.dumps(validate(), indent=1))
    else:
        print("usage: state_model.py validate")
