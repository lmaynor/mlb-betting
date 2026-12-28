#!/usr/bin/env python3
"""Polymarket US book recorder — keyless, measurement only.

Banks Polymarket US order books into tape files in the beezy lanes'
conventions (JSONL, `t` epoch + `ts` ISO-8601 UTC on every row):

  polymarket_us_books.jsonl        BBO rows every cycle for tracked
                                   game markets; full-book rows for
                                   near/in-play game markets; BBO
                                   rows for futures on a slow cadence.
  polymarket_us_market_meta.jsonl  one row per tracked market per
                                   discovery pass (title, teams,
                                   league, game start, tick, min qty).
  polymarket_us_recorder.log       health log, one line per cycle.

Discovery pages the public gateway's sports catalog (no keys; the
gateway is the venue's public market-data host) every hour and
classifies locally (see classify.py): NBA/NFL/NHL/CBB full-game
moneyline/spreads/totals are the priority set; those leagues' futures
are kept on the slow cadence. Everything else on the venue is out of
scope for this recorder.

Every spread/total strike is its own market on this venue (up to
~189 totals strikes for one NBA game), so ladder tracking is
windowed: only strikes within +/-5 points of each ladder's median
strike are tracked, on a 900s BBO cadence, promoted to 120s when a
strike's last mid sat near 0.50 inside the near/in-play window.
Moneyline gets the full treatment; books are banked for tier-A
moneyline only (ladder books are not cheap at ladder scale).
Poll errors above 2% of a cycle stretch all cadences (adaptive
backoff, up to 4x).

Poll tiers (moneyline, by tip time):
  A: tip within [-4h, +12h] or in play — BBO 60s, book 60s
  B: tip within (12h, 72h] — BBO 600s, no book
Futures: BBO 900s. Games older than tip+6h or beyond +72h drop out.

Hard stop: 2026-12-16T08:00:00Z — the recorder exits cleanly at the
stop and the fleet entry carries the same hard_stop, so nothing
relaunches it afterwards.
"""
import json
import os
import random
import sys
import time
from datetime import datetime, timezone

# Environment quirk (this VM): the stock no_proxy value contains a
# bracketed IPv6 entry that crashes httpx's URL-pattern parser.
for _var in ("no_proxy", "NO_PROXY"):
    _val = os.environ.get(_var)
    if _val and "[" in _val:
        os.environ[_var] = ",".join(
            p for p in _val.split(",") if "[" not in p)

import httpx  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from classify import classify, market_league, game_teams, event_key_of, parse_game_slug  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
TAPE_PATH = os.path.join(HERE, "polymarket_us_books.jsonl")
META_PATH = os.path.join(HERE, "polymarket_us_market_meta.jsonl")
LOG_PATH = os.path.join(HERE, "polymarket_us_recorder.log")
GATEWAY = "https://gateway.polymarket.us"
UA = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}
HARD_STOP = datetime(2026, 12, 16, 8, 0, tzinfo=timezone.utc).timestamp()

DISCOVERY_EVERY_S = 3600
PAGE = 500   # the gateway caps page size at 500 (measured Nov 30)
GAME_WINDOW_AHEAD_S = 72 * 3600
GAME_WINDOW_BEHIND_S = 6 * 3600
TIER_A_AHEAD_S = 12 * 3600
TIER_A_BEHIND_S = 4 * 3600


def now_iso(t=None):
    return datetime.fromtimestamp(t or time.time(),
                                  timezone.utc).isoformat()


def log(msg):
    line = f"{now_iso()} {msg}"
    with open(LOG_PATH, "a") as f:
        f.write(line + "\n")


def parse_ts(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


class Recorder:
    def __init__(self):
        self.client = httpx.Client(timeout=20, headers=UA)
        self.tracked = {}       # slug -> meta dict
        self.next_due = {}      # (slug, kind) -> epoch
        self.last_mid = {}      # slug -> last BBO mid (ladder promotion)
        self.backoff = 1.0      # adaptive cadence multiplier on errors
        self.last_discovery = 0.0
        self.rows_written = 0

    # ---------------- discovery ----------------
    def discover(self):
        found = {}
        off = 0
        while True:
            r = self.client.get(
                f"{GATEWAY}/v1/markets",
                params={"active": "true", "closed": "false",
                        "categories": "sports", "limit": PAGE,
                        "offset": off})
            r.raise_for_status()
            ms = r.json().get("markets", [])
            for m in ms:
                kind = classify(m)
                if kind:
                    found[m["slug"]] = (kind, m)
            if len(ms) < PAGE:
                break
            off += PAGE
        now = time.time()
        # Ladder windowing: every spread/total strike is its own
        # market (~33 spreads and up to ~189 totals per NBA game).
        # The ladders are built around the main line, so we track
        # only strikes within +/-5 points of each (event, type)
        # ladder's median strike — the strikes that actually trade.
        ladders = {}
        for slug, (kind, m) in found.items():
            if kind == "game" and m.get("marketType") in ("spreads",
                                                          "totals"):
                parsed = parse_game_slug(slug)
                if parsed and parsed["strike"] is not None:
                    ladders.setdefault(
                        (event_key_of(m), m["marketType"]),
                        []).append(parsed["strike"])
        medians = {k: sorted(v)[len(v) // 2] for k, v in ladders.items()}

        new_tracked = {}
        with open(META_PATH, "a") as mf:
            for slug, (kind, m) in found.items():
                away_ab, home_ab = game_teams(m)
                if away_ab and away_ab == home_ab:
                    away_ab = None   # single-team market (futures)
                parsed = parse_game_slug(slug)
                meta = {
                    "slug": slug, "kind": kind,
                    "league": market_league(m),
                    "market_type": m.get("marketType"),
                    "smt": m.get("sportsMarketType"),
                    "ev": event_key_of(m),
                    "game_start": m.get("gameStartTime"),
                    "game_start_ts": parse_ts(m.get("gameStartTime")),
                    "away": away_ab,
                    "home": home_ab,
                    "strike": parsed["strike"] if parsed else None,
                    "tick": m.get("orderPriceMinTickSize"),
                    "min_qty": m.get("minimumTradeQty"),
                }
                if kind == "game":
                    gst = meta["game_start_ts"]
                    if gst is None \
                            or gst < now - GAME_WINDOW_BEHIND_S \
                            or gst > now + GAME_WINDOW_AHEAD_S:
                        continue
                    if meta["market_type"] in ("spreads", "totals") \
                            and meta["strike"] is not None:
                        med = medians.get((meta["ev"],
                                           meta["market_type"]))
                        if med is not None \
                                and abs(meta["strike"] - med) > 5.0:
                            continue
                new_tracked[slug] = meta
                mf.write(json.dumps(
                    {"t": now, "ts": now_iso(now), **meta}) + "\n")
        self.tracked = new_tracked
        self.last_discovery = now
        games = sum(1 for v in new_tracked.values() if v["kind"] == "game")
        log(f"discovery: tracked={len(new_tracked)} "
            f"games={games} futures={len(new_tracked) - games}")

    # ---------------- polling ----------------
    def cadence(self, meta, kind, now):
        """Seconds between polls of (market, kind); None = never.
        kind: 'bbo' | 'book'. All cadences scale by the adaptive
        backoff multiplier."""
        if meta["kind"] == "futures":
            return int(900 * self.backoff) if kind == "bbo" else None
        gst = meta["game_start_ts"] or now
        tier_a = gst - TIER_A_AHEAD_S <= now <= gst + TIER_A_BEHIND_S + 4 * 3600
        if meta["market_type"] in ("spreads", "totals"):
            # ladder strikes: slow base cadence; a strike whose last
            # mid sat near 0.50 (the trading strike) inside the
            # tier-A window is promoted. Books are not cheap at
            # ladder scale, so ladders are BBO-only.
            if kind == "book":
                return None
            mid = self.last_mid.get(meta["slug"])
            if tier_a and mid is not None and abs(mid - 0.50) <= 0.12:
                return int(120 * self.backoff)
            return int(900 * self.backoff)
        if kind == "bbo":
            return int((60 if tier_a else 600) * self.backoff)
        # book: tier A moneyline only
        if not tier_a:
            return None
        return int(60 * self.backoff)

    def due_items(self, now):
        due = []
        for slug, meta in self.tracked.items():
            for kind in ("bbo", "book"):
                cad = self.cadence(meta, kind, now)
                if cad is None:
                    continue
                key = (slug, kind)
                if key not in self.next_due:
                    # first sighting: stagger over the cadence window
                    # so discovery never creates a thundering herd
                    self.next_due[key] = now + random.uniform(0, cad)
                    continue
                if self.next_due[key] <= now:
                    due.append((slug, kind))
                    self.next_due[key] = now + cad
        # priority: game BBO, then game books, then futures
        def prio(item):
            slug, kind = item
            meta = self.tracked[slug]
            if meta["kind"] == "game":
                return 0 if kind == "bbo" else 1
            return 2
        due.sort(key=prio)
        return due

    def fetch_bbo(self, slug):
        r = self.client.get(f"{GATEWAY}/v1/markets/{slug}/bbo")
        r.raise_for_status()
        return r.json().get("marketData", {})

    def fetch_book(self, slug):
        r = self.client.get(f"{GATEWAY}/v1/markets/{slug}/book")
        r.raise_for_status()
        return r.json().get("marketData", {})

    def poll(self, slug, kind, meta, tf):
        t = time.time()
        row = {"t": t, "ts": now_iso(t), "source": "polymarket_us",
               "kind": kind, "slug": slug, "ev": meta["ev"],
               "league": meta["league"],
               "market_type": meta["market_type"], "smt": meta["smt"],
               "game_start": meta["game_start"],
               "away": meta["away"], "home": meta["home"]}
        if kind == "bbo":
            d = self.fetch_bbo(slug)
            row.update({
                "bid": (d.get("bestBid") or {}).get("value"),
                "ask": (d.get("bestAsk") or {}).get("value"),
                "bid_shares": d.get("bidShares"),
                "ask_shares": d.get("askShares"),
                "bid_depth": d.get("bidDepth"),
                "ask_depth": d.get("askDepth"),
                "last": (d.get("lastTradePx") or {}).get("value"),
                "oi": d.get("openInterest"),
                "state": d.get("state"),
                "strike": meta.get("strike"),
            })
            try:
                bid = float(row["bid"])
                ask = float(row["ask"])
                self.last_mid[slug] = (bid + ask) / 2.0
            except (TypeError, ValueError):
                pass
        else:
            d = self.fetch_book(slug)
            row["ob"] = {
                "bids": [[float(b["px"]["value"]), float(b["qty"])]
                         for b in d.get("bids", [])],
                "offers": [[float(o["px"]["value"]), float(o["qty"])]
                           for o in d.get("offers", [])],
            }
        tf.write(json.dumps(row) + "\n")
        tf.flush()
        self.rows_written += 1

    # ---------------- main loop ----------------
    def run(self):
        log("recorder start")
        while True:
            now = time.time()
            if now >= HARD_STOP:
                log("hard stop reached; exiting")
                return
            if now - self.last_discovery >= DISCOVERY_EVERY_S:
                try:
                    self.discover()
                except Exception as e:  # keep the old poll set
                    log(f"discovery error: {type(e).__name__}: {e}")
            due = self.due_items(now)
            errors = 0
            with open(TAPE_PATH, "a") as tf:
                for slug, kind in due:
                    try:
                        self.poll(slug, kind, self.tracked[slug], tf)
                    except Exception as e:
                        errors += 1
                        if errors <= 3:
                            log(f"poll error {slug} {kind}: "
                                f"{type(e).__name__}: {e}")
                    time.sleep(0.05)
            log(f"cycle: due={len(due)} rows_total={self.rows_written} "
                f"errors={errors} tracked={len(self.tracked)}")
            # adaptive backoff: sustained poll errors (rate limits,
            # gateway trouble) stretch every cadence; clean cycles
            # relax it back toward 1x
            if len(due) >= 50 and errors / max(1, len(due)) > 0.02:
                self.backoff = min(4.0, self.backoff * 1.5)
                log(f"backoff raised to {self.backoff:.2f}x")
            elif errors == 0 and self.backoff > 1.0:
                self.backoff = max(1.0, self.backoff / 1.25)
            time.sleep(10)


if __name__ == "__main__":
    Recorder().run()
