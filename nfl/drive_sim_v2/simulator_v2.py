"""Day 3 v2 variant: vectorized drive-by-drive simulator with the
response-possession late-close state (see model_v2.FoldModelV2).

Single entry point: simulate_from_state_v2(state, params, model, n_sims, rng).
Identical to v1's simulator except that each sim carries an lc_failed
flag -- whether its immediately preceding drive started in the late-close
class and failed to score -- which conditions the late-close table draws
and is cleared whenever the half changes.
Pregame is the opening-kickoff state; the same function prices any
drive-boundary live state. All n_sims paths advance together in numpy;
per-game loops live in the grading harness, never all games at once.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from nfl.drive_sim.model import OUTCOMES, era_of, spline_basis, state_features

CHART_2PT = {-16, -15, -11, -10, -8, -5, -2, 1, 4, 5}
XP_RATE = 0.945
TP_RATE = 0.475
ONSIDE_RATE = 0.06
MAX_DRIVES = 60


@dataclass
class GameState:
    half: int                       # 1, 2, 3 = OT
    clock_remaining_s: float        # seconds left in the half
    score_diff: int                 # home - away
    total_points: int
    possession_home: bool
    start_yardline_100: float | None   # None only for a pregame opening kickoff
    timeouts_home: int = 3
    timeouts_away: int = 3
    receiving_2h_home: bool = True
    ot_state: int = 0               # pre-2025 OT phase tracker (see simulator)
    ot_poss_home: int = 0
    ot_poss_away: int = 0
    mid_drive_down: int | None = None      # v2 live slots, unused in v1
    mid_drive_ydstogo: float | None = None


@dataclass
class TeamParams:
    O: float
    DefStr: float
    tov_off: float
    tov_forced: float
    rz: float
    rz_allowed: float
    pace: float


@dataclass
class GameParams:
    home: TeamParams
    away: TeamParams
    is_dome: bool
    season: int


def _design(yl, eff, tov, rz, pace_diff, is_home, is_dome, hurry, protect,
            poss_diff, clock):
    yl = np.asarray(yl, dtype=float)
    n = len(yl)

    def col(v):
        a = np.asarray(v, dtype=float)
        return np.full(n, float(a)) if a.ndim == 0 else a

    S = spline_basis(yl)
    X = np.column_stack([col(eff), col(tov), col(rz),
                         col(pace_diff), col(is_home),
                         col(is_dome), col(hurry),
                         col(protect)])
    ST = state_features(np.asarray(poss_diff, dtype=float),
                        np.asarray(clock, dtype=float))
    return np.hstack([S, X, ST])


ZONE_EDGES = [0.0, 25.0, 50.0, 75.0, 100.0]
TRACE_OUTCOMES = OUTCOMES + ["END_HALF"]
_TRACE_ARR = np.array(TRACE_OUTCOMES)
_TRACE_SORTED_IDX = np.argsort(_TRACE_ARR)
_TRACE_SORTED = _TRACE_ARR[_TRACE_SORTED_IDX]


def simulate_from_state_v2(state: GameState, params: GameParams, model,
                        n_sims: int, rng: np.random.Generator,
                        trace: bool = False) -> dict:
    era = era_of(params.season)
    ot_2025 = params.season >= 2025
    n = n_sims
    half = np.full(n, state.half, dtype=np.int8)
    clock = np.full(n, float(state.clock_remaining_s))
    diff = np.full(n, float(state.score_diff))
    total = np.full(n, float(state.total_points))
    poss = np.full(n, bool(state.possession_home))
    yl = np.full(n, 75.0 if state.start_yardline_100 is None
                 else float(state.start_yardline_100))
    if state.start_yardline_100 is None:
        yl = model.sample_kickoff(era, n, rng).astype(float)
    to_h = np.full(n, state.timeouts_home, dtype=np.int8)
    to_a = np.full(n, state.timeouts_away, dtype=np.int8)
    ot_state = np.full(n, state.ot_state, dtype=np.int8)
    ot_ph = np.full(n, state.ot_poss_home, dtype=np.int8)
    ot_pa = np.full(n, state.ot_poss_away, dtype=np.int8)
    active = np.ones(n, dtype=bool)
    n_drives = np.zeros(n, dtype=np.int16)
    pts_f2_h1 = np.zeros(n)
    pts_f2_h2 = np.zeros(n)
    went_ot = half == 3
    lc_failed = np.zeros(n, dtype=bool)
    zone_counts = np.zeros((4, len(TRACE_OUTCOMES)), dtype=np.int64)

    H, A = params.home, params.away

    def team_arrays(mask_poss):
        """Per-sim strength differentials for the possessing team."""
        eff = np.where(mask_poss, H.O - A.DefStr, A.O - H.DefStr)
        tov = np.where(mask_poss, H.tov_off - A.tov_forced,
                       A.tov_off - H.tov_forced)
        rz = np.where(mask_poss, H.rz - A.rz_allowed, A.rz - H.rz_allowed)
        pd_ = np.where(mask_poss, H.pace - A.pace, A.pace - H.pace)
        ps = np.where(mask_poss, H.pace + A.pace, A.pace + H.pace)
        return eff, tov, rz, pd_, ps

    for _ in range(MAX_DRIVES):
        if not active.any():
            break
        # ---- half transitions for active sims out of clock ----
        trans = active & (clock <= 0)
        if trans.any():
            t1 = trans & (half == 1)
            half[t1] = 2
            clock[t1] = 1800.0
            poss[t1] = state.receiving_2h_home
            yl[t1] = model.sample_kickoff(era, int(t1.sum()), rng)
            to_h[t1] = 3
            to_a[t1] = 3
            lc_failed[t1] = False
            t2 = trans & (half == 2) & (diff == 0)
            half[t2] = 3
            clock[t2] = 600.0
            poss[t2] = rng.random(int(t2.sum())) < 0.5
            yl[t2] = model.sample_kickoff(era, int(t2.sum()), rng)
            to_h[t2] = 2
            to_a[t2] = 2
            ot_state[t2] = 0
            ot_ph[t2] = 0
            ot_pa[t2] = 0
            lc_failed[t2] = False
            went_ot |= t2
            # whatever is still out of clock and was not transitioned is over
            done = active & (clock <= 0) & ~t1 & ~t2
            active[done] = False
            if not active.any():
                break
        run = active & (clock > 0)
        if not run.any():
            continue
        idx = np.where(run)[0]
        m = len(idx)
        p_poss = poss[idx]
        p_half = half[idx]
        p_clock = clock[idx]
        p_diff = diff[idx]
        p_yl = yl[idx]
        eff, tov, rz, pdiff, psum = team_arrays(poss)
        eff, tov, rz, pdiff, psum = eff[idx], tov[idx], rz[idx], pdiff[idx], psum[idx]
        poss_diff = np.where(p_poss, p_diff, -p_diff)   # from possessor's view
        hurry = (poss_diff < 0) & (p_clock <= 180)
        protect = (p_half == 2) & (poss_diff >= 9) & (p_clock <= 300)
        opp_to = np.where(p_poss, to_a[idx], to_h[idx])

        # ---- kneel rules (ruling sec. 1E) ----
        kneel = np.zeros(m, dtype=bool)
        lead_clock = 40.0 * (3 - opp_to) + 40.0
        kneel |= (p_half == 2) & (poss_diff > 0) & (p_clock <= lead_clock)
        h1k = (p_half == 1) & (p_yl >= 75) & (p_clock <= 35)
        kneel |= h1k & (rng.random(m) < 0.85)

        # ---- sample outcomes + durations ----
        outcome = np.empty(m, dtype=object)
        dur = np.zeros(m)
        lc_mask = (~kneel) & (p_clock <= 300) & (np.abs(poss_diff) <= 8)
        late = (~kneel) & (~lc_mask) & (p_clock <= 120)
        normal = (~kneel) & (~lc_mask) & (~late)
        if normal.any():
            j = np.where(normal)[0]
            X = _design(p_yl[j], eff[j], tov[j], rz[j], pdiff[j],
                        p_poss[j].astype(float), float(params.is_dome),
                        hurry[j].astype(float), protect[j].astype(float),
                        poss_diff[j], p_clock[j])
            probs = model.outcome_probs(X)
            u = rng.random(len(j))
            oi = (np.cumsum(probs, axis=1) < u[:, None]).sum(axis=1)
            oi = np.clip(oi, 0, len(model.classes) - 1)
            outcome[j] = np.array(model.classes, dtype=object)[oi]
            # duration dummies are in canonical OUTCOMES order, not the
            # classifier's class order: remap before sampling durations
            oi_canon = np.array([OUTCOMES.index(c) for c in model.classes])[oi]
            late_close = (np.abs(poss_diff[j]) <= 8) & (p_clock[j] <= 300)
            dur[j] = model.sample_duration(oi_canon, p_yl[j], psum[j], hurry[j],
                                           late_close, rng)
            # clock truncation: drive consumes the rest of the half, no score
            trunc = dur[j] >= p_clock[j]
            oj = outcome[j]
            oj[trunc] = "END_HALF"
            outcome[j] = oj
            dur[j] = np.where(trunc, p_clock[j], dur[j])
        if lc_mask.any():
            j = np.where(lc_mask)[0]
            poss_to = np.where(p_poss[j], to_h[idx][j], to_a[idx][j])
            o, d = model.sample_late_close_v2(p_clock[j], poss_diff[j],
                                              p_half[j], poss_to,
                                              lc_failed[idx][j], rng)
            trunc = d >= p_clock[j]
            o = np.where(trunc, "END_HALF", o)
            d = np.where(trunc, p_clock[j], d)
            # an END_HALF drive consumes the rest of the half by definition
            d = np.where(o == "END_HALF", p_clock[j], d)
            outcome[j] = o
            dur[j] = d
        if late.any():
            j = np.where(late)[0]
            o, d = model.sample_late(len(j), rng)
            outcome[j] = o
            dur[j] = np.where(o == "END_HALF", p_clock[j],
                               np.minimum(d, p_clock[j]))
        outcome[kneel] = "END_HALF"
        dur[kneel] = p_clock[kneel]
        if trace:
            zones = np.clip(np.digitize(p_yl, ZONE_EDGES[1:-1]), 0, 3)
            oidx = _TRACE_SORTED_IDX[np.searchsorted(_TRACE_SORTED, outcome)]
            np.add.at(zone_counts, (zones, oidx), 1)

        # ---- scoring ----
        pts_for = np.zeros(m)
        pts_against = np.zeros(m)
        is_td_off = outcome == "TD_OFF"
        is_def_td = outcome == "DEF_TD"
        for mask_td, scorer_is_poss in ((is_td_off, True), (is_def_td, False)):
            if not mask_td.any():
                continue
            j = np.where(mask_td)[0]
            # post-TD diff from the SCORING team's perspective
            if scorer_is_poss:
                d_after = poss_diff[j] + 6
            else:
                d_after = -poss_diff[j] + 6
            conv = np.ones(len(j))
            try2 = (p_half[j] >= 2) & np.isin(d_after, list(CHART_2PT))
            # in OT sudden-death phases the try is skipped when the TD wins;
            # the XP/2pt only matters for the final margin, so apply normal
            # rules except pre-2025 OT state 0/2 where a TD ends the game.
            skip = (p_half[j] == 3) & (not ot_2025) & np.isin(ot_state[idx][j], [0, 2])
            conv[skip] = 0.0
            u = rng.random(len(j))
            conv[try2] = np.where(u[try2] < TP_RATE, 2.0, 0.0)
            kick = (~try2) & (~skip)
            conv[kick] = np.where(u[kick] < XP_RATE, 1.0, 0.0)
            if scorer_is_poss:
                pts_for[j] = 6.0 + conv
            else:
                pts_against[j] = 6.0 + conv
        pts_for[outcome == "FG_GOOD"] = 3.0
        pts_against[outcome == "SAFETY"] = 2.0

        # ---- response-possession state update ----
        # lc_failed for the next drive: this drive started in the
        # late-close class (pre-drive clock / possessor-view diff, the
        # lc_mask eligibility condition, evaluated for every run sim)
        # and failed to score for the possessor. Drives that started
        # outside the class reset the flag. Kneel drives (END_HALF,
        # pts_for 0) inside the class count as failed.
        lc_started = (p_clock <= 300) & (np.abs(poss_diff) <= 8)
        lc_failed[idx] = np.where(
            lc_started,
            (outcome != "TD_OFF") & (outcome != "FG_GOOD") & (pts_for == 0),
            False)

        drive_pts = pts_for + pts_against
        home_delta = np.where(p_poss, pts_for, pts_against)
        away_delta = drive_pts - home_delta
        clock_after = np.clip(p_clock - dur, 0, None)
        f2 = clock_after <= 120
        pts_f2_h1[idx[(p_half == 1) & f2]] += drive_pts[(p_half == 1) & f2]
        pts_f2_h2[idx[(p_half == 2) & f2]] += drive_pts[(p_half == 2) & f2]
        diff[idx] = p_diff + home_delta - away_delta
        total[idx] = total[idx] + drive_pts
        clock[idx] = clock_after
        n_drives[idx] += 1

        # ---- OT bookkeeping ----
        otm = p_half == 3
        if otm.any():
            j = np.where(otm)[0]
            gidx = idx[j]
            scored = drive_pts[j] > 0
            if ot_2025:
                ot_ph[gidx] += p_poss[j].astype(np.int8)
                ot_pa[gidx] += (~p_poss[j]).astype(np.int8)
                safety_first = (outcome[j] == "SAFETY") & (ot_ph[gidx] + ot_pa[gidx] == 1)
                both = (ot_ph[gidx] >= 1) & (ot_pa[gidx] >= 1)
                over = safety_first | (both & (diff[gidx] != 0))
                active[gidx[over]] = False
            else:
                st = ot_state[gidx]
                fg_only = (pts_for[j] == 3.0) & (pts_against[j] == 0.0)
                over = np.zeros(len(j), dtype=bool)
                s0 = st == 0
                over |= s0 & scored & ~fg_only
                new_state = st.copy()
                new_state[s0 & fg_only] = 1
                new_state[s0 & ~scored] = 2
                s1 = st == 1
                over |= s1 & ((pts_for[j] + pts_against[j]) != 3.0)
                # response FG ties -> sudden death; no score -> opener wins
                over |= s1 & (drive_pts[j] == 0)
                new_state[s1 & (drive_pts[j] == 3.0)] = 2
                s2 = st == 2
                over |= s2 & scored
                ot_state[gidx] = new_state
                active[gidx[over]] = False

        # ---- timeout spend by a trailing defence in H2 ----
        spend = (p_half == 2) & (p_clock <= 300) & (poss_diff > 0) & (poss_diff <= 16)
        if spend.any():
            j = idx[spend]
            def_to = np.where(poss[j], to_a[j], to_h[j])
            dec = np.clip(def_to, 0, 1)
            to_a[j] = np.where(poss[j], to_a[j] - dec, to_a[j])
            to_h[j] = np.where(poss[j], to_h[j], to_h[j] - dec)

        # ---- next possession / start for drives that did not end the half ----
        pos_in_run = np.where(clock[idx] > 0)[0]
        cont = idx[pos_in_run]
        if len(cont):
            o_c = outcome[pos_in_run]
            scored_ko = np.isin(o_c, ["TD_OFF", "FG_GOOD", "DEF_TD", "SAFETY"])
            nonscore = np.isin(o_c, ["PUNT", "TURNOVER", "FG_MISS", "DOWNS_FAIL"])
            new_poss = poss[cont].copy()
            new_yl = yl[cont].copy()
            if nonscore.any():
                cc = cont[nonscore]
                new_yl[nonscore] = model.sample_next_start_vec(
                    o_c[nonscore], yl[cc], rng)
                new_poss[nonscore] = ~poss[cc]
            if scored_ko.any():
                cc = cont[scored_ko]
                new_poss[scored_ko] = ~poss[cc]
                new_yl[scored_ko] = model.sample_kickoff(era, int(scored_ko.sum()), rng)
                # onside: scoring team trails by 1-16, H2, <=180s, ~6%
                # scorer was possessor for TD_OFF/FG_GOOD, defender for DEF_TD/SAFETY
                was_poss = np.isin(o_c[scored_ko], ["TD_OFF", "FG_GOOD"])
                scorer_diff = np.where(was_poss, np.where(poss[cc], diff[cc], -diff[cc]),
                                       np.where(poss[cc], -diff[cc], diff[cc]))
                onside = (half[cc] == 2) & (clock[cc] <= 180) & (scorer_diff < 0) \
                    & (scorer_diff >= -16) & (rng.random(len(cc)) < ONSIDE_RATE)
                if onside.any():
                    oc = cc[onside]
                    new_poss[scored_ko][np.where(onside)[0]] = poss[oc]
                    new_yl[scored_ko][np.where(onside)[0]] = 54.0
            poss[cont] = new_poss
            yl[cont] = new_yl

    out = {
        "margin": diff,
        "total": total,
        "n_drives": n_drives,
        "went_ot": went_ot,
        "pts_f2_h1": pts_f2_h1,
        "pts_f2_h2": pts_f2_h2,
    }
    if trace:
        out["zone_counts"] = zone_counts
    return out
