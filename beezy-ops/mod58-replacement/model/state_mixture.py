"""State-uncertainty mixture for the MOD-58 replacement model.

Per the Astra ULTRA ruling (MOD-58-OPTIMIZATION-ASTRA-ULTRA-2026-12-20,
section 2): represent ambiguous live states as a mixture over legal
alternative states,

    p = sum_z w_z * p(s_z),

e.g. possession flipped, or the score moved by one made/missed FT.
Until source-specific weights are validated, weights are EQUAL by
default, and the prediction *range* across plausible states (not just
the mixture mean) controls abstention: a decision proceeds only if the
minimum edge across plausible states still clears the caller's edge
test.
"""

from __future__ import annotations

import numpy as np


def _predict_one(model, hypothesis) -> float:
    """Evaluate the model on one hypothesis.

    ``model`` may be a plain callable hypothesis -> p, or an object with
    ``predict_state_proba(hypothesis)``, or an object with
    ``predict_proba(X)`` taking a single feature row (positive-class
    probability is used when it returns a 2-vector). A hypothesis is
    whatever the model consumes: typically a 37-dim feature vector from
    ``features.win_features`` for one legal alternative state, or a
    (state, priors) pair behind a closure.
    """
    if callable(model):
        p = model(hypothesis)
    elif hasattr(model, "predict_state_proba"):
        p = model.predict_state_proba(hypothesis)
    elif hasattr(model, "predict_proba"):
        p = model.predict_proba(np.asarray(hypothesis, dtype=float).reshape(1, -1))
        p = np.asarray(p, dtype=float).ravel()
        p = p[-1] if p.size == 2 else p[0]
        return float(p)
    else:
        raise TypeError("model must be callable or expose predict_state_proba/predict_proba")
    p = np.asarray(p, dtype=float).ravel()
    if p.size != 1:
        raise ValueError(f"model returned {p.size} values for one hypothesis")
    return float(p[0])


def predict_with_state_mixture(model, state_hypotheses, weights=None):
    """Mixture prediction over legal alternative states.

    Returns a dict with the weighted mixture probability ``p``, the
    per-hypothesis probabilities ``hypotheses_ps``, ``p_min``, ``p_max``,
    the ``range`` (p_max - p_min), and the normalized ``weights`` used.
    Equal weights are the default until source-specific weights are
    validated (ruling, section 2).
    """
    hyps = list(state_hypotheses)
    if not hyps:
        raise ValueError("at least one state hypothesis is required")
    ps = np.array([_predict_one(model, h) for h in hyps], dtype=float)
    if np.any((ps < 0.0) | (ps > 1.0)):
        raise ValueError(f"model returned probabilities outside [0, 1]: {ps}")
    if weights is None:
        w = np.full(len(hyps), 1.0 / len(hyps))
    else:
        w = np.asarray(weights, dtype=float)
        if w.shape != (len(hyps),) or np.any(w < 0) or w.sum() <= 0:
            raise ValueError("weights must be nonnegative, match hypotheses, and sum > 0")
        w = w / w.sum()
    return {
        "p": float(w @ ps),
        "hypotheses_ps": ps,
        "p_min": float(ps.min()),
        "p_max": float(ps.max()),
        "range": float(ps.max() - ps.min()),
        "weights": w,
    }


def should_abstain(p, hypotheses_ps, edge_floor_fn) -> bool:
    """Abstain unless EVERY plausible state clears the edge test.

    ``edge_floor_fn`` maps a probability to a numeric edge (e.g.
    ``lambda q: q - ask - fee``). The decision is blocked (returns True)
    when the minimum edge across the plausible states is <= 0, i.e. the
    worst legal state fails the test, per the ruling's proposed policy
    that the minimum edge across plausible states must still clear the
    requirements. ``p`` is the mixture probability, accepted for the
    caller's logging/policy use; the abstention rule itself is driven
    by the worst hypothesis, which is <= p whenever p is a convex
    mixture of the hypotheses.
    """
    ps = np.asarray(hypotheses_ps, dtype=float)
    if ps.size == 0:
        return True
    if not (0.0 <= float(p) <= 1.0):
        raise ValueError("p outside [0, 1]")
    edges = np.array([float(edge_floor_fn(float(q))) for q in ps], dtype=float)
    return bool(edges.min() <= 0.0)


def make_edge_fn(ask, fee=0.0):
    """Simple edge function: model probability minus ask minus fee."""
    ask = float(ask)
    fee = float(fee)
    return lambda q: q - ask - fee
