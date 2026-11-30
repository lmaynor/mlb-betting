#!/usr/bin/env python3
"""Kalshi staleness screener — continuous, BestBook-driven (OPS-22).

Watches every Kalshi line BestBook carries and banks every EPISODE in
which Kalshi's takeable price sits stale against the sportsbook panel:
the panel consensus (median implied probability, exchanges excluded)
is at least `move_min_c` away from Kalshi's price AND the gap exceeds
the Kalshi taker fee + `fee_buffer_c`, persisting at least the
surface's persistence bar. One record per continuous stale window.

Surfaces (all measurement, no orders, ever):
  nba_live      NBA game lines (moneyline/spread/total, full game),
                in-game. persist 2.5s.
  nba_pregame   NBA game lines + the five prop families (points,
                rebounds, assists, threes, PRA), pre-tip. persist 60s.
  nfl_pregame   NFL game lines + player props, pre-kickoff only.
                (NFL in-play is closed on Gate A — never screened.)
                persist 60s.
  nhl_pregame   NHL game lines, pre-game only. persist 60s.

INPUT CHOICE (deliberate, see KALSHI-STALENESS-SCREENER.md): the
screener consumes the recorder's raw bank through the same
BoardState/iter_records path the witness uses, NOT the witness's
normalized tape. The normalized tape is change-only: a quiet pregame
line whose prices have not moved since the witness started has no
rows in it, so a stateful consumer folding the tape cannot know the
panel for exactly the quiet lines the pregame surfaces exist to
measure. BoardState reconstructs the full board (snapshots included)
from the bank. The normalized tape remains the right input for
stateless joins; this screener is stateful.

Depth comes ONLY from our own Kalshi book tapes (BestBook `size`
semantics are unverified and are never used): NBA fastml/main tapes,
NFL measurement tape. Depth is the dollars resting at the touch on
the side that fills a buy of the flagged side, read at confirm time.

Peak-panel banking (additive, Nov 30): whenever an episode's peak
devigged gap is set or raised, the full two-sided sportsbook panel
at that tick is banked on the record as `peak_panel`, and the peak
devigged gap recomputed from it under POWER devig is banked as
`gap_devig_power_peak_c` — so the grader can apply the
RUL-20261129 Q4 power-devig arming read offline. The flag rule and
the banked multiplicative devig fields are unchanged.

Live mode tails the bank with a persisted position and its own board
snapshot (screener_board.json) so restarts resume with full state.
Replay mode (--replay --cutoff ISO) folds the bank from the start to
the cutoff through the identical episode core.

Config: screener_config.json (thresholds, per-surface persistence,
kill_date — empty string = no kill date; when today (UTC) reaches a
set kill_date the live process exits cleanly and the supervisor
stops).
"""
import bisect
from collections import deque
import glob
import json
import os
import statistics
import sys
import threading
import time
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
# Episode/summary output dir (scratch override for smoke tests).
OUTDIR = os.environ.get("SCREENER_OUT", BASE)
BB_DIR = os.path.expanduser("~/workspace/beezy/bestbook-eval")
sys.path.insert(0, BB_DIR)
import bestbook_query as bq  # noqa: E402

NBA_DIR = os.path.expanduser("~/workspace/beezy/live-sniper-signals/nba")
MEAS_DIR = os.path.expanduser("~/workspace/beezy/live-odds-measurement")
CONFIG_PATH = os.path.join(BASE, "screener_config.json")
STATE_PATH = os.path.join(BASE, "screener_state.json")
BOARD_PATH = os.path.join(BASE, "screener_board.json")
LOG_PATH = os.path.join(BASE, "screener.log")

EXCHANGES = {"kalshi", "polymarket", "novig", "novigp", "px"}
GAME_LINES = {"moneyline", "spread", "total"}
NBA_PROP5 = {"player_points", "player_rebounds", "player_assists",
             "player_threes", "player_points_rebounds_assists"}
LIVE_WINDOW_S = 4 * 3600          # NBA game lines: live until start+4h
SIDES = ("yes", "no")

DEFAULT_CONFIG = {
    "move_min_c": 3.0,
    "fee_buffer_c": 1.0,
    "min_panel_books": 3,
    "persist_s": {"nba_live": 2.5, "nba_pregame": 60.0,
                  "nfl_pregame": 60.0, "nhl_pregame": 60.0},
    "kill_date": "",
    "surfaces": {"nba_live": True, "nba_pregame": True,
                 "nfl_pregame": True, "nhl_pregame": True},
    "depth_max_age_s": {"live": 180.0, "pregame": 3600.0},
}


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def parse_iso(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def log(msg):
    line = f"[{iso(time.time())}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_PATH, "a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def load_config():
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH) as f:
                over = json.load(f)
            for k, v in over.items():
                if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                    cfg[k].update(v)
                else:
                    cfg[k] = v
        except Exception as e:  # noqa: BLE001
            log(f"config load failed, using defaults: {e}")
    return cfg


# ---------------------------------------------------------------- mapping
SUPPLEMENT_PATH = os.path.join(BASE, "screener_events_supplement.json")
EVENTS_PATH = os.path.join(BASE, "screener_events.json")


class Mapping:
    """Event table for start times, our game codes, and Kalshi
    ticker resolution (resolve_tk mirrors bestbook_witness).

    The integration lane's mapping file is a living document: its
    periodic rebuild DROPS finished events (the 2026-11-30 04:03Z
    rebuild dropped LACGSW hours after tip), which silently breaks
    live/pregame classification for any replay or late read. This
    class therefore treats the file as a feed, not a table: entries
    accumulate into a sticky table that never deletes, an authored
    supplement (screener_events_supplement.json) wins on conflict,
    and the live process persists its accumulated table to
    screener_events.json so a restart never loses an event it has
    already seen."""

    def __init__(self):
        self.by_bb = {}
        self.mtime = 0.0
        if os.path.exists(EVENTS_PATH):
            try:
                with open(EVENTS_PATH) as f:
                    self.by_bb = json.load(f) or {}
            except Exception:  # noqa: BLE001
                self.by_bb = {}
        self._supp = {}
        if os.path.exists(SUPPLEMENT_PATH):
            try:
                with open(SUPPLEMENT_PATH) as f:
                    self._supp = json.load(f) or {}
            except Exception as e:  # noqa: BLE001
                log(f"supplement load failed: {e}")
        self.reload(force=True)

    def reload(self, force=False):
        try:
            mt = os.path.getmtime(bq.MAPPING_PATH)
        except OSError:
            return
        if not force and mt == self.mtime:
            return
        try:
            with open(bq.MAPPING_PATH) as f:
                m = json.load(f)
            for ev, ent in (m.get("by_bb_event") or {}).items():
                self.by_bb[ev] = ent       # accumulate; never delete
            self.mtime = mt
        except Exception as e:  # noqa: BLE001
            log(f"mapping reload failed: {e}")

    def persist(self):
        tmp = EVENTS_PATH + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.by_bb, f)
        os.replace(tmp, EVENTS_PATH)

    def entry(self, bb_event):
        if bb_event in self._supp:
            return self._supp[bb_event]
        return self.by_bb.get(bb_event) or {}

    def start_ts(self, bb_event):
        cache = getattr(self, "_start_cache", None)
        if cache is None:
            cache = self._start_cache = {}
        if bb_event in cache:
            return cache[bb_event]
        s = self.entry(bb_event).get("start")
        ts = None
        if s:
            try:
                ts = parse_iso(s)
            except Exception:  # noqa: BLE001
                ts = None
        cache[bb_event] = ts
        return ts

    def resolve_tk(self, meta, side):
        e = self.entry(meta["bb_event"])
        if not e or not e.get("kalshi_event"):
            return None
        tbe = e.get("kalshi_tickers_by_event") or {}
        mtype = meta["market"]
        if mtype == "moneyline":
            team = (e.get("away") if side == "yes" else e.get("home")) or {}
            want = bq._norm(e.get("league"), team.get("id"))
            for tk in tbe.get(e["kalshi_event"], []):
                suffix = tk.rsplit("-", 1)[-1]
                if bq._norm(e.get("league"), suffix) == want:
                    return tk
            return None
        if mtype == "total":
            strikes = e.get("kalshi_strikes") or {}
            for ev, tks in tbe.items():
                if "TOTAL" not in ev:
                    continue
                for tk in tks:
                    if strikes.get(tk) is not None \
                            and meta["line"] is not None \
                            and float(strikes[tk]) == float(meta["line"]):
                        return tk
            return None
        return None

    def resolve_with_note(self, meta, side):
        """-> (tk, miss_note). miss_note is set only for spread
        lines that provably have no corresponding Kalshi market
        (see _resolve_spread); it is None whenever a ticker
        resolves, and whenever resolution is simply impossible
        (unmapped event, no ladder harvested), in which case the
        caller keeps the legacy no_kalshi_ticker note."""
        if meta["market"] == "spread":
            return self._resolve_spread(meta)
        return self.resolve_tk(meta, side), None

    def _resolve_spread(self, meta):
        """BestBook spread line -> Kalshi spread-series margin
        market (KXNBASPREAD / KXNFLSPREAD).

        Correspondence (verified against both tapes; see the
        spread addendum in KALSHI-STALENESS-SCREENER.md): a
        BestBook spread line is quoted from its team's perspective
        in wins-by-over form -- line -X.5 for team T means YES =
        "T wins by more than X.5 points" (equivalently, T covers
        -X.5). Kalshi's spread series is the same ladder: the
        market for T with floor_strike F settles YES on "T wins
        by over F", every listed floor is a half-point (532/532
        NBA and 260/260 NFL tickers in our meta tapes), and the
        ticker suffix is T + (F + 0.5). So a -X.5 line resolves
        to T's market with floor_strike == X.5, sides 1:1, no
        flip. Both teams carry their own negative lines in
        BestBook's representation, so the underdog's position is
        its own line, never a flipped side of the favorite's.

        No equivalent exists -- (None, "no_kalshi_market") -- when:
        the line is an integer (a book push: Kalshi lists no
        integer floor, and the adjacent half floor would pay the
        push as a win); the line is positive (book-convention
        underdog form, whose equivalent is the opposite side of
        the opponent's market -- the depth path has no side flip,
        and BestBook's feed never emits these); or the half-point
        rung is absent from the ladder Kalshi lists for T
        (ladders have gaps: steps of 1 and 2 both occur). When
        the event carries no harvested spread ladder at all,
        absence cannot be proven: (None, None)."""
        e = self.entry(meta["bb_event"])
        if not e or not e.get("kalshi_event"):
            return None, None
        line, team = meta.get("line"), meta.get("team")
        if isinstance(team, dict):
            team = team.get("id")
        if line is None or not team:
            return None, None
        try:
            line = float(line)
        except (TypeError, ValueError):
            return None, None
        if line == int(line) or line > 0:
            return None, "no_kalshi_market"
        tbe = e.get("kalshi_tickers_by_event") or {}
        ladder = None
        for ev, tks in tbe.items():
            if "SPREAD" in ev:
                ladder = tks
                break
        if not ladder:
            return None, None
        strikes = e.get("kalshi_strikes") or {}
        want_floor = -line
        want_team = bq._norm(e.get("league"), team)
        for tk in ladder:
            if strikes.get(tk) is None \
                    or float(strikes[tk]) != want_floor:
                continue
            suffix = tk.rsplit("-", 1)[-1]
            team_part = suffix.rstrip("0123456789")
            if bq._norm(e.get("league"), team_part) == want_team:
                return tk, None
        return None, "no_kalshi_market"


# ---------------------------------------------------------------- depth
def touch_depths(ob):
    """(depth_yes_usd, depth_no_usd) at the touch. Buying YES lifts
    the NO bids (best NO bid sets the YES ask), so depth for a YES
    buy is the dollars at the highest NO bid price; mirror for NO."""
    def at_best(levels):
        if not levels:
            return None
        try:
            p, d = max(levels, key=lambda lv: float(lv[0]))
            return float(d)
        except Exception:  # noqa: BLE001
            return None
    if not ob:
        return (None, None)
    return (at_best(ob.get("no_dollars")), at_best(ob.get("yes_dollars")))


class DepthBook:
    """Depth from OUR Kalshi book tapes only. Replay mode preloads;
    live mode tails in a background thread."""

    NBA_FILES = [os.path.join(NBA_DIR, "nba_kalshi_books_fastml.jsonl"),
                 os.path.join(NBA_DIR, "nba_kalshi_books.jsonl")]
    NFL_FILES = [os.path.join(MEAS_DIR, "kalshi_books.jsonl")]

    def __init__(self):
        self.series = {}       # tk -> (times[], [(d_yes, d_no), ...])
        self.latest = {}       # tk -> (t, d_yes, d_no)
        self.offsets = {}
        self.lock = threading.Lock()

    def _ingest_row(self, r):
        tk = r.get("tk")
        t = r.get("t")
        if not tk or t is None:
            return
        dy, dn = touch_depths(r.get("ob"))
        with self.lock:
            self.latest[tk] = (t, dy, dn)
            ent = self.series.get(tk)
            if ent is None:
                ent = self.series[tk] = ([], [])
            ent[0].append(t)
            ent[1].append((dy, dn))

    def preload(self, files, t_max):
        n = 0
        for path in files:
            if not os.path.exists(path):
                continue
            with open(path) as f:
                for line in f:
                    try:
                        r = json.loads(line)
                    except Exception:  # noqa: BLE001
                        continue
                    if r.get("t") is not None and r["t"] <= t_max:
                        self._ingest_row(r)
                        n += 1
        for tk, (times, vals) in self.series.items():
            order = sorted(range(len(times)), key=lambda i: times[i])
            self.series[tk] = ([times[i] for i in order],
                               [vals[i] for i in order])
        log(f"depth preload: {n} rows, {len(self.series)} tickers")

    def tail_once(self, files):
        for path in files:
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            off = self.offsets.get(path, 0)
            if size < off:
                off = 0
            if size == off:
                self.offsets[path] = off
                continue
            with open(path) as f:
                f.seek(off)
                for line in f:
                    try:
                        self._ingest_row(json.loads(line))
                    except Exception:  # noqa: BLE001
                        continue
                self.offsets[path] = f.tell()

    def lookup(self, tk, side, t, max_age_s, live_mode=False):
        """-> (depth_usd, tape_t, note)"""
        if not tk:
            return (None, None, "no_kalshi_ticker")
        if live_mode:
            with self.lock:
                ent = self.latest.get(tk)
            if not ent:
                return (None, None, "no_tape_coverage")
            tt, dy, dn = ent
            depth = dy if side == "yes" else dn
            if depth is None:
                return (None, tt, "touch_empty")
            if t - tt > max_age_s:
                return (depth, tt, "tape_stale")
            return (depth, tt, "ok")
        ent = self.series.get(tk)
        if not ent:
            return (None, None, "no_tape_coverage")
        times, vals = ent
        i = bisect.bisect_right(times, t) - 1
        if i < 0:
            return (None, None, "no_tape_coverage")
        tt = times[i]
        dy, dn = vals[i]
        depth = dy if side == "yes" else dn
        if depth is None:
            return (None, tt, "touch_empty")
        if t - tt > max_age_s:
            return (depth, tt, "tape_stale")
        return (depth, tt, "ok")


# ---------------------------------------------------------------- power devig
def power_devig_fair(prob_yes, prob_no):
    """Power-devig fair probability for the YES side of a two-way
    quote: find k with prob_yes**k + prob_no**k == 1 and return
    prob_yes**k. The power counterpart of the multiplicative devig
    in evaluate_condition, mandated by RUL-20261129 Q4 for the
    arming read. None when the pair is unusable."""
    if prob_yes is None or prob_no is None:
        return None
    py, pn = float(prob_yes), float(prob_no)
    if py <= 0.0:
        return 0.0 if pn > 0.0 else None
    if pn <= 0.0:
        return 1.0
    if py >= 1.0:
        return 1.0
    if pn >= 1.0:
        return 0.0
    if abs(py + pn - 1.0) < 1e-12:
        return py
    lo, hi = 1e-9, 1.0
    while py ** hi + pn ** hi > 1.0:
        hi *= 2.0
        if hi > 1e6:
            return None
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if py ** mid + pn ** mid > 1.0:
            lo = mid
        else:
            hi = mid
    return py ** (0.5 * (lo + hi))


def power_devig_gap_c(peak_panel, side, min_books):
    """Devigged gap in cents under POWER devig, recomputed from a
    banked peak panel (see Screener._panel_snapshot): per panel book
    quoting both sides, power-devig the pair, take the episode
    side's fair probability, median across books, minus the Kalshi
    takeable prob at the peak tick. None when fewer than min_books
    books quote both sides (the multiplicative figure's own bar)."""
    if not peak_panel:
        return None
    fairs = []
    for ent in peak_panel.get("books") or []:
        fy = power_devig_fair(ent.get("prob_yes"), ent.get("prob_no"))
        if fy is not None:
            fairs.append(fy if side == "yes" else 1.0 - fy)
    kp = peak_panel.get("kalshi_prob")
    if kp is None or len(fairs) < min_books:
        return None
    return (statistics.median(fairs) - kp) * 100.0


# ---------------------------------------------------------------- core
def line_meta(line):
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


class Screener:
    def __init__(self, cfg, mapping, depth, origin):
        self.cfg = cfg
        self.mapping = mapping
        self.depth = depth
        self.origin = origin            # "live" | "replay"
        self.lines = {}                 # bb_line -> {"meta","prices"}
        self.trackers = {}              # (bb_line, side) -> tracker
        self.banked_ids = set()
        self._unmapped_seen = set()
        self._meta_cache = {}
        self.pos = None                 # bank position (live/replay)
        # steam classification: rolling per-line panel price history
        # (30s) and closed records whose steam window has not yet
        # completed (banking deferred until it has).
        self.history = {}               # bb_line -> deque[(t,book,side,prob)]
        self.pending_steam = []         # episode records awaiting steam
        self._last_prune = 0.0
        self.diag = {
            "evals": 0, "blips": 0, "blips_by_surface": {},
            "candidates_boundary_dropped": 0, "episodes_closed": 0,
            "unmapped_events": 0, "non_full_period_lines": 0,
            "lines_tracked_peak": 0, "msgs": 0,
        }
        self._load_banked_ids()

    # ---------------------------------------------------------- banking
    def _episode_path(self, surface, open_t):
        day = datetime.fromtimestamp(open_t, timezone.utc).strftime("%Y-%m-%d")
        return os.path.join(OUTDIR, f"episodes_{surface}_{day}.jsonl")

    def _load_banked_ids(self):
        for path in glob.glob(os.path.join(OUTDIR, "episodes_*.jsonl")):
            try:
                with open(path) as f:
                    for line in f:
                        try:
                            self.banked_ids.add(json.loads(line)["episode_id"])
                        except Exception:  # noqa: BLE001
                            continue
            except OSError:
                continue

    def _bank(self, rec):
        if rec["episode_id"] in self.banked_ids:
            return
        path = self._episode_path(rec["surface"], rec["open_t"])
        with open(path, "a") as f:
            f.write(json.dumps(rec) + "\n")
        self.banked_ids.add(rec["episode_id"])
        self.diag["episodes_closed"] += 1
        write_daily_summary(rec["open_t"])

    # ---------------------------------------------------------- surfaces
    def classify(self, meta, t):
        if meta["period"] != "full":
            return None
        league, market = meta["league"], meta["market"]
        start = self.mapping.start_ts(meta["bb_event"])
        if league == "nba":
            if market in GAME_LINES:
                if start is not None and t >= start:
                    return "nba_live" if t <= start + LIVE_WINDOW_S else None
                return "nba_pregame"
            if market in NBA_PROP5:
                if start is not None and t >= start:
                    return None
                return "nba_pregame"
            return None
        if league == "nfl":
            if market in GAME_LINES or (market or "").startswith("player_"):
                if start is not None and t >= start:
                    return None        # in-play NFL never screened
                return "nfl_pregame"
            return None
        if league == "nhl":
            if market in GAME_LINES:
                if start is not None and t >= start:
                    return None
                return "nhl_pregame"
            return None
        return None

    # ---------------------------------------------------------- condition
    def evaluate_condition(self, ls, side):
        """ls = line state. Returns dict with ok flag + measurements,
        or a fail dict with reason."""
        prices = ls["prices"]
        kp = prices.get(("kalshi", side))
        if kp is None:
            return {"ok": False, "reason": "kalshi_gone"}
        panel = [(b, p["prob"]) for (b, s), p in prices.items()
                 if s == side and b not in EXCHANGES
                 and p.get("prob") is not None]
        if len(panel) < self.cfg["min_panel_books"]:
            return {"ok": False, "reason": "panel_thin"}
        consensus = statistics.median([p for _, p in panel])
        kprob = kp["prob"]
        gap_c = (consensus - kprob) * 100.0
        fee = kp.get("fee")
        fee_c = (fee if fee is not None else 0.07 * kprob * (1 - kprob)) * 100.0
        ok = gap_c >= self.cfg["move_min_c"] \
            and gap_c > fee_c + self.cfg["fee_buffer_c"]
        # devigged consensus (diagnostic): per book quoting both sides
        devig = []
        for b, _ in panel:
            py = prices.get((b, "yes"), {}).get("prob")
            pn = prices.get((b, "no"), {}).get("prob")
            if py is not None and pn is not None and py + pn > 0:
                devig.append((py if side == "yes" else pn) / (py + pn))
        gap_devig_c = (statistics.median(devig) - kprob) * 100.0 \
            if len(devig) >= self.cfg["min_panel_books"] else None
        return {"ok": ok, "reason": "gap_closed" if not ok else "ok",
                "kalshi_prob": kprob, "consensus": consensus,
                "gap_c": gap_c, "fee_c": fee_c,
                "gap_devig_c": gap_devig_c,
                "panel": [{"book": b, "prob": p} for b, p in
                          sorted(panel, key=lambda x: x[0])]}

    def _panel_snapshot(self, ls, kalshi_prob, t):
        """Full TWO-SIDED sportsbook panel for this line at the
        current tick (panel books only — exchanges excluded, the
        same panel as the consensus), with each price's book_ts.
        Banked on the episode record as peak_panel whenever the
        peak devigged gap is set or raised, so the grader can
        recompute the devigged gap under power devig offline
        (RUL-20261129 Q4). Additive banking only; nothing here
        feeds a flag rule."""
        prices = ls["prices"]
        out = []
        for b in sorted({b for (b, _s) in prices
                         if b not in EXCHANGES}):
            py = prices.get((b, "yes")) or {}
            pn = prices.get((b, "no")) or {}
            out.append({
                "book": b,
                "prob_yes": py.get("prob"), "prob_no": pn.get("prob"),
                "book_ts_yes": py.get("book_ts"),
                "book_ts_no": pn.get("book_ts"),
            })
        return {"t": t, "kalshi_prob": kalshi_prob, "books": out}

    # ---------------------------------------------------------- tracker
    def step(self, bb_line, side, t):
        ls = self.lines.get(bb_line)
        key = (bb_line, side)
        tr = self.trackers.get(key)
        if ls is None:
            if tr:
                self._close_tracker(key, t, "line_removed")
            return
        meta = ls["meta"]
        surface = self.classify(meta, t)
        if tr and surface != tr["surface"]:
            # surface boundary (tip, live window end): close at the
            # boundary instant when it is in the past, else now.
            start = self.mapping.start_ts(meta["bb_event"])
            boundary = t
            if tr["surface"].endswith("pregame") and start is not None \
                    and tr["since"] < start <= t:
                boundary = start
            if tr["phase"] == "open":
                self._close_tracker(key, boundary, "tip"
                                    if boundary == start else "surface_change")
            else:
                self.diag["candidates_boundary_dropped"] += 1
                self.trackers.pop(key, None)
            tr = None
        if surface is None or not self.cfg["surfaces"].get(surface, True):
            return
        self.diag["evals"] += 1
        r = self.evaluate_condition(ls, side)
        if r["ok"]:
            if tr is None:
                tk, tk_miss = self.mapping.resolve_with_note(meta, side)
                self.trackers[key] = {
                    "surface": surface, "phase": "candidate", "since": t,
                    "meta": meta, "side": side, "tk": tk,
                    "tk_miss_note": tk_miss,
                    "peak_gap_c": r["gap_c"],
                    "peak_devig_c": r["gap_devig_c"],
                    "kalshi_open": r["kalshi_prob"],
                    "consensus_open": r["consensus"],
                    "gap_open_c": r["gap_c"], "fee_c": r["fee_c"],
                    "gap_devig_open_c": r["gap_devig_c"],
                    "panel_open": r["panel"],
                    "peak_panel": self._panel_snapshot(
                        ls, r["kalshi_prob"], t)
                    if r["gap_devig_c"] is not None else None,
                    "last": r, "depth": None,
                }
                return
            tr["last"] = r
            if r["gap_c"] > tr["peak_gap_c"]:
                tr["peak_gap_c"] = r["gap_c"]
            if r["gap_devig_c"] is not None and (
                    tr["peak_devig_c"] is None
                    or r["gap_devig_c"] > tr["peak_devig_c"]):
                tr["peak_devig_c"] = r["gap_devig_c"]
                tr["peak_panel"] = self._panel_snapshot(
                    ls, r["kalshi_prob"], t)
            if tr["phase"] == "candidate" \
                    and t - tr["since"] >= self.cfg["persist_s"][surface]:
                tr["phase"] = "open"
                tr["confirm_t"] = tr["since"] + self.cfg["persist_s"][surface]
                kind = "live" if surface == "nba_live" else "pregame"
                if tr.get("tk_miss_note") and not tr["tk"]:
                    tr["depth"] = (None, None, tr["tk_miss_note"])
                else:
                    tr["depth"] = self.depth.lookup(
                        tr["tk"], side, tr["confirm_t"],
                        self.cfg["depth_max_age_s"][kind],
                        live_mode=(self.origin == "live"))
        else:
            if tr:
                if tr["phase"] == "open":
                    self._close_tracker(key, t, r["reason"])
                else:
                    self.diag["blips"] += 1
                    s = tr["surface"]
                    self.diag["blips_by_surface"][s] = \
                        self.diag["blips_by_surface"].get(s, 0) + 1
                    self.trackers.pop(key, None)

    # ---------------------------------------------------------- steam
    LEADER_WINDOW_BACK_S = 10.0     # leader scan: open-10s .. open+5s

    def _steam_classify(self, bb_line, side, open_t, data_until):
        """Panel-breadth + first-mover classification (owner
        addenda, Nov 29). Classification only; flagging thresholds
        are untouched.

        STEAM: how many panel books moved the SAME direction as the
        gap — net prob on the episode's side higher at the end of
        the 10-second window centered on the episode open (open-5s
        to open+5s) than at its start. A book counts only if it
        quoted at both window edges (last price at or before each
        edge; a removal at the end edge disqualifies it). Exchanges
        are excluded — the panel is the same sportsbook panel as
        the consensus. steam = count >= 3 (the consensus minimum).

        LEADER: the first book whose price change began the
        divergence, scanned over open-10s .. open+5s (the
        initiating move can precede the median crossing that opens
        the candidate by several seconds, so the leader scan looks
        further back than the breadth window; both close at
        open+5s). A change is divergence-aligned when a non-Kalshi
        book RAISES its prob on the episode's side, or Kalshi
        LOWERS its takeable price on that side (Kalshi retreating
        opens the gap from its own side). Events sharing the
        earliest timestamp break ties by largest aligned move, then
        book id. leader_class: pin -> pinnacle, fd -> fanduel,
        kalshi/novig/novigp/px/polymarket -> exchange_led, any
        other panel book -> other_book, no aligned change found in
        the window -> none."""
        w0, w1 = open_t - 5.0, open_t + 5.0
        lw0 = open_t - self.LEADER_WINDOW_BACK_S
        start, end = {}, {}
        prev = {}                   # book -> last prob on this side
        leader = None               # (t, -move_c, book, move_c)
        for (et, b, s, p) in self.history.get(bb_line) or ():
            if s != side:
                continue
            if b not in EXCHANGES:
                if et <= w0:
                    start[b] = p
                if et <= w1:
                    end[b] = p
            pp = prev.get(b)
            if lw0 <= et <= w1 and pp is not None and p is not None:
                if b == "kalshi":
                    move_c = (pp - p) * 100.0     # price drop aligns
                else:
                    move_c = (p - pp) * 100.0     # prob rise aligns
                if move_c > 0:
                    cand = (et, -move_c, b, move_c)
                    if leader is None or cand < leader:
                        leader = cand
            prev[b] = p
        moved = sorted(b for b, p0 in start.items()
                       if p0 is not None and end.get(b) is not None
                       and end[b] > p0)
        if leader is None:
            leader_book, leader_class, leader_t, leader_move_c = \
                None, "none", None, None
        else:
            leader_t, _, leader_book, leader_move_c = leader
            if leader_book == "pin":
                leader_class = "pinnacle"
            elif leader_book == "fd":
                leader_class = "fanduel"
            elif leader_book in EXCHANGES:
                leader_class = "exchange_led"
            else:
                leader_class = "other_book"
        return {"steam": len(moved) >= 3,
                "steam_books_moved_10s": len(moved),
                "steam_books": moved,
                "steam_window_complete": data_until >= w1,
                "leader_book": leader_book,
                "leader_class": leader_class,
                "leader_move_t": leader_t,
                "leader_move_c": round(leader_move_c, 2)
                if leader_move_c is not None else None}

    def _finalize_tracker_steam(self, tr, t):
        if tr.get("steam") is None and t >= tr["since"] + 5.0:
            tr.update(self._steam_classify(
                tr["meta"]["bb_line"], tr["side"], tr["since"], t))

    def _flush_pending_steam(self, t, force=False):
        if not self.pending_steam:
            return
        keep = []
        for rec in self.pending_steam:
            if force or t >= rec["open_t"] + 5.0:
                rec.update(self._steam_classify(
                    rec["bb_line"], rec["side"], rec["open_t"], t))
                self._bank(rec)
            else:
                keep.append(rec)
        self.pending_steam = keep

    def _prune_history(self, t):
        if t - self._last_prune < 30.0:
            return
        self._last_prune = t
        for lid in list(self.history):
            dq = self.history[lid]
            while dq and dq[0][0] < t - 30.0:
                dq.popleft()
            if not dq and lid not in self.lines \
                    and (lid, "yes") not in self.trackers \
                    and (lid, "no") not in self.trackers:
                del self.history[lid]

    def _close_tracker(self, key, t, reason):
        tr = self.trackers.pop(key, None)
        if not tr or tr["phase"] != "open":
            return
        meta, side = tr["meta"], tr["side"]
        last = tr.get("last") or {}
        try:
            power_gap_c = power_devig_gap_c(
                tr.get("peak_panel"), side, self.cfg["min_panel_books"])
        except Exception:  # noqa: BLE001
            power_gap_c = None
        depth_usd, depth_t, depth_note = tr.get("depth") or (None, None, None)
        if depth_note is None and not tr.get("tk"):
            depth_note = tr.get("tk_miss_note") or (
                "spread_no_1to1" if meta["market"] == "spread"
                else ("prop_ticker_unresolved"
                      if (meta["market"] or "").startswith("player_")
                      else "no_kalshi_ticker"))
        rec = {
            "episode_id": f"{tr['surface']}:{meta['bb_line']}:{side}:"
                          f"{int(tr['since'] * 1000)}",
            "origin": self.origin,
            "surface": tr["surface"], "league": meta["league"],
            "game": self.mapping.entry(meta["bb_event"]).get("our_code"),
            "bb_event": meta["bb_event"], "bb_line": meta["bb_line"],
            "market": meta["market"], "period": meta["period"],
            "team": meta["team"], "player": meta["player"],
            "line": meta["line"], "side": side, "tk": tr.get("tk"),
            "open_t": tr["since"], "open_utc": iso(tr["since"]),
            "confirm_t": tr.get("confirm_t"), "close_t": t,
            "close_utc": iso(t), "duration_s": round(t - tr["since"], 2),
            "close_reason": reason,
            "kalshi_price_open_c": round(tr["kalshi_open"] * 100, 2),
            "kalshi_price_close_c": round(last["kalshi_prob"] * 100, 2)
            if last.get("kalshi_prob") is not None else None,
            "consensus_open_c": round(tr["consensus_open"] * 100, 2),
            "consensus_close_c": round(last["consensus"] * 100, 2)
            if last.get("consensus") is not None else None,
            "gap_open_c": round(tr["gap_open_c"], 2),
            "gap_peak_c": round(tr["peak_gap_c"], 2),
            "gap_close_c": round(last["gap_c"], 2)
            if last.get("gap_c") is not None else None,
            "gap_devig_open_c": round(tr["gap_devig_open_c"], 2)
            if tr["gap_devig_open_c"] is not None else None,
            "gap_devig_peak_c": round(tr["peak_devig_c"], 2)
            if tr["peak_devig_c"] is not None else None,
            "gap_devig_power_peak_c": round(power_gap_c, 2)
            if power_gap_c is not None else None,
            "peak_panel": tr.get("peak_panel"),
            "fee_c_at_open": round(tr["fee_c"], 2),
            "panel_open": tr["panel_open"],
            "panel_books_n_open": len(tr["panel_open"]),
            "panel_close": last.get("panel"),
            "depth_usd_at_flag": depth_usd,
            "depth_tape_t": depth_t, "depth_note": depth_note,
        }
        # steam classification: computed on the tracker once its
        # window completed; if the episode closed before open+5s,
        # defer banking until the window completes (history is
        # retained), rather than classifying on a partial window.
        if tr.get("steam") is not None:
            for k in ("steam", "steam_books_moved_10s", "steam_books",
                      "steam_window_complete", "leader_book",
                      "leader_class", "leader_move_t", "leader_move_c"):
                rec[k] = tr[k]
            self._bank(rec)
        elif t >= tr["since"] + 5.0:
            rec.update(self._steam_classify(
                meta["bb_line"], side, tr["since"], t))
            self._bank(rec)
        else:
            self.pending_steam.append(rec)

    # ---------------------------------------------------------- feed
    # The screener applies the documented BestBook protocol order
    # (resync clears; snapshot/update apply removed -> lines ->
    # prices -> removed_prices — the same order BoardState documents)
    # directly into dict-keyed line state: O(1) per price instead of
    # BoardState's per-price list rebuilds, which are too slow at
    # this feed's ~2 msg/s x ~1.9k prices. Semantics mirror the
    # witness's consumption of the same bank.
    def _meta(self, line):
        lid = line.get("id") or ""
        meta = self._meta_cache.get(lid)
        if meta is None:
            meta = line_meta(line)
            self._meta_cache[lid] = meta
            if meta["period"] != "full":
                self.diag["non_full_period_lines"] += 1
            if not self.mapping.entry(meta["bb_event"]):
                self._unmapped_seen.add(meta["bb_event"])
                self.diag["unmapped_events"] = len(self._unmapped_seen)
        return meta

    @staticmethod
    def _price_val(p):
        return {"prob": p.get("prob"), "fee": p.get("fee"),
                "book_ts": p.get("book_ts")}

    def set_line_state(self, line):
        """Wholesale line replacement (snapshot / lines-list entry /
        board seed): the line's price set becomes the embedded one."""
        meta = self._meta(line)
        prices = {}
        for p in line.get("prices") or []:
            if p.get("book") and p.get("side") and p.get("prob") is not None:
                prices[(p["book"], p["side"])] = self._price_val(p)
        self.lines[meta["bb_line"]] = {"meta": meta, "prices": prices}

    def drop_line(self, bb_line, t):
        for side in SIDES:
            key = (bb_line, side)
            if key in self.trackers:
                self._close_tracker(key, t, "line_removed")
        self.lines.pop(bb_line, None)

    def apply_raw(self, msg, t):
        mtype = msg.get("type")
        if mtype == "resync":
            for key in list(self.trackers):
                self._close_tracker(key, t, "resync")
            self.lines = {}
            self.history = {}
            return
        if mtype not in ("snapshot", "update"):
            return
        affected, seen = [], set()
        hist_events = {}

        def touch(lid):
            if lid and lid not in seen:
                seen.add(lid)
                affected.append(lid)

        def hist(lid, book, side, prob):
            if lid and book and side:
                hist_events.setdefault(lid, []).append((book, side, prob))

        for lid in msg.get("removed") or []:
            self.drop_line(lid, t)
            touch(lid)
        for line in msg.get("lines") or []:
            self.set_line_state(line)
            touch(line.get("id"))
            for p in line.get("prices") or []:
                hist(line.get("id"), p.get("book"), p.get("side"),
                     p.get("prob"))
        for p in msg.get("prices") or []:
            lid = p.get("line")
            ls = self.lines.get(lid)
            if ls is not None and p.get("book") and p.get("side"):
                if p.get("prob") is not None:
                    ls["prices"][(p["book"], p["side"])] = self._price_val(p)
                    hist(lid, p["book"], p["side"], p["prob"])
                touch(lid)
        for p in msg.get("removed_prices") or []:
            lid = p.get("line")
            ls = self.lines.get(lid)
            if ls is not None:
                ls["prices"].pop((p.get("book"), p.get("side")), None)
                hist(lid, p.get("book"), p.get("side"), None)
                touch(lid)
        self.diag["msgs"] += 1
        for lid in affected:
            ls = self.lines.get(lid)
            if ls is None:
                continue
            screenable = self.classify(ls["meta"], t) is not None
            tracked = (lid, "yes") in self.trackers \
                or (lid, "no") in self.trackers
            if (screenable or tracked) and lid in hist_events:
                dq = self.history.setdefault(lid, deque())
                for (b, s, p) in hist_events[lid]:
                    dq.append((t, b, s, p))
                while dq and dq[0][0] < t - 30.0:
                    dq.popleft()
            for side in SIDES:
                if (lid, side) in self.trackers or screenable:
                    self.step(lid, side, t)
        if len(self.lines) > self.diag["lines_tracked_peak"]:
            self.diag["lines_tracked_peak"] = len(self.lines)

    def tick(self, t):
        for key in list(self.trackers):
            self.step(key[0], key[1], t)
        for tr in self.trackers.values():
            self._finalize_tracker_steam(tr, t)
        self._flush_pending_steam(t)
        self._prune_history(t)

    def close_all(self, t, reason):
        for key in list(self.trackers):
            self._close_tracker(key, t, reason)
        self.trackers = {}
        self._flush_pending_steam(t, force=True)


# ---------------------------------------------------------------- summary
def summarize_day(day):
    """Recompute a day's summary from its banked episode files."""
    per_surface = {}
    per_league = {}
    total = {"episodes": 0, "total_stale_s": 0.0}
    for path in sorted(glob.glob(os.path.join(OUTDIR, f"episodes_*_{day}.jsonl"))):
        surface = os.path.basename(path)[len("episodes_"):-len(f"_{day}.jsonl")]
        eps = []
        with open(path) as f:
            for line in f:
                try:
                    eps.append(json.loads(line))
                except Exception:  # noqa: BLE001
                    continue
        if not eps:
            continue
        durs = sorted(e["duration_s"] for e in eps)
        gaps = sorted(e["gap_peak_c"] for e in eps)
        devig_ok = sum(1 for e in eps
                       if e.get("gap_devig_peak_c") is not None
                       and e["gap_devig_peak_c"] >= 3.0)
        leader_counts = {}
        steam_by_leader = {}
        for e in eps:
            lc = e.get("leader_class") or "none"
            leader_counts[lc] = leader_counts.get(lc, 0) + 1
            cell = steam_by_leader.setdefault(
                lc, {"steam": 0, "non_steam": 0})
            if e.get("steam"):
                cell["steam"] += 1
            elif e.get("steam") is False:
                cell["non_steam"] += 1
        per_surface[surface] = {
            "episodes": len(eps),
            "median_duration_s": round(statistics.median(durs), 2),
            "median_peak_gap_c": round(statistics.median(gaps), 2),
            "total_stale_s": round(sum(durs), 1),
            "episodes_devig_gap_ge_3c": devig_ok,
            "steam_episodes": sum(1 for e in eps if e.get("steam")),
            "non_steam_episodes": sum(1 for e in eps
                                      if e.get("steam") is False),
            "leader_class_counts": leader_counts,
            "steam_by_leader_class": steam_by_leader,
            "with_depth": sum(1 for e in eps
                              if e.get("depth_usd_at_flag") is not None),
        }
        total["episodes"] += len(eps)
        total["total_stale_s"] += sum(durs)
        for e in eps:
            lg = per_league.setdefault(
                e["league"], {"episodes": 0, "total_stale_s": 0.0})
            lg["episodes"] += 1
            lg["total_stale_s"] += e["duration_s"]
    for lg in per_league.values():
        lg["total_stale_s"] = round(lg["total_stale_s"], 1)
    total["total_stale_s"] = round(total["total_stale_s"], 1)
    return {"day": day, "generated_utc": iso(time.time()),
            "per_surface": per_surface, "per_league": per_league,
            "total": total}


def write_daily_summary(any_t):
    day = datetime.fromtimestamp(any_t, timezone.utc).strftime("%Y-%m-%d")
    s = summarize_day(day)
    path = os.path.join(OUTDIR, f"summary_{day}.json")
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(s, f, indent=1)
    os.replace(tmp, path)
    return s


# ---------------------------------------------------------------- state io
def save_board_snapshot(screener):
    lines = {}
    for lid, ls in screener.lines.items():
        lines[lid] = {"meta": ls["meta"], "prices": {
            f"{b}|{s}": v for (b, s), v in ls["prices"].items()}}
    tmp = BOARD_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump({"pos": screener.pos, "lines": lines}, f)
    os.replace(tmp, BOARD_PATH)


def save_live_state(screener):
    trackers = {}
    for (lid, side), tr in screener.trackers.items():
        trackers[f"{lid}|{side}"] = tr
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump({"ts": iso(time.time()), "pos": screener.pos,
                   "trackers": trackers, "diag": screener.diag,
                   "pending_steam": screener.pending_steam}, f)
    os.replace(tmp, STATE_PATH)


def load_live_state(screener):
    restored = False
    if os.path.exists(BOARD_PATH):
        try:
            with open(BOARD_PATH) as f:
                b = json.load(f)
            for lid, ent in (b.get("lines") or {}).items():
                prices = {}
                for k, v in (ent.get("prices") or {}).items():
                    bk, sd = k.rsplit("|", 1)
                    prices[(bk, sd)] = v
                screener.lines[lid] = {"meta": ent["meta"], "prices": prices}
                screener._meta_cache[lid] = ent["meta"]
            screener.pos = b.get("pos")
            restored = screener.pos is not None
            log(f"restored board snapshot: {len(screener.lines)} lines")
        except Exception as e:  # noqa: BLE001
            log(f"board snapshot load failed: {e}")
    if not restored:
        # first start: seed from the query library's shared board
        # cache (fast), then tail to head in the main loop.
        try:
            seeded = bq.BoardState.load(use_cache=True)
            for line in list(seeded.lines.values()):
                screener.set_line_state(line)
            screener.pos = seeded.pos
            log(f"seeded board from shared cache: {len(seeded.lines)} lines")
        except Exception as e:  # noqa: BLE001
            log(f"shared-cache seed failed, will fold bank: {e}")
    if os.path.exists(STATE_PATH):
        try:
            with open(STATE_PATH) as f:
                s = json.load(f)
            for k, tr in (s.get("trackers") or {}).items():
                lid, side = k.rsplit("|", 1)
                screener.trackers[(lid, side)] = tr
            screener.diag.update(s.get("diag") or {})
            screener.pending_steam = s.get("pending_steam") or []
        except Exception as e:  # noqa: BLE001
            log(f"tracker state load failed: {e}")


# ---------------------------------------------------------------- live
def run_live(cfg):
    mapping = Mapping()
    depth = DepthBook()
    threading.Thread(target=_depth_tail_loop, args=(depth,), daemon=True).start()
    screener = Screener(cfg, mapping, depth, origin="live")
    load_live_state(screener)
    log(f"live start: {len(screener.lines)} board lines, "
        f"{len(screener.trackers)} trackers restored")
    last_persist = 0.0
    last_board_save = 0.0
    last_tick = 0.0
    last_map_check = time.time()
    while True:
        kd = cfg.get("kill_date")
        if kd and datetime.now(timezone.utc).strftime("%Y-%m-%d") >= kd:
            log(f"kill_date {kd} reached; exiting cleanly")
            screener.close_all(time.time(), "screener_stop")
            save_live_state(screener)
            save_board_snapshot(screener)
            return 0
        grew = False
        batch_last_t = None
        for pos, rec in bq.iter_records(screener.pos):
            screener.pos = pos
            grew = True
            msg = rec.get("msg") or {}
            rt = rec.get("recv_t") or time.time()
            screener.apply_raw(msg, rt)
            batch_last_t = rt
        now = time.time()
        # tick on the data timeline: while catching up after a
        # restart the batch's last receive time governs, so surface
        # boundaries and persistence are judged in data time, not
        # wall time; at the head the two coincide.
        tick_t = batch_last_t if batch_last_t is not None else now
        if tick_t - last_tick >= 1.0:
            screener.tick(tick_t)
            last_tick = tick_t
        if grew or now - last_persist >= 10:
            save_live_state(screener)
            last_persist = now
        if now - last_board_save >= 60:
            save_board_snapshot(screener)
            mapping.persist()
            last_board_save = now
        if now - last_map_check >= 60:
            mapping.reload()
            last_map_check = now
        if not grew:
            time.sleep(1.0)


def _depth_tail_loop(depth):
    files = DepthBook.NBA_FILES + DepthBook.NFL_FILES
    while True:
        try:
            depth.tail_once(files)
        except Exception as e:  # noqa: BLE001
            log(f"depth tail error: {e}")
        time.sleep(5.0)


# ---------------------------------------------------------------- replay
def run_replay(cfg, cutoff):
    mapping = Mapping()
    depth = DepthBook()
    depth.preload(DepthBook.NBA_FILES + DepthBook.NFL_FILES, cutoff)
    screener = Screener(cfg, mapping, depth, origin="replay")
    first_t = None
    last_tick = None
    n = 0
    for pos, rec in bq.iter_records(None):
        screener.pos = pos
        rt = rec.get("recv_t")
        if rt is None or rt > cutoff:
            if rt is not None and rt > cutoff:
                break
            continue
        if first_t is None:
            first_t = rt
            last_tick = rt
        while last_tick + 1.0 <= rt:
            last_tick += 1.0
            screener.tick(last_tick)
        screener.apply_raw(rec.get("msg") or {}, rt)
        n += 1
    end_t = cutoff
    while last_tick is not None and last_tick + 1.0 <= end_t:
        last_tick += 1.0
        screener.tick(last_tick)
    screener.close_all(end_t, "replay_end")
    days = set()
    for path in glob.glob(os.path.join(OUTDIR, "episodes_*.jsonl")):
        days.add(os.path.basename(path)[:-len(".jsonl")][-10:])
    for day in days:
        try:
            ts = datetime.strptime(day, "%Y-%m-%d").replace(
                tzinfo=timezone.utc).timestamp()
            write_daily_summary(ts)
        except Exception:  # noqa: BLE001
            continue
    result = {"window": {"from": iso(first_t) if first_t else None,
                         "to": iso(end_t), "records": n},
              "diag": screener.diag}
    print(json.dumps(result, indent=1))
    log(f"replay done: {json.dumps(result)}")
    return result


def main(argv):
    cfg = load_config()
    if "--replay" in argv:
        cutoff = None
        for i, a in enumerate(argv):
            if a == "--cutoff" and i + 1 < len(argv):
                cutoff = parse_iso(argv[i + 1])
        if cutoff is None:
            cutoff = time.time()
        run_replay(cfg, cutoff)
        return 0
    return run_live(cfg)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
