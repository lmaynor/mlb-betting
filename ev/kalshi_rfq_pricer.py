"""
ev.kalshi_rfq_pricer -- fair-value book + RFQ quote pricer for the Kalshi RFQ market maker.

Pure and offline: no network, no clock reads except through `now` arguments, so every gate is unit-testable.

Two classes:
  InMemoryFairBook   {kalshi ticker -> LegFairValue}. Loaded from rows shaped like ev.sweep_nfl_props rows
                     (the leave-Kalshi-out, DFS-excluded sportsbook consensus) or any feed that emits the same
                     keys. Swapped atomically so the WebSocket loop never sees a half-built book.
  KalshiRFQPricer    RFQ -> QuoteDecision. Single-leg RFQs get a two-sided quote; k>=2 combo RFQs get the LAY
                     treatment: yes_bid = 0 (never buy a retail parlay) and only a padded no_bid.

Everything is FAIL-CLOSED: any leg that is unmapped, thin, dispersed, stale, hot (lineup/injury flag) or whose
`side` we do not understand rejects the whole RFQ. All defaults are UNVALIDATED starting points to be calibrated
on the shadow tape (scripts/kalshi_rfq_daemon.py --mode record|shadow) -- none is a measured result.

Conventions that differ from the pasted spec (deliberate):
  * game_key follows the repo's ev.kalshi_map convention '{sport}:{YYYY-MM-DD}:{AWAY}@{HOME}'.
  * a combo leg carries its own `side` ('yes'|'no'); a 'no' leg contributes 1 - p_yes to the joint.
  * the model blend uses mlb_core.risk.calibration.market_blend_prob (validated, c=0 -> pure market for every
    NFL stat and every stat without a walk-forward fit), not a flat 85/15; the >0.15 winner's-curse guard stays.
  * the collateral-ROI test is NET of a fee reserve (the quote-creator fee schedule is not documented, so the
    taker formula is used as a conservative stand-in).
"""

from __future__ import annotations

import hashlib
import math
import re
import time
from dataclasses import dataclass, field, replace
from datetime import datetime
from statistics import NormalDist
from typing import Callable

import numpy as np

from mlb.execution.kalshi.fees import taker_fee
from mlb_core.risk.calibration import market_blend_prob

_GAME_SERIES = re.compile(r"^KX([A-Z0-9]+?)(?:GAME|SPREAD|TOTAL)-")
# NCAAF total series is KXNCAFTOTAL (one A, verified in Kalshi's /series listing 2026-11-10): the lazy group parses
# it as 'NCAF', so 'NCAF' maps to ncaaf too (harmless: no other league's series parses to NCAF). NCAAB men's group is
# 'NCAAMB'; the women's 'NCAAWB' is deliberately ABSENT (no source carries women's lines) so those legs classify
# sport_not_covered and stay unpriced.
_COVERED_LEAGUES = {"NFL": "nfl", "NBA": "nba", "NHL": "nhl", "NCAAF": "ncaaf", "NCAF": "ncaaf", "NCAAMB": "ncaab"}

# Soccer series that EXIST on Kalshi but are deliberately unpriced (why_unmapped -> 'known_series_unpriced', never
# 'unknown_series'). The series tickers were verified in Kalshi's own /series listing (scripts/probe_soccer_odds.py,
# probe of 2026-11-10: KXEPL1H, KXEPL1HBTTS, KXEPLBTTS, KXUCL1H, KXUCL1HBTTS, KXUCLBTTS all present), but no open-market
# ticker sample was captured for them, so the market-ticker tail grammar (outcome suffixes) is UNVERIFIED -- and for
# first-half shapes the feeds carry no first-half consensus at all (boards are full-game h2h / totals / btts only).
# Guessing a mapping here would price legs off the wrong contract, so these stay unpriced until a live probe verifies
# the grammar; full-game BTTS rows exist in the fair book but under a placeholder {prefix}BTTS- ticker that no real
# Kalshi leg can match (ev/kalshi_game_legs.soccer_slate_rows).
_KNOWN_UNPRICED_SERIES = frozenset(
    f"{prefix}{suffix}" for prefix in ("KXEPL", "KXUCL") for suffix in ("1H", "1HBTTS", "BTTS"))

# ---- reject codes -------------------------------------------------------------------------------------
REJ_UNMAPPED_TICKER = "REJ_UNMAPPED_TICKER"
REJ_LOW_BOOKS = "REJ_LOW_BOOKS"
REJ_HIGH_DISPERSION = "REJ_HIGH_DISPERSION"
REJ_STALE_CONSENSUS = "REJ_STALE_CONSENSUS"
REJ_HOT_LINEUP_SCRATCH = "REJ_HOT_LINEUP_SCRATCH"
REJ_COMBO_LEG_UNVALIDATED = "REJ_COMBO_LEG_UNVALIDATED"
REJ_SGP_DISABLED = "REJ_SGP_DISABLED"
REJ_SGP_SAME_PLAYER = "REJ_SGP_SAME_PLAYER"
REJ_SGP_COLLINEAR = "REJ_SGP_COLLINEAR"
REJ_COMBO_NOT_LONGSHOT = "REJ_COMBO_NOT_LONGSHOT"
REJ_LOW_ROI = "REJ_LOW_ROI"
REJ_NO_EDGE = "REJ_NO_EDGE"
REJ_SINGLE_LEG_OFF = "REJ_SINGLE_LEG_OFF"

# ---- SGP correlation taxonomy (Workstream G, sgp-proxy-sweep-2026-11-11.md Part 3 section 3.2) -------------------------------------------
# A same-game pair is identified by (relation, stat_a, stat_b), NOT by the stat pair alone: the old frozenset(stat_a, stat_b) key conflated
# relations whose measured rho differs by ~4x (NBA points x threes: 0.70 same-player vs 0.18 different-player). relation is one of:
SGP_RELATION_SAME_PLAYER = "same_player"                        # both legs are the same player (player_norm equal)
SGP_RELATION_SAME_TEAM_DIFF_PLAYER = "same_team_diff_player"    # different players, same team
SGP_RELATION_CROSS_TEAM = "cross_team"                          # different players, opposing teams in the same game
SGP_RELATIONS = frozenset((SGP_RELATION_SAME_PLAYER, SGP_RELATION_SAME_TEAM_DIFF_PLAYER, SGP_RELATION_CROSS_TEAM))

# Pooled measured default for an UNMEASURED different-player pair: the Nov 2 pooled same-game different-player implied rho was 0.108 raw /
# 0.081 margin-adjusted (cross-game baseline divided out), and 0.081 is the honest default for its class. It replaces the old flat
# sgp_default_rho = 0.15, which priced every unmeasured pair. Same-player unmeasured pairs get NO default (None): they stay in Argon
# Candidate 2's grade-first path and fail closed (see lookup_sgp_rho / _pair_rho).
SGP_DIFF_PLAYER_DEFAULT_RHO = 0.081
SGP_DEFAULT_RHO_BY_RELATION = {
    SGP_RELATION_SAME_TEAM_DIFF_PLAYER: SGP_DIFF_PLAYER_DEFAULT_RHO,
    SGP_RELATION_CROSS_TEAM: SGP_DIFF_PLAYER_DEFAULT_RHO,
    SGP_RELATION_SAME_PLAYER: None,
}


def sgp_corr_key(relation: str, stat_a: str, stat_b: str) -> tuple:
    """Canonical SGP_CORR_TABLE key: (relation, stat_lo, stat_hi) with the stats sorted, so a pair resolves the same in either leg order."""
    if relation not in SGP_RELATIONS:
        raise ValueError(f"unknown SGP relation {relation!r}")
    lo, hi = sorted((stat_a, stat_b))
    return (relation, lo, hi)


def derive_sgp_relation(player_a, team_a, player_b, team_b) -> str:
    """The relation of a same-game pair from its two legs' identities (the mapping every lookup call site uses).

    same player id -> same_player. Different players whose teams are both known -> same_team_diff_player / cross_team by team equality.
    Otherwise (a team is unknown, or a leg carries no player at all, e.g. a game-line leg) -> same_team_diff_player, the pooled
    different-player bucket: such a pair cannot be same_player, and both different-player classes share every measured value and the
    pooled default today, so the fallback cannot change a price; it only stops an unknown-team pair from being misread as cross-team."""
    if player_a is not None and player_b is not None and player_a == player_b:
        return SGP_RELATION_SAME_PLAYER
    if team_a is not None and team_b is not None:
        return SGP_RELATION_SAME_TEAM_DIFF_PLAYER if team_a == team_b else SGP_RELATION_CROSS_TEAM
    return SGP_RELATION_SAME_TEAM_DIFF_PLAYER


def sgp_relation(a: "LegFairValue", b: "LegFairValue") -> str:
    """derive_sgp_relation for two fair-book legs (team comes from the ticker / feed row when known; see LegFairValue.team)."""
    return derive_sgp_relation(a.player_norm, a.team, b.player_norm, b.team)


def lookup_sgp_rho(relation: str, stat_a: str, stat_b: str, cfg: "PricerConfig | None" = None) -> float | None:
    """Measured rho for (relation, stat pair), else the per-relation pooled default.

    Returns None for an unmeasured same-player pair: NO numeric default may price it (fail closed; Argon Candidate 2's grade-first
    path owns those cells). Different-player classes fall back to the pooled margin-adjusted 0.081 (cfg.sgp_diff_player_default_rho)."""
    v = SGP_CORR_TABLE.get(sgp_corr_key(relation, stat_a, stat_b))
    if v is not None:
        return v
    if relation == SGP_RELATION_SAME_PLAYER:
        return None
    return cfg.sgp_diff_player_default_rho if cfg is not None else SGP_DIFF_PLAYER_DEFAULT_RHO


# Same-game pairwise correlation of the two events happening, both in the "more / yes" direction.
# NFL / NBA different-player entries are the realized Gaussian-copula MLE on 8,881 settled Kalshi legs (169k real combos, 10-16..11-02,
# game-clustered bootstrap; scripts/kalshi_sgp_rho.py realized, docs/analysis/kalshi_rfq_combo_lay_2026-10-25.md): point estimates rounded
# to 0.02, only where the 95% CI is not wider than ~0.3. The earlier MLB study (research/sgp-empirical-rho) says nothing about these sports.
# The Nov 2 run stratified pairs by PLAYER only (same player vs different players) -- it carried no team field, so a different-player
# measurement pools teammates and opponents. Those entries are therefore registered under BOTH different-player relations at the same
# measured value: assigning them to only one class would silently reprice the other class off a measurement that included it. A future
# team-stratified re-measurement (legs now carry `team`; kalshi_rfq_replay exports it) can split them. k_over x nrfi_yes is still the
# spec's value (not Nov 2-measured): a pitcher prop x a game-line leg can never derive cross_team (the NRFI leg has no team), so it is
# registered under same_team_diff_player only, which is the relation derive_sgp_relation returns for that pair shape.
# Negative entries are clamped to 0 at use (ignoring a negative correlation only overprices the lay).
_SGP_DIFF_PLAYER_MEASURED = {
    # NFL (receiving-corps different-player pairs realized ~0; pass pairs higher)
    ("pass_yds", "rec_yds"): 0.26,          # the spec said 0.38; realized 0.26 [0.15, 0.35]
    ("pass_yds", "receptions"): 0.18,
    ("pass_yds", "rush_yds"): -0.14,
    ("rec_yds", "receptions"): 0.06,
    ("rec_yds", "rush_yds"): 0.00,
    ("receptions", "rush_yds"): 0.02,
    ("rec_yds", "rec_yds"): 0.04,           # same-stat pair (two different players)
    ("receptions", "receptions"): 0.06,
    ("rush_yds", "rush_yds"): -0.14,        # teammates split the carries
    ("pass_tds", "rec_yds"): 0.08,
    ("pass_tds", "receptions"): 0.08,
    ("pass_tds", "rush_yds"): 0.04,
    # NBA (different-player pairs realized 0.14-0.28)
    ("points", "points"): 0.14,
    ("points", "rebounds"): 0.16,
    ("points", "threes"): 0.18,
    ("assists", "points"): 0.14,
    ("rebounds", "threes"): 0.14,
    ("assists", "rebounds"): 0.20,
    ("assists", "threes"): 0.28,
    ("rebounds", "rebounds"): 0.16,
    ("threes", "threes"): 0.22,
    ("assists", "assists"): 0.20,
}

COMBO_STAT_COMPONENTS = {
    "pra": {"points", "rebounds", "assists"},
    "pr": {"points", "rebounds"},
    "pa": {"points", "assists"},
    "ra": {"rebounds", "assists"},
}


def is_sgp_collinear(stat_a: str, stat_b: str) -> bool:
    """Return True if a same-player stat pair is in the collinear hard-reject set."""
    if stat_a in COMBO_STAT_COMPONENTS and stat_b in COMBO_STAT_COMPONENTS[stat_a]:
        return True
    if stat_b in COMBO_STAT_COMPONENTS and stat_a in COMBO_STAT_COMPONENTS[stat_b]:
        return True
    pair = {stat_a, stat_b}
    if pair == {"goals", "points"}:
        return True
    if pair == {"points", "threes"}:
        return True
    return False


SGP_CORR_TABLE = {
    **{sgp_corr_key(rel, a, b): v for (a, b), v in _SGP_DIFF_PLAYER_MEASURED.items()
       for rel in (SGP_RELATION_SAME_TEAM_DIFF_PLAYER, SGP_RELATION_CROSS_TEAM)},
    sgp_corr_key(SGP_RELATION_SAME_TEAM_DIFF_PLAYER, "k_over", "nrfi_yes"): 0.22,
    # Game-line x prop correlations (Batch 2 / RES-12b, pooled under same_team_diff_player;
    # under legs flip the sign via the direction multiplier in _pair_rho)
    sgp_corr_key(SGP_RELATION_SAME_TEAM_DIFF_PLAYER, "ml", "pass_tds"): 0.28,
    sgp_corr_key(SGP_RELATION_SAME_TEAM_DIFF_PLAYER, "ml", "rush_yds"): 0.31,
    sgp_corr_key(SGP_RELATION_SAME_TEAM_DIFF_PLAYER, "ml", "pass_yds"): -0.08,
    sgp_corr_key(SGP_RELATION_SAME_TEAM_DIFF_PLAYER, "total", "pass_yds"): 0.34,
    sgp_corr_key(SGP_RELATION_SAME_TEAM_DIFF_PLAYER, "total", "rec_yds"): 0.26,
    # Same-player measured cells:
    # Note: Argon's spec values (0.68 for rec_yds x receptions) differ from the repo's measured
    # values (0.78 Nov 2 measurement) and the repo's measured values govern.
    sgp_corr_key(SGP_RELATION_SAME_PLAYER, "points", "threes"): 0.70,
    sgp_corr_key(SGP_RELATION_SAME_PLAYER, "rec_yds", "receptions"): 0.78,
    # Same-player allowlisted pairs (Batch 2 / RES-12b)
    # NFL
    sgp_corr_key(SGP_RELATION_SAME_PLAYER, "rush_yds", "anytime_td"): 0.32,
    sgp_corr_key(SGP_RELATION_SAME_PLAYER, "rec_yds", "anytime_td"): 0.32,
    # NBA
    sgp_corr_key(SGP_RELATION_SAME_PLAYER, "points", "rebounds"): 0.18,
    sgp_corr_key(SGP_RELATION_SAME_PLAYER, "points", "assists"): 0.15,
    sgp_corr_key(SGP_RELATION_SAME_PLAYER, "rebounds", "assists"): 0.22,
    # NHL
    sgp_corr_key(SGP_RELATION_SAME_PLAYER, "goals", "assists"): 0.18,
    sgp_corr_key(SGP_RELATION_SAME_PLAYER, "sog", "goals"): 0.35,
    # MLB
    sgp_corr_key(SGP_RELATION_SAME_PLAYER, "hits", "tb"): 0.72,
    sgp_corr_key(SGP_RELATION_SAME_PLAYER, "k_over", "outs"): 0.48,
}


@dataclass(frozen=True)
class PricerConfig:
    # Leg gates were widened 2026-10-26 (3 / 0.06 / 600 s -> 2 / 0.08 / 1500 s): the feeds refresh every ~10-15 min, so a 600 s
    # staleness limit rejected live legs part of every cycle. Still UNVALIDATED -- the tape's per-leg status shows what binds.
    min_books: int = 2
    max_disp: float = 0.08
    max_staleness_sec: float = 1500.0
    base_half_spread: float = 0.020
    size_addon_cap: float = 0.03
    size_addon_per_500: float = 0.005
    inv_gamma: float = 0.02
    max_ticker_contracts: float = 500.0
    tick: float = 0.01
    quote_single_leg: bool = False          # single-leg props are -EV to make passively (market_making_2026-10-12)
    # Argon Candidate 1 (verbatim directions, 2026-11-10): the shipped SGP-OFF default refused the same-game segment, which is
    # the only segment with a positive lay point estimate (+12.5c/contract) and ~83% of the fully priced pool, while every
    # measured run (replay QUOTE_CFG, the recorder) ran with SGP on. Default now matches the tested configuration.
    allow_same_game_combos: bool = True
    max_legs: int = 16
    # A combo may carry up to this many legs we cannot price (unmapped / thin / dispersed / stale). Such a leg is DROPPED from
    # the joint, which is a sound UPPER bound on P(YES) (a leg's probability is <= 1), so the lay quote only gets more
    # conservative. 0 = strict (any unpriced leg rejects the combo). A HOT (scratch/injury) leg always rejects the combo.
    # Argon Candidate 1 cap: 3, not the ad-hoc 16 of the measured runs -- bounded pricing graded +7.4c/contract at 2-3 unpriced
    # legs and decayed to -1.0c at 16+. Bounded pricing additionally requires an SGP anchor (a priced same-game pair; see
    # _price_combo): a pure cross-game combo keeps the hard rejection / effective max_unpriced_legs = 0 (cross-game graded
    # -5.4c/contract), per the same direction.
    max_unpriced_legs: int = 3
    # The SGP-anchor requirement for bounded pricing above, as a switch so the replay's MEASURE pass can disable it: the
    # measure pass is the grading instrument for every population (including the bounded cross-game tail Argon's metric
    # compares against), so it must stay permissive. Quote-path configs leave this True.
    bounded_requires_sgp_anchor: bool = True
    longshot_max_p: float = 0.35
    per_leg_edge: float = 0.015
    min_combo_edge: float = 0.035
    # The spec's edge is k * per_leg_edge, which is LINEAR in legs: a 14-leg combo would demand 21c, i.e. a NO bid of ~0.78 against
    # a fair ~0.998, which nobody accepts -- the lay could never fill by construction. Cap it (UNVALIDATED; tape will say).
    max_combo_edge: float = 0.06
    leg_safety_pad: float = 0.008
    min_collateral_roi: float = 0.030
    sgp_pair_buffer: float = 0.025
    # The buffer is per PAIR, so it grows with m^2 and saturated at the Frechet bound min(p) for any same-game group of 4+ priced
    # legs (13 props + winner => p_cons ~ 0.5 > longshot_max_p => every long SGP rejected as NOT_LONGSHOT). The copula already
    # runs at the measured / pooled rho (sgp_diff_player_default_rho 0.081 for unmeasured different-player pairs), above the
    # empirical prop correlation (research/sgp-empirical-rho: ~1.08-1.10x pairwise lift), so the buffer
    # is a second layer. Cap the total (3 pairs' worth leaves groups of <= 3 legs unchanged). UNVALIDATED.
    sgp_buffer_cap: float = 0.075
    # Per-relation pooled fallback for UNMEASURED different-player pairs (Nov 2 pooled margin-adjusted 0.081; Workstream G section
    # 3.2). Replaces the old flat sgp_default_rho = 0.15. Same-player unmeasured pairs deliberately have NO field here: lookup_sgp_rho
    # returns None for them and the pair fails closed, so no config value can price them.
    sgp_diff_player_default_rho: float = SGP_DIFF_PLAYER_DEFAULT_RHO
    sgp_mc_draws: int = 100_000
    model_guard: float = 0.15               # |p_model - p_cons| above this => trust the market (winner's curse)
    # Fee schedule multipliers (maker_fee_mult = 0.5 for resting maker quotes; taker_fee_mult = 1.0 for taker fills).
    maker_fee_mult: float = 0.5
    taker_fee_mult: float = 1.0
    # Fee reserve as a multiple of the 0.07 taker formula. Retained for backward compatibility.
    fee_mult: float = 0.5
    # P(yes | the protected twin did not void) is above the base series' P(over): a player who exits hurt after the first half settles a *PROT
    # market at the pre-game fair price instead of NO. That only hurts the LAY on a YES leg (a NO leg is already the favourable side), so the pad
    # goes on YES legs of *PROT tickers only. A flat add is the simplest bound for the small p of a longshot leg. UNVALIDATED.
    prot_yes_pad: float = 0.008
    # OPS-134: market-implied SGP correlation blend (ev.sgp_market_blend, v1 mined in OPS-128). PREPARED, NOT ACTIVATED:
    # default-off until shadow/tape calibration promotes it; when False, pricing and notes are byte-identical to pre-OPS-134.
    sgp_market_blend_enabled: bool = False
    sgp_market_table_path: str | None = None
    sgp_market_disagreement_rho: float = 0.05
    # MAK-02 Dec 20 shadow: Kalshi encodes size-unknown RFQs as contracts_fp "0.00" with target_cost_dollars set.
    # parse_rfq turns that into contracts == 0.0 (not None), so the target_cost derivation in _price_combo never
    # fires on production payloads and the maker gate rejects them REJ_RISK_SIZE_UNKNOWN. When True, an RFQ whose
    # contracts is None or <= 0 and which carries target_cost is sized from target_cost. ACTIVATED FOR SHADOW
    # ONLY (daemon shadow config + replay QUOTE_CFG); default False keeps record-mode tape and live behavior
    # byte-identical.
    size_unknown_from_target_cost: bool = False


@dataclass(frozen=True)
class LegFairValue:
    ticker: str
    sport: str                      # 'nfl' | 'mlb' | 'nba' | 'nhl'
    game_key: str                   # '{sport}:{YYYY-MM-DD}:{AWAY}@{HOME}' (ev.kalshi_map.game_key) or str(game_pk)
    market_class: str               # 'game_ml' | 'game_total' | 'game_spread' | 'nrfi' | 'player_prop'
    player_norm: str | None         # None for game lines
    stat: str
    strike: float
    p_cons_yes: float               # leave-Kalshi-out de-vigged consensus P(YES)
    n_books: int
    disp: float                     # MAD (or max-min) dispersion of per-book fair P
    p_model_yes: float | None       # calibrated model probability when one exists
    pooled: bool                    # consensus came from the adjacent-half-point pooled fallback
    updated_ts: float               # epoch seconds
    is_hot_scratch: bool = False
    # RUL-20261123 item 11: the highest de-vigged YES probability among the consensus books for this leg (the V2
    # stress input p_j,max, pre-registration section 5). Populated where the source retains per-book values (raw
    # prop-index exact rungs, directly-quoted game-line rungs); None where it does not (cycle-frame consensus
    # rows, interpolated / curve rungs) -- consumers treat None as "component missing", never as 0.
    p_max: float | None = None
    p_true_yes: float | None = None  # blended truth; defaults to blend(p_cons, p_model) in __post_init__
    protected: bool = False         # a <SERIES>PROT ticker (void-on-first-half-exit twin): see PricerConfig.prot_yes_pad
    team: str | None = None         # player's team code when known (prop ticker / feed row `team`); drives the SGP relation taxonomy
                                    # (sgp_relation): None = unknown, and an unknown-team pair falls back to the pooled different-player
                                    # bucket in derive_sgp_relation rather than guessing cross-team

    def __post_init__(self):
        if self.p_true_yes is None:
            object.__setattr__(self, "p_true_yes", blend_true_prob(self.p_cons_yes, self.p_model_yes,
                                                                   self.sport, self.stat))


def blend_true_prob(p_cons: float, p_model: float | None, sport: str, stat: str, guard: float = 0.15) -> float:
    """p_cons unless a validated blend weight exists for (sport, stat) AND the model does not diverge by more
    than `guard` (a model that far from 4+ books is the winner's-curse signature: trust the market)."""
    if p_model is None or not math.isfinite(float(p_model)) or abs(float(p_model) - p_cons) > guard:
        return float(p_cons)
    p = market_blend_prob(p_cons, p_model, sport, stat)
    return float(p_cons) if p != p else float(p)


def _num(x, default=None):
    try:
        v = float(x)
        return v if math.isfinite(v) else default
    except (TypeError, ValueError):
        return default


def _ts(x, default: float) -> float:
    if x is None:
        return default
    if isinstance(x, (int, float)):
        return float(x)
    try:
        return datetime.fromisoformat(str(x).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return default


def leg_from_row(row: dict, now: float | None = None) -> LegFairValue | None:
    """One feed row -> LegFairValue, or None when it lacks a ticker / a usable probability.

    Accepts an ev.sweep_nfl_props row (YES == the book's OVER, so `p_over` is P(YES)) or the generic keys
    {ticker, sport, game_key, market_class, player_norm, stat, strike, p_yes, n_books, disp, p_model_yes, pooled,
    updated_ts}; a `team` key, when the row carries one, becomes LegFairValue.team (the SGP relation taxonomy)."""
    now = time.time() if now is None else now
    ticker = row.get("ticker")
    p = _num(row.get("p_yes", row.get("p_over")))
    if not ticker or p is None or not (0.0 < p < 1.0):
        return None
    gk = str(row.get("game_key") or "")
    sport = str(row.get("sport") or (gk.split(":", 1)[0] if ":" in gk else "")).lower()
    pooled = bool(row.get("pooled")) or row.get("consensus_src") == "pooled"
    return LegFairValue(
        ticker=str(ticker), sport=sport, game_key=gk, market_class=str(row.get("market_class") or "player_prop"),
        player_norm=row.get("player_norm") or None, team=(str(row["team"]) if row.get("team") else None),
        stat=str(row.get("stat") or ""),
        strike=_num(row.get("strike"), 0.0), p_cons_yes=p, n_books=int(row.get("n_books") or 0),
        disp=_num(row.get("disp"), 1.0), p_max=_num(row.get("p_max")), p_model_yes=_num(row.get("p_model_yes")), pooled=pooled,
        updated_ts=_ts(row.get("updated_ts", row.get("ts")), now),
        protected=bool(row.get("protected")))


class InMemoryFairBook:
    """ticker -> LegFairValue with an atomic swap and a per-game hot-scratch flag (the last-look trigger)."""

    def __init__(self, hot_ttl_sec: float = 300.0, clock: Callable[[], float] = time.time):
        self._legs: dict[str, LegFairValue] = {}
        self._hot: dict[str, float] = {}            # game_key -> hot-until epoch
        self._game_keys: set = set()                # game_keys that have ANY game-market row (for the unmapped reason)
        self._prop_indices: dict = {}               # sport -> ev.kalshi_rfq_props.PropFairIndex (ticker-resolved player props)
        self._dyn: dict[str, tuple] = {}            # per-attach cache: ticker -> (leg | None, why); misses are cached too
        self.hot_ttl_sec, self._clock = hot_ttl_sec, clock

    def __len__(self) -> int:
        return len(self._legs)

    def vintage_id(self) -> str:
        """Tape schema v2 book_build_id: a short fingerprint of the current book vintage -- sha256 over
        (leg count, min updated_ts, max updated_ts) of the legs currently loaded, first 16 hex chars.
        "empty" when no legs are loaded. Two books with the same leg count and the same freshness span
        share an id; that is deliberate (it identifies the feed vintage, not the full book contents)."""
        if not self._legs:
            return "empty"
        stamps = [leg.updated_ts for leg in self._legs.values()]
        payload = f"{len(stamps)}:{min(stamps)}:{max(stamps)}".encode("ascii")
        return hashlib.sha256(payload).hexdigest()[:16]

    def replace_all(self, legs) -> int:
        new = {leg.ticker: leg for leg in legs}
        self._game_keys = {leg.game_key for leg in new.values() if leg.market_class.startswith("game_")}
        self._legs = new                             # single reference swap: readers see old or new, never partial
        return len(new)

    def load_rows(self, rows, now: float | None = None) -> int:
        now = self._clock() if now is None else now
        return self.replace_all([lf for lf in (leg_from_row(r, now) for r in rows) if lf is not None])

    def attach_prop_indices(self, indices: dict) -> None:
        """Swap in the per-sport prop indices (and drop the resolution cache, which is only valid for one set of indices)."""
        self._dyn = {}
        self._prop_indices = dict(indices or {})

    def _resolve_prop(self, ticker: str):
        return self._resolve_prop_why(ticker)[0]

    def _resolve_prop_why(self, ticker: str) -> tuple:
        if ticker in self._dyn:
            return self._dyn[ticker]
        out: tuple = (None, "not_a_prop_ticker")
        from ev.kalshi_props import ParsedPropTicker, parse_prop_ticker
        parsed = parse_prop_ticker(ticker)
        if isinstance(parsed, ParsedPropTicker):
            if parsed.sport not in self._prop_indices:
                # A registered prop series whose sport index is not attached RIGHT NOW (the feed was stale or missing
                # when indices were loaded). The Nov 3 coverage replay booked ~7.5k of these (KXNFLRECYDS / KXNFLREC)
                # as unknown_series because the miss fell through to the game-series check; the truth is that the
                # lookup had no index to resolve against, which is a snapshot gap, not an unknown series. Diagnostic
                # only: pricing is unchanged (the leg is unmapped either way).
                out = (None, "no_sport_index")
            else:
                out = self._prop_indices[parsed.sport].resolve_why(parsed)
        self._dyn[ticker] = out
        return out

    def why_unmapped(self, ticker: str) -> str | None:
        """Why a ticker has no fair value, for the tape: player props -> no_game / no_player / ambiguous_player / team_mismatch /
        no_stat / no_rung, or no_sport_index (a registered prop series whose sport index is not attached, i.e. a snapshot gap);
        game markets -> no_rung (we price that game, not that rung) / no_game_line (a covered league, but no line for that game:
        not on the slate yet, started, or a team we cannot map) / sport_not_covered; known-but-deliberately-unpriced series
        (soccer first-half / BTTS shapes) -> known_series_unpriced; else unknown_series."""
        if ticker in self._legs:
            return None
        why = self._resolve_prop_why(ticker)[1]
        if why != "not_a_prop_ticker":
            return why
        if (ticker or "").split("-", 1)[0] in _KNOWN_UNPRICED_SERIES:
            return "known_series_unpriced"
        m = _GAME_SERIES.match(ticker or "")
        if not m:
            return "unknown_series"
        sport = _COVERED_LEAGUES.get(m.group(1))
        if sport is None:
            return "sport_not_covered"
        from ev.kalshi_map import game_key, parse_event
        from ev.sports import ADAPTERS
        parts = ticker.split("-")
        parsed = parse_event(ADAPTERS[sport], f"{parts[0]}-{parts[1]}") if len(parts) >= 2 else None
        if not isinstance(parsed, tuple):
            return "no_game_line"
        return "no_rung" if game_key(sport, *parsed) in self._game_keys else "no_game_line"

    def upsert(self, leg: LegFairValue) -> None:
        self._legs[leg.ticker] = leg

    def mark_hot(self, game_key: str, now: float | None = None, ttl: float | None = None) -> None:
        now = self._clock() if now is None else now
        self._hot[game_key] = now + (self.hot_ttl_sec if ttl is None else ttl)

    def is_hot(self, game_key: str, now: float | None = None) -> bool:
        now = self._clock() if now is None else now
        return self._hot.get(game_key, 0.0) > now

    def get(self, ticker: str, now: float | None = None) -> LegFairValue | None:
        leg = self._legs.get(ticker)
        if leg is None:
            leg = self._resolve_prop(ticker)          # direct feed rows win; otherwise resolve a player prop from its ticker
        if leg is None:
            return None
        return replace(leg, is_hot_scratch=True) if self.is_hot(leg.game_key, now) else leg


# ---- RFQ payload ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class RFQLeg:
    ticker: str
    side: str                       # 'yes' | 'no' (lowercased)
    event_ticker: str | None = None


@dataclass(frozen=True)
class RFQ:
    rfq_id: str
    market_ticker: str
    legs: tuple                     # () for a single-market RFQ, else RFQLeg per mve_selected_legs
    contracts: float | None
    target_cost: float | None
    collection: str | None = None

    @property
    def is_combo(self) -> bool:
        return bool(self.legs)


def parse_rfq(p: dict) -> RFQ:
    """REST rfq object or WS rfq_created `msg` -> RFQ. Combo = non-empty mve_selected_legs (alias: legs)."""
    raw_legs = p.get("mve_selected_legs") or p.get("legs") or []
    legs = tuple(RFQLeg(str(l.get("market_ticker") or l.get("ticker") or ""), str(l.get("side") or "").lower(),
                        l.get("event_ticker")) for l in raw_legs)
    return RFQ(rfq_id=str(p.get("id") or p.get("rfq_id") or ""), market_ticker=str(p.get("market_ticker") or ""),
               legs=legs, contracts=_num(p.get("contracts_fp", p.get("contracts"))),
               target_cost=_num(p.get("target_cost_dollars")), collection=p.get("mve_collection_ticker"))


# ---- decision ------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class QuoteDecision:
    action: str                     # 'QUOTE' | 'REJECT'
    reason: str                     # 'PLAN' for a quote, else a REJ_* code
    rfq_id: str = ""
    kind: str = ""                  # 'single' | 'combo'
    yes_bid: float = 0.0
    no_bid: float = 0.0
    p_yes_true: float | None = None     # joint P(YES) used for EV (single: p_skewed-free blended truth)
    p_yes_cons: float | None = None     # padded joint used to set the price (combo)
    edge: float = 0.0
    ev_per_contract: float | None = None
    roi_on_collateral: float | None = None
    contracts: float | None = None
    collateral: float = 0.0
    legs: tuple = ()                    # per-leg snapshot dicts (last-look baseline)
    notes: dict = field(default_factory=dict)

    @property
    def quoted(self) -> bool:
        return self.action == "QUOTE"

    @property
    def yes_bid_fp(self) -> str:
        return f"{self.yes_bid:.4f}"

    @property
    def no_bid_fp(self) -> str:
        return f"{self.no_bid:.4f}"


def floor_to_tick(x: float, tick: float = 0.01) -> float:
    """Round DOWN to the grid (a lower bid is the safe direction), guarded against float noise."""
    return round(math.floor(x / tick + 1e-9) * tick, 4)


def _reject(rfq_id: str, kind: str, reason: str, **notes) -> QuoteDecision:
    return QuoteDecision("REJECT", reason, rfq_id=rfq_id, kind=kind, notes=notes)


SIGNED_RHO_BOUNDS = (-0.5, 0.75)


def _pair_rho(a: LegFairValue, da: int, b: LegFairValue, db: int, cfg: PricerConfig, signed: bool = False,
              audit: list | None = None) -> float | None:
    """Pairwise copula rho for a same-game pair, keyed by (relation, stat_a, stat_b) via sgp_relation + lookup_sgp_rho (Workstream G
    section 3.2 taxonomy). Default: floored at 0 (ignoring a negative correlation only overprices the lay: the safe side for p_cons).
    signed=True keeps the sign (bounded) for the unbiased p_true.
    Returns None when the pair has NO priceable rho -- an unmeasured same-player pair, which gets no default and fails closed."""
    relation = sgp_relation(a, b)
    rho = lookup_sgp_rho(relation, a.stat, b.stat, cfg)
    if rho is None:
        return None
    if cfg.sgp_market_blend_enabled:
        from ev.sgp_market_blend import blend_rho, market_read_for
        read = market_read_for(a.sport, a, b, relation, cfg.sgp_market_table_path)
        if read is not None:
            blended = blend_rho(rho, read)
            if audit is not None:
                audit.append({"sport": read.sport, "leg_family": read.leg_family,
                              "pair_type": read.pair_type, "scope": read.scope,
                              "rho_derived": rho, "rho_market": read.rho_market,
                              "rho_blend": blended, "weight_market": read.weight,
                              "n_market": read.n_market,
                              "allowance_market": read.allowance_market, "capped": False})
            rho = blended
    base = rho * da * db
    if signed:
        return min(SIGNED_RHO_BOUNDS[1], max(SIGNED_RHO_BOUNDS[0], base))
    return max(0.0, base)


def pair_rho_true(a: LegFairValue, da: int, b: LegFairValue, db: int, cfg: PricerConfig,
                  audit: list | None = None) -> float | None:
    """Thin wrapper over _pair_rho(..., signed=True) for unbiased p_true."""
    return _pair_rho(a, da, b, db, cfg, signed=True, audit=audit)


def pair_rho_cons(a: LegFairValue, da: int, b: LegFairValue, db: int, cfg: PricerConfig,
                  audit: list | None = None) -> float | None:
    """Thin wrapper over _pair_rho(..., signed=False) for conservative strike ceiling."""
    return _pair_rho(a, da, b, db, cfg, signed=False, audit=audit)


def _copula_joint(ps: list[float], R: np.ndarray, draws: int) -> float:
    """P(all events) under a Gaussian copula with correlation R (deterministic: fixed seed, common draws). Never below independence,
    unless R carries a negative correlation (only the unbiased p_true passes one): then the Monte Carlo value stands."""
    m = len(ps)
    w, v = np.linalg.eigh(R)
    w = np.clip(w, 1e-6, None)                                   # force PSD, then renormalise to unit diagonal
    R2 = (v * w) @ v.T
    d = np.sqrt(np.diag(R2))
    R2 = R2 / np.outer(d, d)
    L = np.linalg.cholesky(R2)
    z = np.random.default_rng(20261025).standard_normal((draws, m)) @ L.T
    nd = NormalDist()
    thr = np.array([nd.inv_cdf(min(max(p, 1e-6), 1 - 1e-6)) for p in ps])
    p_mc = float(np.mean(np.all(z <= thr, axis=1)))
    if bool((R < -1e-12).any()):
        return min(min(ps), p_mc)
    return min(min(ps), max(p_mc, float(np.prod(ps))))           # Frechet upper bound; never below independence


class KalshiRFQPricer:
    def __init__(self, book: InMemoryFairBook, cfg: PricerConfig | None = None,
                 inventory_fn: Callable[[str], float] | None = None):
        self.book, self.cfg = book, cfg or PricerConfig()
        self.inventory_fn = inventory_fn or (lambda ticker: 0.0)

    # ---- gates ----
    def leg_gate(self, leg: LegFairValue | None, now: float) -> str | None:
        cfg = self.cfg
        if leg is None:
            return REJ_UNMAPPED_TICKER
        if leg.n_books < cfg.min_books:
            return REJ_LOW_BOOKS
        if leg.disp > cfg.max_disp:
            return REJ_HIGH_DISPERSION
        if now - leg.updated_ts > cfg.max_staleness_sec:
            return REJ_STALE_CONSENSUS
        if leg.is_hot_scratch:
            return REJ_HOT_LINEUP_SCRATCH
        return None

    def price(self, rfq: RFQ | dict, now: float | None = None) -> QuoteDecision:
        now = time.time() if now is None else now
        if isinstance(rfq, dict):
            rfq = parse_rfq(rfq)
        return self._price_combo(rfq, now) if rfq.is_combo else self._price_single(rfq, now)

    # ---- single leg ----
    def _price_single(self, rfq: RFQ, now: float) -> QuoteDecision:
        cfg = self.cfg
        if not cfg.quote_single_leg:
            return _reject(rfq.rfq_id, "single", REJ_SINGLE_LEG_OFF)
        leg = self.book.get(rfq.market_ticker, now)
        bad = self.leg_gate(leg, now)
        if bad:
            return _reject(rfq.rfq_id, "single", bad, ticker=rfq.market_ticker)
        contracts = rfq.contracts or 0.0
        addon = min(cfg.size_addon_cap, cfg.size_addon_per_500 * (contracts / 500.0))
        req_edge = cfg.base_half_spread + addon
        net = self.inventory_fn(leg.ticker)
        skew = cfg.inv_gamma * max(-1.0, min(1.0, net / cfg.max_ticker_contracts))
        p_sk = leg.p_true_yes - skew
        yes_bid = max(0.0, min(0.99, floor_to_tick(p_sk - req_edge, cfg.tick)))
        no_bid = max(0.0, min(0.99, floor_to_tick((1.0 - p_sk) - req_edge, cfg.tick)))
        if yes_bid + no_bid > 1.0 - 2 * cfg.base_half_spread + 1e-9:
            no_bid = max(0.0, floor_to_tick(1.0 - 2 * cfg.base_half_spread - yes_bid, cfg.tick))
        if yes_bid <= 0.0 and no_bid <= 0.0:
            return _reject(rfq.rfq_id, "single", REJ_NO_EDGE, p=leg.p_true_yes)
        snap = (_snap(leg, "yes", leg.p_true_yes),)
        return QuoteDecision("QUOTE", "PLAN", rfq.rfq_id, "single", yes_bid, no_bid, p_yes_true=leg.p_true_yes,
                             edge=req_edge, contracts=contracts or None,
                             collateral=(contracts or 0.0) * max(yes_bid, no_bid), legs=snap,
                             notes={"skew": round(skew, 5), "size_addon": round(addon, 5)})

    # ---- combo ----
    def _price_combo(self, rfq: RFQ, now: float) -> QuoteDecision:
        cfg = self.cfg
        k = len(rfq.legs)
        if k < 2 or k > cfg.max_legs:
            return _reject(rfq.rfq_id, "combo", REJ_COMBO_LEG_UNVALIDATED, why=f"{k} legs")
        if len({l.ticker for l in rfq.legs}) != k:
            return _reject(rfq.rfq_id, "combo", REJ_COMBO_LEG_UNVALIDATED, why="duplicate leg ticker")
        resolved: list[tuple[LegFairValue, str, float]] = []
        status: list[dict] = []                    # one entry per leg, ALWAYS recorded: shows which gate binds, and how many
        hot = bad_side = False
        for l in rfq.legs:
            fv = self.book.get(l.ticker, now)
            bad = self.leg_gate(fv, now)
            if bad is None and l.side not in ("yes", "no"):
                bad, bad_side = f"unknown side {l.side!r}", True
            status.append({"ticker": l.ticker, "status": bad or "OK"})
            if bad == REJ_UNMAPPED_TICKER:
                status[-1]["why"] = self.book.why_unmapped(l.ticker)
            hot = hot or bad == REJ_HOT_LINEUP_SCRATCH
            if bad is None:
                resolved.append((fv, l.side, fv.p_true_yes if l.side == "yes" else 1.0 - fv.p_true_yes))
        n_unpriced = k - len(resolved)
        notes = {"legs_status": status, "n_priced": len(resolved), "n_unpriced": n_unpriced}
        if hot or bad_side or not resolved:
            return _reject(rfq.rfq_id, "combo", REJ_COMBO_LEG_UNVALIDATED, **notes)

        groups: dict[str, list[tuple[LegFairValue, str, float]]] = {}
        for item in resolved:
            groups.setdefault(item[0].game_key, []).append(item)
        sgp = any(len(g) > 1 for g in groups.values())
        if sgp and not cfg.allow_same_game_combos:
            return _reject(rfq.rfq_id, "combo", REJ_SGP_DISABLED, **notes)
        # Bounded pricing (dropping unpriced legs) is SGP-anchored only (Argon Candidate 1, 2026-11-10): a pure cross-game
        # combo -- no priced same-game pair -- keeps the hard rejection, i.e. its effective max_unpriced_legs is 0. A fully
        # priced cross-game combo is unaffected and still quotes on its own legs.
        if n_unpriced > cfg.max_unpriced_legs or (n_unpriced > 0 and not sgp and cfg.bounded_requires_sgp_anchor):
            return _reject(rfq.rfq_id, "combo", REJ_COMBO_LEG_UNVALIDATED, **notes)
        for g in groups.values():
            m = len(g)
            for i in range(m):
                for j in range(i + 1, m):
                    fv_i, _, _ = g[i]
                    fv_j, _, _ = g[j]
                    if fv_i.player_norm and fv_j.player_norm and fv_i.player_norm == fv_j.player_norm:
                        if is_sgp_collinear(fv_i.stat, fv_j.stat):
                            return _reject(rfq.rfq_id, "combo", REJ_SGP_COLLINEAR, **notes)
                        if lookup_sgp_rho(SGP_RELATION_SAME_PLAYER, fv_i.stat, fv_j.stat, cfg) is None:
                            return _reject(rfq.rfq_id, "combo", REJ_SGP_SAME_PLAYER, **notes)

        audit_true: list = []
        p_true = self._joint(groups, pad=0.0, conservative=False, audit=audit_true)
        p_cons = self._joint(groups, pad=cfg.leg_safety_pad)
        if p_true is None or p_cons is None:
            # Fail closed: a pair in the joint has no priceable rho (an unmeasured same-player pair -- no default may price it).
            # Unreachable today because the duplicate-player check above already rejects every same-player group; this is the
            # defence in depth that keeps the joint fail-closed if that gate ever changes (Argon Candidate 2 owns those cells).
            return _reject(rfq.rfq_id, "combo", REJ_SGP_SAME_PLAYER, why="unmeasured same-player pair has no rho", **notes)
        if audit_true:
            from ev.sgp_market_blend import TABLE_VERSION
            pairs = [{**e, "disagreement_rho": abs(e["rho_derived"] - e["rho_market"])} for e in audit_true]
            notes["sgp_market_blend"] = {
                "table_version": TABLE_VERSION,
                "pairs": pairs,
                "disagreement_rho_max": max(p["disagreement_rho"] for p in pairs),
                "flagged": any(p["disagreement_rho"] >= cfg.sgp_market_disagreement_rho or p["capped"] for p in pairs),
            }
        if p_cons > cfg.longshot_max_p:
            return _reject(rfq.rfq_id, "combo", REJ_COMBO_NOT_LONGSHOT, p_cons=round(p_cons, 4), **notes)
        edge = min(cfg.max_combo_edge, max(cfg.min_combo_edge, k * cfg.per_leg_edge))
        no_bid = min(0.99, floor_to_tick((1.0 - p_cons) - edge, cfg.tick))
        if no_bid <= 0.0:
            return _reject(rfq.rfq_id, "combo", REJ_NO_EDGE, p_cons=round(p_cons, 4), **notes)
        ev = (1.0 - p_true) - no_bid
        fee = taker_fee(no_bid, 100, cfg.maker_fee_mult) / 100.0
        roi = (ev - fee) / no_bid
        snaps = tuple(_snap(fv, side, p) for fv, side, p in resolved)
        notes.update(k=k, same_game=sgp, fee_reserve=round(fee, 5), bounded=n_unpriced > 0)
        if roi < cfg.min_collateral_roi:
            return QuoteDecision("REJECT", REJ_LOW_ROI, rfq.rfq_id, "combo", 0.0, no_bid, p_true, p_cons, edge, ev, roi,
                                 legs=snaps, notes=notes)
        contracts = rfq.contracts
        size_unknown = contracts is None or (cfg.size_unknown_from_target_cost and contracts <= 0)
        if size_unknown and rfq.target_cost:
            contracts = rfq.target_cost / max(1.0 - no_bid, cfg.tick)   # requester pays (1 - no_bid) per YES contract
            if cfg.size_unknown_from_target_cost:
                notes["size_source"] = "target_cost"
        return QuoteDecision("QUOTE", "PLAN", rfq.rfq_id, "combo", 0.0, no_bid, p_true, p_cons, edge, ev, roi,
                             contracts, (contracts or 0.0) * no_bid, snaps, notes)

    def _leg_p(self, fv: LegFairValue, side: str, p: float) -> float:
        """A leg's win probability as priced into the joint: a YES leg on a *PROT ticker carries the void-asymmetry pad."""
        return min(0.995, p + self.cfg.prot_yes_pad) if (fv.protected and side == "yes") else p

    def _joint(self, groups: dict, pad: float, conservative: bool = True, audit: list | None = None) -> float | None:
        """P(every leg wins). Independent across games; Gaussian copula inside a game. Returns None when any same-game pair has no
        priceable rho (an unmeasured same-player pair): the joint fails closed rather than pricing that pair off a default.

        conservative=True (p_cons, which SETS the no_bid): correlations floored at 0 and the capped per-pair buffer added, so it is an upper
        bound. conservative=False (p_true, used for EV / ROI and recorded as p_yes_true): signed correlations, no buffer, no
        independence floor when a pair is negatively correlated: the unbiased estimate, so an anti-synergy parlay shows its real edge."""
        cfg, total = self.cfg, 1.0
        for g in groups.values():
            ps = [min(0.99, self._leg_p(fv, side, p) + pad) for fv, side, p in g]
            if len(g) == 1:
                total *= ps[0]
                continue
            m = len(g)
            dirs = [1 if side == "yes" else -1 for _, side, _ in g]
            R = np.eye(m)
            audit_start = len(audit) if audit is not None else 0
            for i in range(m):
                for j in range(i + 1, m):
                    rho = (pair_rho_cons(g[i][0], dirs[i], g[j][0], dirs[j], cfg, audit=audit)
                           if conservative
                           else pair_rho_true(g[i][0], dirs[i], g[j][0], dirs[j], cfg, audit=audit))
                    if rho is None:
                        return None
                    R[i, j] = R[j, i] = rho
            pj = _copula_joint(ps, R, cfg.sgp_mc_draws)
            if cfg.sgp_market_blend_enabled and m == 2:
                from ev.sgp_market_blend import market_read_for
                read = market_read_for(g[0][0].sport, g[0][0], g[1][0],
                                       sgp_relation(g[0][0], g[1][0]), cfg.sgp_market_table_path)
                if read is not None:
                    cap = read.allowance_market * ps[0] * ps[1]
                    if pj > cap:
                        pj = cap
                        if audit is not None and len(audit) > audit_start:
                            audit[audit_start]["capped"] = True
            if conservative:
                pairs = m * (m - 1) // 2
                pj = min(min(ps), pj + min(cfg.sgp_buffer_cap, cfg.sgp_pair_buffer * pairs))
            total *= pj
        return total


def _snap(fv: LegFairValue, side: str, p_leg: float) -> dict:
    """Per-leg baseline stored with the quote; the last-look shield compares against it.

    Tape schema v2 (additive): the LegFairValue fields the design materializes at write time ride beside
    the v1 keys -- sport, market_class, stat, strike, team, disp, p_max, p_cons_yes, p_model_yes, pooled,
    is_hot_scratch, protected and fv_updated_ts (= fv.updated_ts, the fair-value age input). p_max /
    p_model_yes stay None where the source carries no such component (null = missing, never 0)."""
    return {"ticker": fv.ticker, "game_key": fv.game_key, "player_norm": fv.player_norm, "side": side,
            "p_leg": round(p_leg, 6), "p_true_yes": round(fv.p_true_yes, 6), "n_books": fv.n_books,
            "sport": fv.sport, "market_class": fv.market_class, "stat": fv.stat, "strike": fv.strike,
            "team": fv.team, "disp": fv.disp, "p_max": fv.p_max, "p_cons_yes": fv.p_cons_yes,
            "p_model_yes": fv.p_model_yes, "pooled": fv.pooled, "is_hot_scratch": fv.is_hot_scratch,
            "protected": fv.protected, "fv_updated_ts": fv.updated_ts}


def load_feed_rows(source: str) -> tuple[list[dict], float | None]:
    """Read a fair-value feed -> (rows, published_epoch | None). `source` is a local path or a storage key
    (e.g. 'EVSweep/nfl_props/latest.json'). The payload is either a list of rows or {"ts": ..., "rows": [...]}
    (the sweep's latest.json). The published `ts` becomes every row's updated_ts so staleness reflects the pull,
    not the time this process read the file."""
    import os
    if os.path.exists(source):
        with open(source, "rb") as fh:
            raw = fh.read()
    else:
        from mlb_core import storage
        raw = storage.read_bytes(source)
    import json
    data = json.loads(raw)
    if isinstance(data, list):
        return data, None
    return list(data.get("rows") or []), (_ts(data.get("ts"), 0.0) or None)
