#!/usr/bin/env python3
"""MOD-04 Cluster (f) — NBA turnovers venue availability probe.

READ-ONLY. Reads banked data from GCS only; writes one JSON result per
game day to gs://concrete-crow-445205-m4-mlb-data/MOD04/turnovers_probe/
plus a local copy next to this script. No orders, quotes, or account
actions anywhere. No credentials beyond the VM's existing GCS ADC
(read/write to our own bucket only).

Unlock condition (RUL-20261124-sota-models, Cluster (f)): turnovers props
posted on >=1 automated exchange OR >=3 recreational books, on >=5 of 7
game nights, with two-way vig <= 7% and playable limits. Turnovers
MODELING stays frozen regardless of probe outcome.

Usage: probe.py [--date YYYY-MM-DD] [--no-upload]
Default date = today in America/Chicago.
"""
import argparse, gzip, json, os, re, sys
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

os.environ.setdefault(
    "GOOGLE_APPLICATION_CREDENTIALS",
    os.path.expanduser("~/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json"),
)
os.environ.setdefault("GOOGLE_CLOUD_PROJECT", "concrete-crow-445205-m4")

from google.cloud import storage  # noqa: E402

BUCKET = "concrete-crow-445205-m4-mlb-data"
LOCAL_DIR = os.path.dirname(os.path.abspath(__file__))
REC_BOOKS = ["fanatics", "hardrock", "betrivers", "caesars", "draftkings", "espnbet", "fanduel"]
TOV_RE = re.compile(r"turnover", re.I)
TOV_KALSHI_RE = re.compile(r"(TOV|TURNOVER)", re.I)


def implied(american):
    if american is None:
        return None
    a = float(american)
    return (-a) / (-a + 100.0) if a < 0 else 100.0 / (a + 100.0)


def two_way_vig(over_american, under_american):
    po, pu = implied(over_american), implied(under_american)
    if po is None or pu is None:
        return None
    return round(po + pu - 1.0, 4)


def check_prophetx(b, target):
    """Banked ProphetX sampler runs. Runs for a slate may be banked under
    dt=<target> or dt=<target-1>; scan both, filter scheduled date."""
    out = {"venue": "prophetx", "type": "exchange", "posted": False,
           "markets": [], "evidence": {}, "errors": []}
    cats, games, scanned = {}, set(), 0
    prev = (date.fromisoformat(target) - timedelta(days=1)).isoformat()
    for dt in {prev, target}:
        for blob in b.list_blobs(prefix=f"ProphetX/probe/dt={dt}/"):
            if not blob.name.endswith(".jsonl"):
                continue
            try:
                text = blob.download_as_text()
            except Exception as e:
                out["errors"].append(f"{blob.name}: {e!r:.120}")
                continue
            for line in text.splitlines():
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get("tournament") != "NBA":
                    continue
                if (r.get("scheduled_utc") or "")[:10] != target:
                    continue
                scanned += 1
                games.add(r.get("event"))
                cat = r.get("category") or ""
                cats[cat] = cats.get(cat, 0) + 1
                name = r.get("market_name") or ""
                if TOV_RE.search(cat) or TOV_RE.search(name):
                    m = {"market_id": r.get("market_id"), "market_name": name,
                         "category": cat, "event": r.get("event"),
                         "event_id": r.get("event_id"), "line": r.get("line"),
                         "spread_cents": r.get("spread_cents"), "outcomes": []}
                    for o in r.get("outcomes", []):
                        m["outcomes"].append({
                            "name": o.get("name"), "best_price": o.get("best_price"),
                            "touch_qty": o.get("touch_qty"),
                            "depth3_qty": o.get("depth3_qty")})
                    out["markets"].append(m)
    out["posted"] = len(out["markets"]) > 0
    out["evidence"] = {"nba_market_rows_scanned_for_date": scanned,
                       "games_seen": sorted(g for g in games if g),
                       "categories_seen": cats,
                       "source": f"gs://{BUCKET}/ProphetX/probe/dt={prev}/ and dt={target}/"}
    return out


def check_kalshi(b, target):
    """Banked Kalshi catalog probe rows (VM cannot reach the Kalshi API
    directly; banked data only). Scans the most recent probe partitions
    on/before target; flags staleness explicitly."""
    out = {"venue": "kalshi", "type": "exchange", "posted": False,
           "markets": [], "evidence": {}, "errors": []}
    parts = sorted({bl.name.split("/")[2] for bl in
                    b.list_blobs(prefix="Kalshi/probe/dt=") if "/dt=" in bl.name})
    parts = [p for p in parts if p[3:] <= target]
    if not parts:
        out["errors"].append("no Kalshi probe partitions on/before target date")
        return out
    latest = parts[-1]
    fams, scanned, nfiles = {}, 0, 0
    for blob in b.list_blobs(prefix=f"Kalshi/probe/{latest}/"):
        if not blob.name.endswith(".jsonl"):
            continue
        nfiles += 1
        if nfiles > 12:  # bounded: a few sampler runs carry the full catalog
            break
        try:
            text = blob.download_as_text()
        except Exception as e:
            out["errors"].append(f"{blob.name}: {e!r:.120}")
            continue
        for line in text.splitlines():
            try:
                r = json.loads(line)
            except Exception:
                continue
            fam = r.get("family") or ""
            if not fam.startswith("NBA"):
                continue
            scanned += 1
            fams[fam] = fams.get(fam, 0) + 1
            hay = " ".join(str(r.get(k) or "") for k in
                           ("series", "family", "ticker", "event_ticker", "market_title", "event_title"))
            if TOV_KALSHI_RE.search(hay):
                out["markets"].append({
                    "ticker": r.get("ticker"), "event_ticker": r.get("event_ticker"),
                    "market_title": r.get("market_title"), "series": r.get("series"),
                    "best_bid": r.get("best_bid"), "best_ask": r.get("best_ask"),
                    "bid_size_contracts": r.get("bid_size_contracts"),
                    "ask_size_contracts": r.get("ask_size_contracts"),
                    "scheduled_start_utc": r.get("scheduled_start_utc")})
    out["posted"] = len(out["markets"]) > 0
    out["evidence"] = {"partition_used": latest, "files_scanned": min(nfiles, 12),
                       "nba_rows_scanned": scanned, "nba_families_seen": fams,
                       "stale_note": "Kalshi probe banking may lag the target date; "
                                     "partition date is the evidence date.",
                       "source": f"gs://{BUCKET}/Kalshi/probe/{latest}/"}
    return out


def check_evsweep(b, target):
    """Recreational books + Novig-via-board, from the banked EVSweep NBA
    props board (BNK-12 canonical source payload). Board rows carry
    per-book over/under prices; a turnovers row at any book = posted.
    Also raw-text scans latest.json for 'turnover' so a stat the board
    does not price still registers if present in the raw payload."""
    venues = {}
    board_blob = b.blob("EVSweep/nba_props/odds_board_latest.json")
    board = json.loads(board_blob.download_as_text())
    rows = [r for r in board.get("rows", [])
            if (r.get("game_key") or "").startswith(f"nba:{target}:")]
    stats, books_seen = {}, set()
    for r in rows:
        stats[r.get("stat")] = stats.get(r.get("stat"), 0) + 1
        for bk in r.get("books", []):
            books_seen.add(bk.get("book"))
    tov_rows = [r for r in rows if TOV_RE.search(str(r.get("stat") or ""))]

    def venue_from_board(book):
        ms = []
        for r in tov_rows:
            for bk in r.get("books", []):
                if bk.get("book") == book:
                    ms.append({"key": r.get("key"), "player": r.get("player"),
                               "line": r.get("line"), "over": bk.get("over"),
                               "under": bk.get("under"),
                               "two_way_vig": two_way_vig(bk.get("over"), bk.get("under"))})
        return ms

    for book in REC_BOOKS:
        ms = venue_from_board(book)
        venues[book] = {"venue": book, "type": "recreational_book",
                        "posted": len(ms) > 0, "markets": ms,
                        "evidence": {"source": f"gs://{BUCKET}/EVSweep/nba_props/odds_board_latest.json",
                                     "board_ts": board.get("ts")}}
    nv = venue_from_board("novig")
    venues["novig_board"] = {"venue": "novig", "type": "exchange",
                             "posted": len(nv) > 0, "markets": nv,
                             "evidence": {"source": "EVSweep board per-book rows (book=novig)",
                                          "board_ts": board.get("ts"),
                                          "note": "Board only carries stats our stack prices; "
                                                  "absence here is corroborating, not standalone, evidence."}}
    # Raw payload text scan (latest.json)
    raw_hits = None
    try:
        raw = b.blob("EVSweep/nba_props/latest.json").download_as_text()
        raw_hits = len(TOV_RE.findall(raw))
    except Exception as e:
        raw_hits = f"error: {e!r:.100}"
    games = sorted({r.get("game_key") for r in rows})
    meta = {"board_ts": board.get("ts"), "rows_for_date": len(rows),
            "stats_seen": stats, "books_seen": sorted(books_seen),
            "games_for_date": games, "turnover_rows_on_board": len(tov_rows),
            "raw_latest_json_turnover_mentions": raw_hits}
    return venues, meta


def check_novig_ledgers(b, target):
    """Banked Novig ledgers (maker_study + shadow_ledger) are our own
    quote/fill records, NOT a Novig catalog. Scanned for completeness:
    any NBA turnovers row would be recorded. The deciding Novig read is
    the EVSweep board check above; this is corroboration only."""
    out = {"venue": "novig", "type": "exchange", "posted": False, "markets": [],
           "evidence": {}, "errors": []}
    scanned, nba_rows = 0, 0
    for prefix in (f"Novig/maker_study/{target}/", "Novig/shadow_ledger/"):
        try:
            blobs = list(b.list_blobs(prefix=prefix, max_results=40))
        except Exception as e:
            out["errors"].append(f"{prefix}: {e!r:.100}")
            continue
        for blob in blobs:
            if not blob.name.endswith(".jsonl.gz"):
                continue
            try:
                text = gzip.decompress(blob.download_as_bytes()).decode("utf-8", "replace")
            except Exception:
                continue
            for line in text.splitlines():
                if "turnover" not in line.lower():
                    continue
                try:
                    r = json.loads(line).get("r", {})
                except Exception:
                    continue
                scanned += 1
                if str(r.get("sport", "")).upper() == "NBA":
                    nba_rows += 1
                    out["markets"].append({"player": r.get("player"), "stat": r.get("stat"),
                                           "line": r.get("line"), "game_key": r.get("game_key")})
    out["posted"] = nba_rows > 0
    out["evidence"] = {"turnover_rows_in_ledgers_scanned": scanned,
                       "nba_turnover_rows": nba_rows,
                       "note": "Ledgers are our own Novig quote records (NHL/NFL lanes); "
                               "not a Novig market catalog. Corroboration only."}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None)
    ap.add_argument("--no-upload", action="store_true")
    a = ap.parse_args()
    target = a.date or datetime.now(ZoneInfo("America/Chicago")).date().isoformat()
    client = storage.Client(project="concrete-crow-445205-m4")
    b = client.bucket(BUCKET)

    result = {"probe": "MOD-04 cluster (f) NBA turnovers venue availability",
              "date": target,
              "run_at_utc": datetime.now(timezone.utc).isoformat(),
              "read_only": True,
              "unlock_condition": "turnovers props posted on >=1 automated exchange OR "
                                  ">=3 recreational books, on >=5 of 7 game nights, "
                                  "two-way vig <= 7%, playable limits",
              "venues": {}, "errors": []}

    for fn, key in ((check_prophetx, "prophetx"), (check_kalshi, "kalshi")):
        try:
            result["venues"][key] = fn(b, target)
        except Exception as e:
            result["errors"].append(f"{key}: {e!r:.200}")
            result["venues"][key] = {"venue": key, "posted": None, "error": repr(e)[:200]}
    try:
        venues, meta = check_evsweep(b, target)
        result["venues"].update(venues)
        result["evsweep_meta"] = meta
        result["is_game_day"] = len(meta["games_for_date"]) > 0
        result["games"] = meta["games_for_date"]
    except Exception as e:
        result["errors"].append(f"evsweep: {e!r:.200}")
        result["is_game_day"] = None
    try:
        result["venues"]["novig_ledgers"] = check_novig_ledgers(b, target)
    except Exception as e:
        result["errors"].append(f"novig_ledgers: {e!r:.200}")

    posted = [k for k, v in result["venues"].items()
              if isinstance(v, dict) and v.get("posted")]
    result["summary"] = {"venues_posted": posted,
                         "any_exchange_posted": any(
                             result["venues"].get(k, {}).get("posted")
                             for k in ("prophetx", "kalshi", "novig_board")),
                         "rec_books_posted_count": sum(
                             1 for k in REC_BOOKS if result["venues"].get(k, {}).get("posted"))}

    payload = json.dumps(result, indent=2, default=str)
    local_path = os.path.join(LOCAL_DIR, f"dt={target}.json")
    with open(local_path, "w") as f:
        f.write(payload)
    print(f"local: {local_path}")
    print(json.dumps(result["summary"]))
    print(f"is_game_day={result.get('is_game_day')} games={len(result.get('games') or [])} "
          f"errors={result['errors']}")
    if not a.no_upload:
        blob = b.blob(f"MOD04/turnovers_probe/dt={target}.json")
        blob.upload_from_string(payload, content_type="application/json")
        back = json.loads(blob.download_as_text())
        assert back["date"] == target and "venues" in back
        print(f"banked+verified: gs://{BUCKET}/MOD04/turnovers_probe/dt={target}.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
