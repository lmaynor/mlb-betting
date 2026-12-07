"""Day 2: drive-outcome model + clock + transition tables (RUL-20261203-C sec. 1B/1D).

Everything here is fit on drives from seasons < s for fold s. Market data is
never touched. Components:

  * natural cubic spline basis on start_yardline_100 (knots 90/75/50/30/10);
  * L2 multinomial logistic over the 8 terminal outcomes (END_HALF is clock
    truncation, not a model class), C frozen from a burn-in-only selection;
  * empirical <120s compressed table (9 classes incl. END_HALF) for drives
    starting with <=120s in the half, outcomes + durations;
  * log-normal drive-duration model (outcome, yardline, pace sum, hurry-up);
  * kickoff-receipt start-yardline samples by rule era (pre-2024 / 2024 /
    2025+), and next-drive start samples for non-scoring outcomes by
    (outcome, 10-yard start bin), same-half consecutive pairs only.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

OUTCOMES = ["TD_OFF", "FG_GOOD", "FG_MISS", "PUNT", "TURNOVER",
            "DOWNS_FAIL", "DEF_TD", "SAFETY"]
KNOTS = np.array([10.0, 30.0, 50.0, 75.0, 90.0])


def spline_basis(x: np.ndarray) -> np.ndarray:
    """Natural cubic spline basis for knots KNOTS (Hastie et al. form)."""
    x = np.asarray(x, dtype=float)
    K = len(KNOTS)
    cols = [x]
    for j in range(K - 2):
        kj, kK, kKm1 = KNOTS[j], KNOTS[-1], KNOTS[-2]
        d_j = (np.clip(x - kj, 0, None) ** 3 - np.clip(x - kK, 0, None) ** 3) / (kK - kj)
        d_K = (np.clip(x - kKm1, 0, None) ** 3 - np.clip(x - kK, 0, None) ** 3) / (kK - kKm1)
        cols.append(d_j - d_K)
    return np.column_stack(cols)


FEAT_NAMES = ["eff_diff", "tov_diff", "rz_diff", "pace_diff"]


def state_features(poss_diff: np.ndarray, half_sec: np.ndarray) -> np.ndarray:
    """Score-differential and time state (ruling sec. 1B names both as model
    inputs; the end-of-half states are where the naive model dies)."""
    pd_s = np.clip(poss_diff, -24, 24) / 24.0
    time_frac = np.clip(half_sec, 0, 1800) / 1800.0
    late300 = (half_sec <= 300).astype(float)
    close_late = late300 * (np.abs(poss_diff) <= 8).astype(float)
    return np.column_stack([pd_s, time_frac, late300, close_late])


def design_matrix(df: pd.DataFrame) -> np.ndarray:
    S = spline_basis(df["start_yardline_100"].to_numpy())
    base = df[FEAT_NAMES].to_numpy(dtype=float)
    extra = np.column_stack([
        df["is_home"].to_numpy(dtype=float),
        df["is_dome"].to_numpy(dtype=float),
        df["trailing_hurryup"].to_numpy(dtype=float),
        df["leading_protect"].to_numpy(dtype=float),
    ])
    state = state_features(df["poss_diff"].to_numpy(dtype=float),
                           df["start_half_sec"].to_numpy(dtype=float))
    return np.hstack([S, base, extra, state])


def _standardize_fit(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd[sd == 0] = 1.0
    return mu, sd


def select_C(drives_feat: pd.DataFrame) -> float:
    """C from {0.05, 0.2, 1.0}: fit 2018-2019, validate log-loss on 2020."""
    tr = drives_feat[(drives_feat["season"].isin([2018, 2019]))
                     & (drives_feat["outcome"] != "END_HALF")]
    va = drives_feat[(drives_feat["season"] == 2020)
                     & (drives_feat["outcome"] != "END_HALF")]
    Xtr_raw, ytr = design_matrix(tr), tr["outcome"].to_numpy()
    mu, sd = _standardize_fit(Xtr_raw)
    Xtr = (Xtr_raw - mu) / sd
    Xva = (design_matrix(va) - mu) / sd
    yva = va["outcome"].to_numpy()
    best, best_ll = None, np.inf
    for C in (0.05, 0.2, 1.0):
        m = LogisticRegression(C=C, max_iter=1000)
        m.fit(Xtr, ytr)
        p = np.clip(m.predict_proba(Xva), 1e-9, 1)
        idx = {c: i for i, c in enumerate(m.classes_)}
        ll = -np.mean([np.log(p[i, idx[y]]) for i, y in enumerate(yva)])
        if ll < best_ll:
            best, best_ll = C, ll
    return float(best)


def era_of(season: int) -> int:
    return 0 if season < 2024 else (1 if season == 2024 else 2)


class FoldModel:
    """All fitted objects for one walk-forward fold (trained on seasons < s)."""

    def __init__(self, drives: pd.DataFrame, drives_feat: pd.DataFrame, C: float):
        tr = drives_feat[drives_feat["outcome"] != "END_HALF"]
        X_raw = design_matrix(tr)
        self.x_mu, self.x_sd = _standardize_fit(X_raw)
        self.clf = LogisticRegression(C=C, max_iter=1000)
        self.clf.fit((X_raw - self.x_mu) / self.x_sd, tr["outcome"].to_numpy())
        self.classes = list(self.clf.classes_)
        # --- <120s compressed table (outcomes incl END_HALF + durations) ---
        late = drives[(drives["start_half_sec"] <= 120)
                      & drives["duration_s"].notna()
                      & (drives["duration_s"] > 0)]
        self.late_outcomes = late["outcome"].value_counts(normalize=True)
        self.late_durations = {
            o: g["duration_s"].to_numpy() for o, g in late.groupby("outcome")}
        self.late_duration_all = late["duration_s"].to_numpy()
        # --- late-close empirical table (<=300s, |diff| <= 8, either half):
        # outcomes + durations sampled jointly per clock band; pool for a
        # band = actual late-close drives that started with no more than
        # band_hi + 60 seconds (the simulator's truncation conversion
        # handles any excess duration). See PREREG deviation note.
        lc = drives[drives["duration_s"].notna() & (drives["duration_s"] > 0)
                    & (drives["start_half_sec"] <= 300)
                    & (drives["home_diff_start"].abs() <= 8)].copy()
        # possessor-view diff bucket: the leader kills clock, the tied /
        # trailing team attacks -- pooling the signs destroys the table
        lc["poss_diff"] = np.where(lc["is_home"], lc["home_diff_start"],
                                   -lc["home_diff_start"])
        lc["bucket"] = np.where(lc["poss_diff"] > 0, "lead",
                                np.where(lc["poss_diff"] < 0, "trail", "tied"))
        # Pools are clock-WINDOWED (start within +-45s of the band center):
        # a drive that started with 30s left carries no information about
        # a drive starting with 180s -- its END_HALF duration IS its start
        # clock, and replaying it at a longer clock would eat the whole
        # remaining half. (QA round: pooled-by-ceiling bands put 25%
        # END_HALF into tied states where the actual first-drive rate is
        # ~0%.)
        # Keys: (half, bucket, clock center, timeouts-high). Fallback chain
        # for thin cells: drop the timeout split, then the half split,
        # then use the bucket overall. Timeouts are a GameState field in
        # the design; a team holding 2-3 timeouts plays a different (faster)
        # endgame than one with 0-1, and response drives late are
        # disproportionately by teams that saved theirs.
        lc["to_high"] = np.where(lc["is_home"],
                                 lc["to_home_start"], lc["to_away_start"]) >= 2
        self.lc_centers = (20, 50, 80, 110, 150, 210, 270)
        self.lc_bands: dict[tuple, tuple[np.ndarray, np.ndarray]] = {}
        for center in self.lc_centers:
            win = 25 if center <= 110 else 45
            for half in (1, 2):
                for b in ("lead", "tied", "trail"):
                    base = lc[(lc["start_half_sec"] >= center - win)
                              & (lc["start_half_sec"] <= center + win)
                              & (lc["bucket"] == b)]
                    for th in (True, False):
                        pool = base[(base["half"] == half) & (base["to_high"] == th)]
                        if len(pool) < 40:
                            pool = base[base["half"] == half]
                        if len(pool) < 40:
                            pool = base
                        if len(pool) < 40:
                            pool = lc[lc["bucket"] == b]
                        self.lc_bands[(half, b, center, th)] = (
                            pool["outcome"].to_numpy(),
                            pool["duration_s"].to_numpy())
        # --- duration model (log-normal, OLS on log duration) ---
        dur = drives[(drives["outcome"] != "END_HALF")
                     & drives["duration_s"].notna()
                     & (drives["duration_s"] > 0)].merge(
            drives_feat[["game_id", "fixed_drive", "pace_sum", "trailing_hurryup",
                         "late_close"]],
            on=["game_id", "fixed_drive"], how="left")
        dur["pace_sum"] = dur["pace_sum"].fillna(22.0)
        dur["hurry"] = dur["trailing_hurryup"].fillna(False)
        dur["late_close"] = dur["late_close"].fillna(False)
        Xd = np.column_stack([
            np.ones(len(dur)),
            pd.get_dummies(dur["outcome"]).reindex(columns=OUTCOMES, fill_value=0).to_numpy(dtype=float),
            dur["start_yardline_100"].to_numpy() / 100.0,
            dur["pace_sum"].to_numpy(),
            dur["hurry"].to_numpy(dtype=float),
            dur["late_close"].to_numpy(dtype=float),
        ])
        self.dur_cols = Xd.shape[1]
        y = np.log(np.clip(dur["duration_s"].to_numpy(), 5, None) + 1.0)
        self.dur_beta, *_ = np.linalg.lstsq(Xd, y, rcond=None)
        self.dur_sd = float(np.std(y - Xd @ self.dur_beta))
        # --- kickoff receipt starts by era ---
        ko = drives[drives["starts_with_kickoff"]]
        self.kickoff = {e: g["start_yardline_100"].to_numpy()
                        for e, g in ko.groupby(ko["season"].map(era_of))}
        # --- next-drive starts after non-scoring outcomes (same half) ---
        dd = drives.sort_values(["game_id", "fixed_drive"]).copy()
        dd["next_start"] = dd.groupby("game_id")["start_yardline_100"].shift(-1)
        dd["next_half"] = dd.groupby("game_id")["half"].shift(-1)
        pairs = dd[(dd["outcome"].isin(["PUNT", "TURNOVER", "FG_MISS", "DOWNS_FAIL"]))
                   & (dd["next_half"] == dd["half"]) & dd["next_start"].notna()]
        pairs = pairs.assign(bin=(pairs["start_yardline_100"] // 10).astype(int))
        self.trans = {(o, int(b)): g["next_start"].to_numpy()
                      for (o, b), g in pairs.groupby(["outcome", "bin"])}
        self.trans_by_outcome = {o: g["next_start"].to_numpy()
                                 for o, g in pairs.groupby("outcome")}

    # -- prediction helpers used by the simulator -------------------------
    def outcome_probs(self, X: np.ndarray) -> np.ndarray:
        return self.clf.predict_proba((X - self.x_mu) / self.x_sd)

    def sample_duration(self, outcome_idx: np.ndarray, yl: np.ndarray,
                        pace_sum: np.ndarray, hurry: np.ndarray,
                        late_close: np.ndarray,
                        rng: np.random.Generator) -> np.ndarray:
        n = len(outcome_idx)
        Xd = np.zeros((n, self.dur_cols))
        Xd[:, 0] = 1.0
        for k, o in enumerate(OUTCOMES):
            Xd[outcome_idx == k, 1 + k] = 1.0
        Xd[:, 9] = yl / 100.0
        Xd[:, 10] = pace_sum
        Xd[:, 11] = hurry.astype(float)
        Xd[:, 12] = late_close.astype(float)
        mu = Xd @ self.dur_beta
        return np.exp(rng.normal(mu, self.dur_sd)) - 1.0

    def sample_late_close(self, clocks: np.ndarray, poss_diffs: np.ndarray,
                          halves: np.ndarray, poss_timeouts: np.ndarray,
                          rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
        """Joint (outcome, duration) draws from the late-close table,
        conditioned on clock window, possessor-view diff bucket, half,
        and whether the possessing team holds 2+ timeouts."""
        clocks = np.asarray(clocks, dtype=float)
        poss_diffs = np.asarray(poss_diffs, dtype=float)
        out = np.empty(len(clocks), dtype=object)
        dur = np.zeros(len(clocks))
        centers = np.array(self.lc_centers)
        band = centers[np.argmin(np.abs(clocks[:, None] - centers[None, :]), axis=1)]
        bucket = np.where(poss_diffs > 0, "lead",
                          np.where(poss_diffs < 0, "trail", "tied"))
        to_high = np.asarray(poss_timeouts) >= 2
        halves = np.where(np.asarray(halves) == 3, 2, np.asarray(halves))
        for c in centers:
            for half in (1, 2):
                for bk in ("lead", "tied", "trail"):
                    for th in (True, False):
                        sel = ((band == c) & (bucket == bk)
                               & (to_high == th) & (halves == half))
                        if not sel.any():
                            continue
                        outcomes, durations = self.lc_bands[(half, bk, int(c), th)]
                        ii = rng.integers(0, len(outcomes), int(sel.sum()))
                        out[sel] = outcomes[ii]
                        dur[sel] = durations[ii]
        return out, dur

    def sample_kickoff(self, era: int, n: int, rng: np.random.Generator) -> np.ndarray:
        arr = self.kickoff.get(era)
        if arr is None:  # era unseen in training (cannot happen for our folds)
            arr = np.concatenate(list(self.kickoff.values()))
        return rng.choice(arr, size=n)

    def sample_next_start(self, outcome: str, yl: float,
                          rng: np.random.Generator) -> float:
        arr = self.trans.get((outcome, int(yl // 10)))
        if arr is None or len(arr) < 30:
            arr = self.trans_by_outcome[outcome]
        return float(rng.choice(arr))

    def sample_next_start_vec(self, outcomes: np.ndarray, yl: np.ndarray,
                              rng: np.random.Generator) -> np.ndarray:
        out = np.empty(len(outcomes))
        for o in ("PUNT", "TURNOVER", "FG_MISS", "DOWNS_FAIL"):
            m = outcomes == o
            if not m.any():
                continue
            bins = (yl[m] // 10).astype(int)
            vals = np.empty(m.sum())
            for b in np.unique(bins):
                mb = bins == b
                arr = self.trans.get((o, int(b)))
                if arr is None or len(arr) < 30:
                    arr = self.trans_by_outcome[o]
                vals[mb] = rng.choice(arr, size=mb.sum())
            out[m] = vals
        return out

    def sample_late(self, n: int, rng: np.random.Generator):
        """<120s table: returns (outcome array, duration array)."""
        cats = self.late_outcomes.index.to_numpy()
        probs = self.late_outcomes.to_numpy()
        o = rng.choice(cats, size=n, p=probs)
        dur = np.empty(n)
        for c in cats:
            m = o == c
            if m.any():
                arr = self.late_durations.get(c, self.late_duration_all)
                dur[m] = rng.choice(arr, size=m.sum())
        return o, dur
