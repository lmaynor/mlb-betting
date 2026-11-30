"""BNK-13 backfill inventory: catalog classification, banked-partition inventory,
retention probes, and game-prop offer-shape probes.

Read-only against BettingPros (a bounded number of probe calls, paced >= 1s)
and against the bucket (listings only). Writes inventory.json next to this file.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-fixes")

from mlb_core.odds import bettingpros as bp  # noqa: E402

HERE = Path(__file__).resolve().parent
SPORTS = ["MLB", "NBA", "NFL", "NHL", "NCAAB", "NCAAF", "WNBA", "UFC"]
DECLARED_UA = "Beezy Research (beezy.fyi; research@beezy.fyi)"

REQ = {"n": 0}


def get(sess, path, params):
    time.sleep(1.0)
    REQ["n"] += 1
    return bp.api_get(sess, path, params)


def probe_offers(sess, sport, market_id, ds):
    """(n_events, page1_offers, total_pages) for one sport/market/date."""
    data = get(sess, "events", {"sport": sport, "date": ds})
    events = [e["id"] for e in (data.get("events") or []) if e.get("id") is not None]
    if not events:
        return 0, 0, 0
    data = get(sess, "offers", {
        "sport": sport, "market_id": market_id,
        "event_id": ":".join(str(e) for e in events),
        "location": "ALL", "limit": 10, "page": 1})
    offers = data.get("offers") or []
    total_pages = (data.get("_pagination") or {}).get("total_pages") or (1 if offers else 0)
    return len(events), len(offers), total_pages


def main() -> int:
    sess = bp.make_session()
    sess.headers["User-Agent"] = DECLARED_UA

    # ---- Part A: live catalog, classified ---------------------------------
    catalog = {}
    for sport in SPORTS:
        data = get(sess, "markets", {"sport": sport})
        rows = []
        for m in data.get("markets") or []:
            cat, per = m.get("category"), m.get("period")
            if cat in ("player-futures", "team-futures"):
                fam = "futures"
            elif cat == "specials":
                fam = "specials"
            elif cat == "player-props" and per == "game":
                fam = "props"
            elif cat in ("game-odds", "game-props"):
                fam = "games"
            else:
                fam = f"other:{cat}/{per}"
            rows.append({"id": m["id"], "slug": m["slug"], "category": cat,
                         "period": per, "family": fam})
        catalog[sport] = rows
        print(f"catalog {sport}: {len(rows)} markets", flush=True)

    by_slug = {(s, m["slug"]): m for s, ms in catalog.items() for m in ms}

    # ---- Part B: banked partitions in the bucket ---------------------------
    from mlb_core import storage
    banked = {}  # (prefix, folder) -> {count, min, max}
    prefixes = []
    for sport in SPORTS:
        sl = sport.lower()
        prefixes += [f"Odds/bettingpros_{sl}", f"Odds/bettingpros_{sl}_games"]
    for prefix in prefixes:
        folders: dict[str, list[str]] = {}
        for key in storage.list_keys(prefix + "/"):
            parts = key.split("/")
            if len(parts) >= 4 and parts[-1].endswith(".parquet"):
                folders.setdefault(parts[-2], []).append(parts[-1][:-8])
        n_parts = 0
        for folder, dates in folders.items():
            banked[f"{prefix}|{folder}"] = {
                "count": len(dates), "min": min(dates), "max": max(dates)}
            n_parts += len(dates)
        print(f"banked {prefix}: {len(folders)} folders, {n_parts} partitions", flush=True)

    # ---- Part C: retention probes ------------------------------------------
    # (sport, slug, [dates newest->oldest]); stop at first empty after a hit.
    probes = [
        ("NBA", "points", ["2021-12-01", "2021-10-20"]),
        ("NBA", "q1-over-under", ["2025-01-15", "2023-01-15", "2021-12-15"]),
        ("NHL", "shots", ["2022-11-02", "2022-10-13"]),
        ("NFL", "passing-yards", ["2021-09-12"]),
        ("NFL", "moneyline", ["2021-09-12"]),
        ("NFL", "q1-over-under", ["2025-09-07", "2023-09-10", "2021-09-12"]),
        ("NCAAF", "passing-yards", ["2025-08-30", "2024-09-07", "2023-09-02", "2022-09-03", "2021-09-04"]),
        ("NCAAF", "first-half-spread", ["2025-08-30", "2024-09-07", "2023-09-02", "2022-09-03", "2021-09-04"]),
        ("NCAAB", "points", ["2024-11-04", "2023-11-06", "2022-11-07", "2021-11-09"]),
        ("NCAAB", "team-total-points", ["2024-11-06", "2023-11-08", "2022-11-09", "2021-11-10"]),
        ("WNBA", "points", ["2025-05-16", "2024-05-14", "2023-05-19", "2022-05-06"]),
        ("WNBA", "moneyline", ["2025-05-16", "2024-05-14", "2023-05-19", "2022-05-06"]),
        ("UFC", "moneyline", ["2025-01-18", "2024-01-20", "2023-01-21", "2022-01-22"]),
    ]
    retention = {}
    for sport, slug, dates in probes:
        m = by_slug.get((sport, slug))
        if not m:
            retention[f"{sport}/{slug}"] = {"error": "not in live catalog"}
            continue
        results = []
        for ds in dates:
            nev, noff, pages = probe_offers(sess, sport, m["id"], ds)
            results.append({"date": ds, "events": nev, "offers_p1": noff, "total_pages": pages})
            print(f"probe {sport}/{slug} {ds}: events={nev} offers_p1={noff} pages={pages}", flush=True)
        retention[f"{sport}/{slug}"] = {"market_id": m["id"], "results": results}

    # Draft specials: does BP serve NFL events on draft day 2025-04-24?
    data = get(sess, "events", {"sport": "NFL", "date": "2025-04-24"})
    draft_events = len(data.get("events") or [])
    print(f"probe NFL draft-day events 2025-04-24: {draft_events}", flush=True)

    # ---- Part D: game-prop offer shapes (raw selection structure) ----------
    shapes = {}
    for sport, slug, ds in [("NBA", "team-total-points", "2026-11-17"),
                            ("NBA", "q1-over-under", "2026-11-17"),
                            ("NBA", "overtime", "2026-11-17"),
                            ("NFL", "first-to-10-points", "2026-11-15"),
                            ("NHL", "team-total-goals", "2026-11-17")]:
        m = by_slug.get((sport, slug))
        if not m:
            shapes[f"{sport}/{slug}"] = {"error": "not in live catalog"}
            continue
        data = get(sess, "events", {"sport": sport, "date": ds})
        events = [e["id"] for e in (data.get("events") or []) if e.get("id") is not None]
        if not events:
            shapes[f"{sport}/{slug}"] = {"date": ds, "events": 0}
            continue
        data = get(sess, "offers", {
            "sport": sport, "market_id": m["id"],
            "event_id": ":".join(str(e) for e in events),
            "location": "ALL", "limit": 10, "page": 1})
        offers = data.get("offers") or []
        sample = []
        for o in offers[:2]:
            sample.append({
                "participants": o.get("participants"),
                "selections": [
                    {k: s.get(k) for k in ("selection", "label", "participant",
                                           "opening_line", "books")}
                    for s in (o.get("selections") or [])],
            })
            for s in sample[-1]["selections"]:
                if isinstance(s.get("books"), list):
                    s["books"] = f"<{len(s['books'])} books>"
                if isinstance(s.get("opening_line"), dict):
                    s["opening_line"] = {k: s["opening_line"].get(k)
                                         for k in ("line", "cost", "book_id", "created")}
        shapes[f"{sport}/{slug}"] = {"date": ds, "events": len(events),
                                     "offers_p1": len(offers), "sample": sample}
        print(f"shape {sport}/{slug} {ds}: events={len(events)} offers_p1={len(offers)}", flush=True)

    out = {"catalog": catalog, "banked": banked, "retention": retention,
           "draft_day_nfl_events": draft_events, "shapes": shapes,
           "probe_requests": REQ["n"]}
    (HERE / "inventory.json").write_text(json.dumps(out, indent=1, default=str))
    print(f"WROTE inventory.json ({REQ['n']} probe requests)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
