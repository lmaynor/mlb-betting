#!/usr/bin/env python3
"""Same-day probability BRIDGE for the Kalshi NBA prop singles TAKER desk.

WHY THIS EXISTS (the desk's named next build, SINGLES-PROPS-DESK.md):
the validated STACK+E probabilities for a slate only exist the morning
AFTER its games, because probabilities.py reads the BettingPros daily
panel file, which lands in GCS at ~13:02Z on D+1. This bridge computes
the SAME probabilities BEFORE tip on game day by swapping exactly one
thing: the panel SOURCE. Instead of the daily file, it synthesizes the
identical raw-panel shape from the hourly BettingPros live feed
(GCS Odds/bettingpros_live/nba/latest.json, Odds-API shape, per-book
prop quotes) accumulated across the day. Feature construction, the
frozen artifact, the panel builder, the consensus features and the
repricer are the desk's / shadow's own code, unmodified
(probabilities.build_panel with RS.load_daily_bp_rebounds replaced
in-process; probabilities.DESK_DIR pointed at bridge/ so all state —
crosswalk, injury cache — is bridge-local and nothing writes into the
desk's or the shadow's directories).

SYNTHESIS RULES (how the live feed becomes the daily file's shape):
  - The bridge polls latest.json and records, per (event, player,
    book, side), the change points of (line, american odds) with the
    snapshot's fetched_at as the observation timestamp. The feed
    carries no per-quote timestamps, so fetched_at is the finest
    honest clock available; it is also the bridge's `updated`.
  - OPEN rows (is_open=True, one per (event, player, side)): the
    opening line is the line of the first complete two-sided quote
    (same book, same line, both sides) observed for the player. The
    open over row is the earliest observed over quote at that line
    (its book, its odds, its snapshot time); the open under row the
    same for under. This mirrors the daily file's semantics: one
    attributed opening quote per player-side.
  - NON-OPEN rows (is_open=False, one per (event, player, book,
    side)): the latest observed quote as of computation time, with
    `updated` = the snapshot time at which that (line, odds) value
    first appeared (its last-change time), mirroring the daily
    file's close-snapshot rows whose `updated` is the book's last
    update.
  - Only the six books the feed carries can appear (FanDuel,
    DraftKings, Caesars is NOT among them — the feed books are
    FanDuel, DraftKings, Fanatics, Hard Rock, Novig, ProphetX; all
    six are reference books in the parent-book dedup table). The
    daily file's panel also carries books the feed never sees
    (Caesars, BetRivers, theScore, DFS books, ...). That coverage
    gap is real and is exactly what the admission test measures.
  - Per-event point-in-time discipline: synthesis for an event uses
    only observations with fetched_at < the event's commence_time,
    and probabilities are banked only for games still pregame at
    computation time, each row stamped with computed_utc and the
    game's tip_utc. Nothing is ever backfilled after tip.

BANKING: every computation appends its full probability row set to
bridge/banked/bridge_probabilities_<date>.jsonl (desk probability-row
format plus source="bridge", computed_utc, tip_utc,
snapshot_watermark_utc). The admission test consumes, per
player-game, the LAST computation strictly before that game's tip.

ADMISSION (admission_test.py, standard stated in BRIDGE.md before
any test could run): bridge Nov 30 probabilities vs the validated
path's Nov 30 probabilities, row-for-row on the evaluated player set
and on p_over at every Kalshi strike the desk banked for the slate.

SHADOW ONLY. No orders, no credentials beyond the GCS read the whole
stack uses, public data only.

Usage:
  python bridge.py --once --date 2026-11-30   # accumulate 1 poll + compute
  python bridge.py --daemon                   # poll/compute until hard stop
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

DESK_DIR = Path(__file__).resolve().parent
BRIDGE_DIR = DESK_DIR / "bridge"
SNAP_DIR = BRIDGE_DIR / "snapshots"
BANKED_DIR = BRIDGE_DIR / "banked"
PANEL_DIR = BRIDGE_DIR / "panels"
HISTORY_PATH = BRIDGE_DIR / "quote_history.json"
LOG_PATH = BRIDGE_DIR / "bridge.log"
DONE_PATH = BRIDGE_DIR / "bridge.done"

GCS_BUCKET = "concrete-crow-445205-m4-mlb-data"
LIVE_BLOB = "Odds/bettingpros_live/nba/latest.json"
MARKET_KEY = "player_rebounds"
TARGET_SLATES = ("2026-11-30", "2026-12-01")
HARD_STOP = datetime(2026, 12, 2, 6, 0, tzinfo=timezone.utc)
POLL_S = 60.0
COMPUTE_MIN_GAP_S = 600.0

MODEL_DIR = Path("/home/hatch/workspace/mlb-betting-modeling")
sys.path.insert(0, str(MODEL_DIR))
sys.path.insert(0, str(DESK_DIR))

from modeling.build1 import rebounds_shadow as RS  # noqa: E402
from modeling.build1.library_io import ensure_adc_env  # noqa: E402
from modeling.build1.crosswalks import _match_games_by_date_teams, canon_nba_team  # noqa: E402
import probabilities as P  # noqa: E402

# Feed book key -> (book_id, book name). Cross-checked against
# parent_book_dedup.csv at startup (assert in load_book_map).
FEED_BOOKS = {
    "fanduel": (10, "FanDuel"),
    "draftkings": (12, "DraftKings"),
    "fanatics": (14, "Fanatics"),
    "hardrock": (49, "Hard Rock"),
    "novig": (60, "Novig"),
    "prophetx": (38, "ProphetX"),
}

BOOK_NAME_BY_ID = {v[0]: v[1] for v in FEED_BOOKS.values()}

WANTED_COLS = [
    "date", "event_id", "scheduled", "season_type", "away", "home",
    "player_id", "player", "line", "side", "book_id", "book",
    "book_kind", "odds", "is_main", "is_open", "updated",
]

ET = ZoneInfo("America/New_York")


def log(msg: str) -> None:
    line = f"{datetime.now(timezone.utc).isoformat()} {msg}"
    print(line, flush=True)
    BRIDGE_DIR.mkdir(parents=True, exist_ok=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def fmt_ts(ts: float) -> str:
    """Naive-UTC string, the daily file's timestamp convention."""
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------------------
# Player name resolution: feed description "Name (TEAM)" -> BP player_id
# ---------------------------------------------------------------------------
_SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


def norm_player_name(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace(".", " ").replace("'", "").replace("-", " ")
    toks = [t for t in s.split() if t not in _SUFFIXES]
    return " ".join(toks)


def load_player_map() -> dict[str, int]:
    """normalized name -> bp_player_id, from the crosswalk (status ok)
    plus (player_id, player) pairs in the cached daily panels."""
    out: dict[str, int] = {}
    sources = [
        MODEL_DIR / "docs/analysis/modeling_build1/crosswalk_nba.csv",
        DESK_DIR / "state" / "crosswalk_nba.csv",
    ]
    for src in sources:
        if src.exists():
            xw = pd.read_csv(src)
            if "status" in xw.columns:
                xw = xw[xw["status"] == "ok"]
            for r in xw.itertuples(index=False):
                key = norm_player_name(r.bp_name)
                pid = int(r.bp_player_id)
                if key in out and out[key] != pid:
                    log(f"player map conflict for {key!r}: {out[key]} vs {pid} (keeping first)")
                    continue
                out[key] = pid
    for day in ("2026-11-27", "2026-11-28"):
        p = DESK_DIR / "cache" / "bp_daily" / f"{day}.parquet"
        if p.exists():
            raw = pd.read_parquet(p, columns=["player_id", "player"])
            for pid, name in raw.drop_duplicates().itertuples(index=False):
                out.setdefault(norm_player_name(name), int(pid))
    return out


def load_book_kinds() -> dict[int, str]:
    dedup = pd.read_csv(MODEL_DIR / "docs/analysis/modeling_build1/parent_book_dedup.csv")
    kinds = {int(r.book_id): str(r.book_kind) for r in dedup.itertuples(index=False)}
    names = {int(r.book_id): str(r.book) for r in dedup.itertuples(index=False)}
    for key, (bid, bname) in FEED_BOOKS.items():
        assert names.get(bid) == bname, f"book map mismatch for {key}: dedup says {names.get(bid)}"
    return kinds


# ---------------------------------------------------------------------------
# Snapshot accumulation
# ---------------------------------------------------------------------------
class Bridge:
    def __init__(self) -> None:
        ensure_adc_env()
        from google.cloud import storage
        self.bucket = storage.Client(project=GCS_BUCKET).bucket(GCS_BUCKET)
        self.player_map = load_player_map()
        self.book_kinds = load_book_kinds()
        self.last_fetched_at: str | None = None
        # events: {event_id: {date, scheduled, commence_ts, away, home}}
        self.events: dict[int, dict] = {}
        # changes: {"event|player|book|side": [[ts, line, odds], ...]}
        self.changes: dict[str, list] = {}
        # players: {event_id: {player_id: player_name}}
        self.players: dict[int, dict[int, str]] = {}
        self.unresolved: dict[str, int] = {}
        self.last_compute: dict[str, float] = {}
        self.last_snapshot_for_slate: dict[str, str] = {}
        self._load_history()

    # -- persistence ---------------------------------------------------------
    def _load_history(self) -> None:
        if HISTORY_PATH.exists():
            try:
                h = json.loads(HISTORY_PATH.read_text())
                self.last_fetched_at = h.get("last_fetched_at")
                self.events = {int(k): v for k, v in (h.get("events") or {}).items()}
                self.changes = h.get("changes") or {}
                self.players = {int(k): {int(p): n for p, n in v.items()}
                                for k, v in (h.get("players") or {}).items()}
                self.unresolved = h.get("unresolved") or {}
                log(f"history loaded: {len(self.changes)} quote keys, "
                    f"{len(self.events)} events, last_fetched_at={self.last_fetched_at}")
            except Exception as exc:
                log(f"history load failed ({exc}); starting fresh")

    def _save_history(self) -> None:
        BRIDGE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = HISTORY_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps({
            "last_fetched_at": self.last_fetched_at,
            "events": self.events,
            "changes": self.changes,
            "players": self.players,
            "unresolved": self.unresolved,
        }))
        tmp.replace(HISTORY_PATH)

    # -- polling ---------------------------------------------------------------
    def poll_once(self) -> bool:
        """Download latest.json; if it is a new fetch, archive the
        snapshot and merge its quotes into the change history.
        Returns True when a new snapshot was merged."""
        blob = self.bucket.blob(LIVE_BLOB)
        data = blob.download_as_bytes()
        snap = json.loads(data)
        fetched_at = str(snap.get("fetched_at") or "")
        if not fetched_at or fetched_at == self.last_fetched_at:
            return False
        fetch_ts = datetime.fromisoformat(fetched_at).timestamp()
        SNAP_DIR.mkdir(parents=True, exist_ok=True)
        snap_path = SNAP_DIR / (fetched_at.replace(":", "").replace("+00:00", "Z") + ".json")
        if not snap_path.exists():
            snap_path.write_bytes(data)
        n_new_quotes = 0
        for ev in snap.get("events") or []:
            try:
                eid = int(ev.get("bp_event_id"))
            except Exception:
                continue
            commence = datetime.fromisoformat(
                str(ev.get("commence_time")).replace("Z", "+00:00"))
            commence_ts = commence.timestamp()
            meta = self.events.get(eid)
            if meta is None:
                meta = {
                    "date": commence.astimezone(ET).date().isoformat(),
                    "scheduled": commence.strftime("%Y-%m-%d %H:%M:%S"),
                    "commence_ts": commence_ts,
                    "away": str(ev.get("away_team") or ""),
                    "home": str(ev.get("home_team") or ""),
                }
                self.events[eid] = meta
            for bm in ev.get("bookmakers") or []:
                bkey = str(bm.get("key") or "")
                if bkey not in FEED_BOOKS:
                    continue
                book_id, _bname = FEED_BOOKS[bkey]
                for mkt in bm.get("markets") or []:
                    if mkt.get("key") != MARKET_KEY:
                        continue
                    for oc in mkt.get("outcomes") or []:
                        desc = str(oc.get("description") or "")
                        m = re.match(r"^(.*)\s\(([A-Z]{2,4})\)\s*$", desc)
                        pname = m.group(1) if m else desc
                        pid = self.player_map.get(norm_player_name(pname))
                        if pid is None:
                            self.unresolved[pname] = self.unresolved.get(pname, 0) + 1
                            continue
                        self.players.setdefault(eid, {})[pid] = pname
                        side = str(oc.get("name") or "").strip().lower()
                        if side not in ("over", "under"):
                            continue
                        try:
                            line = float(oc.get("point"))
                            odds = int(oc.get("price"))
                        except Exception:
                            continue
                        key = f"{eid}|{pid}|{book_id}|{side}"
                        hist = self.changes.setdefault(key, [])
                        if not hist or hist[-1][1] != line or hist[-1][2] != odds:
                            hist.append([fetch_ts, line, odds])
                            n_new_quotes += 1
        self.last_fetched_at = fetched_at
        for eid, meta in self.events.items():
            if any(int(k.split("|")[0]) == eid for k in self.changes):
                self.last_snapshot_for_slate[meta["date"]] = fetched_at
        self._save_history()
        log(f"snapshot {fetched_at}: {n_new_quotes} quote changes, "
            f"{len(self.changes)} keys total, unresolved={len(self.unresolved)}")
        return True

    # -- synthesis ---------------------------------------------------------------
    def synthesize_raw_day(self, day: str, asof_ts: float) -> pd.DataFrame:
        """Build the daily-file-shaped raw panel for slate `day` from
        accumulated change points with ts <= asof_ts (and, per event,
        ts < commence_ts). Returns the post-load_daily_bp_rebounds
        shape (WANTED_COLS)."""
        rows: list[dict] = []
        ev_ids = [eid for eid, m in self.events.items() if m["date"] == day]
        for eid in ev_ids:
            meta = self.events[eid]
            cutoff = min(asof_ts, meta["commence_ts"])
            # collect quotes: {(pid, book_id, side): [(ts, line, odds)]}
            quotes: dict[tuple, list] = {}
            for key, hist in self.changes.items():
                e_s, p_s, b_s, side = key.split("|")
                if int(e_s) != eid:
                    continue
                pts = [(ts, ln, od) for ts, ln, od in hist if ts < cutoff]
                if pts:
                    quotes[(int(p_s), int(b_s), side)] = pts
            pids = sorted({q[0] for q in quotes})
            for pid in pids:
                pname = self.players.get(eid, {}).get(pid, "")
                # --- opening line: first complete two-sided quote ---
                open_line = None
                open_tau = None
                taus = sorted({ts for pts in quotes.values() for ts, _ln, _od in pts
                               if (pts and True)})
                # current quote per (book, side) as of tau
                for tau in taus:
                    cur: dict[tuple, tuple] = {}
                    for (p2, b2, s2), pts in quotes.items():
                        if p2 != pid:
                            continue
                        val = None
                        for ts, ln, od in pts:
                            if ts <= tau:
                                val = (ln, od)
                        if val is not None:
                            cur[(b2, s2)] = val
                    books = {b for (b, _s) in cur}
                    hit = None
                    for b in books:
                        o = cur.get((b, "over"))
                        u = cur.get((b, "under"))
                        if o and u and o[0] == u[0]:
                            hit = o[0]
                            break
                    if hit is not None:
                        open_line, open_tau = hit, tau
                        break
                if open_line is None:
                    continue
                # --- open rows: earliest quote at open_line per side ---
                for side in ("over", "under"):
                    best = None
                    for (p2, b2, s2), pts in quotes.items():
                        if p2 != pid or s2 != side:
                            continue
                        for ts, ln, od in pts:
                            if ln == open_line and (best is None or ts < best[0]):
                                best = (ts, b2, od)
                    if best is None:
                        continue
                    ts, b2, od = best
                    rows.append({
                        "date": day, "event_id": eid,
                        "scheduled": meta["scheduled"], "season_type": "REG",
                        "away": meta["away"], "home": meta["home"],
                        "player_id": pid, "player": pname,
                        "line": float(open_line), "side": side,
                        "book_id": b2, "book": BOOK_NAME_BY_ID[b2],
                        "book_kind": self.book_kinds.get(b2, "book"),
                        "odds": od, "is_main": pd.NA, "is_open": True,
                        "updated": fmt_ts(ts),
                    })
                # --- non-open rows: latest quote per (book, side) ---
                for (p2, b2, s2), pts in quotes.items():
                    if p2 != pid:
                        continue
                    ts, ln, od = pts[-1]
                    rows.append({
                        "date": day, "event_id": eid,
                        "scheduled": meta["scheduled"], "season_type": "REG",
                        "away": meta["away"], "home": meta["home"],
                        "player_id": pid, "player": pname,
                        "line": float(ln), "side": s2,
                        "book_id": b2, "book": BOOK_NAME_BY_ID[b2],
                        "book_kind": self.book_kinds.get(b2, "book"),
                        "odds": od, "is_main": True, "is_open": False,
                        "updated": fmt_ts(ts),
                    })
        if not rows:
            return pd.DataFrame(columns=WANTED_COLS)
        df = pd.DataFrame(rows)
        # mirror clean_bettingpros_frame's odds filter (glitch floor)
        odds_num = pd.to_numeric(df["odds"], errors="coerce")
        df = df[odds_num.notna() & ~(odds_num < -100_000)].copy()
        df["event_id"] = df["event_id"].astype("Int64")
        df["player_id"] = df["player_id"].astype("Int64")
        df["book_id"] = df["book_id"].astype("Int64")
        df["odds"] = df["odds"].astype("Int64")
        df["is_open"] = df["is_open"].astype("boolean")
        df["is_main"] = df["is_main"].astype("boolean")
        df = df.sort_values("date", kind="mergesort").reset_index(drop=True)
        return df[WANTED_COLS]

    # -- pregame game-id seeding ---------------------------------------------------
    def seed_game_matches(self, day: str, raw_day: pd.DataFrame) -> int:
        """The validated machinery matches BP events to ESPN game_ids
        from BOXSCORES (extend_nba_crosswalk builds its games table
        from player_boxscores), which cannot exist before tip. The
        bridge's one identity substitution: pre-seed the bridge-local
        game_matches state for this slate's events using the
        machinery's OWN matcher (_match_games_by_date_teams) against
        the hoopR SCHEDULES asset instead of boxscores. ESPN game_ids
        are the same id space in both assets. Everything downstream
        (features, model, consensus) is untouched."""
        state_dir = BRIDGE_DIR / "state"
        state_dir.mkdir(parents=True, exist_ok=True)
        gm_path = state_dir / "game_matches_nba.csv"
        if not gm_path.exists():
            import shutil
            shutil.copy2(P.SHADOW_STATE / "game_matches_nba.csv", gm_path)
        assets = RS.load_fresh_nba_outside_assets(refresh_current_season=True)
        sched = assets["schedules"]
        games_df = sched[["game_id", "game_date", "away_abbreviation",
                          "home_abbreviation"]].rename(
            columns={"away_abbreviation": "away_abbr",
                     "home_abbreviation": "home_abbr"})
        ev = raw_day[["event_id", "date", "away", "home"]].drop_duplicates("event_id")
        gm_new = _match_games_by_date_teams(ev, games_df, canon_nba_team)
        gm_new = gm_new[gm_new["game_id"].notna()].copy()
        if len(gm_new) == 0:
            log(f"seed {day}: schedule matcher found no game_ids")
            return 0
        gm_new["game_id"] = gm_new["game_id"].astype("Int64")
        existing = pd.read_csv(gm_path)
        keep = existing[~existing["event_id"].isin(set(gm_new["event_id"].tolist()))]
        merged = pd.concat([keep, gm_new[existing.columns.tolist()]], ignore_index=True)
        merged.to_csv(gm_path, index=False)
        log(f"seed {day}: schedule-matched {len(gm_new)} events "
            f"({sorted(gm_new['event_id'].astype(int).tolist())})")
        return len(gm_new)

    # -- probability computation ---------------------------------------------------
    def compute_and_bank(self, day: str) -> dict:
        """Run the desk's own provider machinery on the synthesized
        panel and bank the rows (source=bridge, computed_utc, tip_utc).
        Only player-games whose tip is still in the future at
        computation time are banked."""
        asof = time.time()
        raw_day = self.synthesize_raw_day(day, asof)
        if len(raw_day) == 0:
            log(f"compute {day}: synthesized panel empty; nothing banked")
            return {"date": day, "n_rows": 0}
        tips = {eid: m["commence_ts"] for eid, m in self.events.items() if m["date"] == day}
        try:
            self.seed_game_matches(day, raw_day)
        except Exception as exc:
            log(f"seed {day} failed: {type(exc).__name__} {exc}")

        orig_loader = RS.load_daily_bp_rebounds
        orig_desk_dir = P.DESK_DIR
        RS.load_daily_bp_rebounds = lambda d, shadow_cache_dir=None, refresh=False: raw_day
        P.DESK_DIR = BRIDGE_DIR
        try:
            res = P.build_probabilities(day, out_dir=BRIDGE_DIR / "probs_tmp",
                                        refresh_assets=True)
        finally:
            RS.load_daily_bp_rebounds = orig_loader
            P.DESK_DIR = orig_desk_dir
        self.last_compute[day] = asof
        if not res.get("n_rows"):
            log(f"compute {day}: provider returned 0 rows (raw quotes {len(raw_day)})")
            return {"date": day, "n_rows": 0, "raw_rows": len(raw_day)}
        computed_utc = datetime.now(timezone.utc).isoformat()
        src = BRIDGE_DIR / "probs_tmp" / f"probabilities_{day}.jsonl"
        rows = [json.loads(l) for l in open(src)]
        banked, skipped_tipped = [], 0
        for r in rows:
            tip = tips.get(int(r["event_id"]))
            if tip is None or asof >= tip:
                skipped_tipped += 1
                continue
            r["source"] = "bridge"
            r["computed_utc"] = computed_utc
            r["tip_utc"] = datetime.fromtimestamp(tip, tz=timezone.utc).isoformat()
            r["snapshot_watermark_utc"] = self.last_fetched_at
            banked.append(r)
        BANKED_DIR.mkdir(parents=True, exist_ok=True)
        with open(BANKED_DIR / f"bridge_probabilities_{day}.jsonl", "a", encoding="utf-8") as f:
            for r in banked:
                f.write(json.dumps(r) + "\n")
        panel_src = BRIDGE_DIR / "probs_tmp" / f"panel_{day}.parquet"
        if panel_src.exists():
            dst_dir = PANEL_DIR / day
            dst_dir.mkdir(parents=True, exist_ok=True)
            panel_src.replace(dst_dir / (computed_utc.replace(":", "") + ".parquet"))
        log(f"compute {day}: banked {len(banked)} rows "
            f"(skipped {skipped_tipped} already-tipped), watermark="
            f"{self.last_fetched_at}")
        return {"date": day, "n_rows": len(banked), "raw_rows": len(raw_day),
                "computed_utc": computed_utc}

    # -- daemon -----------------------------------------------------------------------
    def cycle(self) -> None:
        new_snap = self.poll_once()
        now = time.time()
        for day in TARGET_SLATES:
            evs = [m for m in self.events.values() if m["date"] == day]
            if not evs or all(now >= m["commence_ts"] for m in evs):
                continue
            has_data = any(int(k.split("|")[0]) in self.events and
                           self.events[int(k.split("|")[0])]["date"] == day
                           for k in self.changes)
            if not has_data:
                continue
            gap_ok = now - self.last_compute.get(day, 0) >= COMPUTE_MIN_GAP_S
            if new_snap or (day not in self.last_compute and has_data):
                if gap_ok or day not in self.last_compute:
                    try:
                        self.compute_and_bank(day)
                    except Exception as exc:
                        log(f"compute {day} failed: {type(exc).__name__} {exc}")

    def run_daemon(self) -> int:
        log(f"bridge daemon start; slates={TARGET_SLATES}; hard_stop={HARD_STOP.isoformat()}")
        while datetime.now(timezone.utc) < HARD_STOP:
            try:
                self.cycle()
            except Exception as exc:
                log(f"cycle error: {type(exc).__name__} {exc}")
            time.sleep(POLL_S)
        DONE_PATH.write_text(datetime.now(timezone.utc).isoformat())
        log("hard stop reached; exiting")
        return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--daemon", action="store_true")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--date", default=None)
    args = ap.parse_args()
    bridge = Bridge()
    if args.daemon:
        return bridge.run_daemon()
    bridge.poll_once()
    day = args.date or TARGET_SLATES[0]
    res = bridge.compute_and_bank(day)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
