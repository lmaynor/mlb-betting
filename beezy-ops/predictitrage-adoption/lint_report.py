"""CLI linter validating B-J2 denominator headers in markdown reports.

Usage:
    python3 lint_report.py <report.md>

Exit codes:
    0  Header present and conservation identity holds.
    1  Missing header, malformed fields, or conservation violation.
"""

from __future__ import annotations

from pathlib import Path
import re
import sys

from report_header import DenominatorHeader, SECTION_HEADING

_HEADING_RE = re.compile(r"^#{1,6}\s+")
_B_J2_HEADING_RE = re.compile(r"^##\s+Join denominators \(B-J2\)\s*$")
_INT_RE = re.compile(r"^-?\d+$")

_REQUIRED_SCALAR_KEYS = (
    "events_total",
    "events_compared",
    "lines_total",
    "lines_compared",
    "blocked_by_BJ1",
)
_OPTIONAL_SCALAR_KEYS = ("post_filter_qualifiers",)
_KNOWN_TOP_KEYS = frozenset(
    (*_REQUIRED_SCALAR_KEYS, *_OPTIONAL_SCALAR_KEYS, "single_venue_or_unmapped")
)


def _parse_int(raw: str, label: str, problems: list[str]) -> int | None:
    text = raw.strip()
    if not _INT_RE.match(text):
        problems.append(f"field '{label}' must be an integer, got {raw!r}")
        return None
    return int(text)


def lint_text(text: str) -> list[str]:
    """Validate the B-J2 header block in markdown ``text``.

    Returns an empty list when clean, or a list of human-readable problems.
    """
    lines = text.splitlines()
    heading_indices = [
        idx for idx, line in enumerate(lines) if _B_J2_HEADING_RE.match(line)
    ]

    if not heading_indices:
        return [f"missing '{SECTION_HEADING}' header block"]
    if len(heading_indices) > 1:
        return [
            f"found {len(heading_indices)} '{SECTION_HEADING}' blocks (expected exactly 1)"
        ]

    start = heading_indices[0] + 1
    block_lines: list[str] = []
    for line in lines[start:]:
        if _HEADING_RE.match(line):
            break
        block_lines.append(line)

    problems: list[str] = []
    scalars: dict[str, int] = {}
    single_venue_or_unmapped: dict[str, int] = {}
    saw_single_venue_key = False
    in_single_venue = False

    for line_no, raw_line in enumerate(block_lines, start=start + 1):
        if not raw_line.strip():
            continue

        is_indented = raw_line[0] in (" ", "\t")
        if is_indented:
            if not in_single_venue:
                problems.append(
                    f"line {line_no}: unexpected indented line outside 'single_venue_or_unmapped': {raw_line!r}"
                )
                continue
            if ":" not in raw_line:
                problems.append(
                    f"line {line_no}: malformed cause entry (expected 'cause: count'): {raw_line!r}"
                )
                continue
            cause_raw, count_raw = raw_line.split(":", 1)
            cause = cause_raw.strip()
            if not cause:
                problems.append(f"line {line_no}: empty cause name in {raw_line!r}")
                continue
            if cause in single_venue_or_unmapped:
                problems.append(
                    f"line {line_no}: duplicate cause {cause!r} in single_venue_or_unmapped"
                )
                continue
            val = _parse_int(count_raw, f"single_venue_or_unmapped.{cause}", problems)
            if val is not None:
                single_venue_or_unmapped[cause] = val
            continue

        # Top-level key: value line.
        in_single_venue = False
        if ":" not in raw_line:
            problems.append(
                f"line {line_no}: expected 'key: value' inside B-J2 block, got {raw_line!r}"
            )
            continue

        key_raw, value_raw = raw_line.split(":", 1)
        key = key_raw.strip()
        value = value_raw.strip()

        if key not in _KNOWN_TOP_KEYS:
            problems.append(f"line {line_no}: unknown key {key!r} in B-J2 block")
            continue

        if key == "single_venue_or_unmapped":
            if saw_single_venue_key:
                problems.append(
                    f"line {line_no}: duplicate key 'single_venue_or_unmapped'"
                )
                continue
            saw_single_venue_key = True
            in_single_venue = True
            if value:
                problems.append(
                    f"line {line_no}: 'single_venue_or_unmapped' expects indented 'cause: count' lines, got inline {value!r}"
                )
            continue

        if key in scalars:
            problems.append(f"line {line_no}: duplicate key {key!r}")
            continue
        parsed = _parse_int(value, key, problems)
        if parsed is not None:
            if key == "post_filter_qualifiers" and parsed < 0:
                problems.append(
                    f"line {line_no}: field 'post_filter_qualifiers' must be non-negative, got {parsed}"
                )
            scalars[key] = parsed

    for req_key in _REQUIRED_SCALAR_KEYS:
        if req_key not in scalars:
            problems.append(f"missing required field '{req_key}' in B-J2 block")
    if not saw_single_venue_key:
        problems.append(
            "missing required field 'single_venue_or_unmapped' in B-J2 block"
        )

    if problems:
        return problems

    header = DenominatorHeader(
        events_total=scalars["events_total"],
        events_compared=scalars["events_compared"],
        lines_total=scalars["lines_total"],
        lines_compared=scalars["lines_compared"],
        single_venue_or_unmapped=single_venue_or_unmapped,
        blocked_by_BJ1=scalars["blocked_by_BJ1"],
    )
    try:
        header.validate()
    except ValueError as exc:
        problems.append(str(exc))

    return problems


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python3 lint_report.py <report.md>", file=sys.stderr)
        return 1

    report_path = Path(args[0])
    try:
        text = report_path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error reading {report_path}: {exc}", file=sys.stderr)
        return 1

    problems = lint_text(text)
    if problems:
        for problem in problems:
            print(f"B-J2 lint error: {problem}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
