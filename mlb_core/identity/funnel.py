"""Miss-bucket telemetry counter and funnel conservation receipt (spec section 4B)."""
from __future__ import annotations

from typing import Any

from mlb_core.identity.model import MISS_BUCKETS


class ConservationError(ValueError):
    """Raised when input_rows != resolved_rows + sum(miss_buckets)."""


class MissCounter:
    """Structured counter over the 6 spec-defined miss buckets."""

    def __init__(self) -> None:
        self._counts: dict[str, int] = {b: 0 for b in MISS_BUCKETS}

    def increment(self, bucket: str, n: int = 1) -> None:
        if bucket not in self._counts:
            raise ValueError(f"Unknown miss bucket {bucket!r}; expected one of {MISS_BUCKETS}")
        if n < 0:
            raise ValueError(f"Increment count must be >= 0, got {n}")
        self._counts[bucket] += n

    def get(self, bucket: str) -> int:
        if bucket not in self._counts:
            raise ValueError(f"Unknown miss bucket {bucket!r}; expected one of {MISS_BUCKETS}")
        return self._counts[bucket]

    def __getitem__(self, bucket: str) -> int:
        return self.get(bucket)

    def counts(self) -> dict[str, int]:
        return dict(self._counts)

    def total(self) -> int:
        return sum(self._counts.values())

    def reset(self) -> None:
        for b in self._counts:
            self._counts[b] = 0

    def to_dict(self) -> dict[str, int]:
        return self.counts()


_JOIN_MISS_BUCKETS = (
    "UNMAPPED_TEAM_CODE",
    "UNMAPPED_PLAYER_NO_CANDIDATE",
    "AMBIGUOUS_PLAYER_MULTI_MATCH",
    "TEAM_MISMATCH",
)


def funnel_receipt(
    input_rows: int,
    resolved_rows: int,
    miss_counter: MissCounter | dict[str, int] | None = None,
    *,
    strict: bool = True,
) -> dict[str, Any]:
    """Build a structured JSON-serializable funnel receipt enforcing count conservation
    (input_rows == resolved_rows + sum(miss_buckets)) and the empty-result rule."""
    if input_rows < 0 or resolved_rows < 0:
        raise ValueError(f"Row counts must be non-negative (got input_rows={input_rows}, resolved_rows={resolved_rows})")

    if miss_counter is None:
        buckets = {b: 0 for b in MISS_BUCKETS}
    elif isinstance(miss_counter, MissCounter):
        buckets = miss_counter.counts()
    else:
        unknown = set(miss_counter) - set(MISS_BUCKETS)
        if unknown:
            raise ValueError(f"Unknown miss bucket(s): {sorted(unknown)}")
        buckets = {b: int(miss_counter.get(b, 0)) for b in MISS_BUCKETS}
        if any(v < 0 for v in buckets.values()):
            raise ValueError("Miss bucket counts must be non-negative")

    total_misses = sum(buckets.values())
    conserved = input_rows == (resolved_rows + total_misses)
    if strict and not conserved:
        raise ConservationError(
            f"Funnel conservation violated: input_rows={input_rows} != "
            f"resolved_rows={resolved_rows} + total_misses={total_misses} ({buckets})"
        )

    join_miss_rows = sum(buckets[b] for b in _JOIN_MISS_BUCKETS)
    no_boxscore_rows = buckets["NO_BOXSCORE_OUTCOME_BANKED"]
    no_witness_rows = buckets["NO_WITNESS_PANEL"]

    is_empty = resolved_rows == 0
    empty_reason: str | None = None
    if is_empty:
        if input_rows == 0:
            empty_reason = "NO_INPUT_ROWS"
        elif join_miss_rows == input_rows:
            empty_reason = "ALL_ROWS_FAILED_IDENTITY_JOIN"
        elif no_boxscore_rows == input_rows:
            empty_reason = "ALL_ROWS_NO_BOXSCORE_OUTCOME_BANKED"
        elif no_witness_rows == input_rows:
            empty_reason = "ALL_ROWS_NO_WITNESS_PANEL"
        elif total_misses == input_rows:
            empty_reason = "ALL_ROWS_DROPPED_MIXED_BUCKETS"
        else:
            empty_reason = "UNCONSERVED_EMPTY_RESULT"

    return {
        "input_rows": int(input_rows),
        "resolved_rows": int(resolved_rows),
        "miss_buckets": buckets,
        "total_misses": int(total_misses),
        "join_miss_rows": int(join_miss_rows),
        "no_boxscore_rows": int(no_boxscore_rows),
        "no_witness_rows": int(no_witness_rows),
        "is_empty": is_empty,
        "empty_reason": empty_reason,
        "conserved": conserved,
    }
