#!/usr/bin/env python3
"""WP model v2 components for the improvement pass (2026-11-29).

WP ONLY -- no market prices anywhere in this module.

Holds the pieces the v2 artifact needs at load time:
  - feature-set definitions (candidate feature groups),
  - interaction-feature derivation (candidate 3c),
  - calibrator classes (isotonic / recency-weighted isotonic /
    Platt + home terms),
  - the endgame blend weight (candidate 4),
  - WPModelV2: booster + calibrator (+ optional endgame head), with
    the same predict()/predict_raw() surface as wp_model.LearnedWP
    so the wp_eval harness patterns carry over.

The v1 artifact (wp_model_artifact.joblib) is untouched; v2 lives in
wp_model_artifact_v2.joblib and is produced by wp_improve.py only if
the improvement protocol's final read beats v1.
"""
import numpy as np
import pandas as pd

from wp_model import FEATURES as BASE_FEATURES

# ------------------------------------------------------------ feature groups

LINEUP_FEATURES = [
    "lu_rapm_home", "lu_rapm_away", "lu_rapm_sum_diff", "lu_bpm_diff",
    "lu_orapm_diff", "lu_drapm_diff", "lu_rapm_max_diff",
    "lu_rapm_min_diff", "lu_off_rapm", "lu_def_rapm", "lu_resolved",
]

FOUL_FEATURES = [
    "foul_max_home", "foul_max_away", "foul_max_diff",
    "foul_n4_home", "foul_n4_away", "foul_n4_diff",
    "foul_n5_home", "foul_n5_away",
    "foul_sum_home", "foul_sum_away",
    "star_fouls_home", "star_fouls_away",
    "star_on_home", "star_on_away",
]

HOMEINT_FEATURES = [
    "ix_anchor_stern", "ix_net_stern", "ix_net_late",
    "ix_rest_stern", "ix_anchor_margin",
]


def derive_ix(df):
    """(Re)compute the candidate-3c interaction features in place from
    base columns. Must be called after anchor_wp / stern_wp are final
    for the frame (e.g. on jump pre-frames after the stern override)."""
    anchor = df["anchor_wp"].to_numpy(dtype=float)
    stern = df["stern_wp"].to_numpy(dtype=float)
    df["ix_anchor_stern"] = anchor * stern
    df["ix_net_stern"] = df["exp_net_diff"].to_numpy(dtype=float) * stern
    df["ix_net_late"] = (df["exp_net_diff"].to_numpy(dtype=float)
                         * (df["period"].to_numpy() >= 3))
    df["ix_rest_stern"] = df["rest_diff"].to_numpy(dtype=float) * stern
    df["ix_anchor_margin"] = (anchor - 0.5) * df["margin"].to_numpy(dtype=float)
    return df


# ------------------------------------------------------------ calibrators

def _logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


class IsoCalibrator:
    """Plain isotonic on the calibration slice (the v1 method)."""

    kind = "isotonic"

    def fit(self, raw, y, states=None, sample_weight=None):
        from sklearn.isotonic import IsotonicRegression
        self.iso_ = IsotonicRegression(out_of_bounds="clip")
        self.iso_.fit(np.asarray(raw, dtype=float),
                      np.asarray(y, dtype=float),
                      sample_weight=sample_weight)
        return self

    def predict(self, raw, states=None):
        return self.iso_.predict(np.asarray(raw, dtype=float))


class RecencyIsoCalibrator(IsoCalibrator):
    """Isotonic with exponential recency weights inside the calib
    slice (candidate 3a). Half-life in days, set at construction."""

    kind = "isotonic_recency"

    def __init__(self, half_life_days=45.0):
        self.half_life_days = half_life_days

    def fit(self, raw, y, states=None, sample_weight=None):
        dates = pd.to_datetime(states["game_date"])
        age_days = (dates.max() - dates).dt.days.to_numpy(dtype=float)
        w = 0.5 ** (age_days / self.half_life_days)
        return super().fit(raw, y, states=states, sample_weight=w)


class PlattTermsCalibrator:
    """Logistic recalibration on [logit(raw), anchor terms]
    (candidate 3b): lets the correction differ for home favorites vs
    home underdogs, which a one-dimensional isotonic cannot express."""

    kind = "platt_terms"

    @staticmethod
    def _design(raw, states):
        lg = _logit(raw)
        anchor = states["anchor_wp"].to_numpy(dtype=float)
        fav = (anchor >= 0.5).astype(float)
        return np.column_stack([lg, anchor - 0.5, fav, lg * fav])

    def fit(self, raw, y, states=None, sample_weight=None):
        from sklearn.linear_model import LogisticRegression
        X = self._design(raw, states)
        self.lr_ = LogisticRegression(max_iter=1000, C=1.0)
        self.lr_.fit(X, np.asarray(y, dtype=float),
                     sample_weight=sample_weight)
        return self

    def predict(self, raw, states=None):
        return self.lr_.predict_proba(self._design(raw, states))[:, 1]


CALIBRATORS = {
    "isotonic": IsoCalibrator,
    "isotonic_recency": RecencyIsoCalibrator,
    "platt_terms": PlattTermsCalibrator,
}


# ------------------------------------------------------------ endgame head

def endgame_mask(df):
    """The endgame regime: final 3:00 of Q4 or any OT period,
    |margin| <= 10."""
    late = ((df["period"] == 4) | (df["period"] >= 5)) & (df["clock_sec"] <= 180)
    return (late & (df["margin"].abs() <= 10)).to_numpy()


def blend_weight(df):
    """Smooth regime weight in [0, 1]: ramps in over clock 240->180s
    and |margin| 14->10, Q4/OT only. No hard cliff at the boundary."""
    period = df["period"].to_numpy(dtype=float)
    clock = df["clock_sec"].to_numpy(dtype=float)
    margin = np.abs(df["margin"].to_numpy(dtype=float))
    w_t = np.clip((240.0 - clock) / 60.0, 0.0, 1.0)
    w_m = np.clip((14.0 - margin) / 4.0, 0.0, 1.0)
    w = w_t * w_m
    return np.where(period >= 4, w, 0.0)


# ------------------------------------------------------------ the model

class WPModelV2:
    """Booster + calibrator (+ optional endgame head with blending).

    predict(states) mirrors wp_model.LearnedWP.predict; the states
    frame must carry every column in self.features plus anchor_wp
    (needed by the platt_terms calibrator and the ix features).
    """

    def __init__(self, features, calibrator_kind="isotonic"):
        self.features = list(features)
        self.calibrator_kind = calibrator_kind
        self.booster_ = None
        self.best_iter_ = None
        self.calibrator_ = None
        self.head_booster_ = None
        self.head_best_iter_ = None
        self.head_calibrator_ = None
        self.fit_counts_ = {}

    def predict_raw(self, states):
        return self.booster_.predict(states[self.features],
                                     num_iteration=self.best_iter_)

    def predict(self, states):
        raw = self.predict_raw(states)
        p = self.calibrator_.predict(raw, states)
        if self.head_booster_ is not None:
            w = blend_weight(states)
            if np.any(w > 0):
                raw_h = self.head_booster_.predict(
                    states[self.features],
                    num_iteration=self.head_best_iter_)
                p_h = self.head_calibrator_.predict(raw_h, states)
                p = (1.0 - w) * p + w * p_h
        return np.clip(p, 1e-6, 1 - 1e-6)


def load_v2(path=None):
    import os

    import joblib
    if path is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "wp_model_artifact_v2.joblib")
    return joblib.load(path)
