"""De-vig for the MOD-44 market witness (ITEM 3, Dec 11, 2026).

METHOD CHOSEN: POWER de-vig. For a two-sided pair with raw implied
probabilities q_over, q_under (booksum S = q_over + q_under > 1), the
power de-vig finds the exponent k > 1 with

    q_over**k + q_under**k == 1

and reports (q_over**k, q_under**k) as the fair probabilities.

WHY POWER, NOT PROPORTIONAL (the thing being replaced): proportional
de-vig divides both sides by S, scaling the longshot and the favourite
by the same factor. On this market that is exactly wrong: the PPP over
at the 0.5 line is a skewed longshot (fair prob roughly 0.20-0.30, raw
implied ~0.27-0.33) against a heavy favourite under. The favourite-
longshot bias means the longshot side carries proportionally more of
the book's margin; proportional de-vig therefore leaves the over
systematically overpriced and the under underpriced in the witness,
which flatters/deflates model-vs-market edges on the side the model
mostly takes. The power transform (k > 1) shrinks small probabilities
proportionally more than large ones, moving margin off the longshot
onto the favourite, which is the standard correction for this skew
(the same family as Shin's method; power is chosen over Shin here
because it is a one-parameter root solve with no insider-trading
proportion to estimate on a thin ~500-row panel, and its two-sided
form is exactly hand-checkable).

HAND-CHECKED EXAMPLE (asserted in test_tiered_grading.py):
over +250 -> q_over = 100/350 = 0.285714; under -350 -> q_under =
350/450 = 0.777778; booksum = 1.063492. Power exponent k = 1.121019
solves 0.285714**k + 0.777778**k = 1, giving fair (0.245521, 0.754479).
Proportional de-vig would give (0.268657, 0.731343): the power method
moves 2.31 pp from the longshot over to the favourite under.
"""
from __future__ import annotations


def power_devig_pair(q_over: float, q_under: float, tol: float = 1e-12):
    """Return (p_over, p_under, k): power-de-vigged two-sided pair.

    If the pair is already fair (booksum <= 1 + tol) the inputs are
    returned renormalized with k = 1.0 (no margin to remove).
    """
    qo, qu = float(q_over), float(q_under)
    if not (0.0 < qo < 1.0 and 0.0 < qu < 1.0):
        raise ValueError(f"raw implied probs must be in (0,1), got {qo}, {qu}")
    s = qo + qu
    if s <= 1.0 + tol:
        return qo / s, qu / s, 1.0
    lo, hi = 1.0, 64.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if qo ** mid + qu ** mid > 1.0:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-13:
            break
    k = 0.5 * (lo + hi)
    return qo ** k, qu ** k, k


def power_devig_many(q_over, q_under):
    """Vectorized wrapper returning (p_over array, p_under array)."""
    import numpy as np
    qo = np.asarray(q_over, dtype=float)
    qu = np.asarray(q_under, dtype=float)
    po = np.empty_like(qo)
    pu = np.empty_like(qu)
    for i in range(len(qo)):
        a, b, _k = power_devig_pair(qo[i], qu[i])
        po[i], pu[i] = a, b
    return po, pu
