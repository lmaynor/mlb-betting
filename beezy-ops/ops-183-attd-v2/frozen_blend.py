"""Frozen MOD-45 served blend, with the RB revert (Dec 11, 2026).

The served blend is the frozen band-recalibrated blend of the MOD-45 Lane C
hillclimb (grade_outputs/hillclimb_results.json): band-wise monotone
recalibration fit on 2024 OOF rows only, blend weight w = 0.32 fit on 2024
band-recalibrated rows only, both frozen:

    blend_p = w * recalibrated_model_p + (1 - w) * market_p

RB REVERT (this module's reason to exist). Per the AI Studio ruling on the
WR/TE program (~/workspace/beezy/argon-rulings/
MOD-45-WRTE-AISTUDIO-RULING-2026-12-11.md, section 6: "Revert RBs to the
market baseline"), rows whose position is RB are served at the market
probability exactly; the model contributes nothing on RB rows.

Evidence: the RB shard of the frozen blend on the 2025 holdout was
significantly negative — paired log-loss gain vs the market alone of
-0.00476, 95% game-clustered CI [-0.00856, -0.00117], n = 1,876 rows /
272 games (grade_outputs/exploratory_shards_2025.json, shard
"position_RB"; exploratory family, but the interval is entirely below
zero). WR, TE, QB and unknown-position rows are blended exactly as before.
"""

from __future__ import annotations

from typing import Optional, Sequence, Union

import numpy as np

FROZEN_BLEND_W = 0.32  # fit on 2024 band-recalibrated rows only (frozen)
REVERT_POSITIONS = ("RB",)

ArrayLike = Union[float, Sequence[float], np.ndarray]


def is_reverted(position) -> bool:
    """True when a row's position reverts to the market baseline."""
    return isinstance(position, str) and position.strip().upper() in REVERT_POSITIONS


def apply_frozen_blend(recal_model_p: ArrayLike, market_p: ArrayLike,
                       positions: Optional[Sequence] = None,
                       w: float = FROZEN_BLEND_W):
    """Blend recalibrated model probabilities with the market.

    positions, when given, is a per-row sequence aligned with the inputs;
    rows whose position is in REVERT_POSITIONS return market_p exactly
    (RB revert, ruling section 6 — see module docstring). Rows with a
    missing/unknown position are blended normally (fail-open to the frozen
    blend, never to a fabricated position). Scalar inputs return a float.
    """
    recal = np.asarray(recal_model_p, dtype=float)
    mkt = np.asarray(market_p, dtype=float)
    blend = w * recal + (1.0 - w) * mkt
    if positions is not None:
        pos = np.asarray([str(p) if p is not None else "" for p in positions])
        mask = np.isin(np.char.upper(np.char.strip(pos)), list(REVERT_POSITIONS))
        blend = np.where(mask, mkt, blend)
    if np.ndim(blend) == 0:
        return float(blend)
    return blend


def blend_one(recal_model_p: float, market_p: float,
              position: Optional[str] = None, w: float = FROZEN_BLEND_W) -> float:
    """Single-row served blend (RB rows return market_p exactly)."""
    if is_reverted(position):
        return float(market_p)
    return float(w * recal_model_p + (1.0 - w) * market_p)
