#!/usr/bin/env python3
"""BestBook price query layer (OPS-21, integration lane, Nov 29 2026).

SOURCE HIERARCHY (owner-directed Nov 29, 2026):
  PRIMARY   BestBook API (this module) — the standing witness/execution
            price source for the beezy stack.
  SECONDARY ParlayAPI capture tapes — a FILLER source only, used where
            BestBook coverage is thin or during BestBook live:false
            episodes. Its tapes live at
            live-sniper-signals/parlay_odds.jsonl (NFL) and
            live-odds-measurement/parlay_points.jsonl. This module does
            not read them; consumers fall back to them explicitly.
BestBook prices are WITNESS / BENCHMARK / STALENESS / BEST-PRICE-ROUTING
data only. They are never a model input (modeling doctrine).

What this module answers, from the banked stream tape
(bestbook_stream.jsonl, maintained by bestbook_recorder.py) and the
REST API:
  (a) current price for a line across all books
  (b) best available price per side, with book, size and fee on
      exchange prices (fee-adjusted decimal shown alongside raw)
  (c) our-identifier mapping: our game codes (LVCLE, MINSAC) and
      Kalshi tickers <-> BestBook event / line ids
      (bestbook_mapping.json, built by `build-mapping`, refreshed
      daily by the witness daemon or on demand)

The API key is read from the BESTBOOK_KEY environment variable only
(REST calls). Tape queries need no key. The `bbq` wrapper pulls the
key from Secret Manager into the environment at launch; the key is
never written to disk or logged.

CLI:
  bbq state-info                 tape/state freshness + line counts
  bbq events [--league nba]      events on the board (REST)
  bbq game LVCLE                 all lines + prices for one of our games
  bbq game nba:2026-11-29-LV-CLE same, by BestBook event id
  bbq price <line_id>            every book's current price for a line
  bbq best <line_id>             best price per side (fee-aware)
  bbq lines <event_id>           a game's lines (REST, live)
  bbq build-mapping              rebuild bestbook_mapping.json
"""
import glob
import gzip
import json
import os
import sys
import time
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
STREAM_PATH = os.path.join(BASE, "bestbook_stream.jsonl")
CACHE_PATH = os.path.join(BASE, "bestbook_state_cache.json")
MAPPING_PATH = os.path.join(BASE, "bestbook_mapping.json")
API = "https://api.bestbook.app"
SNIPER = os.path.expanduser("~/workspace/beezy/live-sniper-signals")
MEASURE = os.path.expanduser("~/workspace/beezy/live-odds-measurement")
KALSHI_META_FILES = [
    os.path.join(MEASURE, "kalshi_market_meta.jsonl"),
    os.path.join(SNIPER, "nba", "nba_kalshi_market_meta.jsonl"),
    os.path.join(SNIPER, "kalshi_market_meta.jsonl"),
]
GAME_LINE_TYPES = ("moneyline", "spread", "total", "team_total")

# Team-abbreviation alias groups: canonical (Kalshi/ours) -> variants
# seen at BestBook or in our own desk codes. Matching normalizes both
# sides through this table; anything unlisted must match literally.
ALIASES = {
    "nfl": {"WAS": ["WSH"], "LV": ["OAK"], "LAR": ["LA"], "JAX": ["JAC"]},
    "nba": {"GSW": ["GS"], "NYK": ["NY"], "NOP": ["NO"], "SAS": ["SA"],
            "UTA": ["UTAH"], "WAS": ["WSH"]},
    "nhl": {"UTA": ["ARI"]},
}


def iso(ts=None):
    return datetime.fromtimestamp(
        ts if ts is not None else time.time(), timezone.utc).isoformat()


# ---------------------------------------------------------------- tape
def tape_files():
    """Ordered [(key, path, is_gz)] for the recorder's bank: rolled
    segments ascending (a segment may still be plain .jsonl while its
    gzip is pending, or .jsonl.gz after), then the live file under
    key "LIVE". Segment keys are the segment basenames sans .gz."""
    segs = {}
    for p in glob.glob(os.path.join(BASE, "bestbook_stream_seg*.jsonl*")):
        name = os.path.basename(p)
        is_gz = name.endswith(".gz")
        key = name[:-3] if is_gz else name
        if key not in segs or not is_gz:   # prefer the plain form
            segs[key] = (p, is_gz)
    out = [(k, segs[k][0], segs[k][1]) for k in sorted(segs)]
    if os.path.exists(STREAM_PATH):
        out.append(("LIVE", STREAM_PATH, False))
    return out


def iter_records(pos=None):
    """Yield (new_pos, record) for every tape record after `pos`.

    pos = {"key": segment key or "LIVE", "offset": bytes consumed in
    that file (uncompressed bytes for .gz), "records": total so far}.
    Handles the live file rolling into a new segment between calls:
    a saved LIVE offset beyond the live file's current size means the
    old live content is now the newest segment, so reading resumes
    there at the same (uncompressed) offset.
    """
    files = tape_files()
    if not files:
        return
    start_key = (pos or {}).get("key")
    start_off = (pos or {}).get("offset", 0) or 0
    total = (pos or {}).get("records", 0) or 0
    keys = [f[0] for f in files]
    if start_key == "LIVE":
        live_size = (os.path.getsize(STREAM_PATH)
                     if os.path.exists(STREAM_PATH) else 0)
        seg_keys = [k for k in keys if k != "LIVE"]
        if live_size < start_off and seg_keys:
            start_key = seg_keys[-1]
        elif live_size < start_off:
            start_off = 0
    if start_key in keys:
        start_idx = keys.index(start_key)
    else:
        # saved segment rotated away entirely: rebuild from the
        # earliest available file (consumers re-apply idempotently;
        # snapshots re-establish state)
        start_idx, start_off = 0, 0
    for i in range(start_idx, len(files)):
        key, path, is_gz = files[i]
        off = start_off if i == start_idx else 0
        try:
            f = gzip.open(path, "rb") if is_gz else open(path, "rb")
        except OSError:
            continue
        with f:
            if off:
                try:
                    f.seek(off)
                except Exception:
                    continue
            for raw in f:
                off += len(raw)
                total += 1
                try:
                    rec = json.loads(raw)
                except Exception:
                    continue
                yield {"key": key, "offset": off, "records": total}, rec


# ---------------------------------------------------------------- state
class BoardState:
    """Current board built by replaying the banked stream tape.

    Applies the documented protocol order: resync clears; snapshot and
    update parts apply removed -> lines -> prices -> removed_prices.
    """

    def __init__(self):
        self.lines = {}          # line_id -> line dict (with prices list)
        self.live = None
        self.seq = None
        self.pos = None          # tape position consumed (iter_records)
        self.built_utc = None

    @property
    def msgs(self):
        return (self.pos or {}).get("records", 0)

    def _apply_line(self, line):
        self.lines[line["id"]] = line

    def _apply_price(self, p):
        line = self.lines.get(p.get("line"))
        if line is None:
            return
        prices = [x for x in line.get("prices", [])
                  if not (x.get("book") == p.get("book")
                          and x.get("side") == p.get("side"))]
        prices.append(p)
        line["prices"] = prices

    def apply(self, msg):
        t = msg.get("type")
        if t in ("snapshot", "update", "heartbeat", "resync"):
            if msg.get("live") is not None:
                self.live = msg.get("live")
            if msg.get("seq") is not None:
                self.seq = msg.get("seq")
        if t == "resync":
            self.lines = {}
            return
        if t not in ("snapshot", "update"):
            return
        for lid in msg.get("removed") or []:
            self.lines.pop(lid, None)
        for line in msg.get("lines") or []:
            self._apply_line(line)
        for p in msg.get("prices") or []:
            self._apply_price(p)
        for p in msg.get("removed_prices") or []:
            line = self.lines.get(p.get("line"))
            if line is not None:
                line["prices"] = [
                    x for x in line.get("prices", [])
                    if not (x.get("book") == p.get("book")
                            and x.get("side") == p.get("side"))]

    def save_cache(self):
        tmp = CACHE_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"pos": self.pos, "live": self.live,
                       "seq": self.seq, "built_utc": iso(),
                       "lines": self.lines}, f)
        os.replace(tmp, CACHE_PATH)

    @classmethod
    def load(cls, use_cache=True):
        st = cls()
        if use_cache and os.path.exists(CACHE_PATH):
            try:
                with open(CACHE_PATH) as f:
                    c = json.load(f)
                st.lines = c.get("lines") or {}
                st.pos = c.get("pos")
                st.live = c.get("live")
                st.seq = c.get("seq")
            except Exception:
                st = cls()
        for pos, rec in iter_records(st.pos):
            st.pos = pos
            st.apply(rec.get("msg") or {})
        st.built_utc = iso()
        return st


# ---------------------------------------------------------------- REST
def api_get(path):
    """GET a REST path. Transport is curl with the Authorization header
    fed via stdin config (-K -), so the key never appears in argv, on
    disk, or in logs; urllib's chunked reads truncate through this
    VM's egress proxy (observed Nov 30), curl's do not."""
    key = os.environ.get("BESTBOOK_KEY")
    if not key:
        raise SystemExit("BESTBOOK_KEY not in environment (use the bbq "
                         "wrapper, which pulls it from Secret Manager)")
    import subprocess
    cfg = f'header = "Authorization: Bearer {key}"\n'
    out = subprocess.run(
        ["curl", "-s", "--fail", "--max-time", "60", "-K", "-",
         API + path],
        input=cfg, capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"bestbook api_get {path}: curl rc="
                           f"{out.returncode} {out.stderr.strip()[:200]}")
    return json.loads(out.stdout)


# ---------------------------------------------------------------- mapping
def _norm(league, code):
    """Normalize a team code to its canonical (ours/Kalshi) form."""
    if not code:
        return code
    for canon, variants in ALIASES.get(league, {}).items():
        if code == canon or code in variants:
            return canon
    return code


def our_codes_from_kalshi_meta():
    """our game code -> {kalshi_event, tickers, league, kalshi_date}
    harvested from the Kalshi market-meta files our own pollers bank."""
    out = {}
    for path in KALSHI_META_FILES:
        if not os.path.exists(path):
            continue
        with open(path) as f:
            for raw in f:
                try:
                    m = json.loads(raw)
                except Exception:
                    continue
                ev = m.get("ev") or ""
                # KXNFLGAME-26NOV29LVCLE / KXNBAGAME-26NOV29MINSAC
                parts = ev.split("-")
                if len(parts) != 2 or len(parts[1]) < 7:
                    continue
                date, code = parts[1][:7], parts[1][7:]
                league = ("nfl" if ev.startswith("KXNFL")
                          else "nba" if ev.startswith("KXNBA")
                          else "nhl" if ev.startswith("KXNHL") else None)
                if not league or not code:
                    continue
                e = out.setdefault(code, {"kalshi_event": ev, "tickers": [],
                                          "tickers_by_event": {},
                                          "strikes": {},
                                          "league": league,
                                          "kalshi_date": date})
                if ev.startswith(("KXNFLGAME", "KXNBAGAME", "KXNHLGAME")):
                    e["kalshi_event"] = ev   # the game (moneyline) event
                if m.get("tk"):
                    e["tickers"].append(m["tk"])
                    e["tickers_by_event"].setdefault(ev, []).append(m["tk"])
                    if m.get("floor_strike") is not None:
                        e["strikes"][m["tk"]] = m["floor_strike"]
    return out


def build_mapping(leagues=("nba", "nfl", "nhl", "cbb")):
    """Build bestbook_mapping.json from the events endpoint + line
    structure + our Kalshi meta. The mapping is BIDIRECTIONAL
    (by_our_code and by_bb_event indexes over the same entries) and
    VERSIONED BY DATE: mapping_version is the build's US date, and a
    dated snapshot bestbook_mapping_<date>.json is written alongside
    the live file. Returns the mapping dict."""
    ours = our_codes_from_kalshi_meta()
    version = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    mapping = {"mapping_version": version, "built_utc": iso(),
               "source_hierarchy": {
                   "primary": "bestbook", "secondary_filler": "parlayapi"},
               "by_our_code": {}, "by_bb_event": {},
               "unmatched_bestbook": [], "unmatched_ours": []}
    matched_ours = set()
    for league in leagues:
        data = api_get(f"/v1/events?league={league}")
        for ev in data.get("events", []):
            away = (ev.get("away") or {}).get("id")
            home = (ev.get("home") or {}).get("id")
            cand = _norm(league, away) + _norm(league, home)
            ours_hit = ours.get(cand)
            if ours_hit and ours_hit.get("league") != league:
                # Cross-league code collision (e.g. a CBB school-code
                # pair spelling an NBA/NFL code): never a real match.
                # Added with the CBB board, Nov 30 2026.
                ours_hit = None
            entry = {
                "league": league, "date": ev.get("date"),
                "start": ev.get("start"), "bb_event_id": ev.get("id"),
                "away": ev.get("away"), "home": ev.get("home"),
                "our_code": cand if ours_hit else None,
                "kalshi_event": ours_hit["kalshi_event"] if ours_hit else None,
                "kalshi_tickers": sorted(ours_hit["tickers"]) if ours_hit else [],
                "kalshi_tickers_by_event": ours_hit["tickers_by_event"] if ours_hit else {},
                "kalshi_strikes": ours_hit["strikes"] if ours_hit else {},
                "n_lines_reported": ev.get("lines"),
            }
            mapping["by_bb_event"][ev.get("id")] = entry
            if ours_hit:
                matched_ours.add(cand)
                # line structure: game-line ids in full, counts for all
                try:
                    ld = api_get(f"/v1/events/{ev['id']}/lines")
                    by_type = {}
                    for ln in ld.get("lines", []):
                        by_type.setdefault(ln.get("type"), []).append(ln["id"])
                    entry["line_counts_by_type"] = {
                        k: len(v) for k, v in sorted(by_type.items())}
                    entry["game_line_ids"] = sorted(
                        lid for t in GAME_LINE_TYPES
                        for lid in by_type.get(t, []))
                except Exception as e:  # noqa: BLE001
                    entry["line_structure_error"] = str(e)
                mapping["by_our_code"][cand] = entry
            else:
                mapping["unmatched_bestbook"].append(entry)
    for code, info in sorted(ours.items()):
        if code not in matched_ours:
            mapping["unmatched_ours"].append(
                {"our_code": code, "league": info["league"],
                 "kalshi_event": info["kalshi_event"],
                 "kalshi_date": info["kalshi_date"]})
    for path in (MAPPING_PATH,
                 os.path.join(BASE, f"bestbook_mapping_{version}.json")):
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(mapping, f, indent=1)
        os.replace(tmp, path)
    return mapping


def load_mapping():
    if os.path.exists(MAPPING_PATH):
        with open(MAPPING_PATH) as f:
            return json.load(f)
    return {"by_our_code": {}, "by_bb_event": {},
            "unmatched_bestbook": [], "unmatched_ours": []}


def resolve_game(ref):
    """Resolve our code or a BestBook event id -> mapping entry
    (bidirectional: both directions are first-class lookups)."""
    m = load_mapping()
    if ref in m.get("by_our_code", {}):
        return m["by_our_code"][ref]
    if ref in m.get("by_bb_event", {}):
        return m["by_bb_event"][ref]
    for e in m.get("unmatched_bestbook", []):
        if e.get("bb_event_id") == ref:
            return e
    return None


# ---------------------------------------------------------------- queries
def best_per_side(line):
    """Best taker price per side. Ranked by decimal odds; exchange
    prices also carry size + fee and a fee-adjusted decimal
    (decimal * (1 - fee), fee being per $1 of payout)."""
    out = {}
    for side in ("yes", "no"):
        cands = [p for p in line.get("prices", []) if p.get("side") == side]
        if not cands:
            continue

        def keyf(p):
            d = p.get("decimal") or 0
            fee = p.get("fee")
            adj = d * (1 - fee) if fee else d
            return adj

        best = max(cands, key=keyf)
        fee = best.get("fee")
        out[side] = {
            "book": best.get("book"), "american": best.get("american"),
            "decimal": best.get("decimal"), "prob": best.get("prob"),
            "fee": fee, "size": best.get("size"),
            "fee_adj_decimal": (round(best["decimal"] * (1 - fee), 4)
                                if fee and best.get("decimal") else None),
            "book_ts": best.get("book_ts"), "since": best.get("since"),
            "n_books": len(cands),
        }
    return out


# ---------------------------------------------------------------- CLI
def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="bbq")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("state-info")
    pe = sub.add_parser("events")
    pe.add_argument("--league")
    pg = sub.add_parser("game")
    pg.add_argument("ref")
    pp = sub.add_parser("price")
    pp.add_argument("line_id")
    pb = sub.add_parser("best")
    pb.add_argument("line_id")
    pl = sub.add_parser("lines")
    pl.add_argument("event_id")
    sub.add_parser("build-mapping")
    a = ap.parse_args(argv)

    if a.cmd == "build-mapping":
        m = build_mapping()
        print(json.dumps({
            "built_utc": m["built_utc"],
            "mapping_version": m["mapping_version"],
            "matched": len(m["by_our_code"]),
            "unmatched_bestbook": len(m["unmatched_bestbook"]),
            "unmatched_ours": len(m["unmatched_ours"])}, indent=1))
        return 0
    if a.cmd == "events":
        path = "/v1/events" + (f"?league={a.league}" if a.league else "")
        print(json.dumps(api_get(path), indent=1))
        return 0
    if a.cmd == "lines":
        print(json.dumps(api_get(f"/v1/events/{a.event_id}/lines"),
                         indent=1))
        return 0

    st = BoardState.load()
    if a.cmd == "state-info":
        by_event = {}
        for ln in st.lines.values():
            by_event[ln.get("event")] = by_event.get(ln.get("event"), 0) + 1
        print(json.dumps({
            "tape_msgs_replayed": st.msgs, "lines_in_state": len(st.lines),
            "events_in_state": len(by_event), "live": st.live,
            "seq": st.seq, "state_built_utc": st.built_utc}, indent=1))
        st.save_cache()
        return 0
    if a.cmd == "game":
        entry = resolve_game(a.ref)
        evid = entry["bb_event_id"] if entry else a.ref
        lines = [ln for ln in st.lines.values() if ln.get("event") == evid]
        lines.sort(key=lambda x: x["id"])
        print(json.dumps({
            "game": a.ref, "bb_event_id": evid,
            "our_code": entry.get("our_code") if entry else None,
            "kalshi_event": entry.get("kalshi_event") if entry else None,
            "n_lines": len(lines),
            "lines": [{"id": ln["id"], "type": ln.get("type"),
                       "best": best_per_side(ln)} for ln in lines]},
            indent=1))
        st.save_cache()
        return 0
    if a.cmd in ("price", "best"):
        line = st.lines.get(a.line_id)
        if line is None:
            print(json.dumps({"error": "line not in current state",
                              "line_id": a.line_id}))
            return 1
        if a.cmd == "price":
            print(json.dumps(line, indent=1))
        else:
            print(json.dumps({"line_id": a.line_id,
                              "best": best_per_side(line)}, indent=1))
        st.save_cache()
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
