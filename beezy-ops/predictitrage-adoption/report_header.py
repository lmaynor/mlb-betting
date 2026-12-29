"""B-J2 join-denominator header model and markdown renderer.

Every join-derived report must include this block before its conclusions so
readers can audit the full population of events and lines considered, how many
were compared, why lines were excluded as single-venue or unmapped, and how
many were blocked by B-J1.

Conservation identity:
    lines_compared + sum(single_venue_or_unmapped.values()) + blocked_by_BJ1 == lines_total
"""

from __future__ import annotations

from dataclasses import dataclass

SECTION_HEADING = "## Join denominators (B-J2)"


def _require_non_negative_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer, got {value!r}")
    if value < 0:
        raise ValueError(f"{name} must be non-negative, got {value}")
    return value


@dataclass(frozen=True)
class DenominatorHeader:
    """Validated B-J2 denominator counts for a join-derived report."""

    events_total: int
    events_compared: int
    lines_total: int
    lines_compared: int
    single_venue_or_unmapped: dict[str, int]
    blocked_by_BJ1: int

    def validate(self) -> None:
        """Validate non-negativity and the line-count conservation identity."""
        events_total = _require_non_negative_int(self.events_total, "events_total")
        events_compared = _require_non_negative_int(
            self.events_compared, "events_compared"
        )
        lines_total = _require_non_negative_int(self.lines_total, "lines_total")
        lines_compared = _require_non_negative_int(
            self.lines_compared, "lines_compared"
        )
        blocked_by_bj1 = _require_non_negative_int(
            self.blocked_by_BJ1, "blocked_by_BJ1"
        )

        if events_compared > events_total:
            raise ValueError(
                f"events_compared ({events_compared}) exceeds events_total ({events_total})"
            )

        if not isinstance(self.single_venue_or_unmapped, dict):
            raise ValueError("single_venue_or_unmapped must be a dict of cause -> count")

        excluded_sum = 0
        for cause, count in self.single_venue_or_unmapped.items():
            if not isinstance(cause, str) or not cause.strip():
                raise ValueError(
                    f"single_venue_or_unmapped cause must be a non-empty string, got {cause!r}"
                )
            excluded_sum += _require_non_negative_int(
                count, f"single_venue_or_unmapped[{cause!r}]"
            )

        accounted = lines_compared + excluded_sum + blocked_by_bj1
        if accounted != lines_total:
            raise ValueError(
                "B-J2 conservation violated: "
                f"lines_compared ({lines_compared}) "
                f"+ sum(single_venue_or_unmapped) ({excluded_sum}) "
                f"+ blocked_by_BJ1 ({blocked_by_bj1}) "
                f"= {accounted} != lines_total ({lines_total})"
            )


def render_markdown(header: DenominatorHeader) -> str:
    """Render a validated ``DenominatorHeader`` as a B-J2 markdown section."""
    header.validate()
    lines = [
        SECTION_HEADING,
        f"events_total: {header.events_total}",
        f"events_compared: {header.events_compared}",
        f"lines_total: {header.lines_total}",
        f"lines_compared: {header.lines_compared}",
        "single_venue_or_unmapped:",
    ]
    for cause, count in header.single_venue_or_unmapped.items():
        lines.append(f"  {cause}: {count}")
    lines.append(f"blocked_by_BJ1: {header.blocked_by_BJ1}")
    return "\n".join(lines) + "\n"
