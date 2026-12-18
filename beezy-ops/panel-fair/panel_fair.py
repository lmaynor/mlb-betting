#!/usr/bin/env python3
"""panel_fair -- Provisional v1 Maker Fair service (RUL-20261129, Q1).

Shared fair-value service built from Neon ruling
RUL-20261129-bestbook-panel-maker-sequencing (verbatim in
~/workspace/beezy/argon-rulings/). It computes, for any venue, the
panel fair for a two-way market from the BestBook websocket bank,
with the venue's own prices strictly excluded.

CONSUMPTION PATTERN: the raw BestBook bank (bestbook_stream*.jsonl via
bestbook_query.iter_records), NOT the change-only normalized tape --
the same deliberate choice the staleness screener made: a stateful
consumer folding the change-only tape cannot know the panel for quiet
lines. PanelState applies the documented protocol order (resync
clears; snapshot/update apply removed -> lines -> prices ->
removed_prices), mirroring bestbook_query.BoardState and the
screener's dict-keyed apply_raw -- with ONE deliberate difference:

RECONSTRUCTION SEMANTICS (measured 2026-11-30): ``lines`` entries in
update messages are POLL BATCHES, not complete line states. On a live
moneyline the entry's book set oscillated 17 -> 8 -> 13 books within
seconds, books flickering in and out -- a polling-cadence artifact,
not books suspending and un-suspending every second. PanelState
therefore MERGES (upserts) entry prices by (book, side); a price
leaves only via removed_prices / removed / resync, and per-price
staleness is carried by each price's own `since`, which is exactly
the age model the ruling's freshness gates assume. (BoardState and
the screener replace wholesale; that approximation holds while
entries are near-complete and loses books late in games and on
far-future lines. This service deliberately differs.)

THE FAIR (ruling Q1, provisional v1 -- final weights are gated on the
ruling's empirical derivation: 7 banked slates, per-book Brier +
lead-lag scoring, before live money on MAK-03/MAK-04):
  * Power devig on every two-way market (solve p1^k + p2^k = 1).
    Multiplicative devig is never used anywhere in this module (the
    ruling prohibits it outside 35-65c; power is used at all prices).
  * A book's quote is dropped when its two-way overround exceeds
    6.5% pregame / 8.5% in-play, and one-sided quotes never devig.
  * Book tiers (tape codes; names from the BestBook /v1/books list):
      Tier 1 (weight 2.0): kalshi, px, polymarket, pin
        (peer exchanges Kalshi/ProphetX/Polymarket + Pinnacle.
         Circa and Bookmaker/CRIS are named Tier 1 in the ruling but
         do NOT appear on this feed under any code in the 27-book
         list, so they contribute nothing until they appear.)
      Tier 2 (weight 1.0): fd, dk (FanDuel, DraftKings sportsbook;
        dkp is "DK Predictions", a different product -- excluded.)
      Tier 3 (weight 0.0, EXCLUDED): every other code, including
        novig/novigp. Novig is an exchange by kind, but it is not in
        the ruling's named Tier 1 set, and the standing rule is that
        unrecognized/unlisted books default to EXCLUDED, never
        silently included. (For a Novig-venue fair, self-exclusion
        would remove Novig anyway.) Flagged for the Dec 4 read.
  * Self-exclusion: the fair for venue V never reads V's rows.
    Venue -> book codes: kalshi->{kalshi}, novig->{novig, novigp},
    prophetx->{px}, polymarket->{polymarket}. A raw book code is
    also accepted as a venue (excludes just itself).
  * Aggregation: weighted median of the books' devigged YES
    probabilities (never a mean: one stuck tick cannot drag it).
  * Validity gates: >= 3 fresh non-self Tier 1/2 books and
    cross-book dispersion (max - min across those books) <= 3.0c,
    else the fair is INVALID with the reason named.
  * Freshness: poll/connection freshness (`poll_age` vs
    `POLL_AGE_LIMIT_S`, heartbeat bookkeeping via `note_poll`) is
    decoupled from book-tick recency. A book's quote age is measured on
    the book's own set-time -- the price's `since` field (ms epoch;
    `book_ts` when `since` is absent; `recv_t` as the final fallback),
    applied to the fresher of its two sides (min of the two side ages =
    last change to the mid, per Neon Q8). Pregame book recency window
    is `PREGAME_RECENCY_FAR_S` (1800s), tightening to
    `PREGAME_RECENCY_NEAR_S` (1200s) inside T-60m (`NEAR_START_S` 3600s),
    for books present on the panel (presence = active/non-suspended;
    suspension manifests as price removal). Ticks beyond the window are
    abandoned and dropped from the weighted median; in-play stays 60s.

API:
    svc = FairService()
    svc.set_start(bb_event, start_epoch)      # phase registry
    svc.apply_record(rec)                     # fold one bank record
    svc.fair(venue, event, market, as_of=None, phase=None)
        -> {"prob", "valid", "reason", "books_used", "dispersion_c",
            "as_of", "phase", "n_fresh_books"}
    `market` is a BestBook line id; `prob` is the fair probability
    of the line's YES side. Replay is deterministic: folding the same
    bank through a fresh service reproduces identical fairs.

No orders, no network, no credentials: this module reads only the
local bank through bestbook_query.iter_records when a driver asks it
to; the service itself is pure state + math.
"""
import bisect
import json
import math
import os
import sys

BB_DIR = os.path.expanduser("~/workspace/beezy/bestbook-eval")
if BB_DIR not in sys.path:
    sys.path.insert(0, BB_DIR)
import bestbook_query as bq  # noqa: E402

# ------------------------------------------------------------ book tiers
# Authoritative code->name list: BestBook REST /v1/books (fetched
# 2026-11-30, 27 books). Tier assignment per RUL-20261129 Q1.
BOOK_NAMES = {
    "dk": "DraftKings", "dkp": "DK Predictions", "fd": "FanDuel",
    "mgm": "BetMGM", "pin": "Pinnacle", "hr": "Hard Rock",
    "brs": "BetRivers", "bally": "Bally Bet", "parx": "betPARX",
    "ub": "Unibet", "rebet": "Rebet", "stake": "Stake",
    "b105": "Bet105", "bov": "Bovada", "fan": "Fanatics",
    "tsb": "theScore", "bwy": "Betway", "onyx": "Onyx",
    "bol": "BetOnline", "fliff": "Fliff", "pb": "PointsBet",
    "s888": "888sport", "kalshi": "Kalshi",
    "polymarket": "Polymarket", "novig": "Novig",
    "novigp": "Novig (protected)", "px": "ProphetX",
}
BOOK_KIND = {c: ("exchange" if c in
                 ("kalshi", "polymarket", "novig", "novigp", "px")
                 else "sportsbook") for c in BOOK_NAMES}

TIER1 = {"kalshi", "px", "polymarket", "pin"}       # weight 2.0
TIER2 = {"fd", "dk"}                                # weight 1.0
TIER_OF = {}
for _c in TIER1:
    TIER_OF[_c] = 1
for _c in TIER2:
    TIER_OF[_c] = 2


def tier_of(code):
    """1, 2, or 0 (excluded). Unknown codes are excluded, never
    silently included."""
    return TIER_OF.get(code, 0)


def tier_weight(code):
    t = tier_of(code)
    return 2.0 if t == 1 else 1.0 if t == 2 else 0.0


VENUE_BOOK_CODES = {
    "kalshi": {"kalshi"},
    "novig": {"novig", "novigp"},
    "prophetx": {"px"},
    "polymarket": {"polymarket"},
}


def venue_self_codes(venue):
    """Book codes excluded from `venue`'s own fair. Accepts a venue
    name or a raw book code (excludes just itself)."""
    if venue in VENUE_BOOK_CODES:
        return set(VENUE_BOOK_CODES[venue])
    return {venue}


# ------------------------------------------------------------ devig
def power_devig(q_yes, q_no):
    """Power-method devig of a two-way quote: find k > 0 with
    q_yes^k + q_no^k = 1 and return (p_yes, p_no, k). Returns None
    for unusable quotes (a side at 0 or >= 1)."""
    if q_yes is None or q_no is None:
        return None
    if not (0.0 < q_yes < 1.0 and 0.0 < q_no < 1.0):
        return None
    if abs(q_yes + q_no - 1.0) < 1e-12:
        return (q_yes, q_no, 1.0)

    def f(k):
        return q_yes ** k + q_no ** k - 1.0

    lo, hi = 1e-9, 1.0
    while f(hi) > 0.0:
        hi *= 2.0
        if hi > 1e7:
            return None
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0.0:
            lo = mid
        else:
            hi = mid
    k = 0.5 * (lo + hi)
    return (q_yes ** k, q_no ** k, k)


def multiplicative_devig(q_yes, q_no):
    """Reference only (tests / documentation of the ruled
    divergence). Never used in the fair."""
    s = q_yes + q_no
    return (q_yes / s, q_no / s)


def weighted_median(pairs):
    """Lower weighted median of [(value, weight), ...]."""
    if not pairs:
        return None
    pairs = sorted(pairs, key=lambda x: x[0])
    total = sum(w for _, w in pairs)
    acc = 0.0
    for v, w in pairs:
        acc += w
        if acc >= total / 2.0:
            return v
    return pairs[-1][0]


# ------------------------------------------------------------ line meta
def line_meta(line):
    """Parse a BestBook line object into the shared meta shape
    (mirrors kalshi-staleness/screener.py line_meta)."""
    bb_line = line.get("id") or ""
    bb_event = line.get("event") or ""
    parts = bb_line.split("/")
    seg3 = parts[3] if len(parts) > 3 else None
    player = None
    if line.get("player"):
        player = line["player"].get("id")
    team = line.get("team")
    if team is None and len(parts) > 3 and parts[1] == "spread":
        team = seg3
    if player is None and parts[1:2] and parts[1].startswith("player_") \
            and seg3 not in (None, "-"):
        player = seg3
    return {
        "bb_line": bb_line, "bb_event": bb_event,
        "league": bb_event.split(":")[0] if bb_event else None,
        "market": line.get("type"), "period": line.get("period"),
        "team": team, "player": player, "line": line.get("line"),
    }


# ------------------------------------------------------------ panel state
class PanelState:
    """Dict-keyed reconstruction of the BestBook board from the raw
    bank. `line_filter(meta) -> bool` optionally restricts which
    lines are tracked (state for untracked lines is never built;
    price updates for them are dropped, exactly as a line the feed
    never described would be)."""

    def __init__(self, line_filter=None):
        self.lines = {}            # bb_line -> {"meta", "prices"}
        self.line_filter = line_filter
        self.last_msg_t = None     # recv_t of the newest record seen
        self.msgs = 0
        self.poll_gap_events = 0
        self._meta_cache = {}

    def note_poll(self, recv_t):
        if recv_t is None:
            return
        if self.last_msg_t is not None and recv_t - self.last_msg_t > POLL_AGE_LIMIT_S:
            self.poll_gap_events += 1
        if self.last_msg_t is None or recv_t > self.last_msg_t:
            self.last_msg_t = recv_t

    def _meta(self, line):
        lid = line.get("id") or ""
        meta = self._meta_cache.get(lid)
        if meta is None:
            meta = line_meta(line)
            self._meta_cache[lid] = meta
        return meta

    @staticmethod
    def _price_val(p, recv_t):
        return {"prob": p.get("prob"), "fee": p.get("fee"),
                "since": p.get("since"), "book_ts": p.get("book_ts"),
                "recv_t": recv_t}

    def set_line_state(self, line, recv_t):
        meta = self._meta(line)
        if self.line_filter is not None and not self.line_filter(meta):
            return None
        cur = self.lines.get(meta["bb_line"])
        if cur is None:
            cur = {"meta": meta, "prices": {}}
            self.lines[meta["bb_line"]] = cur
        # Merge, never wholesale-replace: update entries carry poll
        # batches (see module docstring). Upsert the prices present;
        # books the batch did not poll keep their last price and age
        # out through their own `since` under the freshness gates.
        for p in line.get("prices") or []:
            if p.get("book") and p.get("side") and p.get("prob") is not None:
                cur["prices"][(p["book"], p["side"])] = \
                    self._price_val(p, recv_t)
        return meta["bb_line"]

    def drop_line(self, bb_line):
        self.lines.pop(bb_line, None)

    def apply(self, msg, recv_t):
        """Apply one bank message in protocol order. Returns the
        list of tracked line ids whose state changed."""
        self.note_poll(recv_t)
        mtype = msg.get("type")
        if mtype == "resync":
            self.lines = {}
            return []
        if mtype not in ("snapshot", "update"):
            return []
        self.msgs += 1
        affected, seen = [], set()

        def touch(lid):
            if lid and lid not in seen and lid in self.lines:
                seen.add(lid)
                affected.append(lid)

        for lid in msg.get("removed") or []:
            self.drop_line(lid)
        for line in msg.get("lines") or []:
            lid = self.set_line_state(line, recv_t)
            if lid:
                touch(lid)
        for p in msg.get("prices") or []:
            lid = p.get("line")
            ls = self.lines.get(lid)
            if ls is not None and p.get("book") and p.get("side"):
                if p.get("prob") is not None:
                    ls["prices"][(p["book"], p["side"])] = \
                        self._price_val(p, recv_t)
                touch(lid)
        for p in msg.get("removed_prices") or []:
            lid = p.get("line")
            ls = self.lines.get(lid)
            if ls is not None:
                ls["prices"].pop((p.get("book"), p.get("side")), None)
                touch(lid)
        return affected


# ------------------------------------------------------------ the fair
AGE_LIMIT_INPLAY_S = 60.0            # in-play book-age limit (unchanged)
PREGAME_RECENCY_FAR_S = 1800.0       # pregame window, more than 60 min to start
PREGAME_RECENCY_NEAR_S = 1200.0      # pregame window (1200s), inside T-60m
NEAR_START_S = 3600.0
POLL_AGE_LIMIT_S = 180.0             # feed/poll freshness limit
POLL_HEARTBEAT_S = 60.0              # nominal poll heartbeat


def recency_window_s(phase, secs_to_start=None):
    if phase == "inplay":
        return AGE_LIMIT_INPLAY_S
    if secs_to_start is not None and secs_to_start <= NEAR_START_S:
        return PREGAME_RECENCY_NEAR_S
    return PREGAME_RECENCY_FAR_S


# Retained ONLY for the Kalshi shadow quoter's active-book counting heuristic;
# the fair service itself no longer reads it.
AGE_LIMIT_S = {"pregame": PREGAME_RECENCY_FAR_S, "inplay": AGE_LIMIT_INPLAY_S}
OVERRROUND_CAP = {"pregame": 0.065, "inplay": 0.085}
MIN_BOOKS = 3
DISPERSION_MAX_C = 3.0


class FairService:
    """Streaming panel + fair queries. One instance owns one
    PanelState; drivers fold bank records via apply_record (or feed
    PanelState directly) and query fair()."""

    def __init__(self, line_filter=None):
        self.state = PanelState(line_filter=line_filter)
        self.starts = {}           # bb_event -> start epoch (phase)
        self.pos = None            # bank position (iter_records)

    def set_start(self, bb_event, start_epoch):
        if start_epoch is not None:
            self.starts[bb_event] = start_epoch

    def note_poll(self, recv_t):
        self.state.note_poll(recv_t)

    def poll_age_s(self, as_of=None):
        if self.state.last_msg_t is None:
            return None
        if as_of is None:
            as_of = self.state.last_msg_t
        return max(0.0, as_of - self.state.last_msg_t)

    def missed_heartbeats(self, as_of=None):
        poll_age = self.poll_age_s(as_of=as_of)
        if poll_age is None:
            return None
        return int(poll_age // POLL_HEARTBEAT_S)

    def book_age_limit_s(self, phase, event=None, as_of=None):
        if phase == "inplay":
            return AGE_LIMIT_INPLAY_S
        start = self.starts.get(event) if event is not None else None
        secs_to_start = (start - as_of) if (start is not None and as_of is not None) else None
        return recency_window_s(phase, secs_to_start)

    def apply_record(self, rec):
        msg = rec.get("msg") or {}
        rt = rec.get("recv_t")
        return self.state.apply(msg, rt)

    def phase_of(self, event, as_of):
        start = self.starts.get(event)
        if start is None or as_of is None or as_of < start:
            return "pregame"
        return "inplay"

    @staticmethod
    def _quote_age_s(price, as_of):
        """Age of one side's quote on the book's own clock."""
        ref = None
        if price.get("since") is not None:
            ref = price["since"] / 1000.0
        elif price.get("book_ts") is not None:
            ref = price["book_ts"] / 1000.0
        elif price.get("recv_t") is not None:
            ref = price["recv_t"]
        if ref is None:
            return None
        return max(0.0, as_of - ref)

    def devigged_books(self, market, venue, as_of, phase):
        """Per-book view of one line for `venue`: every Tier 1/2
        non-self book quoting both sides, with its power-devigged
        YES prob, quote age, and eligibility. Returns {} when the
        line is not on the panel. Eligibility reasons are named so
        callers (quoter degradation rules) can count fresh books."""
        ls = self.state.lines.get(market)
        if ls is None:
            return {}
        self_codes = venue_self_codes(venue)
        window = self.book_age_limit_s(phase, event=ls["meta"]["bb_event"], as_of=as_of)
        cap = OVERRROUND_CAP[phase]
        out = {}
        books = {b for (b, _s) in ls["prices"]}
        for book in sorted(books):
            if book in self_codes:
                continue
            tier = tier_of(book)
            if tier == 0:
                continue
            py = ls["prices"].get((book, "yes"))
            pn = ls["prices"].get((book, "no"))
            if py is None or pn is None:
                out[book] = {"book": book, "tier": tier,
                             "eligible": False, "reason": "one_sided"}
                continue
            age = None
            ages = [self._quote_age_s(py, as_of),
                    self._quote_age_s(pn, as_of)]
            if None not in ages:
                # Book age is the last change to the mid (Neon Q8): the min
                # of the two side ages, since any change to either side moves
                # the mid.
                age = min(ages)
            over = (py["prob"] or 0.0) + (pn["prob"] or 0.0) - 1.0
            if over > cap:
                out[book] = {"book": book, "tier": tier,
                             "eligible": False, "reason": "overround",
                             "overround": over, "age_s": age}
                continue
            dv = power_devig(py["prob"], pn["prob"])
            if dv is None:
                out[book] = {"book": book, "tier": tier,
                             "eligible": False, "reason": "devig_failed",
                             "age_s": age}
                continue
            fresh = age is not None and age <= window
            age_reason = "abandoned" if phase == "pregame" else "stale"
            out[book] = {"book": book, "tier": tier,
                         "weight": tier_weight(book),
                         "prob": dv[0], "age_s": age, "fresh": fresh,
                         "eligible": fresh,
                         "reason": None if fresh else age_reason}
        return out

    def fair(self, venue, event, market, as_of=None, phase=None):
        """The provisional v1 maker fair for one line's YES side.

        -> {"prob", "valid", "reason", "books_used", "dispersion_c",
            "as_of", "phase", "n_fresh_books", "poll_age_s",
            "missed_heartbeats", "book_window_s"}"""
        if as_of is None:
            as_of = self.state.last_msg_t
        if phase is None:
            phase = self.phase_of(event, as_of)
        poll_age = self.poll_age_s(as_of)
        book_window = self.book_age_limit_s(phase, event=event, as_of=as_of)
        base = {"prob": None, "valid": False, "reason": None,
                "books_used": [], "dispersion_c": None,
                "as_of": as_of, "phase": phase, "n_fresh_books": 0,
                "poll_age_s": round(poll_age, 2) if poll_age is not None else None,
                "missed_heartbeats": self.missed_heartbeats(as_of),
                "book_window_s": book_window}
        if poll_age is not None and poll_age > POLL_AGE_LIMIT_S:
            base["reason"] = "feed_stale"
            return base
        if market not in self.state.lines:
            base["reason"] = "line_not_on_panel"
            return base
        books = self.devigged_books(market, venue, as_of, phase)
        elig = [b for b in books.values() if b["eligible"]]
        base["n_fresh_books"] = len(elig)
        if len(elig) < MIN_BOOKS:
            base["reason"] = "insufficient_fresh_books"
            return base
        probs = [b["prob"] for b in elig]
        disp_c = (max(probs) - min(probs)) * 100.0
        base["dispersion_c"] = round(disp_c, 4)
        if disp_c > DISPERSION_MAX_C:
            base["reason"] = "dispersion_too_wide"
            return base
        prob = weighted_median([(b["prob"], b["weight"]) for b in elig])
        base.update({
            "prob": prob, "valid": True,
            "books_used": [{"book": b["book"], "tier": b["tier"],
                            "weight": b["weight"],
                            "prob": round(b["prob"], 6),
                            "age_s": round(b["age_s"], 2)
                            if b["age_s"] is not None else None}
                           for b in sorted(elig,
                                           key=lambda x: x["book"])],
        })
        return base


def fair(venue, event, market, service, as_of=None, phase=None):
    """Module-level convenience matching the fair(venue, event,
    market) shape: the service carries the streaming state."""
    return service.fair(venue, event, market, as_of=as_of, phase=phase)


# ------------------------------------------------------------ replay
def replay_fairs(records, venue, line_filter=None, starts=None):
    """Fold an iterable of bank records through a fresh service and
    yield (recv_t, fair_dict) for every line a record touches.
    Deterministic: the same records reproduce the same fairs."""
    svc = FairService(line_filter=line_filter)
    for ev, ts in (starts or {}).items():
        svc.set_start(ev, ts)
    for rec in records:
        rt = rec.get("recv_t")
        affected = svc.apply_record(rec)
        for lid in affected:
            meta = svc.state.lines[lid]["meta"]
            yield rt, svc.fair(venue, meta["bb_event"], lid, as_of=rt)


if __name__ == "__main__":
    # Smoke: current board from the shared cache path, Kalshi fair
    # for the first NBA moneyline found.
    st = bq.BoardState.load(use_cache=True)
    svc = FairService()
    now = svc.state.last_msg_t
    import time as _time
    now = _time.time()
    shown = 0
    for line in list(st.lines.values()):
        svc.state.set_line_state(line, now)
        meta = svc.state.lines[line["id"]]["meta"]
        if meta["league"] == "nba" and meta["market"] == "moneyline" \
                and meta["period"] == "full":
            print(json.dumps(svc.fair("kalshi", meta["bb_event"],
                                      meta["bb_line"], as_of=now),
                             indent=1))
            shown += 1
            if shown >= 2:
                break
