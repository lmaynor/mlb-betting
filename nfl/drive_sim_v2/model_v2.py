"""v2 variant: late-close empirical table with a response-possession state.

FoldModelV2 extends v1's FoldModel with one extra conditioning dimension
on the late-close table (self.lc_bands_resp): whether the immediately
preceding drive in the same half also started in the late-close class
(<=300s in the half, |score diff| <= 8) and failed to score for the
possessing team (outcome not in {TD_OFF, FG_GOOD} and pts_for == 0).
Everything else is inherited from v1 unchanged.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from nfl.drive_sim.model import FoldModel

_SCORED = ("TD_OFF", "FG_GOOD")


class FoldModelV2(FoldModel):
    """v1 fold model plus the response-conditioned late-close table."""

    def __init__(self, drives: pd.DataFrame, drives_feat: pd.DataFrame, C: float):
        super().__init__(drives, drives_feat, C)
        # --- late-close candidates, recomputed exactly as v1 builds lc ---
        lc = drives[drives["duration_s"].notna() & (drives["duration_s"] > 0)
                    & (drives["start_half_sec"] <= 300)
                    & (drives["home_diff_start"].abs() <= 8)].copy()
        lc["poss_diff"] = np.where(lc["is_home"], lc["home_diff_start"],
                                   -lc["home_diff_start"])
        lc["bucket"] = np.where(lc["poss_diff"] > 0, "lead",
                                np.where(lc["poss_diff"] < 0, "trail", "tied"))
        lc["to_high"] = np.where(lc["is_home"],
                                 lc["to_home_start"], lc["to_away_start"]) >= 2
        # --- prev_failed: the immediately preceding drive in the same game
        # (full drives frame, sorted by game/drive) also started in the
        # late-close class in the SAME half and failed to score. ---
        dd = drives.sort_values(["game_id", "fixed_drive"])
        prev_half = dd.groupby("game_id")["half"].shift(1)
        prev_clock = dd.groupby("game_id")["start_half_sec"].shift(1)
        prev_hdiff = dd.groupby("game_id")["home_diff_start"].shift(1)
        prev_outcome = dd.groupby("game_id")["outcome"].shift(1)
        prev_pts = dd.groupby("game_id")["pts_for"].shift(1)
        prev_failed_all = (
            (prev_half == dd["half"])
            & (prev_clock <= 300)
            & (prev_hdiff.abs() <= 8)
            & (~prev_outcome.isin(_SCORED))
            & (prev_pts == 0)
        ).fillna(False).astype(int)
        lc["prev_failed"] = prev_failed_all.reindex(lc.index).fillna(0).astype(int)
        # --- response-conditioned pools: v1 banding + v1 fallback chain
        # with one extra first level. Chain, in order:
        #   (half, bucket, center, to_high, prev_failed) >= 40
        #   drop prev_failed: (half, bucket, center, to_high) >= 40
        #   drop to_high split: (half, bucket, center) >= 40
        #   drop half split: (bucket, center) >= 40   [v1's third fallback]
        #   bucket overall (all late-close candidates in the bucket)
        # An entry is stored for every key after fallback resolution.
        self.lc_bands_resp: dict[tuple, tuple[np.ndarray, np.ndarray]] = {}
        for center in self.lc_centers:
            win = 25 if center <= 110 else 45
            for half in (1, 2):
                for b in ("lead", "tied", "trail"):
                    base = lc[(lc["start_half_sec"] >= center - win)
                              & (lc["start_half_sec"] <= center + win)
                              & (lc["bucket"] == b)]
                    for th in (True, False):
                        for pf in (False, True):
                            pool = base[(base["half"] == half)
                                        & (base["to_high"] == th)
                                        & (base["prev_failed"] == int(pf))]
                            if len(pool) < 40:
                                pool = base[(base["half"] == half)
                                            & (base["to_high"] == th)]
                            if len(pool) < 40:
                                pool = base[base["half"] == half]
                            if len(pool) < 40:
                                pool = base
                            if len(pool) < 40:
                                pool = lc[lc["bucket"] == b]
                            self.lc_bands_resp[(half, b, center, th, pf)] = (
                                pool["outcome"].to_numpy(),
                                pool["duration_s"].to_numpy())

    def sample_late_close_v2(self, clocks: np.ndarray, poss_diffs: np.ndarray,
                             halves: np.ndarray, poss_timeouts: np.ndarray,
                             prev_failed, rng: np.random.Generator
                             ) -> tuple[np.ndarray, np.ndarray]:
        """Joint (outcome, duration) draws from the response-conditioned
        late-close table: v1's sample_late_close grouping plus the
        prev_failed boolean."""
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
        pf_in = np.asarray(prev_failed)
        if pf_in.ndim == 0:
            pf_arr = np.full(len(clocks), bool(pf_in))
        else:
            pf_arr = pf_in.astype(bool)
        for c in centers:
            for half in (1, 2):
                for bk in ("lead", "tied", "trail"):
                    for th in (True, False):
                        for pf in (True, False):
                            sel = ((band == c) & (bucket == bk)
                                   & (to_high == th) & (halves == half)
                                   & (pf_arr == pf))
                            if not sel.any():
                                continue
                            outcomes, durations = self.lc_bands_resp[
                                (half, bk, int(c), th, pf)]
                            ii = rng.integers(0, len(outcomes), int(sel.sum()))
                            out[sel] = outcomes[ii]
                            dur[sel] = durations[ii]
        return out, dur
