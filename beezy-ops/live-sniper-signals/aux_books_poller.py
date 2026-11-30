#!/usr/bin/env python3
"""Auxiliary spread/total orderbook capture for the sniper signal layer.

The measurement poller captures top-5 books for moneyline markets only.
This SEPARATE poller captures top-5 books for SPREAD and TOTAL markets
of today's remaining games (NELAC, WASARI, SEASF, LVCLE), restricted to
near-the-money strikes, at ~15s cadence, into spread_total_books.jsonl
in this directory. It never touches the measurement poller's files
(read-only incremental reads of its snapshot/scoreboard tapes to choose
strikes) and never touches the running signal runner.

Near-the-money strike set, recomputed every 3 minutes from the tape:
  spreads: a market's home-margin threshold T (home team floor f -> T=f;
    away team floor f -> T=-f) is selected when |T - current home
    margin| <= 6 OR |T - market anchor| <= 6, where the market anchor
    is the threshold of the spread market whose latest mid is closest
    to 0.50 (the market's own live line). The second clause is what
    keeps a big favorite's central strikes in the set early, when the
    current margin is still ~0.
  totals: a market with floor f is selected when |f - current total|
    <= 6 OR |f - market anchor| <= 6 (anchor = floor of the total
    market whose latest mid is closest to 0.50).
Rows are written on change plus a 60s heartbeat per ticker, in the
same {"t","ts","tk","ev","series","ob"} shape as the ML books file.

Exit: clean (rc 0) once LVCLE has been final for 5 minutes, or at the
hard stop 2026-11-30 08:00 UTC.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests

MEAS = "/home/hatch/workspace/beezy/live-odds-measurement"
OUTDIR = "/home/hatch/workspace/beezy/live-sniper-signals"
BOOKS_PATH = f"{OUTDIR}/spread_total_books.jsonl"
STATE_PATH = f"{OUTDIR}/aux_books_state.json"
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
UA_K = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
GAMES = ["NELAC", "WASARI", "SEASF", "LVCLE"]
# game code -> (away, home) in Kalshi team abbreviations
MATCHUPS = {"NELAC": ("NE", "LAC"), "WASARI": ("WSH", "ARI"),
            "SEASF": ("SEA", "SF"), "LVCLE": ("LV", "CLE")}
BOOK_CAD = 15.0
RESELECT_S = 180.0
HB_S = 60.0
NEAR_PTS = 6.0
HARD_STOP_EPOCH = 1796025600  # 2026-11-30 08:00 UTC

sess = requests.Session()


def now() -> float:
    return time.time()


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def log(msg: str):
    print(f"[{iso(now())}] {msg}", flush=True)


# ---------------------------------------------------------------- meta
def load_targets() -> dict:
    """tk -> {code, series, floor, threshold_home (spreads), team}"""
    targets = {}
    with open(f"{MEAS}/kalshi_market_meta.jsonl") as f:
        for line in f:
            m = json.loads(line)
            series = m.get("series")
            if series not in ("KXNFLSPREAD", "KXNFLTOTAL"):
                continue
            ev = m.get("ev", "")
            code = ev.replace(f"{series}-26NOV29", "")
            if code not in GAMES:
                continue
            tk = m["tk"]
            floor = float(m["floor_strike"])
            entry = {"code": code, "series": series, "floor": floor,
                     "ev": ev}
            if series == "KXNFLSPREAD":
                suffix = tk.rsplit("-", 1)[-1]
                mm = re.match(r"^([A-Z]+?)(\d+)$", suffix)
                team = mm.group(1)
                away, home = MATCHUPS[code]
                entry["team"] = team
                entry["threshold_home"] = floor if team == home else -floor
            targets[tk] = entry
    return targets


# ------------------------------------------------------- tape following
class Tape:
    """Incremental reader over the measurement poller's files."""

    def __init__(self):
        self.offsets: dict[str, int] = {}
        self.latest_snap: dict[str, dict] = {}   # tk -> snapshot row
        self.latest_sb: dict[str, dict] = {}     # code -> scoreboard row

    def _read_new(self, name: str) -> list[dict]:
        path = f"{MEAS}/{name}"
        off = self.offsets.get(name, 0)
        try:
            size = os.path.getsize(path)
        except OSError:
            return []
        if size < off:
            off = 0
        if size == off:
            return []
        with open(path, "rb") as f:
            f.seek(off)
            data = f.read()
        end = data.rfind(b"\n")
        if end < 0:
            return []
        chunk = data[: end + 1]
        self.offsets[name] = off + len(chunk)
        rows = []
        for line in chunk.decode("utf-8", "replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return rows

    def refresh(self):
        for r in self._read_new("kalshi_snapshots.jsonl"):
            tk = r.get("tk")
            if tk:
                self.latest_snap[tk] = r
        for r in self._read_new("espn_scoreboard.jsonl"):
            if r.get("code"):
                self.latest_sb[r["code"]] = r


# ------------------------------------------------------------ selection
def select_strikes(targets: dict, tape: Tape) -> set[str]:
    chosen: set[str] = set()
    for code in GAMES:
        sb = tape.latest_sb.get(code) or {}
        try:
            hs, as_ = int(sb.get("hs") or 0), int(sb.get("as") or 0)
        except (TypeError, ValueError):
            hs, as_ = 0, 0
        cur_margin = hs - as_
        cur_total = hs + as_
        # market anchors from latest snapshot mids
        spread_anchor = None
        total_anchor = None
        best_s, best_t = 9.9, 9.9
        for tk, tg in targets.items():
            if tg["code"] != code:
                continue
            r = tape.latest_snap.get(tk)
            if not r or r.get("yb") is None or r.get("ya") is None:
                continue
            mid = (float(r["yb"]) + float(r["ya"])) / 2.0
            d = abs(mid - 0.50)
            if tg["series"] == "KXNFLSPREAD" and d < best_s:
                best_s, spread_anchor = d, tg["threshold_home"]
            if tg["series"] == "KXNFLTOTAL" and d < best_t:
                best_t, total_anchor = d, tg["floor"]
        for tk, tg in targets.items():
            if tg["code"] != code:
                continue
            if tg["series"] == "KXNFLSPREAD":
                T = tg["threshold_home"]
                if abs(T - cur_margin) <= NEAR_PTS or (
                        spread_anchor is not None
                        and abs(T - spread_anchor) <= NEAR_PTS):
                    chosen.add(tk)
            else:
                f = tg["floor"]
                if abs(f - cur_total) <= NEAR_PTS or (
                        total_anchor is not None
                        and abs(f - total_anchor) <= NEAR_PTS):
                    chosen.add(tk)
    return chosen


# --------------------------------------------------------------- books
def fetch_book(tk: str):
    try:
        r = sess.get(f"{KALSHI}/markets/{tk}/orderbook", headers=UA_K,
                     params={"depth": 5}, timeout=15)
        if r.status_code == 429:
            return tk, None, "429"
        r.raise_for_status()
        d = r.json()
        ob = d.get("orderbook_fp") or d.get("orderbook") or {}
        return tk, ob, None
    except Exception as e:  # noqa: BLE001
        return tk, None, str(e)[:120]


def main() -> int:
    targets = load_targets()
    tape = Tape()
    tape.refresh()
    selected = select_strikes(targets, tape)
    log(f"aux books poller start: {len(targets)} spread/total targets, "
        f"{len(selected)} selected across {GAMES}")
    last_book: dict[str, tuple[str, float]] = {}
    last_cycle = 0.0
    last_select = now()
    lvcle_final_since = None
    f_out = open(BOOKS_PATH, "a", buffering=1)
    pool = ThreadPoolExecutor(max_workers=6)
    while True:
        t = now()
        if t >= HARD_STOP_EPOCH:
            log("hard stop reached; exiting")
            return 0
        tape.refresh()
        sb_lv = tape.latest_sb.get("LVCLE") or {}
        if sb_lv.get("state") == "post":
            if lvcle_final_since is None:
                lvcle_final_since = t
            elif t - lvcle_final_since >= 300:
                log("LVCLE final for 5 min; exiting clean")
                return 0
        else:
            lvcle_final_since = None
        if t - last_select >= RESELECT_S:
            last_select = t
            new_sel = select_strikes(targets, tape)
            if new_sel != selected:
                log(f"strike set updated: {len(selected)} -> {len(new_sel)}")
                selected = new_sel
        if t - last_cycle >= BOOK_CAD and selected:
            last_cycle = t
            results = list(pool.map(fetch_book, sorted(selected)))
            wrote = 0
            for tk, ob, err in results:
                if err is not None:
                    if err == "429":
                        log("kalshi 429 on books; backing off one cycle")
                    continue
                state = json.dumps(ob, sort_keys=True)
                prev = last_book.get(tk)
                if prev is None or prev[0] != state or (t - prev[1]) >= HB_S:
                    tg = targets[tk]
                    f_out.write(json.dumps({
                        "t": round(t, 3), "ts": iso(t), "tk": tk,
                        "ev": tg["ev"], "series": tg["series"],
                        "code": tg["code"], "ob": ob}) + "\n")
                    last_book[tk] = (state, t)
                    wrote += 1
            log(f"book cycle: {len(selected)} tickers, {wrote} written")
        time.sleep(2)


if __name__ == "__main__":
    sys.exit(main())
