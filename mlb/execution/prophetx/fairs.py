"""mlb.execution.prophetx.fairs -- Fair-probability providers for ProphetX quoting.

Safety invariants:
- `BookMidFairProvider` anchors to ProphetX's own book mid and is a STAND-IN for offline
  proof/dry-run replay ONLY. It is NOT a model and NOT leave-venue-out.
- Live quoting MUST use `FileFairProvider` backed by an external model fair snapshot.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from mlb.execution.prophetx.books import BookView


class BookMidFairProvider:
    """STAND-IN for offline proof only; anchors to ProphetX's own book mid.

    NOT a pricing model and NOT leave-venue-out; live mode must use `FileFairProvider`.
    """

    def fair_prob0(self, view: BookView) -> float | None:
        if len(view.outcomes) != 2:
            return None
        p0 = float(view.outcomes[0].best_prob)
        p1 = float(view.outcomes[1].best_prob)
        denom = p0 + p1
        if denom <= 0.0:
            return None
        return p0 / denom


class FileFairProvider:
    """Fair-probability provider backed by a JSON mapping `"<event_id>:<market_id>:<line>" -> prob0`."""

    def __init__(self, path: str | os.PathLike[str]):
        self.path = Path(path)
        self._fairs: dict[str, float] = {}
        self.reload()

    def reload(self) -> None:
        with open(self.path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        if not isinstance(raw, dict):
            raise ValueError(f"fairs file {self.path} must contain a JSON object")
        self._fairs = {str(k): float(v) for k, v in raw.items() if v is not None}

    def fair_prob0(self, view: BookView) -> float | None:
        line_str = "None" if view.line is None else str(view.line)
        key = f"{view.event_id}:{view.market_id}:{line_str}"
        return self._fairs.get(key)
