#!/usr/bin/env python3
"""Pregame snapshot generator for MOD-REB-v2 (the canary live source).

Why this exists: the proven race row-builder (rebounds-shadow-arms/
reb_row_builder.py) reads the target game's OWN T1/T2/priors-v2 rows
out of the ENGINE-01 trunk, and those rows are only created by the
post-game trunk re-derivation. It therefore cannot score a slate
before that slate's games bank, which is why the props taker desk
evaluated zero tickers on Dec 2, 2026.

This generator is the pregame variant. It synthesizes the target
game's trunk inputs from strictly-prior data, using the trunk's own
stage math, then runs the race builder's probability machinery
(node tensor, chain calibration) on the synthesized rows:

  * priors-v2 state per player: the snapshot attached to the player's
    earliest banked game on/after the target date (that snapshot is,
    by the trunk's construction, the state after all his games
    strictly before the target), else priors_v2_final (the state
    after his last banked game). No target-date data can enter: a
    snapshot attached to a game on/after the target never contains
    the target game's own data for a player who plays it, and a
    player whose earliest later game is after the target did not
    play the target game in the archive at all.
  * team shooting states and player OREB-share states: the race
    builder's sequential replays (reb_row_builder.compute_states),
    run over archive games with date < target only; the hats are the
    pre-game hats a game on the target date would have received.
  * T1 game priors: stage 2's walk-forward (the T1Forward pattern
    from tweet-drafter/ast3pm_scorer.py, itself stage2_t1.py's math),
    walked over team games with date < target, second stage refit on
    the fit window exactly as stage 2 does.
  * T2 minutes mixture: stage 3's prediction math (engine-build/code/
    stage3_t2.py) with its fitted constants from t2_metrics.json,
    applied to a synthesized roster: every player whose latest
    archive team is the team in question, with the normalization core
    restricted to the players who played the team's most recent
    banked game (the AST/3PM forward pattern: fringe and returning
    players are scored with the core's scale factors but do not
    dilute the rotation's 240 minutes). Injury-bank Out players are
    removed from the roster before synthesis, so their minutes
    redistribute; Doubtful players stay in the roster and their rows
    carry the desk's own-downgrade stamp.
  * probabilities: reb_row_builder.node_tensor / raw_probs /
    apply_platt with the walk-forward chain link for the season,
    evaluated at every Kalshi floor strike listed for the player.

Slate identity comes from the ESPN scoreboard for the date and the
KXNBAREB markets Kalshi lists for those games (public GETs only).
Player identity resolves inside the game's synthesized rosters by
surname with an exact-name tiebreak (the race builder's rule),
cross-checked against the BNK-26 bridge (id-bridge-nba/crosswalk)
for the ESPN id the desk's rows carry as native_id.

Every emitted row is stamped: source and prob_source "live_model",
computed_utc, tip_utc, and feature_asof (the newest archive game
date consumed, always < the slate date). Point-in-time discipline
is by construction and asserted in the canary tests.

Output: live_probs/probabilities_live_<date>.jsonl in this folder,
in the desk's prob-row shape (the probabilities.py / bridge shape),
plus a per-strike "strike_probs" map the desk's repricer consumes
directly for live-model rows, so the desk evaluates the model's own
calibrated curve rather than a phi-table re-anchoring of it.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.special import expit

HERE = Path(__file__).resolve().parent
B = Path("/home/hatch/workspace/beezy")
DESK_DIR = B / "live-sniper-signals" / "nba" / "props_taker_desk"
NBA_DIR = DESK_DIR.parent
sys.path.insert(0, str(B / "rebounds-shadow-arms"))
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")
sys.path.insert(0, str(DESK_DIR))

import reb_row_builder as RB  # noqa: E402
from modeling.build1 import rebounds_shadow as RS  # noqa: E402

CROSSWALK_PATH = B / "id-bridge-nba" / "crosswalk.csv"
T2_METRICS = B / "engine-build" / "outputs" / "t2_metrics.json"
T1_METRICS = B / "engine-build" / "outputs" / "t1_metrics.json"
INJURY_OFFICIAL = DESK_DIR / "cache" / "injuries" / "NBA" / "injuries" / "official"
FIT_CUTOFF = pd.Timestamp("2024-10-01")
UA_ESPN = "beezy-props-canary/0.1"  # ESPN 403s on UAs containing "@"
EPS = 1e-6


def kalshi_player_name(sub_title: str | None) -> str:
    """Desk's own helper (desk.py): yes_sub_title is 'Player Name: 4+'."""
    return (sub_title or "").split(":")[0].strip()


def fold_name(s: str) -> str:
    return RB.norm_name(str(s or ""))


# ---------------------------------------------------------------------------
# T1 walk-forward (stage2_t1.py's math, via tweet-drafter/ast3pm_scorer's
# T1Forward pattern, copied so the second stage can be refit on the fit
# window and the state frozen at the target date).
# ---------------------------------------------------------------------------
class T1Forward:
    K_SHRINK = 6.0

    def __init__(self, halflife: float):
        self.rho = 0.5 ** (1.0 / halflife) if np.isfinite(halflife) else 1.0
        self.st: dict = {}
        self.lg = {"n": 0, "off": 0.0, "def_": 0.0, "pace": 0.0}
        self.second: dict | None = None

    def _est(self, tid):
        s = self.st.get(tid)
        if s is None or s["W"] <= 0 or self.lg["n"] == 0:
            return None
        W = s["W"]
        rel = W / (W + self.K_SHRINK)
        lg_off = self.lg["off"] / self.lg["n"]
        lg_def = self.lg["def_"] / self.lg["n"]
        lg_pace = self.lg["pace"] / self.lg["n"]
        return {
            "off": lg_off + rel * (s["off"] / W - lg_off),
            "def": lg_def + rel * (s["def_"] / W - lg_def),
            "pace": lg_pace + rel * (s["pace"] / W - lg_pace),
            "vol": float(np.sqrt(max(s["m2"] / W - (s["m1"] / W) ** 2, 25.0))),
            "rel": rel, "last_date": s["last_date"],
        }

    def predict_game(self, home_id, away_id) -> dict:
        if self.lg["n"] == 0:
            return {"pace_g": np.nan, "pts_h": np.nan, "pts_a": np.nan,
                    "vol_h": np.nan, "vol_a": np.nan, "asof": None}
        lg_off = self.lg["off"] / self.lg["n"]
        lg_def = self.lg["def_"] / self.lg["n"]
        lg_pace = self.lg["pace"] / self.lg["n"]
        eh = self._est(home_id) or {"off": lg_off, "def": lg_def,
                                    "pace": lg_pace, "vol": 13.5, "rel": 0.0,
                                    "last_date": None}
        ea = self._est(away_id) or {"off": lg_off, "def": lg_def,
                                    "pace": lg_pace, "vol": 13.5, "rel": 0.0,
                                    "last_date": None}
        pace_g = 0.5 * (eh["pace"] + ea["pace"])
        raw_h = eh["off"] * ea["def"] / lg_off
        raw_a = ea["off"] * eh["def"] / lg_off
        w_h = np.sqrt(eh["rel"] * ea["rel"])
        ppp_h = lg_off + w_h * (raw_h - lg_off)
        ppp_a = lg_off + w_h * (raw_a - lg_off)
        asof = max([d for d in (eh["last_date"], ea["last_date"])
                    if d is not None], default=None)
        return {"pace_g": pace_g, "pts_h": pace_g * ppp_h,
                "pts_a": pace_g * ppp_a, "vol_h": eh["vol"],
                "vol_a": ea["vol"], "asof": asof}

    def update_game(self, home_id, away_id, h_pts, a_pts, h_poss, a_poss,
                    when) -> None:
        lg = self.lg
        lg["n"] += 2
        lg["off"] += h_pts / h_poss + a_pts / a_poss
        lg["def_"] += a_pts / a_poss + h_pts / h_poss
        lg["pace"] += h_poss + a_poss
        rho = self.rho
        for tid, off_p, def_p, poss, mgn in (
                (home_id, h_pts / h_poss, a_pts / a_poss, h_poss, h_pts - a_pts),
                (away_id, a_pts / a_poss, h_pts / h_poss, a_poss, a_pts - h_pts)):
            s = self.st.setdefault(tid, {"W": 0.0, "off": 0.0, "def_": 0.0,
                                         "pace": 0.0, "m1": 0.0, "m2": 0.0,
                                         "last_date": None})
            s["W"] = s["W"] * rho + 1.0
            s["off"] = s["off"] * rho + off_p
            s["def_"] = s["def_"] * rho + def_p
            s["pace"] = s["pace"] * rho + poss
            s["m1"] = s["m1"] * rho + mgn
            s["m2"] = s["m2"] * rho + mgn * mgn
            s["last_date"] = when

    def fit_second_stage(self, fw: pd.DataFrame) -> None:
        from scipy.stats import norm  # noqa: F401
        fw = fw.copy()
        fw["margin_mean_raw"] = fw["pts_h"] - fw["pts_a"]
        hca = float(np.mean((fw["real_h"] - fw["real_a"]) - fw["margin_mean_raw"]))
        fw["margin_mean"] = fw["margin_mean_raw"] + hca
        fw["resid"] = (fw["real_h"] - fw["real_a"]) - fw["margin_mean"]
        sigma_global = float(fw["resid"].std())
        X = np.column_stack([np.ones(len(fw)), np.abs(fw["margin_mean"]),
                             fw["pace_g"], fw["pts_h"] + fw["pts_a"],
                             fw["vol_h"], fw["vol_a"]])
        y = np.log(fw["resid"] ** 2 + 1.0)
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        head_resid = y - X @ beta
        smear = float(np.exp(np.var(head_resid) / 2.0))
        ot_fw = fw[fw["n_periods"] >= 5]
        p_2ot = float(np.mean(ot_fw["n_periods"] >= 6)) if len(ot_fw) else 0.15
        base_ot = norm.cdf((0.5 - fw["margin_mean"]) / sigma_global) \
            - norm.cdf((-0.5 - fw["margin_mean"]) / sigma_global)
        c_ot = float(np.mean(fw["n_periods"] >= 5) / np.mean(base_ot))
        Xq = np.column_stack([np.ones(len(fw)), fw["margin_mean"]])
        bq, *_ = np.linalg.lstsq(Xq, fw["q3m"].to_numpy(), rcond=None)
        s_q3 = float(np.std(fw["q3m"].to_numpy() - Xq @ bq))
        self.second = {
            "hca": hca, "sigma_global": sigma_global, "beta": beta,
            "smear": smear, "p_2ot": p_2ot, "c_ot": c_ot, "bq": bq,
            "s_q3": s_q3,
            "base_p_ot": float(np.mean(fw["n_periods"] >= 5)),
            "base_p_blow": float(np.mean(np.abs(fw["q3m"]) >= 18)),
            "lg_pts": float(np.mean(np.concatenate([fw["real_h"], fw["real_a"]]))),
            "lg_pace": float(np.mean(fw["pace_g"])),
        }

    def apply_second_stage(self, pred: dict) -> dict:
        from scipy.stats import norm
        sc = self.second
        assert sc is not None, "fit_second_stage first"
        p = dict(pred)
        nah = p["pts_h"] is None or (isinstance(p["pts_h"], float)
                                     and np.isnan(p["pts_h"]))
        if nah:
            p["pts_h"] = sc["lg_pts"]
            p["pts_a"] = sc["lg_pts"]
            p["pace_g"] = sc["lg_pace"]
            p["vol_h"] = 13.5
            p["vol_a"] = 13.5
        p["margin_mean"] = p["pts_h"] - p["pts_a"] + sc["hca"]
        Xp = np.array([1.0, abs(p["margin_mean"]), p["pace_g"],
                       p["pts_h"] + p["pts_a"], p["vol_h"], p["vol_a"]])
        p["sigma_head"] = float(np.clip(
            np.exp(0.5 * float(Xp @ sc["beta"])) * np.sqrt(sc["smear"]),
            6.0, 20.0))
        p["sigma_global"] = sc["sigma_global"]
        base = norm.cdf((0.5 - p["margin_mean"]) / p["sigma_head"]) \
            - norm.cdf((-0.5 - p["margin_mean"]) / p["sigma_head"])
        p["p_ot"] = float(np.clip(sc["c_ot"] * base, 0.005, 0.30))
        if nah:
            p["p_ot"] = sc["base_p_ot"]
        mean_q3 = sc["bq"][0] + sc["bq"][1] * p["margin_mean"]
        p["p_blowout"] = float((1 - norm.cdf((18 - mean_q3) / sc["s_q3"]))
                               + norm.cdf((-18 - mean_q3) / sc["s_q3"]))
        if nah:
            p["p_blowout"] = sc["base_p_blow"]
        p["w_ot"] = p["p_ot"]
        p["w_blowout"] = p["p_blowout"] * (1 - p["p_ot"])
        p["w_competitive"] = 1 - p["w_ot"] - p["w_blowout"]
        p["ot_regime_total"] = 240.0 + 25.0 * (1.0 + sc["p_2ot"])
        p["p_2ot_given_ot"] = sc["p_2ot"]
        p["no_history"] = bool(nah)
        return p


def walk_t1(tg: pd.DataFrame, cutoff: pd.Timestamp,
            halflife: float) -> T1Forward:
    """Walk team_game games with date < cutoff (stage 2's walk),
    refit the second stage on the fit window, return the frozen
    state. Identical predictions to the shipped T1 for any banked
    game on/after the fit window (asserted in the canary tests)."""
    tg = tg.copy()
    tg["game_date"] = pd.to_datetime(tg["game_date"])
    games = (tg.sort_values(["game_date", "game_id"])
             .drop_duplicates("game_id")
             [["game_id", "game_date", "season", "season_type",
               "in_quarantine"]])
    home = tg[tg["is_home"]].set_index("game_id")
    away = tg[~tg["is_home"]].set_index("game_id")
    G = games.set_index("game_id").copy()
    G["home_id"] = home["team_id"]
    G["away_id"] = away["team_id"]
    G["h_pts"], G["a_pts"] = home["pts"], away["pts"]
    G["h_poss"], G["a_poss"] = home["poss"], away["poss"]
    G["h_q3m"] = home["q3_margin"]
    G["n_periods"] = home["n_periods"]
    G = G.reset_index()
    G = G[G["game_date"] < cutoff]
    t1 = T1Forward(halflife)
    raw_rows = []
    for date, day in G.groupby("game_date", sort=True):
        preds = []
        for g in day.itertuples(index=False):
            pred = t1.predict_game(int(g.home_id), int(g.away_id))
            pred.update({"game_id": g.game_id, "game_date": date,
                         "real_h": g.h_pts, "real_a": g.a_pts,
                         "q3m": g.h_q3m, "n_periods": g.n_periods})
            preds.append(pred)
        raw_rows.extend(preds)
        for g in day.itertuples(index=False):
            t1.update_game(int(g.home_id), int(g.away_id), g.h_pts, g.a_pts,
                           g.h_poss, g.a_poss, date)
    P = pd.DataFrame(raw_rows)
    fw = P[P["game_date"] < FIT_CUTOFF].dropna(subset=["pts_h"]).copy()
    t1.fit_second_stage(fw)
    return t1


# ---------------------------------------------------------------------------
# Forward states (priors, shooting, share, role, rosters)
# ---------------------------------------------------------------------------
class ForwardState:
    """Everything the synthesis needs, all computed from archive
    games with date < the target date."""

    def __init__(self, arch: dict, target_date: str):
        self.target = pd.Timestamp(target_date)
        pg = arch["pg"]
        tg = arch["tg"]
        pri = arch["pri"]
        self.feature_asof = str(
            pd.to_datetime(tg["game_date"]).max().date()) \
            if len(tg) else None
        pg = pg.copy()
        pg["game_date"] = pd.to_datetime(pg["game_date"])
        self.pg_prior = pg[pg["game_date"] < self.target].copy()
        tg2 = tg.copy()
        tg2["game_date"] = pd.to_datetime(tg2["game_date"])
        self.tg_prior = tg2[tg2["game_date"] < self.target].copy()
        assert len(self.tg_prior), "no archive games before target"
        self.feature_asof = str(self.tg_prior["game_date"].max().date())
        assert self.feature_asof < target_date

        self._priors(pri, arch)
        self._shooting_and_share()
        self._roles_and_rosters()

    def _priors(self, pri: pd.DataFrame, arch: dict) -> None:
        """Pre-target priors-v2 state per person: the snapshot on his
        earliest game on/after the target, else priors_v2_final."""
        pri = pri.copy()
        pri["game_date"] = pd.to_datetime(pri["game_date"])
        self.state: dict[int, dict] = {}
        later = pri[pri["game_date"] >= self.target].sort_values(
            ["person_id", "game_date"])
        first_later = later.groupby("person_id").first().reset_index()
        cols = ["min_mu", "min_var", "reb36_mu", "pf36_mu"]
        for r in first_later.itertuples(index=False):
            self.state[int(r.person_id)] = {
                c: float(getattr(r, c)) for c in cols}
        final = pd.read_parquet(
            B / "engine-build/tables/priors_v2_final.parquet")
        for r in final.itertuples(index=False):
            pid = int(r.person_id)
            if pid not in self.state:
                self.state[pid] = {c: float(getattr(r, c)) for c in cols}

    def _shooting_and_share(self) -> None:
        """reb_row_builder.compute_states' replays, restricted to
        dates < target, returning the FINAL states (the pre-game
        hats a target-date game would receive)."""
        pg = self.pg_prior
        tg = self.tg_prior
        s2223 = pg[pg["season"] == "2022-23"]
        lg_oreb_share = float(s2223["oreb"].sum() / max(s2223["reb"].sum(), 1))
        tsum = (pg.groupby(["game_id", "team_id"])
                .agg(fga=("fga", "sum"), fgm=("fgm", "sum"),
                     fta=("fta", "sum"), ftm=("ftm", "sum"))
                .reset_index())
        tgm = tg[["game_id", "game_date", "team_id", "poss"]].merge(
            tsum, on=["game_id", "team_id"], how="left")
        tgm["fga_poss"] = tgm["fga"] / tgm["poss"]
        tgm["fg_pct"] = tgm["fgm"] / tgm["fga"]
        tgm = tgm.sort_values(["game_date", "game_id", "team_id"])
        pre = tgm[tgm["game_date"] < "2023-10-01"]
        lg_init = {
            "fga_poss": float(np.average(pre["fga_poss"], weights=pre["poss"])),
            "fg_pct": float(pre["fgm"].sum() / pre["fga"].sum()),
        }
        hl = 25.0
        alpha_ewm = 1 - 0.5 ** (1.0 / hl)
        team_state: dict[int, dict[str, float]] = {}
        for date, day in tgm.groupby("game_date"):
            for rec in day.itertuples(index=False):
                st = team_state.setdefault(
                    rec.team_id,
                    {"fga_poss": lg_init["fga_poss"], "fgm": 0.0,
                     "fga": 0.0, "n": 0})
                st["fga_poss"] = (1 - alpha_ewm) * st["fga_poss"] \
                    + alpha_ewm * rec.fga_poss
                st["fgm"] = (1 - alpha_ewm) * st["fgm"] + alpha_ewm * rec.fgm
                st["fga"] = (1 - alpha_ewm) * st["fga"] + alpha_ewm * rec.fga
                st["n"] += 1
        self.team_hats: dict[int, dict[str, float]] = {}
        for tid, st in team_state.items():
            w_shrink = st["n"] / (st["n"] + 6.0)
            self.team_hats[int(tid)] = {
                "fga_poss_hat": w_shrink * st["fga_poss"]
                + (1 - w_shrink) * lg_init["fga_poss"],
                "fg_pct_hat": w_shrink * (st["fgm"] / max(st["fga"], 1))
                + (1 - w_shrink) * lg_init["fg_pct"],
            }
        for tid in set(tg["team_id"].astype(int)):
            self.team_hats.setdefault(tid, dict(lg_init_named(lg_init)))
        k_share = 60.0
        cum: dict[int, tuple[float, float]] = {}
        for rec in pg.sort_values(
                ["game_date", "game_id", "person_id"]).itertuples(index=False):
            co, cd = cum.get(rec.person_id, (0.0, 0.0))
            cum[rec.person_id] = (co + float(rec.oreb or 0),
                                  cd + float(rec.dreb or 0))
        self.share_hat: dict[int, float] = {
            int(pid): (co + k_share * lg_oreb_share) / (co + cd + k_share)
            for pid, (co, cd) in cum.items()}

    def _roles_and_rosters(self) -> None:
        pg = self.pg_prior.sort_values(["game_date", "game_id"])
        # started EWM (stage 3: halflife 8 over the player's games,
        # shifted by one) -> the value after his last prior game.
        pgx = pg.copy()
        pgx["started_f"] = pgx["started"].astype(float)
        pgx["ewm"] = pgx.groupby("person_id")["started_f"].transform(
            lambda s: s.ewm(halflife=8).mean())
        last_ewm = pgx.groupby("person_id")["ewm"].last()
        self.started_ewm: dict[int, float] = {
            int(k): float(v) for k, v in last_ewm.items()}
        # latest team + display name per person
        last_rows = pg.groupby("person_id").last().reset_index()
        self.latest_team: dict[int, int] = {}
        self.name_of: dict[int, str] = {}
        for r in last_rows.itertuples(index=False):
            self.latest_team[int(r.person_id)] = int(r.team_id)
            self.name_of[int(r.person_id)] = str(r.player_name)
        # core per team: played (exposure > 0) in the team's most
        # recent prior game.
        self.core: dict[int, set[int]] = {}
        tg = self.tg_prior
        for tid, gdf in tg.groupby("team_id"):
            last_date = gdf["game_date"].max()
            gids = set(gdf.loc[gdf["game_date"] == last_date,
                               "game_id"].astype(int))
            played = pg[(pg["game_id"].isin(gids))
                        & (pg["team_id"] == tid)
                        & (pg["exposure"] > 0)]
            self.core[int(tid)] = set(played["person_id"].astype(int))

    def roster(self, team_id: int) -> list[int]:
        return sorted(pid for pid, tid in self.latest_team.items()
                      if tid == team_id)


def lg_init_named(lg_init: dict) -> dict:
    return {"fga_poss_hat": lg_init["fga_poss"],
            "fg_pct_hat": lg_init["fg_pct"]}


# ---------------------------------------------------------------------------
# T2 synthesis (stage3_t2.py's prediction math + fitres from t2_metrics)
# ---------------------------------------------------------------------------
def t2_pooled_sd(arch: dict) -> float:
    """Stage 3's sd_comp fallback, recomputed with its exact row set
    (the ast3pm_scorer.t2_pooled_sd computation, on the archive)."""
    pg = arch["pg"]
    tg = arch["tg"]
    snap = arch["pri"]
    m = pg.merge(tg[["game_id", "team_id", "game_date", "q3_margin",
                     "n_periods", "in_quarantine"]],
                 on=["game_id", "team_id"], how="inner",
                 suffixes=("", "_tg"))
    m = m.merge(snap[["game_id", "person_id", "min_mu"]],
                on=["game_id", "person_id"], how="inner")
    m["game_date"] = pd.to_datetime(m["game_date_tg"]
                                    if "game_date_tg" in m else m["game_date"])
    fw = m[(m["game_date"] < FIT_CUTOFF) & (~m["in_quarantine"])
           & (m["min_mu"] >= 3)]
    comp = fw[(fw["q3_margin"].abs() < 18) & (fw["n_periods"] < 5)]
    return float((comp["exposure"] - comp["min_mu"]).std())


def synthesize_t2(roster: list[dict], fitres: dict, t1w: dict,
                  pooled_sd: float) -> list[dict]:
    """roster rows: {person_id, min_mu, pf36_mu, role_starter}.
    Returns rows with the full T2 component set. Normalization sums
    run over the core subset (core=True rows); every row is scaled
    by the core's factors (the AST/3PM forward adaptation)."""
    rows = [dict(r) for r in roster]
    order = sorted(range(len(rows)), key=lambda i: -rows[i]["min_mu"])
    closing = set(order[:5])
    coef = fitres["foul_lr_coef"]
    intercept = fitres["foul_lr_intercept"]
    for i, r in enumerate(rows):
        r["closing_five"] = i in closing
        r["delta_blow"] = (fitres["delta_blow_starter"] if r["role_starter"]
                           else fitres["delta_blow_bench"])
        r["delta_ot"] = (fitres["delta_ot_closing"] if r["closing_five"]
                         else fitres["delta_ot_other"])
        r["mu_comp_raw"] = r["min_mu"]
        r["mu_blow_raw"] = max(r["min_mu"] + r["delta_blow"], 0.0)
        r["mu_ot_raw"] = max(r["min_mu"] + r["delta_ot"], 0.0)
        mm = r["min_mu"]
        band = ("<15" if 0 < mm <= 15 else "15-25" if mm <= 25
                else "25-32" if mm <= 32 else "32+" if mm <= 100 else None)
        r["sd_comp"] = (fitres["band_sd_comp"][band]
                        if band in fitres["band_sd_comp"] else pooled_sd)
        r["sd_blow"] = r["sd_comp"] * fitres["sd_blow_scale"]
        r["sd_ot"] = r["sd_comp"] * fitres["sd_ot_scale"]
        r["p_foul"] = float(expit(intercept + coef[0] * r["pf36_mu"]
                                  + coef[1] * r["min_mu"]))
        r["mu_foul_raw"] = max(r["min_mu"] + fitres["delta_foul"], 0.0)
        r["sd_foul"] = fitres["sd_foul"]
    core_idx = [i for i, r in enumerate(rows) if r.get("core", True)]
    if not core_idx:
        core_idx = list(range(len(rows)))
    CAP = 58.0
    for reg, tot in (("comp", 240.0), ("blow", 240.0),
                     ("ot", float(t1w["ot_regime_total"]))):
        raw = np.array([r[f"mu_{reg}_raw"] for r in rows], float)
        s = raw[core_idx].sum()
        scaled = raw * (tot / s) if s > 0 else raw
        scaled = np.clip(scaled, None, CAP)
        s2 = scaled[core_idx].sum()
        scaled = scaled * (tot / s2) if s2 > 0 else scaled
        for r, v in zip(rows, scaled):
            r[f"mu_{reg}"] = float(v) if np.isfinite(v) else 0.0
    rawf = np.array([r["mu_foul_raw"] for r in rows], float)
    sf = rawf[core_idx].sum()
    scaledf = rawf * (240.0 / sf) if sf > 0 else rawf
    for r, v in zip(rows, scaledf):
        r["mu_foul"] = float(v) if np.isfinite(v) else 0.0
    for r in rows:
        r["w_competitive"] = float(t1w["w_competitive"])
        r["w_blowout"] = float(t1w["w_blowout"])
        r["w_ot"] = float(t1w["w_ot"])
    return rows


# ---------------------------------------------------------------------------
# Injury bank (the desk's official reports; slate-date game_date only)
# ---------------------------------------------------------------------------
def load_injury_status(slate: str) -> tuple[dict, dict, str | None]:
    """({team_code: {folded_name: status}}, report_ts, source_note).
    Newest report file (by report_ts_et) whose rows carry the slate
    game_date, searched in the slate and slate+1 bank dirs (the
    bank's observed layout). Empty when nothing is banked."""
    import datetime as _dt
    dirs = []
    for delta in (0, 1):
        d = (pd.Timestamp(slate) + pd.Timedelta(days=delta)).date()
        dirs.append(INJURY_OFFICIAL / str(d))
    best: tuple[pd.DataFrame, str] | None = None
    for day_dir in dirs:
        if not day_dir.is_dir():
            continue
        for p in sorted(day_dir.glob("report_*.csv")):
            try:
                df = pd.read_csv(p, usecols=["report_ts_et", "game_date",
                                              "team_code", "player",
                                              "status"])
            except Exception:
                continue
            df = df[df["game_date"] == slate]
            if not len(df):
                continue
            ts = str(df["report_ts_et"].max())
            if best is None or ts > best[1]:
                best = (df, ts)
    if best is None:
        return {}, {}, None
    df, ts = best
    out: dict[str, dict[str, str]] = {}
    for r in df.itertuples(index=False):
        out.setdefault(str(r.team_code), {})[fold_name(r.player)] = \
            str(r.status).strip()
    return out, {}, ts


# ---------------------------------------------------------------------------
# Slate identity: ESPN scoreboard + Kalshi markets
# ---------------------------------------------------------------------------
def espn_slate_games(date_str: str) -> list[dict]:
    import requests
    r = requests.get(
        "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard",
        params={"dates": date_str.replace("-", "")},
        headers={"User-Agent": UA_ESPN}, timeout=20)
    r.raise_for_status()
    games = []
    for ev in r.json().get("events") or []:
        comp = (ev.get("competitions") or [{}])[0]
        teams = {c.get("homeAway"): (c.get("team") or {}).get("abbreviation")
                 for c in comp.get("competitors") or []}
        start = datetime.fromisoformat(str(ev.get("date")).replace("Z", "+00:00"))
        if teams.get("away") and teams.get("home"):
            games.append({"espn_id": int(ev.get("id")),
                          "away": teams["away"], "home": teams["home"],
                          "tip_utc": start})
    return games


def requests_from_markets(client, date_str: str,
                          games: list[dict]) -> tuple[list[dict], dict]:
    """One request per (ticker) from the listed KXNBAREB markets."""
    reqs: list[dict] = []
    meta: dict[str, Any] = {"events": {}}
    for g in games:
        ev_tk = RS._kalshi_event_ticker(date_str, g["away"], g["home"])
        try:
            markets = client.get_event_markets(ev_tk)
        except Exception as exc:
            meta["events"][ev_tk] = f"error {type(exc).__name__}"
            continue
        meta["events"][ev_tk] = len(markets or [])
        code = f"{g['away']}{g['home']}"
        for m in markets or []:
            tk = m.get("ticker")
            if not tk:
                continue
            reqs.append({
                "date": date_str, "ticker": tk,
                "player": kalshi_player_name(m.get("yes_sub_title")),
                "game": code, "strike": float(m.get("floor_strike") or 0),
                "tip_utc": g["tip_utc"].isoformat(),
                "espn_id": g["espn_id"], "away": g["away"],
                "home": g["home"],
            })
    return reqs, meta


# ---------------------------------------------------------------------------
# The generator
# ---------------------------------------------------------------------------
class PregameGenerator:
    def __init__(self, arch: dict | None = None, refit_chain: bool = False):
        self.arch = arch or RB.load_archive()
        meta = json.loads(
            (B / "mod-reb-v2/outputs/bridge_meta.json").read_text())
        tg = self.arch["tg"]
        lg_pace = float(tg[pd.to_datetime(tg["game_date"])
                           < "2023-10-01"]["poss"].mean())
        self.consts = {"lg_pace": lg_pace,
                       "miss_per_poss_lg": float(meta["miss_per_poss_lg"])}
        self.chain = RB.load_chain(
            B / "rebounds-shadow-arms/reb_chain_fit.json",
            B / "mod-reb-v2/outputs/rows_all.parquet",
            lg_pace, self.consts["miss_per_poss_lg"], refit=refit_chain)
        self.fitres = json.loads(T2_METRICS.read_text())["fit"]
        self.halflife = float(json.loads(
            T1_METRICS.read_text())["chosen_halflife"])
        self._pooled_sd: float | None = None
        xw = pd.read_csv(CROSSWALK_PATH)
        self.espn_of_person: dict[int, int] = {}
        self.bp_of_person: dict[int, int] = {}
        for r in xw.itertuples(index=False):
            if pd.notna(r.nba_id):
                self.espn_of_person[int(r.nba_id)] = int(r.espn_id)
                if pd.notna(r.bp_id):
                    self.bp_of_person[int(r.nba_id)] = int(r.bp_id)

    @property
    def pooled_sd(self) -> float:
        if self._pooled_sd is None:
            self._pooled_sd = t2_pooled_sd(self.arch)
        return self._pooled_sd

    def generate(self, date_str: str,
                 requests: list[dict]) -> tuple[list[dict], list[dict], dict]:
        season = RB.season_label_of(date_str)
        link = self.chain["links"].get(season)
        summary: dict[str, Any] = {
            "date": date_str, "season": season,
            "n_requests": len(requests), "n_rows": 0, "by_reason": {},
            "source": "live_model"}
        if link is None:
            summary["fatal"] = f"no chain link for season {season}"
            return [], [], summary
        alpha = float(link["alpha"])
        platt = (float(link["platt"][0]), float(link["platt"][1]))
        summary.update({"alpha": alpha, "platt": list(platt),
                        "fit_on": link["fit_on"]})
        fs = ForwardState(self.arch, date_str)
        summary["feature_asof"] = fs.feature_asof
        # Tip times and ESPN ids come from the scoreboard for every
        # game, whatever the request source: the desk's consumption
        # rule (computed < tip) needs a real tip on every row.
        tip_map: dict[str, tuple[str, int]] = {}
        try:
            for g in espn_slate_games(date_str):
                tip_map[f"{g['away']}{g['home']}"] = (
                    g["tip_utc"].isoformat(), g["espn_id"])
        except Exception as exc:
            summary["scoreboard_error"] = f"{type(exc).__name__}: {exc}"
        t1 = walk_t1(self.arch["tg"], pd.Timestamp(date_str),
                     self.halflife)
        inj, _unused, inj_ts = load_injury_status(date_str)
        summary["injury_report_ts"] = inj_ts

        def bump(reason: str) -> None:
            summary["by_reason"][reason] = \
                summary["by_reason"].get(reason, 0) + 1

        # Group requests by game; synthesize each game once.
        by_game: dict[str, list[dict]] = {}
        for req in requests:
            by_game.setdefault(str(req.get("game") or ""), []).append(req)

        computed_utc = datetime.now(timezone.utc).isoformat()
        out_rows: list[dict] = []
        diag: list[dict] = []
        for code, greqs in sorted(by_game.items()):
            split = RB.split_game_code(code)
            if split is None:
                for req in greqs:
                    bump("BAD_GAME_CODE")
                    diag.append({**req, "status": "BAD_GAME_CODE"})
                continue
            away_abbr, home_abbr = split
            home_id = RB.ABBR2ID[home_abbr]
            away_id = RB.ABBR2ID[away_abbr]
            pred = t1.apply_second_stage(
                t1.predict_game(home_id, away_id))
            game_rows: dict[int, dict] = {}
            for team_abbr, team_id, opp_id in (
                    (away_abbr, away_id, home_id),
                    (home_abbr, home_id, away_id)):
                t1w = {"w_competitive": pred["w_competitive"],
                       "w_blowout": pred["w_blowout"],
                       "w_ot": pred["w_ot"],
                       "ot_regime_total": pred["ot_regime_total"]}
                roster = []
                inj_team = inj.get(team_abbr, {})
                for pid in fs.roster(team_id):
                    st = fs.state.get(pid)
                    if st is None:
                        continue
                    status = inj_team.get(fold_name(fs.name_of.get(pid, "")))
                    if status and status.lower() == "out":
                        bump("INJURY_OUT_EXCLUDED")
                        continue
                    ewm = fs.started_ewm.get(pid)
                    role = (ewm >= 0.5) if ewm is not None \
                        else (st["min_mu"] >= 22.0)
                    roster.append({
                        "person_id": pid, "min_mu": st["min_mu"],
                        "pf36_mu": st["pf36_mu"],
                        "reb36_mu": st["reb36_mu"],
                        "role_starter": bool(role),
                        "core": pid in fs.core.get(team_id, set()),
                        "inj_status": status,
                    })
                if not roster:
                    continue
                comp_rows = synthesize_t2(roster, self.fitres, t1w,
                                          self.pooled_sd)
                own_hats = fs.team_hats.get(team_id) or {}
                opp_hats = fs.team_hats.get(opp_id) or {}
                for r in comp_rows:
                    r.update({
                        "reb36_mu": r["reb36_mu"],
                        "oreb_share_hat": fs.share_hat.get(
                            r["person_id"], np.nan),
                        "pace_g": float(pred["pace_g"]),
                        "fga_poss_hat": own_hats.get("fga_poss_hat", np.nan),
                        "fg_pct_hat": own_hats.get("fg_pct_hat", np.nan),
                        "opp_fga_poss_hat": opp_hats.get(
                            "fga_poss_hat", np.nan),
                        "opp_fg_pct_hat": opp_hats.get("fg_pct_hat", np.nan),
                        "_team_abbr": team_abbr,
                    })
                    game_rows[r["person_id"]] = r
            if not game_rows:
                for req in greqs:
                    bump("NO_GAME_SYNTH")
                    diag.append({**req, "status": "NO_GAME_SYNTH"})
                continue
            # Resolve this game's requests to synthesized players.
            by_surname: dict[str, list[int]] = {}
            for pid in game_rows:
                by_surname.setdefault(
                    RB.surname(fs.name_of.get(pid, "")), []).append(pid)
            resolved: dict[int, list[dict]] = {}
            for req in greqs:
                sn = RB.surname(str(req.get("player") or ""))
                hits = by_surname.get(sn, [])
                pid = None
                if len(hits) == 1:
                    pid = hits[0]
                elif len(hits) > 1:
                    exact = [p for p in hits
                             if RB.norm_name(fs.name_of.get(p, ""))
                             == RB.norm_name(str(req.get("player") or ""))]
                    if len(exact) == 1:
                        pid = exact[0]
                if pid is None:
                    bump("NO_PLAYER" if not hits else "AMBIGUOUS_PLAYER")
                    diag.append({**req, "status":
                                 "NO_PLAYER" if not hits
                                 else "AMBIGUOUS_PLAYER"})
                    continue
                resolved.setdefault(pid, []).append(req)
            if not resolved:
                continue
            frame = pd.DataFrame([game_rows[pid] for pid in resolved])
            MU, WT, EY, _EMU2 = RB.node_tensor(
                frame, self.consts["lg_pace"],
                self.consts["miss_per_poss_lg"])
            for i, pid in enumerate(resolved):
                reqs_p = resolved[pid]
                strikes = sorted({float(r["strike"]) for r in reqs_p})
                # raw_probs is vectorized over rows; evaluate per strike
                # on this player's single-row tensor slice.
                probs = {}
                for s in strikes:
                    pr = RB.raw_probs(MU[i:i + 1], WT[i:i + 1],
                                      np.array([s]), alpha)
                    probs[s] = float(RB.apply_platt(pr, platt)[0])
                ref = min(strikes, key=lambda s: abs(probs[s] - 0.5))
                r0 = game_rows[pid]
                inj_status = r0.get("inj_status")
                detail = ""
                flag = False
                if inj_status:
                    if inj_status.lower() == "doubtful":
                        detail = (f"own:{reqs_p[0].get('player')}"
                                  f":Listed->Doubtful")
                        flag = True
                    elif inj_status.lower() not in ("available",):
                        detail = f"ctx:{reqs_p[0].get('player')}:{inj_status}"
                        flag = True
                tip = reqs_p[0].get("tip_utc") or ""
                espn_id = reqs_p[0].get("espn_id")
                sb_tip, sb_id = tip_map.get(code, ("", 0))
                if not tip:
                    tip = sb_tip
                if not espn_id:
                    espn_id = sb_id or None
                out_rows.append({
                    "date": date_str, "g_date": date_str,
                    "event_id": int(espn_id) if espn_id else 0,
                    "game_id": int(espn_id) if espn_id else 0,
                    "kalshi_event": RS._kalshi_event_ticker(
                        date_str, away_abbr, home_abbr),
                    "away": away_abbr, "home": home_abbr,
                    "scheduled_utc": tip,
                    "bp_player_id": self.bp_of_person.get(pid, 0),
                    "native_id": self.espn_of_person.get(pid, pid),
                    "person_id": pid,
                    "player": reqs_p[0].get("player"),
                    "open_line": float(ref),
                    "open_book_name": "",
                    "open_upd_utc": "",
                    "p_open": None,
                    "p_glm": round(probs[ref], 6),
                    "p_calib": round(probs[ref], 6),
                    "p_close_target": None,
                    "implied_mu": round(float(EY[i]), 4),
                    "phi_at_open_line": round(1.0 + alpha * float(EY[i]), 4),
                    "post_open_inj_flag": flag,
                    "post_open_inj_detail": detail,
                    "stack_e_fired": False,
                    "strike_probs": {repr(float(s)): round(probs[s], 6)
                                     for s in strikes},
                    "source": "live_model",
                    "prob_source": "live_model",
                    "model": "MOD-REB-v2",
                    "computed_utc": computed_utc,
                    "tip_utc": tip,
                    "feature_asof": fs.feature_asof,
                    "injury_report_ts": inj_ts,
                })
                for req in reqs_p:
                    diag.append({**req, "status": "EMITTED",
                                 "person_id": pid})
        summary["n_rows"] = len(out_rows)
        summary["n_diag"] = len(diag)
        return out_rows, diag, summary


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Pregame MOD-REB-v2 snapshot generator (live model source).")
    ap.add_argument("--date", required=True)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--live-markets", action="store_true",
                     help="slate identity + strikes from ESPN + Kalshi")
    src.add_argument("--requests", type=Path)
    src.add_argument("--from-decisions", type=Path)
    ap.add_argument("--out-dir", type=Path, default=HERE / "live_probs")
    ap.add_argument("--diag-out", type=Path, default=None)
    args = ap.parse_args(argv)

    gen = PregameGenerator()
    if args.live_markets:
        games = espn_slate_games(args.date)
        client = RS.KalshiPublicClient()
        requests, meta = requests_from_markets(client, args.date, games)
        print(json.dumps({"slate_games": len(games), "market_meta": meta},
                         indent=1))
    elif args.requests:
        requests = [r for r in _read_jsonl(args.requests)
                    if str(r.get("date")) == args.date]
    else:
        requests = RB.requests_from_decisions(
            _read_jsonl(args.from_decisions), args.date)

    rows, diag, summary = gen.generate(args.date, requests)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_path = args.out_dir / f"probabilities_live_{args.date}.jsonl"
    with out_path.open("w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    summary["path"] = str(out_path)
    (args.out_dir / f"summary_live_{args.date}.json").write_text(
        json.dumps(summary, indent=1))
    if args.diag_out:
        args.diag_out.write_text(
            "\n".join(json.dumps(d) for d in diag) + "\n")
    print(json.dumps(summary, indent=1))
    return 0 if rows else 2


if __name__ == "__main__":
    raise SystemExit(main())
