"""Tests for B-J2 denominator header rendering and report linting."""

from pathlib import Path
import subprocess
import sys

import pytest

from lint_report import lint_text
from report_header import DenominatorHeader, render_markdown

LINT_SCRIPT = Path(__file__).resolve().parent.parent / "lint_report.py"


def _sample_header() -> DenominatorHeader:
    return DenominatorHeader(
        events_total=50,
        events_compared=42,
        lines_total=200,
        lines_compared=140,
        single_venue_or_unmapped={
            "single_venue_only": 35,
            "unmapped_team": 10,
        },
        blocked_by_BJ1=15,
    )


def test_valid_header_renders_and_lints_clean():
    header = _sample_header()
    md = render_markdown(header) + "\n## Conclusions\nSample findings.\n"
    assert md.startswith("## Join denominators (B-J2)\n")
    assert lint_text(md) == []


def test_valid_header_empty_unmapped_lints_clean():
    header = DenominatorHeader(
        events_total=10,
        events_compared=10,
        lines_total=40,
        lines_compared=32,
        single_venue_or_unmapped={},
        blocked_by_BJ1=8,
    )
    md = render_markdown(header)
    assert lint_text(md) == []


def test_missing_block_fails():
    md = "# Report\n\n## Conclusions\nNo denominator block here.\n"
    problems = lint_text(md)
    assert problems
    assert any("missing" in p.lower() for p in problems)


def test_conservation_violation_fails_validate_and_lint():
    bad = DenominatorHeader(
        events_total=10,
        events_compared=8,
        lines_total=100,
        lines_compared=50,
        single_venue_or_unmapped={"unmapped": 10},
        blocked_by_BJ1=5,
    )
    with pytest.raises(ValueError, match="conservation"):
        bad.validate()

    bad_md = (
        "## Join denominators (B-J2)\n"
        "events_total: 10\n"
        "events_compared: 8\n"
        "lines_total: 100\n"
        "lines_compared: 50\n"
        "single_venue_or_unmapped:\n"
        "  unmapped: 10\n"
        "blocked_by_BJ1: 5\n"
    )
    problems = lint_text(bad_md)
    assert problems
    assert any("conservation" in p.lower() for p in problems)


def test_negative_count_fails_validate():
    bad = DenominatorHeader(
        events_total=10,
        events_compared=10,
        lines_total=10,
        lines_compared=11,
        single_venue_or_unmapped={},
        blocked_by_BJ1=-1,
    )
    with pytest.raises(ValueError, match="non-negative"):
        bad.validate()


def test_prefiltered_shard_annotation_is_additive():
    header = _sample_header()
    md = render_markdown(header) + "post_filter_qualifiers: 12\n\n## Conclusions\n"
    assert lint_text(md) == []

    # Annotation alone must never substitute for the B-J2 denominator header.
    substitute_only = "## Join denominators (B-J2)\npost_filter_qualifiers: 12\n"
    problems = lint_text(substitute_only)
    assert problems
    assert any("missing required field" in p for p in problems)


def test_cli_exit_codes(tmp_path: Path):
    good_file = tmp_path / "good.md"
    good_file.write_text(render_markdown(_sample_header()), encoding="utf-8")
    res_ok = subprocess.run(
        [sys.executable, str(LINT_SCRIPT), str(good_file)],
        capture_output=True,
        text=True,
    )
    assert res_ok.returncode == 0

    bad_file = tmp_path / "bad.md"
    bad_file.write_text("# Missing header\n", encoding="utf-8")
    res_bad = subprocess.run(
        [sys.executable, str(LINT_SCRIPT), str(bad_file)],
        capture_output=True,
        text=True,
    )
    assert res_bad.returncode == 1
    assert res_bad.stderr.strip()
