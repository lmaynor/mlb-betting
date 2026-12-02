"""ESPN scoreboard discovery dates — pure logic, no network.

ESPN keys its scoreboards to US/Eastern dates, not UTC dates: a game
tipping at 04:00Z sits on the *prior* ET date's board. The desk used to
build its query window from the UTC date, so at UTC rollover (00:00Z)
every late game fell out of discovery hours before its tip — the desk
stopped evaluating late games in their final pregame hour and their
closing snapshots came out hours stale (see
CLOSING-SNAPSHOT-BUILD-REPORT.md).

The fix: anchor the window to the Eastern date. The queried dates are
the ET date of `now` plus the next `days_ahead` ET dates — the same
span the old UTC window covered, shifted onto the boards ESPN actually
uses. The current ET date is always in the window, so a game is
discoverable from the start of its ET slate day until its tip.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")


def query_dates(now: datetime, days_ahead: int = 2) -> list[date]:
    """ET scoreboard dates to query at instant `now` (tz-aware).

    Returns [et_today, et_today + 1, ..., et_today + days_ahead].
    """
    if now.tzinfo is None:
        raise ValueError("query_dates requires a tz-aware datetime")
    et_today = now.astimezone(ET).date()
    return [et_today + timedelta(days=off) for off in range(0, days_ahead + 1)]
