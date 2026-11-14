"""
Shared odds math used by all systems.
Single source of truth - do not reimplement in notebooks.
"""
import numpy as np
import pandas as pd


def american_to_implied_prob(odds) -> float:
    """Convert American odds to vig-inclusive implied probability."""
    if pd.isna(odds):
        return np.nan
    odds = float(odds)
    return 100 / (odds + 100) if odds > 0 else abs(odds) / (abs(odds) + 100)


def implied_to_american(prob) -> float:
    """Convert a probability to American odds."""
    if pd.isna(prob) or prob <= 0 or prob >= 1:
        return np.nan
    return round(-prob / (1 - prob) * 100) if prob > 0.5 else round((1 - prob) / prob * 100)


def american_to_decimal(odds) -> float:
    """Convert American odds to decimal (total return per 1 unit staked)."""
    if pd.isna(odds):
        return np.nan
    odds = float(odds)
    return 1.0 + (odds / 100.0 if odds > 0 else 100.0 / abs(odds))


def clv_pct_from_prices(entry_odds, closing_odds) -> float:
    """Closing Line Value as a price ratio (the industry-standard CLV).

    CLV% = (decimal_entry / decimal_close - 1) * 100

    Positive => you got a better price than the close (line moved your way).
    This is bounded and stable, unlike a probability-relative CLV which divides
    by the closing probability and blows up for small probs / mismatched lines.
    Same-side prices are compared, so book vig largely cancels.
    """
    d_entry = american_to_decimal(entry_odds)
    d_close = american_to_decimal(closing_odds)
    if pd.isna(d_entry) or pd.isna(d_close) or d_close <= 1.0:
        return np.nan
    return round((d_entry / d_close - 1.0) * 100.0, 4)


def remove_vig(prob_a: float, prob_b: float) -> tuple:
    """Remove vig from a two-sided market (PROPORTIONAL method). Returns (fair_a, fair_b).

    Proportional de-vig assumes vig is split in proportion to implied prob. It is
    known to MISPRICE favorites/longshots (the favorite-longshot bias): it shades
    too little off favorites. Shin and log de-vig (below) are the standard
    alternatives. See devig_two_way() for a method-selectable wrapper.
    """
    total = prob_a + prob_b
    if total <= 0 or pd.isna(total):
        return np.nan, np.nan
    return prob_a / total, prob_b / total


def shin_two_way(prob_a: float, prob_b: float) -> tuple:
    """Shin (1992) de-vig for a two-sided market. Returns (fair_a, fair_b).

    Models the vig as protection against insider/sharp money (proportion z) and
    backs out true probs. Shades favorites more than proportional, which better
    matches observed favorite-longshot bias. Solves for z numerically (robust for
    any over-round); falls back to proportional if inputs are degenerate.
    """
    if pd.isna(prob_a) or pd.isna(prob_b):
        return np.nan, np.nan
    s = prob_a + prob_b
    if s <= 0:
        return np.nan, np.nan
    if s <= 1.0:  # no vig present -> nothing to remove beyond normalization
        return remove_vig(prob_a, prob_b)

    def _fair(z):
        out = []
        for q in (prob_a, prob_b):
            val = (np.sqrt(z * z + 4.0 * (1.0 - z) * q * q / s) - z) / (2.0 * (1.0 - z))
            out.append(val)
        return out

    # Solve sum(_fair(z)) == 1 by bisection on z in (0, 0.5).
    lo, hi = 1e-9, 0.5
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if sum(_fair(mid)) > 1.0:
            lo = mid
        else:
            hi = mid
    fa, fb = _fair((lo + hi) / 2.0)
    tot = fa + fb
    if tot <= 0 or pd.isna(tot):
        return remove_vig(prob_a, prob_b)
    return fa / tot, fb / tot


def log_two_way(prob_a: float, prob_b: float) -> tuple:
    """Power/odds-ratio de-vig: fair_i proportional to q_i**k, solve k so sum==1.

    Another standard favorite-longshot correction. Returns (fair_a, fair_b).
    """
    if pd.isna(prob_a) or pd.isna(prob_b):
        return np.nan, np.nan
    s = prob_a + prob_b
    if s <= 0:
        return np.nan, np.nan
    if s <= 1.0:
        return remove_vig(prob_a, prob_b)

    def _sum(k):
        return prob_a ** k + prob_b ** k

    # k >= 1 shrinks the over-round; bisection on k in [1, 8].
    lo, hi = 1.0, 8.0
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if _sum(mid) > 1.0:
            lo = mid
        else:
            hi = mid
    k = (lo + hi) / 2.0
    tot = _sum(k)
    if tot <= 0 or pd.isna(tot):
        return remove_vig(prob_a, prob_b)
    return prob_a ** k / tot, prob_b ** k / tot


def prelec_inverse(prob: float, alpha: float) -> float:
    """Inverse one-parameter Prelec (1998) probability weighting, w^-1(q) = exp(-(-ln q) ** (1/alpha)).

    Snowberg & Wolfers (2010) explain the favorite-longshot bias as probability weighting:
    quoted/implied probabilities behave like w(p) = exp(-(-ln p) ** alpha) applied to true
    probabilities (plus the over-round), so recovering fair probabilities means applying the
    INVERSE weighting before normalizing. alpha == 1 is the identity (w(p) = p), so the
    de-vig reduces exactly to proportional. alpha < 1 deflates longshots relative to
    proportional (their implied probs are the most inflated); alpha > 1 does the opposite.
    `prob` must lie in (0, 1) and alpha > 0; anything else raises ValueError.
    """
    if not (alpha > 0.0):
        raise ValueError(f"prelec_inverse: alpha must be > 0, got {alpha!r}")
    if pd.isna(prob) or not (0.0 < float(prob) < 1.0):
        raise ValueError(f"prelec_inverse: prob must be in (0, 1), got {prob!r}")
    return float(np.exp(-((-np.log(float(prob))) ** (1.0 / alpha))))


def devig_prelec(probs, alpha: float) -> list:
    """N-outcome Prelec de-vig: r_i = w^-1(q_i) (see prelec_inverse), fair_i = r_i / sum(r).

    alpha is a SINGLE global curvature fitted out-of-sample (RES-06); it is not solved
    per market. A book whose implied probs sum to <= 1 carries no over-round to
    redistribute, so -- like shin/log -- it is only normalized (proportional). Inputs
    must be vig-inclusive implied probs in (0, 1) with sum > 1 for the transform to act.
    """
    probs = [float(p) for p in probs]
    if any(pd.isna(p) for p in probs):
        return [np.nan] * len(probs)
    s = float(sum(probs))
    if s <= 0.0:
        return [np.nan] * len(probs)
    if s <= 1.0:
        return [p / s for p in probs]
    raw = [prelec_inverse(p, alpha) for p in probs]
    tot = float(sum(raw))
    if tot <= 0.0 or pd.isna(tot):
        return [p / s for p in probs]
    return [r / tot for r in raw]


def devig_two_way(prob_a: float, prob_b: float, method: str = "proportional", alpha: float = 1.0) -> tuple:
    """Method-selectable two-way de-vig. method in {proportional, shin, log, prelec}.

    `alpha` is used only by method="prelec" (the Prelec curvature; 1.0 = proportional).
    It is a fitted global constant (RES-06), never solved per market.
    """
    if method == "shin":
        return shin_two_way(prob_a, prob_b)
    if method == "log":
        return log_two_way(prob_a, prob_b)
    if method == "prelec":
        fa, fb = devig_prelec([prob_a, prob_b], alpha)
        return fa, fb
    return remove_vig(prob_a, prob_b)


def devig_unilateral(market_prob: float, vig_pct: float = 0.07) -> float:
    """Remove vig from a one-sided prop market (HR yes/no, K over/under, etc.).

    For markets where only one side is quoted, there is no complementary
    probability to use the proportional devig method. We assume a fixed vig
    percentage embedded by the book and divide through.

    For YES props (HR yes, K over) where market_prob is vig-inclusive, devigging
    produces a LOWER fair probability — dividing by (1 + vig_pct) achieves this.

    Previous run_hr.py code used `market_prob / 1.07` which is arithmetically
    equivalent but hardcoded. This function centralises and names the assumption.

    Args:
        market_prob: vig-inclusive implied probability from American odds.
        vig_pct: book's embedded vig as a fraction (0.07 = 7% for DK HR props).
                 Calibrate empirically from historical closing-line analysis.

    Returns:
        Fair (no-vig) probability for the YES/OVER side.
    """
    if pd.isna(market_prob) or market_prob <= 0:
        return np.nan
    return float(market_prob) / (1.0 + vig_pct)


def kelly_stake(
    model_prob: float,
    odds,
    bankroll: float,
    fraction: float = 0.25,
    min_pct: float = 0.005,
    max_pct: float = 0.05,
) -> float:
    """Fractional Kelly criterion. Returns dollar stake.

    Full Kelly: f* = edge * (b + 1) / b
    where b = decimal odds - 1 (net payout per unit wagered), and
    edge = model_prob - p_breakeven. p_breakeven = 1/(b+1) is the
    VIG-INCLUSIVE implied probability of the *same* odds used for b -- NOT
    the de-vigged fair probability. b and the probability subtracted from
    model_prob must share the same price basis or Kelly is mis-specified;
    that basis is derived here internally (via american_to_implied_prob on
    the same `odds` passed for b) so callers can't mismatch it.

    Callers should still gate min_edge/EDGE_CAP on a de-vigged edge
    (model_prob - fair_prob) -- "does the model disagree with the sharp
    consensus" is a different, legitimate question from "is this specific
    price +EV," which is what Kelly sizing must answer. Pass the model's
    raw (post-calibration) probability here, not a precomputed edge.

    Previous formula used edge / b which undersized by ~52% at -110.
    Fixed 2026-05-19 (T01).

    Probability-basis fix 2026-08-17: previously this function took a
    precomputed `edge = model_prob - fair_prob` (de-vigged) while `b` came
    from the vig-inclusive price -- a basis mismatch that inflated every
    stake by roughly half the market's vig and could flag kelly_triggered
    on bets that were breakeven-or-worse against the actual price taken.
    See docs/audits/2026-08-16_cloud_efficiency_and_profitability_review.md
    finding A1.
    """
    if pd.isna(model_prob) or pd.isna(odds):
        return 0.0
    market_prob = american_to_implied_prob(odds)
    if pd.isna(market_prob):
        return 0.0
    edge = model_prob - market_prob
    if edge <= 0:
        return 0.0
    b = odds / 100 if odds > 0 else 100 / abs(odds)
    pct = max(0.0, edge * (b + 1) / b * fraction)
    if pct < min_pct:
        return 0.0
    return round(min(pct, max_pct) * bankroll, 2)


def _shin_fair_n(probs, z: float) -> list:
    """Shin's fair probabilities for an n-outcome market at insider fraction z (no renormalization)."""
    s = float(sum(probs))
    return [(np.sqrt(z * z + 4.0 * (1.0 - z) * p * p / s) - z) / (2.0 * (1.0 - z)) for p in probs]


def devig_three_way(p_home: float, p_draw: float, p_away: float, method: str = "power", alpha: float = 1.0) -> tuple:
    """Remove vig from a THREE-way market (soccer 1X2: home / draw / away). Returns (fair_home, fair_draw, fair_away)
    summing to 1.0 within 1e-9.

    Two-way devig cannot price a draw, so soccer needs its own: the overround must be allocated across three mutually
    exclusive outcomes. Methods:
      * "proportional": fair_i = p_i / S (S = sum of implied probs). Splits vig in proportion to price, which is known
        to under-shade longshots (the favorite-longshot bias, same flaw as remove_vig in two-way markets).
      * "power" (default): fair_i = p_i**k with k >= 1 solved so the fairs sum to 1; the exponent shrinks small
        probabilities proportionally more, pushing more of the overround onto the draw / underdog legs.
      * "shin": Shin (1993) insider-trading model generalized to three outcomes; solves for the insider fraction
        z in [0, 0.4). Also shades longshots harder than proportional.
      * "prelec": inverse one-parameter Prelec weighting (see devig_prelec) with the fitted global
        curvature `alpha` (1.0 = proportional). RES-06.

    Inputs must be vig-inclusive implied probabilities in (0, 1) with sum >= 1.0 (a sum below 1 is an arbitrage /
    data error, not a book); anything else raises ValueError -- callers must fail closed, never price a bad book.
    """
    probs = (float(p_home), float(p_draw), float(p_away))
    if any(pd.isna(p) or p <= 0.0 or p >= 1.0 for p in probs):
        raise ValueError(f"devig_three_way: implied probs must be in (0, 1), got {probs}")
    s = sum(probs)
    if s < 1.0 - 1e-12:
        raise ValueError(f"devig_three_way: implied probs sum to {s:.6f} < 1.0 (not a valid book)")
    if method not in ("proportional", "power", "shin", "prelec"):
        raise ValueError(f"devig_three_way: unknown method {method!r}")
    if s <= 1.0 + 1e-12 or method == "proportional":
        return tuple(p / s for p in probs)
    if method == "prelec":
        return tuple(devig_prelec(probs, alpha))
    if method == "power":
        # sum(p_i**k) decreases in k for p_i in (0, 1); at k=1 it is s > 1, so the root has k > 1. 20-step bisection
        # on [0.5, 5.0] per the soccer spec; a final renormalization pins the sum to 1.0 exactly.
        lo, hi = 0.5, 5.0
        for _ in range(20):
            mid = (lo + hi) / 2.0
            if sum(p ** mid for p in probs) > 1.0:
                lo = mid
            else:
                hi = mid
        k = (lo + hi) / 2.0
        raw = [p ** k for p in probs]
    else:  # shin
        lo, hi = 0.0, 0.4
        if sum(_shin_fair_n(probs, hi)) > 1.0:
            return tuple(p / s for p in probs)      # overround too large for z < 0.4: proportional fallback
        for _ in range(60):
            mid = (lo + hi) / 2.0
            if sum(_shin_fair_n(probs, mid)) > 1.0:
                lo = mid
            else:
                hi = mid
        raw = _shin_fair_n(probs, (lo + hi) / 2.0)
    tot = float(sum(raw))
    if tot <= 0 or pd.isna(tot):
        return tuple(p / s for p in probs)
    return tuple(float(v / tot) for v in raw)


def kelly_pct(model_prob: float, odds, fraction: float = 0.25) -> float:
    """Returns Kelly as fraction of bankroll. Use for signal gating.

    Full Kelly: f* = edge * (b + 1) / b (fixed 2026-05-19, T01).
    Same probability-basis fix as kelly_stake (2026-08-17) -- see its
    docstring. Pass the model's raw (post-calibration) probability, not a
    precomputed edge; the vig-inclusive breakeven prob is derived internally
    from `odds`.
    """
    if pd.isna(model_prob) or pd.isna(odds):
        return 0.0
    market_prob = american_to_implied_prob(odds)
    if pd.isna(market_prob):
        return 0.0
    edge = model_prob - market_prob
    if edge <= 0:
        return 0.0
    b = odds / 100 if odds > 0 else 100 / abs(odds)
    return max(0.0, edge * (b + 1) / b * fraction)