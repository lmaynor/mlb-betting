"""runner -- MAK-01 Novig offset ladder PAPER runner (continuous, 90s poll).

Spec: ~/workspace/beezy/novig-offset-ladder-preregistration-DRAFT-2026-11-24.md (RATIFIED Nov 24, 2026).
PAPER ONLY: the only trading client constructed here is the Novig PAPER sandbox client
(ev.novig.setup.trading_client with NOVIG_PAPER_TRADING_* env). No production client is
constructed anywhere in this file; the corrupt live key ID is never read.

The NOV-03 maker stack is imported READ-ONLY from the MAK-03 worktree
(~/workspace/mlb-betting-mak03, env LADDER_MAK03_ROOT overrides). Nothing in that
worktree is modified. The ladder banks under its own GCS prefix (Novig/offset_ladder)
and never touches the NOV-03 bank, the singles-study workspace, the Rebounds shadow,
or the Discord bot.

Loop (every POLL_SEC=90s, inside the preregistration's 60-120s heartbeat):
  snapshots -> shock guard -> resting-quote management (fills, band, TTL, T-15m stop,
  peak windows) -> new placements (rung assignment + pricing) -> settlement sweep
  (T+2h / T+24h) -> risk breakers -> bank heartbeat.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import logging
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
MAK03_ROOT = os.environ.get("LADDER_MAK03_ROOT", os.path.expanduser("~/workspace/mlb-betting-mak03"))
sys.path.insert(0, MAK03_ROOT)

import depth_bank  # noqa: E402
import ladder  # noqa: E402
import ladder_bank as lb  # noqa: E402

from ev import maker_settlement  # noqa: E402
from ev.maker_settlement import NHLSogResolver, Outcome  # noqa: E402
from ev.novig import exec as nx  # noqa: E402
from ev.novig import maker, nba_snapshot, nhl_snapshot, setup, shadow_job  # noqa: E402
from ev.novig.client import NovigClient  # noqa: E402
from ev.novig.live_maker import LiveMakerConfig, assign_rung  # noqa: E402
from ev.novig.map import NovigLeg, event_index, map_prop_market_for_sport  # noqa: E402
from ev.novig.maker_venue import UNIT, MakerPaperVenue, _OPEN_STATUSES  # noqa: E402
from ev.props import DFS_BOOKS, norm_name  # noqa: E402
from mlb_core.odds.utils import american_to_implied_prob, devig_two_way  # noqa: E402

log = logging.getLogger("ladder_runner")
_ET = ZoneInfo("America/New_York")
LM_CFG = LiveMakerConfig()  # rung offsets (1,2,3)c, allocations 30/30/20/20, clean disp max 0.02
BOXSCORES_CSV = os.path.expanduser("~/workspace/beezy/p8-screen-cache/masters/skater_boxscores_master.csv")
MAX_BOOK_FETCHES_PER_POLL = 300
LEGS_CACHE_SEC = 600
NBA_UNCERTAIN_STATUSES = frozenset({"Questionable", "Day-To-Day", "Doubtful"})


def _iso(dt: datetime | None) -> str | None:
    return dt.astimezone(timezone.utc).isoformat() if dt else None


def _parse_iso(s) -> datetime | None:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def strip_fairs_for_stats(board: dict, stats: set) -> dict:
    """{(game_key, player_norm, stat, line): {book: de-vigged fair P(over)}} -- the
    nba_snapshot._strip_fairs construction, parameterized by stat so NBA points
    (excluded from the repo module's allowlist) gets its LONO strip for the ladder."""
    out: dict = {}
    for r in board.get("rows", []):
        if r.get("stat") not in stats or r.get("line") is None:
            continue
        fairs: dict = {}
        for b in r.get("books") or []:
            book, over, under = b.get("book"), b.get("over"), b.get("under")
            if not book or book in DFS_BOOKS or over is None or under is None:
                continue
            fair_over, _ = devig_two_way(american_to_implied_prob(over), american_to_implied_prob(under),
                                         "proportional")
            fairs[book] = float(fair_over)
        if fairs:
            out[(r["game_key"], r["player_norm"], r["stat"], float(r["line"]))] = fairs
    return out


def load_points_legs(client, now: datetime) -> dict:
    """NBA points legs via the repo's sport-parameterized mapper (map_prop_market_for_sport).
    The strict mapper deliberately leaves POINTS unmapped for the taker path; the ladder's
    stratum 3 includes NBA points, and the live catalog's plain POINTS marketType was
    verified against api.novig.com on 2026-11-29. *_PROTECTED twins stay unmapped."""
    out = {}
    try:
        events = event_index(client.list_events("NBA"), "NBA")
        for m in client.list_markets("NBA"):
            leg = map_prop_market_for_sport(m, events, "nba")
            if isinstance(leg, NovigLeg) and leg.stat == "points" and leg.start_utc > now:
                out[(leg.game_key, leg.stat, leg.player_norm, leg.strike)] = leg
    except Exception as e:  # noqa: BLE001
        log.warning("NBA points leg load failed: %r", e)
    return out


class NovigCatalogResolver:
    """Resolve a fill from the venue's own settled outcome statuses (Winner/Loser),
    the same source ev.novig.exec.grade uses. Paper market ids resolve on the paper
    client; falls back to the public client. Anything not cleanly settled stays
    UNRECONCILED with a reason -- never guessed (FMV voids included)."""

    def __init__(self, paper_client, public_client):
        self.paper = paper_client
        self.public = public_client

    def resolve(self, fill: dict) -> Outcome:
        mid = fill.get("paper_market_id")
        if not mid:
            return Outcome(None, maker_settlement.STATUS_UNRECONCILED, "novig_catalog",
                           "no paper_market_id on fill", None)
        m = None
        for client in (self.paper, self.public):
            try:
                m = client.request("GET", f"/v3/public/catalog/markets/{mid}")
                break
            except Exception:  # noqa: BLE001
                continue
        if not m:
            return Outcome(None, maker_settlement.STATUS_UNRECONCILED, "novig_catalog",
                           "market fetch failed", None)
        status = str(m.get("status") or "")
        if status != "SETTLED":
            return Outcome(None, maker_settlement.STATUS_UNRECONCILED, "novig_catalog",
                           f"venue market status {status!r}, not SETTLED", None)
        want = "Over" if str(fill.get("side")) == "yes" else "Under"
        mine = None
        for o in m.get("outcomes", []):
            if str(o.get("name", "")).split(" ")[0] == want:
                mine = str(o.get("status"))
        if mine not in ("Winner", "Loser", "WINNER", "LOSER"):
            return Outcome(None, maker_settlement.STATUS_UNRECONCILED, "novig_catalog",
                           f"outcome status {mine!r} (void/FMV or unsettled)", None)
        won = mine.lower() == "winner"
        return Outcome(1.0 if won else 0.0,
                       maker_settlement.STATUS_WIN if won else maker_settlement.STATUS_LOSS,
                       "novig_catalog", f"venue settled: {want} {mine}", None)


class LadderRunner:
    def __init__(self, once: bool = False):
        self.once = once
        env = setup.read_env()
        self.paper_client = setup.trading_client(env)
        self.public_nc = NovigClient("public-data")
        self.venue = MakerPaperVenue(self.paper_client)
        from ev.novig import shadow_bank as sb
        self.store = sb.make_store("gcs")
        self.states: dict[str, dict] = lb.load_quote_states(self.store)
        self.settlements: dict[str, dict] = lb.load_settlements(self.store)
        self.control: dict[str, dict] = lb.load_control(self.store)
        self.dirty: list[tuple[str, dict]] = []
        self.poll_seq = 0
        self.consecutive_poll_errors = 0
        self.prev_strips: dict[str, dict] = {}
        self.snap_ts: dict[str, str | None] = {}
        self.league_stale_cycles: dict[str, int] = {"NFL": 0, "NHL": 0, "NBA": 0}
        self.league_stale_killed: set[str] = set()
        self.legs_cache: dict[str, tuple[float, dict, dict]] = {}
        self._nhl_resolver: NHLSogResolver | None = None
        self._nhl_resolver_mtime: float = 0.0
        self.catalog_resolver = NovigCatalogResolver(self.paper_client, self.public_nc)
        self.fill_events: list[tuple[str, float]] = []  # (game_key, epoch) for burst detection
        # OPS-191: last raw Book fetched per market_id, so depth banking reuses
        # the runner's existing book fetches (no extra venue call).
        self._last_book: dict = {}
        self._seen_prints: set = set()  # OPS-191: tradeIds already banked this process
        # RUL-20261129 fix 4: markets whose Control quote was cancelled this poll; they are
        # re-evaluated FIRST in the same poll's placement phase (no next-poll forfeit of
        # decide()'s 300s publication window).
        self.control_cancel_marks: set[tuple] = set()
        # RUL-20261129 fix 3: fast local shock proxy -- per quoted market, Novig mid/touch
        # samples across the 90s polls: {(game_key, stat, player_norm, line): [(epoch, value)]}
        self.mid_hist: dict[tuple, list[tuple[float, float]]] = {}
        self.started_at = datetime.now(timezone.utc)
        log.info("ladder runner up: restored %d quote states, %d settlements, %d control rows",
                 len(self.states), len(self.settlements), len(self.control))

    # ------------------------------------------------------------ control (cooldowns / halts)
    def _control_set(self, key: str, **kw):
        rec = {"key": key, **kw}
        self.control[key] = rec
        self.dirty.append(("control", rec))

    def cooldown_until(self, scope: str) -> datetime | None:
        rec = self.control.get(f"cooldown:{scope}")
        return _parse_iso(rec.get("until")) if rec else None

    def set_cooldown(self, scope: str, seconds: float, reason: str, now: datetime):
        self._control_set(f"cooldown:{scope}", until=_iso(now + timedelta(seconds=seconds)),
                          reason=reason, set_at=_iso(now))

    def in_cooldown(self, scope: str, now: datetime) -> bool:
        u = self.cooldown_until(scope)
        return u is not None and now < u

    def halted(self, scope: str) -> dict | None:
        return self.control.get(f"halt:{scope}")

    def set_halt(self, scope: str, reason: str, now: datetime):
        if not self.halted(scope):
            log.error("HALT %s: %s", scope, reason)
            self._control_set(f"halt:{scope}", reason=reason, set_at=_iso(now))

    def lane_halted(self) -> bool:
        if self.halted("lane"):
            return True
        if os.environ.get("LADDER_STOP") == "1" or os.path.exists(os.path.join(_HERE, "STOP")):
            return True
        return False

    # ------------------------------------------------------------ banking
    def bank_dirty(self, now: datetime):
        if not self.dirty:
            return
        rows, self.dirty = self.dirty, []
        try:
            lb.bank_rows(self.store, rows, now=now)
        except Exception as e:  # noqa: BLE001
            log.error("bank failed (%d rows re-queued): %r", len(rows), e)
            self.dirty = rows + self.dirty

    def touch(self, state: dict):
        self.states[state["order_id"]] = state
        self.dirty.append(("quote_state", state))

    # ------------------------------------------------------------ snapshots & strips
    def load_league_data(self, now: datetime):
        """-> {league: {'ts', 'age_min', 'fresh', 'strips', 'proj_rows', 'events'}}"""
        out = {}
        # NFL
        try:
            snap = shadow_job.load_snapshot()
            if snap is None:
                raise ValueError("snapshot missing")
            age = shadow_job.snapshot_age_min(snap, now)
            strips = {}
            for ev in snap.get("events", []):
                for point in ev.get("points", []):
                    if point.get("book_fair"):
                        strips[(ev.get("game_key"), point.get("player_norm"), point.get("stat"),
                                float(point.get("point", 0.0)))] = point["book_fair"]
            out["NFL"] = {"ts": snap.get("ts"), "age_min": age, "snap": snap, "strips": strips}
        except Exception as e:  # noqa: BLE001
            log.warning("NFL snapshot load failed: %r", e)
            out["NFL"] = {"ts": None, "age_min": None, "snap": None, "strips": {}}
        # NHL
        try:
            proj, board = nhl_snapshot.read_latest()
            if proj is None:
                raise ValueError("projections missing")
            age = nhl_snapshot.snapshot_age_min(proj, now)
            out["NHL"] = {"ts": _iso(nhl_snapshot.snapshot_ts(proj)), "age_min": age,
                          "proj": proj, "strips": nhl_snapshot._strip_fairs(board)}
        except Exception as e:  # noqa: BLE001
            log.warning("NHL snapshot load failed: %r", e)
            out["NHL"] = {"ts": None, "age_min": None, "proj": None, "strips": {}}
        # NBA
        try:
            proj, board = nba_snapshot.read_latest()
            if proj is None:
                raise ValueError("projections missing")
            age = nba_snapshot.snapshot_age_min(proj, now)
            strips = nba_snapshot._strip_fairs(board)
            strips.update(strip_fairs_for_stats(board, {"points"}))
            out["NBA"] = {"ts": _iso(nba_snapshot.snapshot_ts(proj)), "age_min": age,
                          "proj": proj, "strips": strips}
        except Exception as e:  # noqa: BLE001
            log.warning("NBA snapshot load failed: %r", e)
            out["NBA"] = {"ts": None, "age_min": None, "proj": None, "strips": {}}
        for lg, d in out.items():
            d["fresh"] = d["age_min"] is not None and d["age_min"] <= ladder.FRESHNESS_GATE_MIN[lg]
        return out

    def detect_shocks(self, league: str, data: dict, now: datetime):
        """On a NEW snapshot for the league: per-market shock checks vs the previous
        snapshot; a shock cancels every resting quote in the affected game and puts
        the game on a 5-minute cooldown (preregistration section 5)."""
        ts = data.get("ts")
        if ts is None or ts == self.snap_ts.get(league):
            return
        prev = self.prev_strips.get(league)
        self.snap_ts[league] = ts
        self.prev_strips[league] = data["strips"]
        if prev is None:
            return
        shocked_games: dict[str, str] = {}
        for key, new_fairs in data["strips"].items():
            old_fairs = prev.get(key)
            if old_fairs is None:
                continue
            gk = key[0]
            if gk in shocked_games:
                continue
            reason = ladder.shock_between(old_fairs, new_fairs,
                                          nx.leave_out({"book_fair": old_fairs}),
                                          nx.leave_out({"book_fair": new_fairs}))
            if reason:
                shocked_games[gk] = reason
        for gk, reason in shocked_games.items():
            n = self.cancel_game(gk, f"SHOCK:{reason}", now)
            self.set_cooldown(f"game:{gk}", ladder.SHOCK_COOLDOWN_SEC, reason, now)
            log.warning("shock %s in %s: cancelled %d resting quotes, game cooldown 5m", reason, gk, n)

    def detect_local_shocks(self, prod_by_league: dict, now: datetime, stats: dict):
        """Fast local shock proxy (RUL-20261129 fix 3, amendment to section 5): on the
        runner's own 90-second poll, track each quoted market's Novig mid (or touch when
        only one side is posted) across polls; a move of >= 1.5pp within 5 minutes fires
        the same response as a consensus shock -- cancel the game's resting quotes and
        put the game on a 5-minute cooldown. This carries the preregistered 5-minute
        rule at its literal granularity; the cross-snapshot consensus check in
        detect_shocks keeps running with drift-scaled 3.7pp thresholds."""
        markets: dict[tuple, dict] = {}
        for st in self.states.values():
            if st.get("terminal_status") in ("RESTING", "PARTIAL"):
                key = (st.get("game_key"), st.get("stat"), st.get("player_norm"), st.get("line"))
                markets.setdefault(key, st)
        shocked_games: set[str] = set()
        for key, st in markets.items():
            leg = prod_by_league.get(st.get("league") or "", {}).get(key)
            if leg is None:
                continue
            try:
                bid_over, ask_over = self.fetch_book(leg)
            except Exception as e:  # noqa: BLE001
                log.warning("local shock book fetch failed for %s: %r", leg.market_id, e)
                continue
            self.bank_depth_for(st, leg, "poll", now)  # OPS-191 depth banking
            self.bank_market_prints_for(st, leg, now)  # OPS-191 market prints
            if bid_over is not None and ask_over is not None:
                value = (bid_over + ask_over) / 2.0
            elif bid_over is not None:
                value = bid_over
            elif ask_over is not None:
                value = ask_over
            else:
                continue
            hist = self.mid_hist.setdefault(key, [])
            hist.append((now.timestamp(), value))
            cutoff = now.timestamp() - ladder.LOCAL_SHOCK_HISTORY_SEC
            hist[:] = [(t, v) for t, v in hist if t >= cutoff]
            window_start = now.timestamp() - ladder.LOCAL_SHOCK_WINDOW_SEC
            moved = any(t >= window_start and abs(value - v) >= ladder.LOCAL_SHOCK_MOVE_PP
                        for t, v in hist[:-1])
            if moved:
                shocked_games.add(st.get("game_key"))
        for gk in shocked_games:
            n = self.cancel_game(gk, "SHOCK:LOCAL_MID_MOVE", now)
            self.set_cooldown(f"game:{gk}", ladder.SHOCK_COOLDOWN_SEC, "LOCAL_MID_MOVE", now)
            stats["cancels"] += n
            log.warning("local shock LOCAL_MID_MOVE in %s: cancelled %d resting quotes, "
                        "game cooldown 5m", gk, n)

    # ------------------------------------------------------------ legs
    def load_legs(self, league: str, now: datetime):
        cached = self.legs_cache.get(league)
        if cached and (now.timestamp() - cached[0]) < LEGS_CACHE_SEC:
            return cached[1], cached[2]
        prod = nx.load_novig_legs(self.public_nc, now, league)
        paper = nx.load_novig_legs(self.paper_client, now, league)
        if league == "NBA":
            prod.update(load_points_legs(self.public_nc, now))
            paper.update(load_points_legs(self.paper_client, now))
        self.legs_cache[league] = (now.timestamp(), prod, paper)
        return prod, paper

    # ------------------------------------------------------------ book fetch
    def fetch_book(self, leg) -> tuple[float | None, float | None]:
        kb = self.public_nc.get_book(leg.market_id, depth=10)
        self._last_book[leg.market_id] = kb  # OPS-191: stash for depth banking
        bid_over_raw = kb.best_bid(leg.over_id)
        bid_under_raw = kb.best_bid(leg.under_id)
        bid_over = float(bid_over_raw) if bid_over_raw is not None else None
        ask_over = (1.0 - float(bid_under_raw)) if bid_under_raw is not None else None
        return bid_over, ask_over

    def bank_depth_for(self, state: dict, leg, phase: str, now: datetime):
        """OPS-191: bank a book_depth row for this quote from the Book stashed
        by fetch_book for the same market (no extra venue call). Banking only;
        never affects quoting, guards, or placement."""
        kb = self._last_book.get(leg.market_id)
        if kb is None:
            return
        try:
            row = depth_bank.build_depth_row(
                order_id=state["order_id"], rung=state.get("rung"), side=state.get("side"),
                quote_price=state.get("quote_price"), book=kb,
                over_id=leg.over_id, under_id=leg.under_id, poll_ts=now, phase=phase)
            self.dirty.append(("book_depth", row))
        except Exception as e:  # noqa: BLE001
            log.warning("depth banking failed for %s: %r", state.get("order_id"), e)

    def bank_market_prints_for(self, state: dict, leg, now: datetime):
        """OPS-191: bank new public trade prints for this quote's market
        (GET /v3/public/catalog/markets/{id}/trades). Banking only; each
        tradeId is banked once per process (loader dedupes across restarts)."""
        try:
            resp = self.public_nc.request(
                "GET", f"/v3/public/catalog/markets/{leg.market_id}/trades", {"limit": 50})
            items = [t for t in (resp or {}).get("items", [])
                     if t.get("tradeId") and t["tradeId"] not in self._seen_prints]
            if not items:
                return
            our_id = leg.under_id if state.get("side") == "no" else leg.over_id
            for prow in depth_bank.build_market_print_rows(
                    order_id=state["order_id"], rung=state.get("rung"),
                    market_id=leg.market_id, our_outcome_id=our_id,
                    trades=items, detected_ts=now):
                self.dirty.append(("trade_print", prow))
            self._seen_prints.update(t["tradeId"] for t in items)
        except Exception as e:  # noqa: BLE001
            log.warning("market print banking failed for %s: %r", state.get("order_id"), e)

    # ------------------------------------------------------------ candidate assembly
    def assemble(self, league: str, data: dict, prod_legs: dict, now: datetime) -> list[dict]:
        cands: list[dict] = []
        if not data["fresh"]:
            return cands
        age_sec = float(data["age_min"]) * 60.0
        stats = ladder.LADDER_STATS[league]
        if league == "NFL":
            for ev in data["snap"].get("events", []):
                gk = ev.get("game_key")
                if not gk or not ev.get("commence"):
                    continue
                comm = _parse_iso(ev["commence"])
                if comm is None:
                    continue
                mins = (comm - now).total_seconds() / 60.0
                if mins < ladder.T_STOP_MIN or mins > ladder.T_START_MIN:
                    continue
                for point in ev.get("points", []):
                    stat = point.get("stat")
                    if stat not in stats:
                        continue
                    lo = nx.leave_out(point)
                    if lo is None or int(lo["n_books"]) < ladder.MIN_LONO_BOOKS:
                        continue
                    line = float(point.get("point", 0.0))
                    leg = prod_legs.get((gk, stat, point.get("player_norm"), line))
                    if leg is None:
                        continue
                    cands.append({"league": league, "stat": stat, "game_key": gk,
                                  "player_norm": point.get("player_norm"), "player": leg.player,
                                  "line": line, "leg": leg, "p_cons": float(lo["p_over"]),
                                  "p_model": float(lo["p_over"]), "n_books": int(lo["n_books"]),
                                  "disp": float(lo["disp"]), "book_fair": point.get("book_fair", {}),
                                  "commence": comm, "mins": mins, "snapshot_age_sec": age_sec,
                                  "snapshot_ts": data["ts"], "injury_flags": {}})
            return cands
        # NHL / NBA from projections rows
        proj = data["proj"]
        inj = self.nba_injury_flags(now) if league == "NBA" else {}
        for row in proj.get("rows", []):
            stat = row.get("stat")
            if stat not in stats:
                continue
            if not row.get("has_line") or row.get("line") is None or row.get("p_over_model") is None:
                continue
            if not row.get("commence"):
                continue
            comm = _parse_iso(row["commence"])
            if comm is None:
                continue
            mins = (comm - now).total_seconds() / 60.0
            if mins < ladder.T_STOP_MIN or mins > ladder.T_START_MIN:
                continue
            gk, p_norm, line = row.get("game_key"), row.get("player_norm"), float(row["line"])
            fairs = data["strips"].get((gk, p_norm, stat, line), {})
            lo = nx.leave_out({"book_fair": fairs})
            if lo is None or int(lo["n_books"]) < ladder.MIN_LONO_BOOKS:
                continue
            leg = prod_legs.get((gk, stat, p_norm, line))
            if leg is None:
                continue
            flags = {}
            if league == "NBA":
                teams_part = gk.split(":")[-1] if ":" in gk else ""
                away, _, home = teams_part.partition("@")
                if inj.get("fresh"):
                    flags = {"injury_reports_clean": True,
                             "game_unresolved_q": bool(inj["by_team"].get(away) or inj["by_team"].get(home)),
                             "news_surcharge": bool(inj["by_team"].get(row.get("team")))}
                else:
                    flags = {"injury_reports_clean": False, "game_unresolved_q": True,
                             "news_surcharge": False}
            cands.append({"league": league, "stat": stat, "game_key": gk, "player_norm": p_norm,
                          "player": leg.player, "line": line, "leg": leg,
                          "p_cons": float(lo["p_over"]), "p_model": float(row["p_over_model"]),
                          "n_books": int(lo["n_books"]), "disp": float(lo["disp"]),
                          "book_fair": fairs, "commence": comm, "mins": mins,
                          "snapshot_age_sec": age_sec, "snapshot_ts": data["ts"],
                          "injury_flags": flags})
        return cands

    def nba_injury_flags(self, now: datetime) -> dict:
        """NBA injury report (ESPN pointer in GCS), NOV-03 assemble_nba semantics:
        fresh <= 90 min; uncertain = Questionable / Day-To-Day / Doubtful."""
        cached = getattr(self, "_inj_cache", None)
        if cached and (now.timestamp() - cached[0]) < 300:
            return cached[1]
        out = {"fresh": False, "by_team": {}}
        try:
            from mlb_core import storage
            ptr = json.loads(storage.read_bytes("NBA/injuries/espn/latest.json"))
            checked = _parse_iso(ptr.get("checked_at"))
            if checked and (now - checked).total_seconds() / 60.0 <= 90.0:
                csv_bytes = storage.read_bytes(ptr.get("key"))
                by_team: dict[str, list[str]] = {}
                reader = csv.DictReader(io.StringIO(csv_bytes.decode("utf-8")))
                for r in reader:
                    if r.get("status") in NBA_UNCERTAIN_STATUSES:
                        team, pn = r.get("team_abbrev"), norm_name(r.get("player") or "")
                        if team and pn:
                            by_team.setdefault(team, []).append(pn)
                out = {"fresh": True, "by_team": by_team}
        except Exception as e:  # noqa: BLE001
            log.warning("NBA injury load failed: %r", e)
        self._inj_cache = (now.timestamp(), out)
        return out

    # ------------------------------------------------------------ cancels / exposure
    def cancel_state(self, state: dict, reason: str, now: datetime):
        if state.get("terminal_status") not in ("RESTING", "PARTIAL"):
            return
        try:
            self.venue.cancel(state["order_id"])
        except Exception as e:  # noqa: BLE001
            log.warning("cancel failed for %s: %r", state["order_id"], e)
        state["terminal_status"] = "CANCELLED" if (state.get("fill_qty_units") or 0) <= 0 else "PARTIAL"
        state["cancel_reason"] = reason
        state["t_end"] = _iso(now)
        if state.get("rung") == "control":
            # RUL-20261129 fix 4: mark for same-poll repost re-evaluation.
            self.control_cancel_marks.add((state.get("game_key"), state.get("stat"),
                                           state.get("player_norm"), state.get("line")))
        self.touch(state)
        log.info("cancelled %s (%s %s %s) reason=%s", state["order_id"], state.get("league"),
                 state.get("stat"), state.get("player_norm"), reason)

    def cancel_game(self, game_key: str, reason: str, now: datetime) -> int:
        n = 0
        for st in list(self.states.values()):
            if st.get("game_key") == game_key and st.get("terminal_status") in ("RESTING", "PARTIAL"):
                self.cancel_state(st, reason, now)
                n += 1
        return n

    def cancel_league(self, league: str, reason: str, now: datetime) -> int:
        n = 0
        for st in list(self.states.values()):
            if st.get("league") == league and st.get("terminal_status") in ("RESTING", "PARTIAL"):
                self.cancel_state(st, reason, now)
                n += 1
        return n

    def cancel_all(self, reason: str, now: datetime) -> int:
        n = 0
        for st in list(self.states.values()):
            if st.get("terminal_status") in ("RESTING", "PARTIAL"):
                self.cancel_state(st, reason, now)
                n += 1
        return n

    def market_resting(self, game_key: str, stat: str, player_norm: str, line: float) -> bool:
        for st in self.states.values():
            if (st.get("game_key") == game_key and st.get("stat") == stat
                    and st.get("player_norm") == player_norm and st.get("line") == line
                    and st.get("terminal_status") in ("RESTING", "PARTIAL")):
                return True
        return False

    def exposure(self, state: dict) -> float:
        """Committed USD of one quote state: full cost while unsettled, 0 once settled."""
        if state.get("settlement_status") in (maker_settlement.STATUS_WIN, maker_settlement.STATUS_LOSS,
                                              maker_settlement.STATUS_VOID):
            return 0.0
        if state.get("terminal_status") in ("CANCELLED", "EXPIRED") and not (state.get("fill_qty_units") or 0):
            return 0.0
        return float(state.get("contracts_units") or 0) * float(state.get("quote_price") or 0)

    def caps_ok(self, cand: dict, cost: float) -> bool:
        mkt = sum(self.exposure(st) for st in self.states.values()
                  if st.get("game_key") == cand["game_key"] and st.get("stat") == cand["stat"]
                  and st.get("player_norm") == cand["player_norm"] and st.get("line") == cand["line"])
        if mkt + cost > ladder.PER_MARKET_NET_CAP_USD + 1e-9:
            return False
        game = sum(self.exposure(st) for st in self.states.values() if st.get("game_key") == cand["game_key"])
        return game + cost <= ladder.PER_GAME_NET_CAP_USD + 1e-9

    def cons_side_now(self, state: dict, data_by_league: dict) -> float | None:
        d = data_by_league.get(state.get("league") or "")
        if not d or not d.get("fresh"):
            return None
        fairs = d["strips"].get((state["game_key"], state["player_norm"], state["stat"], state["line"]))
        lo = nx.leave_out({"book_fair": fairs}) if fairs else None
        if lo is None:
            return None
        p_over = float(lo["p_over"])
        return p_over if state.get("side") == "yes" else 1.0 - p_over

    # ------------------------------------------------------------ resting management
    def manage_resting(self, data: dict, prod_by_league: dict, now: datetime, stats: dict):
        burst_games: dict[str, int] = {}
        for state in list(self.states.values()):
            if state.get("terminal_status") not in ("RESTING", "PARTIAL"):
                continue
            oid = state["order_id"]
            # --- fills sync (reconcile-don't-resend venue is the source of truth)
            try:
                fills = self.venue.fills_for(state["client_id"])
            except Exception as e:  # noqa: BLE001
                log.warning("fills_for failed for %s: %r", oid, e)
                fills = []
            if fills:
                total_qty = sum(int(f.get("qty", 0)) for f in fills)
                filled_units = total_qty / UNIT
                prev = float(state.get("fill_qty_units") or 0.0)
                if filled_units > prev + 1e-9:
                    # OPS-191: bank each venue fill as a trade print before the
                    # aggregate below discards the individuals (banking only).
                    for prow in depth_bank.build_print_rows(
                            order_id=oid, client_id=state.get("client_id"),
                            rung=state.get("rung"), fills=fills, detected_ts=now):
                        self.dirty.append(("trade_print", prow))
                    total_cost = sum(float(f.get("cost", 0.0)) for f in fills if f.get("cost") is not None)
                    state["fill_qty_units"] = filled_units
                    state["p_fill"] = round(total_cost / filled_units, 6) if filled_units > 0 else state.get("p_fill")
                    if state.get("t_fill") is None:
                        state["t_fill"] = _iso(now)
                        state["p_cons_at_fill"] = self.cons_side_now(state, data)
                        # RUL-20261129 fix 5: consensus snapshot age at fill.
                        lg_age = (data.get(state.get("league") or "") or {}).get("age_min")
                        state["snapshot_age_sec_at_fill"] = \
                            round(float(lg_age) * 60.0, 1) if lg_age is not None else None
                    self.fill_events.append((state["game_key"], now.timestamp()))
                    burst_games[state["game_key"]] = burst_games.get(state["game_key"], 0) + 1
                    stats["fills_detected"] += 1
                    log.info("FILL %s %s %s %s: %.2f units @ %s (rung %s)", oid, state.get("league"),
                             state.get("stat"), state.get("player_norm"), filled_units,
                             state.get("p_fill"), state.get("rung"))
                    if filled_units >= float(state.get("contracts_units") or 0) - 1e-9:
                        state["terminal_status"] = "FILLED"
                        state["t_end"] = _iso(now)
                    elif state["terminal_status"] == "RESTING":
                        state["terminal_status"] = "PARTIAL"
                    self.touch(state)
            # --- venue order status
            if state["terminal_status"] in ("RESTING", "PARTIAL"):
                try:
                    od = self.venue.get_order(oid)
                    vstatus = str((od or {}).get("status") or "").upper()
                except Exception as e:  # noqa: BLE001
                    log.warning("get_order failed for %s: %r", oid, e)
                    vstatus = ""
                if vstatus and vstatus not in _OPEN_STATUSES:
                    state["terminal_status"] = {"CANCELLED": "CANCELLED", "CANCELED": "CANCELLED",
                                                "EXPIRED": "EXPIRED", "FILLED": "FILLED"}.get(vstatus, vstatus)
                    state["t_end"] = _iso(now)
                    if state["terminal_status"] not in ("FILLED",):
                        state["cancel_reason"] = state.get("cancel_reason") or f"VENUE_{vstatus}"
                    self.touch(state)
            if state["terminal_status"] not in ("RESTING", "PARTIAL"):
                continue
            # --- marks (filled quotes only)
            if (state.get("fill_qty_units") or 0) > 0:
                t_fill = _parse_iso(state.get("t_fill"))
                cons = self.cons_side_now(state, data)
                if cons is not None and t_fill is not None:
                    age_fill = (now - t_fill).total_seconds()
                    if state.get("p_cons_fill_plus_5m") is None and age_fill >= 300:
                        state["p_cons_fill_plus_5m"] = cons
                        self.touch(state)
                    if state.get("p_cons_fill_plus_30m") is None and age_fill >= 1800:
                        state["p_cons_fill_plus_30m"] = cons
                        self.touch(state)
            # --- close capture at the T-15m boundary
            comm = _parse_iso(state.get("commence"))
            mins = (comm - now).total_seconds() / 60.0 if comm else None
            if mins is not None and mins <= ladder.T_STOP_MIN and state.get("p_cons_close") is None:
                cons = self.cons_side_now(state, data)
                if cons is not None:
                    state["p_cons_close"] = cons
                leg = prod_by_league.get(state.get("league") or "", {}).get(
                    (state["game_key"], state["stat"], state["player_norm"], state["line"]))
                if leg is not None:
                    try:
                        bid_over, ask_over = self.fetch_book(leg)
                        _, bid_s, ask_s = ladder.side_view(state["p_cons_over_at_post"] or 0.5,
                                                           bid_over, ask_over, state["side"])
                        if bid_s is not None and ask_s is not None:
                            state["p_novig_close"] = round((bid_s + ask_s) / 2.0, 6)
                    except Exception as e:  # noqa: BLE001
                        log.warning("close book fetch failed for %s: %r", oid, e)
                self.touch(state)
            # --- section 5 guards
            if mins is not None and mins <= ladder.T_STOP_MIN:
                self.cancel_state(state, "T_MINUS_15M_HARD_STOP", now)
                stats["cancels"] += 1
                continue
            t_post = _parse_iso(state.get("t_post"))
            if t_post and (now - t_post).total_seconds() >= ladder.MAX_QUOTE_AGE_SEC:
                self.cancel_state(state, "TTL_60M", now)
                stats["cancels"] += 1
                continue
            cons = self.cons_side_now(state, data)
            if cons is not None and state.get("p_cons_at_post") is not None:
                anchor = float(state["p_cons_at_post"])
                if cons < anchor - ladder.band_pp(state.get("rung") or ""):
                    self.cancel_state(state, "CONS_BAND_ADVERSE", now)
                    stats["cancels"] += 1
                    continue
                if cons > anchor + ladder.FAVORABLE_MOVE_PP:
                    self.cancel_state(state, "CONS_BAND_FAVORABLE", now)
                    stats["cancels"] += 1
                    continue
            if mins is not None and ladder.in_peak_window(state.get("league") or "", mins):
                rung = state.get("rung")
                if rung == "rung_1c":
                    d = data.get(state.get("league") or "", {})
                    fairs = d.get("strips", {}).get((state["game_key"], state["player_norm"],
                                                     state["stat"], state["line"]))
                    lo = nx.leave_out({"book_fair": fairs}) if fairs else None
                    if lo is None or float(lo["disp"]) > ladder.PEAK_1C_DISP_MAX:
                        self.cancel_state(state, "PEAK_WINDOW_1C_PAUSE", now)
                        stats["cancels"] += 1
                        continue
                elif rung == "rung_2c" and (state.get("offset_c") or 0) < 3.0:
                    self.cancel_state(state, "PEAK_WINDOW_2C_WIDEN", now)
                    stats["cancels"] += 1
                    continue
        # --- fill burst breaker (section 7)
        cutoff = now.timestamp() - ladder.BURST_WINDOW_SEC
        self.fill_events = [(g, t) for g, t in self.fill_events if t >= cutoff - 3600]
        for gk, n in burst_games.items():
            recent = sum(1 for g, t in self.fill_events if g == gk and t >= cutoff)
            if recent >= ladder.BURST_FILLS:
                c = self.cancel_game(gk, "FILL_BURST", now)
                self.set_cooldown(f"game:{gk}", ladder.BURST_COOLDOWN_SEC, "FILL_BURST", now)
                log.warning("fill burst in %s: cancelled %d, game cooldown 10m", gk, c)
                stats["cancels"] += c

    # ------------------------------------------------------------ placement
    def place_candidates(self, cands: list[dict], now: datetime, stats: dict):
        fetches = 0
        # RUL-20261129 fix 4: markets whose Control quote was cancelled earlier in THIS
        # poll are re-evaluated first, inside the same poll, so the repost evaluation
        # cannot be crowded out by the per-poll fetch cap or pushed past decide()'s
        # 300-second publication window by the 90s poll lag.
        marks = self.control_cancel_marks

        def _sort_key(c: dict):
            key = (c["game_key"], c["stat"], c["player_norm"], c["line"])
            return (0 if key in marks else 1, c["mins"])

        for cand in sorted(cands, key=_sort_key):
            if fetches >= MAX_BOOK_FETCHES_PER_POLL:
                break
            if self.market_resting(cand["game_key"], cand["stat"], cand["player_norm"], cand["line"]):
                continue
            if self.in_cooldown(f"game:{cand['game_key']}", now):
                continue
            rung = assign_rung(cand["game_key"], cand["league"], cand["stat"], LM_CFG)
            fam = f"{cand['league']}:{cand['stat']}"
            if self.halted(f"rung:{rung}") or self.halted(f"family:{fam}"):
                continue
            try:
                bid_over, ask_over = self.fetch_book(cand["leg"])
                fetches += 1
                time.sleep(0.05)
            except Exception as e:  # noqa: BLE001
                log.warning("book fetch failed for %s: %r", cand["leg"].market_id, e)
                continue
            if bid_over is None or ask_over is None:
                continue
            spread = ask_over - bid_over
            stratum = ladder.stratum_for(cand["league"], cand["stat"], spread)
            if stratum is None:
                continue
            cand = dict(cand, bid_over=bid_over, ask_over=ask_over, spread=spread, stratum=stratum)
            if rung == "control":
                placed = self._place_control(cand, now, stats)
            else:
                placed = self._place_clean(cand, rung, now, stats)
            if placed:
                stats["placed"] += 1

    def _place_clean(self, cand: dict, rung: str, now: datetime, stats: dict) -> bool:
        if cand["disp"] > ladder.CLEAN_DISP_MAX:
            return False
        eff_off, pause = ladder.effective_offset_c(rung, cand["league"], cand["mins"], cand["disp"])
        if eff_off is None:
            return False

        def bid_for_side(side, p_side, bid_side, ask_side):
            # RUL-20261129 fix 1: literal fixed offset via ladder.clean_price -- no
            # best_bid + 1c cap, no inside-book gate; only the post-only ceiling.
            bid = ladder.clean_price(p_side, eff_off / 100.0, ask_side)
            return bid, "" if bid is not None else "NO_PRICE"

        # RUL-20261129 fix 2: deterministic 50/50 hash tie-break key.
        tie_key = (f"{cand['game_key']}|{cand['league']}|{cand['stat']}|"
                   f"{cand['leg'].market_id}")
        side, bid, _reason = ladder.pick_clean_side(cand["p_cons"], cand["bid_over"], cand["ask_over"],
                                                    bid_for_side, tie_key=tie_key)
        if side is None or bid is None:
            return False
        contracts = maker.quote_contracts(bid, ladder.QUOTE_LIABILITY_USD)
        if contracts <= 0:
            return False
        return self._submit(cand, rung, side, bid, contracts, eff_off, now,
                            extra={"p_blend_at_post": None, "fair_floor": None, "delta": None})

    def _place_control(self, cand: dict, now: datetime, stats: dict) -> bool:
        # RUL-20261129 fix 5: count Control repost evaluations dropped because
        # decide()'s 300-second publication window had already closed (decide()
        # abstains on snapshot_age_sec > 300; the evaluation still runs its course).
        key = (cand["game_key"], cand["stat"], cand["player_norm"], cand["line"])
        if key in self.control_cancel_marks and float(cand["snapshot_age_sec"]) > 300.0:
            stats["control_repost_dropped_300s"] += 1
            log.info("control repost evaluation dropped (300s window closed) for %s %s %s",
                     cand["game_key"], cand["stat"], cand["player_norm"])
        flags = cand.get("injury_flags") or {}
        mc = maker.MakerCandidate(
            league=cand["league"], stat=cand["stat"], game_key=cand["game_key"],
            player_norm=cand["player_norm"], line=cand["line"], is_alt=False,
            p_cons=cand["p_cons"], p_model=cand["p_model"], n_books=cand["n_books"],
            disp=cand["disp"], novig_bid_over=cand["bid_over"], novig_ask_over=cand["ask_over"],
            mins_to_start=cand["mins"], snapshot_age_sec=cand["snapshot_age_sec"],
            news_surcharge=bool(flags.get("news_surcharge", False)),
            game_unresolved_q=bool(flags.get("game_unresolved_q", False)),
            injury_reports_clean=bool(flags.get("injury_reports_clean", True)),
            goalie_confirmed=True)
        decision = maker.decide(mc)
        if decision.mode == "TAKER":
            stats["control_taker_signals"] += 1
            return False
        if decision.mode != "MAKER_PAPER" or decision.bid_price is None or decision.side is None:
            return False
        bid = float(decision.bid_price)
        contracts = maker.quote_contracts(bid, ladder.QUOTE_LIABILITY_USD)
        if contracts <= 0:
            return False
        cfg = maker.STAT_CFG.get((cand["league"], cand["stat"]))
        blend = maker.p_blend(mc.p_cons, mc.p_model, cfg.c_stat) if cfg else None
        return self._submit(cand, "control", decision.side, bid, contracts,
                            (decision.delta or 0.0) * 100.0, now,
                            extra={"p_blend_at_post": blend, "fair_floor": decision.fair_floor,
                                   "delta": decision.delta})

    def _submit(self, cand: dict, rung: str, side: str, bid: float, contracts: int,
                offset_c: float, now: datetime, extra: dict) -> bool:
        cost = round(contracts * bid, 6)
        if not self.caps_ok(cand, cost):
            return False
        game_day = cand["commence"].astimezone(_ET).date().isoformat()
        gen = sum(1 for st in self.states.values()
                  if st.get("game_key") == cand["game_key"] and st.get("stat") == cand["stat"]
                  and st.get("player_norm") == cand["player_norm"] and st.get("line") == cand["line"]
                  and st.get("side") == side)
        intent_id = (f"ladder|{game_day}|{cand['game_key']}|{cand['stat']}|{cand['player_norm']}|"
                     f"{cand['line']}|{side}|{rung}|g{gen}")
        ack = self.venue.place_resting(cand["leg"], intent_id=intent_id, side=side,
                                       price=bid, contracts_units=contracts)
        status = str((ack or {}).get("status") or "ERROR")
        p_side, bid_side, ask_side = ladder.side_view(cand["p_cons"], cand["bid_over"], cand["ask_over"], side)
        base = {"client_id": (ack or {}).get("client_id"), "intent_id": intent_id,
                "game_key": cand["game_key"], "game_day": game_day, "league": cand["league"],
                "sport": cand["league"].lower(), "stat": cand["stat"],
                "player_norm": cand["player_norm"], "player": cand["player"], "line": cand["line"],
                "side": side, "rung": rung, "stratum": cand["stratum"],
                "cluster_key": ladder.cluster_key(cand["game_key"], cand["league"], cand["stat"]),
                "offset_c": offset_c,
                # RUL-20261129 fix 5: realized offset (consensus - posted price) and the
                # consensus snapshot age at quote creation, for the Dec 4 checkpoint.
                "realized_offset_c": round((p_side - bid) * 100.0, 4),
                "snapshot_age_sec_at_post": cand.get("snapshot_age_sec"),
                "t_post": _iso(now), "quote_price": bid,
                "contracts_units": contracts, "qty": (ack or {}).get("qty"),
                "novig_bid_at_post": bid_side, "novig_ask_at_post": ask_side,
                "novig_spread_at_post": cand["spread"], "p_cons_at_post": p_side,
                "p_cons_over_at_post": cand["p_cons"], "disp_at_post": cand["disp"],
                "n_books_at_post": cand["n_books"], "snapshot_ts_at_post": cand["snapshot_ts"],
                "commence": _iso(cand["commence"]),
                "sharp_at_post": {b: (float(cand["book_fair"][b]) if side == "yes"
                                      else 1.0 - float(cand["book_fair"][b]))
                                  for b in maker.SHARP_BOOKS if b in cand.get("book_fair", {})},
                "paper_market_id": (ack or {}).get("paper_market_id"), **extra}
        if status == "OPEN" and (ack or {}).get("order_id"):
            state = lb.new_quote_state(order_id=str(ack["order_id"]), terminal_status="RESTING", **base)
            self.touch(state)
            self.bank_depth_for(state, cand["leg"], "post", now)  # OPS-191: depth at post
            log.info("POSTED %s %s %s %s %s @ %.3f x%d (rung %s, stratum %s, cost $%.2f)",
                     state["order_id"], cand["league"], cand["stat"], cand["player_norm"],
                     side, bid, contracts, rung, cand["stratum"], cost)
            return True
        if status == "UNKNOWN":
            state = lb.new_quote_state(order_id=f"unknown:{(ack or {}).get('client_id')}",
                                       terminal_status="UNKNOWN", t_end=_iso(now),
                                       cancel_reason=f"PLACE_UNKNOWN: {(ack or {}).get('error')}", **base)
            self.touch(state)
            log.error("placement UNKNOWN for %s: %s", intent_id, (ack or {}).get("error"))
            return False
        log.info("placement skipped status=%s market=%s err=%s", status, cand["leg"].market_id,
                 (ack or {}).get("error"))
        return False

    # ------------------------------------------------------------ settlement sweep
    def _nhl_sog_resolver(self) -> NHLSogResolver | None:
        try:
            mtime = os.path.getmtime(BOXSCORES_CSV)
        except OSError:
            return None
        if self._nhl_resolver is None or mtime != self._nhl_resolver_mtime:
            try:
                self._nhl_resolver = NHLSogResolver(BOXSCORES_CSV)
                self._nhl_resolver_mtime = mtime
            except Exception as e:  # noqa: BLE001
                log.warning("NHLSogResolver load failed: %r", e)
                return None
        return self._nhl_resolver

    def settlement_sweep(self, now: datetime, stats: dict):
        settled_statuses = (maker_settlement.STATUS_WIN, maker_settlement.STATUS_LOSS,
                            maker_settlement.STATUS_VOID)
        for state in list(self.states.values()):
            if (state.get("fill_qty_units") or 0) <= 0:
                continue
            if state.get("terminal_status") not in ("FILLED", "PARTIAL", "CANCELLED", "EXPIRED"):
                continue
            comm = _parse_iso(state.get("commence"))
            if comm is None or (now - comm).total_seconds() < ladder.SETTLE_FIRST_PASS_H * 3600:
                continue
            oid = state["order_id"]
            existing = self.settlements.get(oid)
            if existing and existing.get("settlement_status") in settled_statuses:
                if state.get("settlement_status") != existing.get("settlement_status"):
                    state["settlement_status"] = existing.get("settlement_status")
                    self.touch(state)
                continue
            passes = int(state.get("settlement_passes") or 0)
            if passes >= 1 and (now - comm).total_seconds() < ladder.SETTLE_SECOND_PASS_H * 3600:
                continue
            if passes >= 2:
                continue
            fill = {"order_id": oid, "sport": state.get("sport"), "stat": state.get("stat"),
                    "player": state.get("player"), "player_norm": state.get("player_norm"),
                    "game_day": state.get("game_day"), "line": state.get("line"),
                    "side": state.get("side"), "p_fill": state.get("p_fill"),
                    "fill_qty_units": state.get("fill_qty_units"),
                    "p_cons_at_post": state.get("p_cons_at_post"),
                    "p_cons_at_fill": state.get("p_cons_at_fill"),
                    "p_cons_close": state.get("p_cons_close"),
                    "paper_market_id": state.get("paper_market_id"),
                    "window_type": "PREGAME"}
            outcome = None
            if state.get("league") == "NHL" and state.get("stat") == "sog":
                res = self._nhl_sog_resolver()
                if res is not None:
                    outcome = res.resolve(fill)
            if outcome is None or outcome.status == maker_settlement.STATUS_UNRECONCILED:
                cat = self.catalog_resolver.resolve(fill)
                if outcome is None or cat.status != maker_settlement.STATUS_UNRECONCILED:
                    outcome = cat
            resolver = maker_settlement.DictResolver({oid: outcome}) if outcome is not None else None
            rec = maker_settlement.settle_fill(fill, resolver=resolver, venue="novig",
                                               lane_id="MAK-01", rung_id=state.get("rung"),
                                               mode="PAPER")
            self.settlements[oid] = rec
            self.dirty.append(("settlement", rec))
            state["settlement_status"] = rec.get("settlement_status")
            state["settlement_passes"] = passes + 1
            self.touch(state)
            stats["settlements_written"] += 1
            log.info("settlement pass %d for %s: %s", passes + 1, oid, rec.get("settlement_status"))

    # ------------------------------------------------------------ risk breakers (section 7)
    def evaluate_breakers(self, now: datetime):
        # UNKNOWN share
        total = len(self.states)
        n_unknown = sum(1 for st in self.states.values() if st.get("terminal_status") == "UNKNOWN")
        if total >= ladder.UNKNOWN_HALT_MIN_N and n_unknown / max(total, 1) > ladder.UNKNOWN_HALT_RATE:
            self.set_halt("lane", f"UNKNOWN rate {n_unknown}/{total} > 2%", now)
        # rolling drift / NCM per rung and per family, over settlement records in bank order
        recs = list(self.settlements.values())
        scopes: dict[str, list[dict]] = {}
        for rec in recs:
            st = self.states.get(rec.get("order_id") or "", {})
            rung = rec.get("rung_id") or st.get("rung")
            fam = f"{(st.get('league') or '').upper()}:{(st.get('stat') or '')}"
            if rung:
                scopes.setdefault(f"rung:{rung}", []).append(rec)
            if fam != ":":
                scopes.setdefault(f"family:{fam}", []).append(rec)
        for scope, srecs in scopes.items():
            drifts = [float(r["pickoff_drift_pp"]) for r in srecs if r.get("pickoff_drift_pp") is not None]
            if len(drifts) >= ladder.DRIFT_BREAKER_N:
                window = drifts[-ladder.DRIFT_BREAKER_N:]
                if sum(window) / len(window) > ladder.DRIFT_BREAKER_PP:
                    self.set_halt(scope, f"rolling {ladder.DRIFT_BREAKER_N}-fill mean drift "
                                         f"{sum(window) / len(window):+.2f}pp > +1.50pp", now)
            ncms = []
            for r in srecs:
                if r.get("net_closing_markout_usd") is not None and r.get("consensus_close") is not None \
                        and float(r.get("filled_contracts") or 0) > 0:
                    ncms.append(float(r["net_closing_markout_usd"]) / float(r["filled_contracts"]) * 100.0)
            if len(ncms) >= ladder.NCM_BREAKER_N:
                window = ncms[-ladder.NCM_BREAKER_N:]
                if sum(window) / len(window) < 0:
                    self.set_halt(scope, f"rolling {ladder.NCM_BREAKER_N}-fill NCM "
                                         f"{sum(window) / len(window):+.3f}c < 0", now)
        if self.lane_halted() and not getattr(self, "_lane_halt_applied", False):
            n = self.cancel_all("LANE_HALT", now)
            self._lane_halt_applied = True
            log.error("lane halt applied: cancelled %d resting quotes", n)
        if not self.lane_halted():
            self._lane_halt_applied = False

    # ------------------------------------------------------------ poll
    def poll(self):
        now = datetime.now(timezone.utc)
        self.poll_seq += 1
        stats = {"placed": 0, "cancels": 0, "fills_detected": 0, "settlements_written": 0,
                 "control_taker_signals": 0, "candidates": 0, "control_repost_dropped_300s": 0}
        data = self.load_league_data(now)
        for lg in ("NFL", "NHL", "NBA"):
            self.detect_shocks(lg, data[lg], now)
            age = data[lg]["age_min"]
            if age is None:
                self.league_stale_cycles[lg] += 1
            else:
                self.league_stale_cycles[lg] = 0
            kill = (age is None and self.league_stale_cycles[lg] >= ladder.STALE_CYCLES_KILL) or \
                   (age is not None and age > ladder.STALE_KILL_AGE_MIN)
            if kill and lg not in self.league_stale_killed:
                n = self.cancel_league(lg, "FEED_STALE_KILL", now)
                self.league_stale_killed.add(lg)
                log.error("feed stale kill %s: cancelled %d resting quotes", lg, n)
            if age is not None and age <= ladder.STALE_KILL_AGE_MIN:
                self.league_stale_killed.discard(lg)
        prod_by_league, all_paper = {}, {}
        for lg in ("NFL", "NHL", "NBA"):
            prod, paper = self.load_legs(lg, now)
            prod_by_league[lg] = prod
            all_paper.update(paper)
        self.venue.set_legs(all_paper)
        self.detect_local_shocks(prod_by_league, now, stats)
        self.manage_resting(data, prod_by_league, now, stats)
        self.evaluate_breakers(now)
        if not self.lane_halted():
            for lg in ("NHL", "NBA", "NFL"):
                cands = self.assemble(lg, data[lg], prod_by_league[lg], now)
                stats["candidates"] += len(cands)
                self.place_candidates(cands, now, stats)
        # RUL-20261129 fix 4: repost marks are per-poll; they have had their same-poll
        # re-evaluation (or the lane was halted, in which case no repost is wanted).
        self.control_cancel_marks.clear()
        self.settlement_sweep(now, stats)
        resting = sum(1 for st in self.states.values() if st.get("terminal_status") in ("RESTING", "PARTIAL"))
        filled = sum(1 for st in self.states.values() if (st.get("fill_qty_units") or 0) > 0)
        run_rec = {"ts": _iso(now), "poll": self.poll_seq, "resting": resting,
                   "states_total": len(self.states), "filled_orders": filled,
                   "settlements_total": len(self.settlements),
                   "snap_ages_min": {lg: (round(data[lg]["age_min"], 1) if data[lg]["age_min"] is not None else None)
                                      for lg in data},
                   "halts": sorted(k for k in self.control if k.startswith("halt:")),
                   **stats}
        self.dirty.append(("run", run_rec))
        self.bank_dirty(now)
        log.info("poll %d: candidates=%d placed=%d cancels=%d fills=%d resting=%d ages=%s",
                 self.poll_seq, stats["candidates"], stats["placed"], stats["cancels"],
                 stats["fills_detected"], resting, run_rec["snap_ages_min"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="MAK-01 Novig offset ladder PAPER runner")
    ap.add_argument("--once", action="store_true", help="run a single poll cycle and exit")
    ap.add_argument("--poll-sec", type=float, default=ladder.POLL_SEC)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    runner = LadderRunner()
    try:
        open_orders = runner.venue.list_open_orders()
        log.info("paper account open orders at startup: %d (foreign orders are never touched)",
                 len(open_orders))
    except Exception as e:  # noqa: BLE001
        log.warning("startup open-order check failed: %r", e)
    while True:
        t0 = time.time()
        try:
            runner.poll()
            runner.consecutive_poll_errors = 0
        except Exception:  # noqa: BLE001
            runner.consecutive_poll_errors += 1
            log.exception("poll failed (%d consecutive)", runner.consecutive_poll_errors)
            if runner.consecutive_poll_errors >= ladder.API_ERROR_HALT_CYCLES:
                now = datetime.now(timezone.utc)
                runner.set_halt("lane", "3 consecutive poll/API errors", now)
                runner.evaluate_breakers(now)
                runner.bank_dirty(now)
        if args.once:
            return 0
        time.sleep(max(5.0, args.poll_sec - (time.time() - t0)))


if __name__ == "__main__":
    raise SystemExit(main())
