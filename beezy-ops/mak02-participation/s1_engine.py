"""
OPS-225 S1 engine subclass.

The frozen files (`candidate.py`, `engine.py`, `journal.py`, `manifest.py`,
`risk.py`, `settlement.py`, `manifest.json`) are untouched. The swap of
`candidate.decide` inside `S1Engine.process_rfq` is process-local to the S1
process and exists solely to apply the prereg's early-window reserve, which the
frozen candidate deliberately does not have. The control process never imports
this module.
"""

from __future__ import annotations

import candidate as cand
import s1_decide
from engine import Engine


class S1Engine(Engine):
    """Engine subclass that applies S1 early-window reserve during `process_rfq`."""

    def process_rfq(
        self,
        rfq: cand.RFQInput,
        snapshot_ts: float,
        now: float | None = None,
    ) -> cand.Decision:
        orig_decide = cand.decide
        cand.decide = lambda r, n, c, comp, dlv: s1_decide.decide_with_reserve(
            r, n, c, comp, dlv, _base_decide=orig_decide
        )
        try:
            return super().process_rfq(rfq, snapshot_ts, now=now)
        finally:
            cand.decide = orig_decide
