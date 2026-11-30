"""BNK-13 backfill plan generator.

Builds plan_units.jsonl (the drip's work list) from:
  * the live catalog classification in inventory.json (futures + specials
    excluded -- futures were never captured and cannot be backfilled; specials
    attach to no game-day events: NFL draft day 2025-04-24 returned 0 events),
  * the exact banked date sets in the bucket (so already-banked units are
    never re-planned, and stale-gap units are exactly the missing dates),
  * measured retention starts (inventory.py + microprobe.py, Nov 19, 2026).

Tier order (Luc's priority): T1a stale-gap closure for banked NBA/NHL/NFL
markets; T1b the six configured-but-unbanked NBA prop markets' full retained
history; T2 remaining NBA/NHL/NFL history; T3 NCAAF + NCAAB; T4 WNBA + UFC.
MLB contributes zero units: its 16 uncollected catalog markets are all
futures (excluded), and its 29 collected markets live in the frozen wide
bank -- forward long-format MLB banking is the BNK-13 build lane's job from
spring 2027, not this drip's.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

from google.cloud import storage as gcs

HERE = Path(__file__).resolve().parent
BUCKET = "concrete-crow-445205-m4-mlb-data"
END = date(2026, 11, 18)  # last closed day at plan time

# Measured retention starts (oldest dates with offers, Nov 19, 2026 probes):
#   NBA props+games: offers on 2021-10-20 -> season start 2021-10-01
#   NFL props+games: offers on 2021-09-12 -> 2021-09-01
#   NHL props: offers on 2022-10-13 -> 2022-10-01; NHL game props (team-total-
#     goals) offers on 2022-11-02 -> games family also starts 2022-10-01
#   NCAAF games: 1H spread offers 2022-09-03, none 2021-09-04 -> 2022-09-01
#   NCAAF props: offers ONLY in the 2026 season (2026-11-14 yes; 2025-11-29
#     and five earlier Saturdays no) -> 2026-08-01
#   NCAAB props+games: offers on 2021-11-09/10 -> 2021-11-01
#   WNBA props: offers 2025 only (2024 zero for points and assists) -> 2025-05-01
#   WNBA games: moneyline offers 2024-05-14, none 2023 -> 2024-05-01
#   UFC: moneyline offers 2022-01-22 (2023-01-21 card empty -- markers absorb)
RETENTION_START = {
    ("NBA", "props"): date(2021, 10, 1), ("NBA", "games"): date(2021, 10, 1),
    ("NFL", "props"): date(2021, 9, 1), ("NFL", "games"): date(2021, 9, 1),
    ("NHL", "props"): date(2022, 10, 1), ("NHL", "games"): date(2022, 10, 1),
    ("NCAAF", "props"): date(2026, 8, 1), ("NCAAF", "games"): date(2022, 9, 1),
    ("NCAAB", "props"): date(2021, 11, 1), ("NCAAB", "games"): date(2021, 11, 1),
    ("WNBA", "props"): date(2025, 5, 1), ("WNBA", "games"): date(2024, 5, 1),
    ("UFC", "games"): date(2022, 1, 1),
}
MONTHS = {
    "NBA": {10, 11, 12, 1, 2, 3, 4, 5, 6}, "NHL": {10, 11, 12, 1, 2, 3, 4, 5, 6},
    "NFL": {9, 10, 11, 12, 1, 2}, "NCAAF": {8, 9, 10, 11, 12, 1},
    "NCAAB": {11, 12, 1, 2, 3, 4}, "WNBA": {5, 6, 7, 8, 9, 10},
    "UFC": set(range(1, 13)),
}
SPORT_ORDER = ["NBA", "NHL", "NFL", "NCAAF", "NCAAB", "WNBA", "UFC"]
NBA_SIX = {"points-rebounds", "points-assists", "rebounds-assists",
           "steals", "blocks", "double-double"}
CORE_LABEL = {"moneyline": "moneyline", "spread": "spread", "total": "total",
              "puck-line": "spread"}
# Rough offers-pages per unit, from the Nov 19, 2026 probes (upper-bound
# planning factors; the events call adds 1 per sport-date group).
PAGE_FACTOR = {
    ("NBA", "props"): 8, ("NHL", "props"): 12, ("NFL", "props"): 4,
    ("NCAAF", "props"): 10, ("NCAAB", "props"): 9, ("WNBA", "props"): 4,
    ("NBA", "games"): 2, ("NHL", "games"): 2, ("NFL", "games"): 2,
    ("NCAAF", "games"): 6, ("NCAAB", "games"): 4, ("WNBA", "games"): 2,
    ("UFC", "games"): 2,
}

DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.parquet$")


def season_dates(sport: str, start: date, end: date) -> list[str]:
    out = []
    d = start
    while d <= end:
        if d.month in MONTHS[sport] and (sport != "UFC" or d.weekday() in (4, 5, 6)):
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def main() -> None:
    inv = json.loads((HERE / "inventory.json").read_text())
    catalog = inv["catalog"]

    # exact banked date sets per (prefix, folder)
    client = gcs.Client(project="concrete-crow-445205-m4")
    bucket = client.bucket(BUCKET)
    done: dict[tuple[str, str], set] = {}
    prefixes = sorted({f"Odds/bettingpros_{s.lower()}" for s in SPORT_ORDER}
                      | {f"Odds/bettingpros_{s.lower()}_games" for s in SPORT_ORDER})
    for prefix in prefixes:
        for blob in bucket.list_blobs(prefix=prefix + "/"):
            parts = blob.name.split("/")
            if len(parts) != 4:  # Odds / bettingpros_{sport}[_games] / folder / file
                continue
            m = DATE_RE.match(parts[3])
            if m:
                done.setdefault((prefix, parts[2]), set()).add(m.group(1))
    print(f"banked folders: {len(done)}, partitions: {sum(len(v) for v in done.values())}")

    units: list[dict] = []
    excluded = {"futures": 0, "specials": 0}
    # MLB is excluded from the drip entirely (see module docstring); count its
    # futures/specials here so the exclusion accounting covers all 364 markets.
    for m in catalog.get("MLB", []):
        if m["family"] in ("futures", "specials"):
            excluded[m["family"]] += 1
    for sport in SPORT_ORDER:
        for m in catalog[sport]:
            kind = m["family"]
            if kind in ("futures", "specials"):
                excluded[kind] += 1
                continue
            family = kind  # "props" | "games"
            slug = m["slug"]
            if family == "props":
                prefix, folder, core_label = f"Odds/bettingpros_{sport.lower()}", slug, None
            else:
                prefix = f"Odds/bettingpros_{sport.lower()}_games"
                core_label = CORE_LABEL.get(slug)
                folder = core_label or slug
            banked_dates = done.get((prefix, folder), set())
            start = RETENTION_START[(sport, family)]
            if banked_dates:
                start = min(start, date.fromisoformat(min(banked_dates)))
            candidates = season_dates(sport, start, END)
            missing = [ds for ds in candidates if ds not in banked_dates]
            if banked_dates and sport in ("NBA", "NHL", "NFL"):
                tier = "T1a"
            elif sport == "NBA" and family == "props" and slug in NBA_SIX:
                tier = "T1b"
            elif sport in ("NBA", "NHL", "NFL"):
                tier = "T2"
            elif sport in ("NCAAF", "NCAAB"):
                tier = "T3"
            else:
                tier = "T4"
            for ds in missing:
                units.append({"tier": tier, "sport": sport, "family": family,
                              "slug": slug, "market_id": m["id"], "folder": folder,
                              "prefix": prefix, "core_label": core_label, "date": ds})

    # Order: tier, sport, date descending (newest first), props before games,
    # slug. Same-(sport, date) units stay adjacent so they share one events call.
    def sort_key(u):
        return (u["tier"], SPORT_ORDER.index(u["sport"]),
                -date.fromisoformat(u["date"]).toordinal(),
                0 if u["family"] == "props" else 1, u["slug"])
    units.sort(key=sort_key)

    with (HERE / "plan_units.jsonl").open("w") as f:
        for u in units:
            f.write(json.dumps(u) + "\n")

    # summary + request estimate
    from collections import Counter
    tier_units = Counter(u["tier"] for u in units)
    groups = {(u["sport"], u["date"]) for u in units}
    est_requests = len(groups)
    tier_requests: Counter = Counter()
    for u in units:
        r = PAGE_FACTOR[(u["sport"], u["family"])]
        est_requests += r
        tier_requests[u["tier"]] += r
    summary = {
        "generated": "2026-11-19",
        "plan_end_date": END.isoformat(),
        "total_units": len(units),
        "sport_date_groups": len(groups),
        "estimated_requests_upper": est_requests,
        "units_by_tier": dict(sorted(tier_units.items())),
        "est_requests_by_tier": dict(sorted(tier_requests.items())),
        "excluded_markets": excluded,
        "mlb_note": "MLB contributes 0 units: its 16 uncollected markets are all "
                    "futures (counted in excluded_markets); its 29 collected markets "
                    "live in the frozen wide bank; forward long-format MLB banking "
                    "rides the BNK-13 build lane / Mar 1, 2027 relaunch.",
        "retention_starts": {f"{s}/{f}": d.isoformat()
                             for (s, f), d in sorted(RETENTION_START.items())},
    }
    (HERE / "plan_summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
