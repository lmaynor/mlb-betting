#!/usr/bin/env python3
"""Assemble a dated AI Studio context pack for beezy consults.

Output: ~/workspace/beezy/aistudio/packs/pack-<YYYY-MM-DD>.md containing
  1. MISSION.md in full (the governing document),
  2. a scoreboard section: every WORKSTREAMS.md line carrying a date that
     falls in the next WINDOW_DAYS days (the live gates), and
  3. a blank TASK section the caller fills with the question + evidence.

Idempotent: same inputs + same date produce the same file. Runnable from
any directory; all paths resolve from this script's location.
"""
from __future__ import annotations

import re
import sys
from datetime import date, timedelta
from pathlib import Path

WINDOW_DAYS = 30
SCOREBOARD_BYTE_CAP = 9_500
LINE_CHAR_CAP = 500

HERE = Path(__file__).resolve().parent          # ~/workspace/beezy/aistudio
BEEZY = HERE.parent                             # ~/workspace/beezy
MISSION = BEEZY / "MISSION.md"
REGISTRY = BEEZY / "WORKSTREAMS.md"
OUT_DIR = HERE / "packs"

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
MONTH_RE = "|".join(sorted(MONTHS, key=len, reverse=True))
ISO_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
NAMED_RE = re.compile(
    rf"\b({MONTH_RE})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:\s*,?\s*(\d{{4}}))?",
    re.IGNORECASE,
)


def line_dates(line: str, today: date) -> list[date]:
    """All concrete dates mentioned on a line (yearless ones resolved to the
    nearest plausible year: this year, or next if >45 days in the past)."""
    found: list[date] = []
    for y, m, d in ISO_RE.findall(line):
        try:
            found.append(date(int(y), int(m), int(d)))
        except ValueError:
            pass
    for mon, d, y in NAMED_RE.findall(line):
        month = MONTHS[mon.lower()]
        day = int(d)
        if y:
            try:
                found.append(date(int(y), month, day))
            except ValueError:
                pass
        else:
            for year in (today.year, today.year + 1):
                try:
                    cand = date(year, month, day)
                except ValueError:
                    continue
                if year == today.year and cand < today - timedelta(days=45):
                    continue
                found.append(cand)
                break
    return found


def scoreboard(today: date) -> str:
    horizon = today + timedelta(days=WINDOW_DAYS)
    picked: list[str] = []
    for raw in REGISTRY.read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        if any(today <= d <= horizon for d in line_dates(line, today)):
            if len(line) > LINE_CHAR_CAP:
                line = line[:LINE_CHAR_CAP].rstrip() + " …"
            picked.append(line)
    body = "\n".join(picked)
    encoded = body.encode("utf-8")
    if len(encoded) > SCOREBOARD_BYTE_CAP:
        cut = encoded[:SCOREBOARD_BYTE_CAP].decode("utf-8", errors="ignore")
        body = cut.rsplit("\n", 1)[0] + (
            "\n\n[Scoreboard truncated to fit the pack budget; "
            "full registry: ~/workspace/beezy/WORKSTREAMS.md]"
        )
    return body


def main() -> int:
    today = date.today()
    horizon = today + timedelta(days=WINDOW_DAYS)
    mission = MISSION.read_text(encoding="utf-8").strip()
    pack = f"""# Beezy context pack — {today.isoformat()}

Assembled by aistudio/build-context-pack.py. This pack plus the attached
MISSION.md are the consult's full context. Standing rules are in the master
prompt (system instructions).

## Mission (full text of MISSION.md)

{mission}

## Scoreboard — registry lines with a dated gate in the next {WINDOW_DAYS} days
## (through {horizon.isoformat()}, extracted {today.isoformat()} from WORKSTREAMS.md)

{scoreboard(today)}

## Task

<!-- CALLER: replace this section before sending. State the question, the
decision it feeds, and the evidence (numbers, file excerpts, prior rulings).
Anything the reviewer needs that is not pasted here or in the mission will
be answered "not in pack". -->
"""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"pack-{today.isoformat()}.md"
    out.write_text(pack, encoding="utf-8")
    print(f"{out}  ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
