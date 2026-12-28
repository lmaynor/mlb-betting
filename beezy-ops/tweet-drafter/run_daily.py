"""Daily runner for the analysis-first tweet drafter.

One pass over the current slate, then the queue:

1. Scan the BestBook tape for the slate's prop markets and evaluate
   the full thesis library on every rebounds candidate (the desk
   family), with evidence from the banked game logs and the desk's
   banked official injury reports. This is the same scan
   run_samples_dec2.py ran for the Dec 2 samples: same evidence, same
   thesis gates, same eligibility rules, nothing loosened.
2. Every candidate is also put through drafter.build_draft, the full
   pipeline (eligibility gate, price pull, thesis selection, anatomy,
   self-check). A candidate that completes AND passes the self-check
   is a complete draft. A candidate that does not stops at a named
   gate, and the stop is counted by reason.
3. Alt-line ladder pass (rung_pricing): every non-main rung on the
   tape for an evaluated player is thesis-evaluated and priced off
   the family's sanctioned count distribution when one is banked for
   the slate (distribution_bank/<slate>.json), never off the book's
   ladder. Rungs face the same gates as the main line. Completed rung
   drafts are volume-capped per player + market + side (best rung by
   edge, plus a second only at a materially different price) and
   ranked by edge against each rung's own price.
4. Main-line drafts are posted to the Discord #tweet-queue via
   post_queue (each draft its own message, for Luc's 1-tap approval;
   nothing posts to X automatically). Rung drafts are HELD at the
   posting step (Luc, Dec 27, 2026: queue main-line drafts only, hold
   the rungs): they are drafted, self-checked, written to the samples
   file, and counted in the run log as rung_drafts_held, but never
   posted. A day with no complete main-line draft posts NOTHING: no
   filler, no "no plays today" message. The queue staying silent is
   the honest output of a gated pipeline.
5. The day's samples/evaluations file (samples-YYYY-MM-DD.md) is
   written either way, and one line is appended to run_log.jsonl:
   drafts posted, rung drafts held, candidates evaluated, gate stops
   by reason.

Assists and threes run through the same full pipeline as rebounds
(main lines and alt-line rungs), priced off the per-slate count
distributions the AST/3PM slate scorer banks for the slate
(distribution_bank/<slate>.json, written by ast3pm_scorer from the
MOD-AST-v2 / MOD-3PM-v2 refits): each pick's claimed probability is
the sanctioned blend of the model's calibrated probability and the
tape panel at that line, at the weight the family earned, stated in
the draft. When the scorer cannot honestly score the slate (stale
features beyond its stated tolerance, missing artifacts), it banks
nothing and every assists/threes candidate stops at
no_sanctioned_probability, the same honesty gate as any family
without a distribution. Points stays banned from claimed model
probability at every rung and is tape-tallied only.

Usage:
  run_daily.py [--slate YYYY-MM-DD] [--dry-run]

--slate defaults to today in America/Chicago (the runner is scheduled
for 11:00 CT, before the evening slate tips). --dry-run runs the full
pipeline and prints exactly what would be posted, but never calls the
webhook and never appends "posted" counts as real: the run log line
is marked dry_run.

Run with ~/workspace/.minutes-venv/bin/python. Before the run, the
operator syncs the day's injury reports with the desk's own sync
(~/.build1-venv/bin/python, modeling.build1.rebounds_shadow).
"""

from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

import drafter
import evidence as ev_mod
import post_queue
import rung_pricing as rp_mod
import selfcheck

HERE = Path(__file__).parent
RUN_LOG = HERE / "run_log.jsonl"
TAPE_MARKETS = {
    "player_rebounds": "rebounds",
    "player_assists": "assists",
    "player_threes": "threes",
    "player_points": "points",
}


def gate_bucket(reason: str) -> str:
    """Short stable bucket label for a DraftKilled reason."""
    r = reason.lower()
    if "no sanctioned probability" in r:
        return "no_sanctioned_probability"
    if "banned from model probability" in r or "banned family" in r:
        return "banned_family"
    if "blend" in r:
        return "blend_gate"
    if "no measured thesis" in r:
        return "no_measured_thesis"
    if "no live price" in r:
        return "no_live_price"
    if "no banked game log" in r:
        return "no_game_log"
    if "sourced evidence bullets" in r:
        return "insufficient_evidence_bullets"
    return reason[:80]


def _fold_name(s: str) -> str:
    """Diacritic-folded name form, identical to ast3pm_scorer's _fold:
    the injury report's name forms and the box master's name forms
    are compared folded on both sides."""
    s = unicodedata.normalize("NFKD", str(s)).encode(
        "ascii", "ignore").decode()
    return s.lower().strip()


def _blend_weight(family: str) -> float:
    """The weight a blend family consumes at. BLEND_EARNED records
    each refit's fitted optimum c* (assists 0.21, threes 0.26); the
    sanctioned band in drafter.BLEND_BAND caps consumption at 0.25,
    so threes consumes at the band edge until the band itself is
    widened by a gate decision above this runner."""
    return min(drafter.BLEND_EARNED[family], drafter.BLEND_BAND[1])


def _injury_exclusions(slate: str, games: list[str]) -> dict:
    """Per-game Out / Doubtful name sets (folded) from the desk's
    newest banked official injury report for the slate date, in the
    form ast3pm_scorer.build_slate_rows consumes. Empty when no
    report is banked: the scorer then applies no exclusions."""
    out: dict[str, set] = {}
    doubtful: dict[str, set] = {}
    day_dir = ev_mod.DESK_INJURY_OFFICIAL / slate
    got = ev_mod._newest_report_in(day_dir) if day_dir.is_dir() else None
    if got is None:
        return {"out": out, "doubtful": doubtful}
    df, _ts = got
    df = df[df["game_date"] == slate]
    by_team: dict[str, list] = defaultdict(list)
    for row in df.itertuples(index=False):
        by_team[str(row.team_code)].append(row)
    for game in games:
        o: set = set()
        d: set = set()
        for abbr in game.split("-"):
            for row in by_team.get(abbr, []):
                status = str(row.status).strip().lower()
                folded = _fold_name(str(row.player))
                if status == "out":
                    o.add(folded)
                elif status == "doubtful":
                    d.add(folded)
        if o:
            out[game] = o
        if d:
            doubtful[game] = d
    return {"out": out, "doubtful": doubtful}


def _build_ast3pm_feed(slate: str, games: list[str]) -> dict:
    """Score tonight's assists/threes slate with ast3pm_scorer and
    bank the per-player count distributions the rung pass and the
    main-line loop price from. Returns the scorer's metadata for the
    run log and samples file. Never raises: on any failure the
    families bank nothing and every candidate stops at
    no_sanctioned_probability, with the error recorded here."""
    import ast3pm_scorer as ast_scorer

    meta: dict = {"banked_players": {}}
    try:
        exclusions = _injury_exclusions(slate, games)
        rows, smeta = ast_scorer.build_slate_rows(slate, games, exclusions)
        meta.update({k: smeta[k] for k in (
            "features_through", "feature_gap_days",
            "freshness_tolerance_days", "scored_players", "bridge",
            "unscored", "blend_weights", "earned_cstar",
            "early_season_anchor_window") if k in smeta})
        fams: dict[str, dict] = {"assists": {}, "threes": {}}
        lane_of = {"assists": "MOD-AST-v2", "threes": "MOD-3PM-v2"}
        for row in rows:
            name = row.get("player")
            if not name:
                continue
            mus, ws = ast_scorer.mixture_nodes(row)
            fams[row["market"]][name] = {
                "kind": "negbin_mixture",
                "mu_nodes": [round(float(m), 6) for m in mus],
                "w_nodes": [round(float(w), 8) for w in ws],
                "alpha": float(row["_alpha_eff"]),
                "calibration": ast_scorer.family_calibration(row["market"]),
                # The refits' own convention (build_refits /
                # probabilities_for): the under is the complement of
                # the calibrated over, minus the raw push mass.
                "complement_under": True,
                "projection": float(row["_mu"]),
                "lane": lane_of[row["market"]],
            }
        # Merge into any existing bank file for the slate (another
        # lane may own other families in the same file); only the two
        # feed families are replaced.
        bank_path = rp_mod.BANK_DIR / f"{slate}.json"
        raw: dict = {}
        if bank_path.exists():
            try:
                raw = json.loads(bank_path.read_text())
            except Exception:
                raw = {}
        raw["slate"] = slate
        raw["generated_by"] = "ast3pm_scorer (MOD-AST-v2 / MOD-3PM-v2 feed)"
        raw.setdefault("families", {}).update(
            {fam: {"players": players} for fam, players in fams.items()})
        rp_mod.BANK_DIR.mkdir(parents=True, exist_ok=True)
        bank_path.write_text(json.dumps(raw))
        meta["banked_players"] = {fam: len(players)
                                  for fam, players in fams.items()}
    except Exception as e:  # honesty gate: no scorer, no probabilities
        meta["error"] = f"{type(e).__name__}: {e}"
    return meta


def name_maps() -> tuple[dict, dict, dict, str]:
    """lower-name -> box-master name, player_id -> name, name -> team,
    and the newest date present in the banked box master."""
    lower2name: dict[str, str] = {}
    id2name: dict[int, str] = {}
    team_by_player: dict[str, tuple[str, str]] = {}
    box_max_date = ""
    cols = ["name", "player_id", "team_abbr", "date", "season_year"]
    for chunk in pd.read_csv(ev_mod.BOX_CSV, usecols=cols, chunksize=400_000,
                             low_memory=False):
        for row in chunk.itertuples(index=False):
            lower2name.setdefault(str(row.name).lower(), str(row.name))
            try:
                id2name[int(row.player_id)] = str(row.name)
            except Exception:
                pass
            if str(row.date) > box_max_date:
                box_max_date = str(row.date)
            if int(row.season_year) == 2026:
                cur = team_by_player.get(str(row.name))
                if cur is None or str(row.date) > cur[0]:
                    team_by_player[str(row.name)] = (str(row.date), str(row.team_abbr))
    return lower2name, id2name, {k: v[1] for k, v in team_by_player.items()}, box_max_date


def tape_scan(slate: str) -> tuple[dict, str, list[str]]:
    """Newest-batch snapshots for the slate, keyed
    (player_lower, market, line, side) -> TapeSnapshot, plus the slate
    batch timestamp and the game list."""
    raw_rows: dict[tuple, list[dict]] = defaultdict(list)
    batch_t: dict[tuple, float] = {}
    games: set[str] = set()
    slate_ts = ""
    with open(ev_mod.TAPE) as f:
        for raw in f:
            if f"nba:{slate}-" not in raw:
                continue
            try:
                row = json.loads(raw)
            except Exception:
                continue
            if row.get("market") not in TAPE_MARKETS or row.get("american") is None \
                    or row.get("removed"):
                continue
            ev = str(row.get("bb_event") or "")
            if not ev.startswith(f"nba:{slate}-"):
                continue
            games.add(ev.replace(f"nba:{slate}-", ""))
            key = (str(row.get("player")), TAPE_MARKETS[row["market"]],
                   float(row.get("line", -1)))
            t = float(row.get("t", 0))
            if t > batch_t.get(key, -1.0):
                batch_t[key] = t
                raw_rows[key] = [row]
            elif t == batch_t[key]:
                raw_rows[key].append(row)
            if str(row.get("ts", "")) > slate_ts:
                slate_ts = str(row.get("ts"))
    snaps: dict[tuple, ev_mod.TapeSnapshot] = {}
    for (player_l, market, line), rows in raw_rows.items():
        by_book: dict[str, dict[str, dict]] = {}
        for r in rows:
            by_book.setdefault(str(r.get("book")), {})[str(r.get("side"))] = r
        for side, tape_side in (("over", "yes"), ("under", "no")):
            side_rows = [b[tape_side] for b in by_book.values() if tape_side in b]
            if not side_rows:
                continue
            side_rows.sort(key=lambda r: int(r["american"]), reverse=True)
            top = side_rows[0]
            probs = []
            for sides in by_book.values():
                if "yes" in sides and "no" in sides:
                    probs.append(ev_mod._devig_prob(
                        ev_mod.american_to_implied(int(sides["yes"]["american"])),
                        ev_mod.american_to_implied(int(sides["no"]["american"])),
                        side,
                    ))
            panel = None
            if probs:
                probs.sort()
                n = len(probs)
                panel = probs[n // 2] if n % 2 else 0.5 * (probs[n // 2 - 1] + probs[n // 2])
            snaps[(player_l, market, line, side)] = ev_mod.TapeSnapshot(
                best=ev_mod.PriceQuote(
                    american=int(top["american"]),
                    implied=ev_mod.american_to_implied(int(top["american"])),
                    book=str(top.get("book")),
                    ts=str(top.get("ts")),
                ),
                batch_ts=str(rows[0].get("ts")),
                panel_prob=panel,
                panel_books=len(probs),
                second_best_implied=(
                    ev_mod.american_to_implied(int(side_rows[1]["american"]))
                    if len(side_rows) > 1 else None
                ),
                n_books_line=len(by_book),
            )
    return snaps, slate_ts, sorted(games)


def main_line(snaps: dict, player_l: str, market: str) -> float | None:
    """The line with the most two-sided books (ties: panel closest to a coin flip)."""
    cands = {}
    for (p, m, line, side), s in snaps.items():
        if p == player_l and m == market and side == "over":
            cands[line] = s
    if not cands:
        return None
    return max(
        cands,
        key=lambda L: (cands[L].panel_books, -abs((cands[L].panel_prob or 0.5) - 0.5)),
    )


def _rung_pass(family, player_l, name, team, inj, rotation_out, log,
               snaps, dist, blend_weight, slate, main,
               rung_tallies, rung_fired, rung_gate_stops,
               rung_completed, rung_sides) -> None:
    """Evaluate every non-main rung of one player's ladder for one
    family, both sides, under the same gates as the main line.

    Thesis verdicts are tallied per rung (separately from the
    main-line tallies, so the headline thesis section stays the
    main-line read). The completion attempt mirrors the pipeline's
    own gate order: with no sanctioned distribution the pick stops at
    the eligibility gate (counted directly, the same verdict
    build_draft returns first); with a distribution but no fired
    thesis it stops at thesis selection; otherwise it goes through
    the full build_draft + self-check pipeline. Completed rung
    drafts are collected as rung_pricing.CompletedRung records for
    the volume cap and edge ranking."""
    ladder = sorted({L for (p, m, L, _s) in snaps
                     if p == player_l and m == family and L != main})
    for rung_line in ladder:
        for side in ("over", "under"):
            snap = snaps.get((player_l, family, rung_line, side))
            if snap is None:
                continue
            rung_sides[family] += 1
            rung = None
            rung_error = None
            if dist is not None:
                try:
                    rung = rp_mod.price_rung(
                        dist, family, rung_line, side,
                        panel_prob=snap.panel_prob
                        if blend_weight is not None else None,
                        blend_weight=blend_weight)
                except ValueError:
                    rung_error = "blend_gate"
            pick = drafter.Pick(
                player=name, market=family, line=rung_line, side=side,
                probability=rung.probability if rung else None,
                projection=rung.projection if rung else None,
                lane=dist.lane if dist is not None
                else "props taker desk (rebounds bridge)",
                game_date=slate, team_abbr=team,
                model_probability=rung.model_probability
                if rung is not None and blend_weight is not None else None,
                panel_prob=rung.panel_prob if rung is not None else None,
                blend_weight=blend_weight if rung is not None else None,
                projection_source=(f"{dist.lane} distribution")
                if rung is not None else None,
            )
            ev_r = ev_mod.assemble_evidence(
                log, family, rung_line, side,
                absentees=tuple(n for n, _ in rotation_out))
            outcomes = drafter.evaluate_theses(
                pick, ev_r, snap.best, inj, snap, rotation_out)
            for o in outcomes:
                rung_tallies[o.type]["evaluated"] += 1
                if o.fired:
                    rung_tallies[o.type]["fired"] += 1
                    rung_fired[o.type].append({
                        "player": name, "team": team, "family": family,
                        "line": rung_line, "side": side,
                    })
                else:
                    rung_tallies[o.type][o.reason] += 1
            if rung is None:
                bucket = rung_error or "no_sanctioned_probability"
                rung_gate_stops[f"{family}:{bucket}"] += 1
                continue
            if not any(o.fired for o in outcomes):
                rung_gate_stops[f"{family}:no_measured_thesis"] += 1
                continue
            try:
                draft = drafter.build_draft(pick)
            except drafter.DraftKilled as e:
                rung_gate_stops[f"{family}:{gate_bucket(str(e))}"] += 1
                continue
            ok, _failures = selfcheck.verify(pick, draft)
            if ok:
                rung_completed.append(rp_mod.CompletedRung(
                    player=name, market=family, side=side, line=rung_line,
                    edge_pp=draft.trace["block"]["edge_pp"],
                    implied=draft.trace["block"]["implied_pct"] / 100.0,
                    payload=(pick, draft),
                ))
            else:
                rung_gate_stops[f"{family}:selfcheck_failed"] += 1


def fmt_pct(p: float) -> str:
    return f"{p * 100:.1f}%"


def _snap_dict(s) -> dict:
    return {
        "american": s.best.american, "book": s.best.book,
        "implied": s.best.implied, "panel_prob": s.panel_prob,
        "panel_books": s.panel_books,
    }


def post_main_line_only(complete, rung_drafts, *, post=None):
    """The posting step: post the main-line drafts, hold the rungs.

    Luc's queue policy (Dec 27, 2026): #tweet-queue receives main-line
    drafts only. Rung drafts arrive here fully drafted and
    self-checked and are rendered into the samples file by the
    caller; at this step they are counted as held and never handed to
    the poster. The hold lives at this step only: no drafting gate,
    thesis bar, or self-check changes.

    Returns (posted, rung_held, poster_error). A poster failure keeps
    post_queue's fail-closed semantics: the error carries the count
    that landed before it.
    """
    post = post if post is not None else post_queue.post_drafts
    rung_held = len(rung_drafts)
    if not complete:
        return 0, rung_held, None
    try:
        posted = post([d.text for _p, d in complete])
    except post_queue.QueuePostError as e:
        return e.posted, rung_held, str(e)
    return posted, rung_held, None


def run(slate: str, dry_run: bool) -> dict:
    gen_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Memoize the banked game-log scans for this run: every
    # load_game_log / load_game_log_full call streams the 70 MB box
    # master, and the same (player, date, watch set) log is re-read
    # by the thesis pass, _rotation_out, build_draft, and the
    # self-check for every candidate. The caches are per-run and
    # keyed exactly, so semantics are unchanged.
    _orig_full = ev_mod.load_game_log_full
    _orig_plain = ev_mod.load_game_log
    _orig_inj = ev_mod.injury_context
    _orig_player_rows = ev_mod._player_rows
    _orig_newest = ev_mod._newest_report_in
    _full_cache: dict = {}
    _plain_cache: dict = {}
    _inj_cache: dict = {}
    _newest_cache: dict = {}
    _box_frame: list = []

    def _cached_full(player, before_date, watch=()):
        key = (player, before_date, tuple(watch))
        if key not in _full_cache:
            _full_cache[key] = _orig_full(player, before_date, watch)
        return _full_cache[key]

    def _cached_plain(player, before_date):
        key = (player, before_date)
        if key not in _plain_cache:
            _plain_cache[key] = _orig_plain(player, before_date)
        return _plain_cache[key]

    def _cached_inj(team_abbr, player, game_date):
        # injury_context re-reads every banked report file in the
        # slate's day directory on each call to find the newest one;
        # the bank does not change during a run.
        key = (team_abbr, player, game_date)
        if key not in _inj_cache:
            _inj_cache[key] = _orig_inj(team_abbr, player, game_date)
        return _inj_cache[key]

    def _mem_player_rows(player, season_year):
        # evidence._player_rows streams the whole box master per
        # call; with three families evaluated the run needs hundreds
        # of player logs. Materialize the same columns once and serve
        # the identical filter/dedup/sort from memory.
        if not _box_frame:
            _box_frame.append(pd.read_csv(
                ev_mod.BOX_CSV, usecols=ev_mod._PLAYER_COLS,
                low_memory=False))
        frame = _box_frame[0]
        df = frame[
            (frame["name"] == player)
            & (frame["season_year"] == season_year)
            & (frame["season_type"] == "Regular Season")
        ]
        if not len(df):
            return pd.DataFrame()
        df = df.drop_duplicates(subset=["game_id", "name"])
        df = df[df["played"] == True]  # noqa: E712
        df = df.sort_values("date").reset_index(drop=True).copy()
        df["minutes_f"] = df["minutes"].apply(ev_mod._minutes_float)
        return df

    def _cached_newest(day_dir):
        key = str(day_dir)
        if key not in _newest_cache:
            _newest_cache[key] = _orig_newest(day_dir)
        return _newest_cache[key]

    ev_mod.load_game_log_full = _cached_full
    ev_mod.load_game_log = _cached_plain
    ev_mod.injury_context = _cached_inj
    ev_mod._player_rows = _mem_player_rows
    ev_mod._newest_report_in = _cached_newest
    try:
        return _run_inner(slate, dry_run, gen_ts)
    finally:
        ev_mod.load_game_log_full = _orig_full
        ev_mod.load_game_log = _orig_plain
        ev_mod.injury_context = _orig_inj
        ev_mod._player_rows = _orig_player_rows
        ev_mod._newest_report_in = _orig_newest


def _run_inner(slate: str, dry_run: bool, gen_ts: str) -> dict:
    lower2name, _id2name, team_by_player, box_max_date = name_maps()
    # Fold-aware name resolution for the assists/threes loops: the
    # tape's name forms are diacritic-folded ("luka doncic") where
    # the box master carries the accented form ("luka dončić"), so an
    # exact-lower lookup misses those players entirely. A folded key
    # is used only when it maps to exactly one box name.
    _fold_seen: dict[str, set] = defaultdict(set)
    for _nm in set(lower2name.values()):
        _fold_seen[_fold_name(_nm)].add(_nm)
    fold2name = {k: next(iter(v)) for k, v in _fold_seen.items()
                 if len(v) == 1}

    def resolve_name(player_l: str) -> str | None:
        return lower2name.get(player_l) or fold2name.get(
            _fold_name(player_l))

    snaps, slate_ts, games = tape_scan(slate)

    # The assists/threes probability feed: score the slate with the
    # MOD-AST-v2 / MOD-3PM-v2 slate scorer and bank its distributions
    # BEFORE the bank is read, so the main-line loop and the rung
    # pass below price from them. A failed or stale feed banks
    # nothing (recorded in feed_meta) and the families evaluate to
    # no_sanctioned_probability, never to a tape-derived number.
    feed_meta: dict | None = None
    if games and any(m in ("assists", "threes")
                     for (_p, m, _l, _s) in snaps):
        feed_meta = _build_ast3pm_feed(slate, games)

    # Sanctioned per-slate count distributions banked by the owning
    # lanes (rung_pricing). An empty bank is the normal state until a
    # lane's slate scorer writes one: every rung then stops at the
    # eligibility gate, exactly like a main line with no probability.
    bank = rp_mod.load_distribution_bank(slate)
    rung_tallies: dict[str, Counter] = defaultdict(Counter)
    rung_fired: dict[str, list[dict]] = defaultdict(list)
    rung_gate_stops: Counter = Counter()
    rung_sides: Counter = Counter()
    rung_completed: list[rp_mod.CompletedRung] = []
    ladder_coverage: dict[str, dict] = {}
    for fam in ("rebounds", "assists", "threes", "points"):
        pairs = {(p, L) for (p, m, L, _s) in snaps if m == fam}
        ladder_coverage[fam] = {
            "players": len({p for p, _L in pairs}),
            "player_lines": len(pairs),
            "alt_rungs": len(pairs) - len({p for p, _L in pairs}),
            "banked_distributions": len(bank.get(fam) or {}),
        }

    # Injury contexts per team on the slate, cached.
    inj_cache: dict[str, ev_mod.InjuryContext] = {}

    def inj_for(team: str) -> ev_mod.InjuryContext:
        if team not in inj_cache:
            inj_cache[team] = ev_mod.injury_context(team, "__no_pick__", slate)
        return inj_cache[team]

    teams_tonight = sorted({t for g in games for t in g.split("-")})
    for t in teams_tonight:
        inj_for(t)
    fresh = max(
        (c for c in inj_cache.values() if c.covered),
        key=lambda c: c.report_ts or "",
        default=None,
    )
    fresh_note = fresh.coverage_note if fresh is not None else None

    # Rebounds candidates: every player with a main line, both sides.
    players = sorted({p for (p, m, _l, _s) in snaps if m == "rebounds"})
    tallies: dict[str, Counter] = defaultdict(Counter)
    fired: dict[str, list[dict]] = defaultdict(list)
    unevaluable: list[str] = []
    price_lag_evidence_met = 0
    candidates_evaluated = 0
    gate_stops: Counter = Counter()
    complete: list[tuple[drafter.Pick, drafter.Draft]] = []
    outcomes_by_candidate: dict[tuple, str] = {}

    for player_l in players:
        line = main_line(snaps, player_l, "rebounds")
        if line is None:
            continue
        name = lower2name.get(player_l)
        if name is None:
            unevaluable.append(f"{player_l} (not in the banked game logs)")
            continue
        team = team_by_player.get(name)
        inj = inj_for(team) if team else None
        rotation_out = drafter._rotation_out(inj, slate) if inj else []
        log = ev_mod.load_game_log_full(
            name, slate, watch=tuple(n for n, _ in rotation_out))
        if log.n_games < 8:
            unevaluable.append(f"{name} ({log.n_games} banked games)")
            continue
        for side in ("over", "under"):
            snap = snaps.get((player_l, "rebounds", line, side))
            if snap is None:
                continue
            candidates_evaluated += 1
            ev = ev_mod.assemble_evidence(
                log, "rebounds", line, side,
                absentees=tuple(n for n, _ in rotation_out))
            pick = drafter.Pick(
                player=name, market="rebounds", line=line, side=side,
                probability=None, projection=None,
                lane="props taker desk (rebounds bridge)", game_date=slate,
                team_abbr=team,
            )
            outcomes = drafter.evaluate_theses(
                pick, ev, snap.best, inj, snap, rotation_out)
            for o in outcomes:
                tallies[o.type]["evaluated"] += 1
                if o.fired:
                    tallies[o.type]["fired"] += 1
                    fired[o.type].append({
                        "player": name, "team": team, "line": line,
                        "side": side, "snap": _snap_dict(snap),
                        "evidence": o.evidence, "text": o.text,
                    })
                else:
                    tallies[o.type][o.reason] += 1
                if o.type == "price_lag_panel" and snap.panel_prob is not None \
                        and snap.panel_prob > snap.best.implied + 0.02:
                    price_lag_evidence_met += 1
            # Completion attempt through the full pipeline. The gates
            # are the product: a stop here is a counted outcome, not
            # an error.
            try:
                draft = drafter.build_draft(pick)
            except drafter.DraftKilled as e:
                bucket = gate_bucket(str(e))
                gate_stops[bucket] += 1
                outcomes_by_candidate[(name, side)] = f"stopped at the gate: {bucket}"
                continue
            ok, failures = selfcheck.verify(pick, draft)
            if ok:
                complete.append((pick, draft))
                outcomes_by_candidate[(name, side)] = "completed the pipeline"
            else:
                gate_stops["selfcheck_failed"] += 1
                outcomes_by_candidate[(name, side)] = (
                    f"built but failed the self-check: {failures[0] if failures else 'unknown'}"
                )

        # Alt-line ladder for this player: every non-main rung, both
        # sides, priced off the banked distribution when one exists.
        dist = rp_mod.distribution_for(bank, "rebounds", name)
        _rung_pass("rebounds", player_l, name, team, inj, rotation_out,
                   log, snaps, dist, None, slate, line,
                   rung_tallies, rung_fired, rung_gate_stops,
                   rung_completed, rung_sides)

    # Assists / threes main lines: the same full pipeline as
    # rebounds (thesis evaluation on banked evidence, then
    # build_draft + self-check), priced off the distributions the
    # feed banked above. The claimed probability is the sanctioned
    # blend at the family's consumed weight; with no banked
    # distribution the pick carries no probability and stops at the
    # eligibility gate, exactly like a rebounds pick with no bridge
    # probability.
    fam_tallies: dict[str, dict[str, Counter]] = {}
    fam_fired: dict[str, dict[str, list[dict]]] = {}
    fam_gate_stops: dict[str, Counter] = {}
    fam_evaluated: Counter = Counter()
    fam_carried: Counter = Counter()
    fam_outcomes: dict[tuple, str] = {}
    fam_unevaluable: list[str] = []
    for fam in ("assists", "threes"):
        w_fam = _blend_weight(fam)
        fam_tallies[fam] = defaultdict(Counter)
        fam_fired[fam] = defaultdict(list)
        fam_gate_stops[fam] = Counter()
        for player_l in sorted({p for (p, m, _l, _s) in snaps if m == fam}):
            line = main_line(snaps, player_l, fam)
            if line is None:
                continue
            name = resolve_name(player_l)
            if name is None:
                fam_unevaluable.append(
                    f"{player_l} ({fam}: not in the banked game logs)")
                continue
            team = team_by_player.get(name)
            inj = inj_for(team) if team else None
            rotation_out = drafter._rotation_out(inj, slate) if inj else []
            log = ev_mod.load_game_log_full(
                name, slate, watch=tuple(n for n, _ in rotation_out))
            if log.n_games < 8:
                fam_unevaluable.append(
                    f"{name} ({fam}: {log.n_games} banked games)")
                continue
            dist = rp_mod.distribution_for(bank, fam, name)
            for side in ("over", "under"):
                snap = snaps.get((player_l, fam, line, side))
                if snap is None:
                    continue
                fam_evaluated[fam] += 1
                ev = ev_mod.assemble_evidence(
                    log, fam, line, side,
                    absentees=tuple(n for n, _ in rotation_out))
                rung = None
                rung_error = None
                if dist is not None:
                    try:
                        rung = rp_mod.price_rung(
                            dist, fam, line, side,
                            panel_prob=snap.panel_prob, blend_weight=w_fam)
                    except ValueError:
                        rung_error = "blend_gate"
                pick = drafter.Pick(
                    player=name, market=fam, line=line, side=side,
                    probability=rung.probability if rung else None,
                    projection=rung.projection if rung else None,
                    lane=dist.lane if dist is not None
                    else ("MOD-AST-v2" if fam == "assists" else "MOD-3PM-v2"),
                    game_date=slate, team_abbr=team,
                    model_probability=rung.model_probability
                    if rung is not None else None,
                    panel_prob=rung.panel_prob if rung is not None else None,
                    blend_weight=w_fam if rung is not None else None,
                    projection_source=(f"{dist.lane} distribution")
                    if rung is not None else None,
                )
                outcomes = drafter.evaluate_theses(
                    pick, ev, snap.best, inj, snap, rotation_out)
                for o in outcomes:
                    fam_tallies[fam][o.type]["evaluated"] += 1
                    if o.fired:
                        fam_tallies[fam][o.type]["fired"] += 1
                        fam_fired[fam][o.type].append({
                            "player": name, "team": team, "line": line,
                            "side": side, "snap": _snap_dict(snap),
                            "evidence": o.evidence, "text": o.text,
                        })
                    else:
                        fam_tallies[fam][o.type][o.reason] += 1
                if rung is not None:
                    fam_carried[fam] += 1
                if rung_error is not None:
                    # The sanctioned blend cannot be formed at this
                    # line (no panel probability): counted directly,
                    # the same verdict the rung pass returns for it.
                    fam_gate_stops[fam][rung_error] += 1
                    fam_outcomes[(fam, name, side)] = \
                        f"stopped at the gate: {rung_error}"
                    continue
                try:
                    draft = drafter.build_draft(pick)
                except drafter.DraftKilled as e:
                    bucket = gate_bucket(str(e))
                    fam_gate_stops[fam][bucket] += 1
                    fam_outcomes[(fam, name, side)] = \
                        f"stopped at the gate: {bucket}"
                    continue
                ok, failures = selfcheck.verify(pick, draft)
                if ok:
                    complete.append((pick, draft))
                    fam_outcomes[(fam, name, side)] = "completed the pipeline"
                else:
                    fam_gate_stops[fam]["selfcheck_failed"] += 1
                    fam_outcomes[(fam, name, side)] = (
                        "built but failed the self-check: "
                        f"{failures[0] if failures else 'unknown'}"
                    )

    # Assists / threes ladders: the same rung pass, on slates where a
    # lane has banked a sanctioned distribution for the family (the
    # AST/3PM slate-scorer feed writes distribution_bank/<slate>.json).
    # Until a distribution is banked, their ladders are
    # coverage-counted only. Blends form at the weight each family
    # consumes (see _blend_weight).
    for fam in ("assists", "threes"):
        if not bank.get(fam):
            continue
        for player_l in sorted({p for (p, m, _l, _s) in snaps if m == fam}):
            name = resolve_name(player_l)
            if name is None:
                continue
            dist = rp_mod.distribution_for(bank, fam, name)
            if dist is None:
                continue
            team = team_by_player.get(name)
            inj_f = inj_for(team) if team else None
            rot_f = drafter._rotation_out(inj_f, slate) if inj_f else []
            log_f = ev_mod.load_game_log_full(
                name, slate, watch=tuple(n for n, _ in rot_f))
            if log_f.n_games < 8:
                continue
            _rung_pass(fam, player_l, name, team, inj_f, rot_f, log_f,
                       snaps, dist, _blend_weight(fam), slate,
                       main_line(snaps, player_l, fam),
                       rung_tallies, rung_fired, rung_gate_stops,
                       rung_completed, rung_sides)

    # Volume cap + edge ranking over the completed rung drafts.
    kept_rungs = rp_mod.cap_rung_drafts(rung_completed)
    rung_drafts = [c.payload for c in kept_rungs]
    rung_stats = {
        "sides_evaluated": dict(rung_sides),
        "gate_stops": dict(rung_gate_stops),
        "completed": len(rung_completed),
        "kept": len(rung_drafts),
        "capped_out": len(rung_completed) - len(rung_drafts),
        "coverage": ladder_coverage,
        "tallies": {t: dict(c) for t, c in rung_tallies.items()},
        "fired": {t: recs for t, recs in rung_fired.items() if recs},
    }

    # Tape-only tallies for points (banned from claimed model
    # probability; no drafts from these). Assists and threes are
    # fully evaluated above, not tallied.
    fam_lines: dict[str, int] = {}
    soft_book_other = 0
    for market in ("points",):
        pls = sorted({p for (p, m, _l, _s) in snaps if m == market})
        fam_lines[market] = len(pls)
        for p in pls:
            L = main_line(snaps, p, market)
            if L is None:
                continue
            for side in ("over", "under"):
                s = snaps.get((p, market, L, side))
                if s and s.panel_prob is not None and s.panel_books >= 3 \
                        and s.best.implied <= s.panel_prob - 0.03 \
                        and s.second_best_implied is not None \
                        and s.second_best_implied >= s.best.implied + 0.02:
                    soft_book_other += 1

    fam_eval = {
        "tallies": fam_tallies, "fired": fam_fired,
        "gate_stops": fam_gate_stops, "evaluated": dict(fam_evaluated),
        "carried": dict(fam_carried), "outcomes": fam_outcomes,
        "unevaluable": fam_unevaluable,
    }
    _render(slate, gen_ts, tallies, fired, unevaluable, price_lag_evidence_met,
            fam_lines, soft_book_other, games, slate_ts, fresh_note,
            box_max_date, candidates_evaluated, gate_stops, complete,
            outcomes_by_candidate, rung_drafts=rung_drafts,
            rung_stats=rung_stats, feed_meta=feed_meta, fam_eval=fam_eval)

    # The queue: main-line drafts only (Luc, Dec 27, 2026). The
    # capped rung drafts are held at this posting step: drafted,
    # self-checked, rendered into the samples file above, and counted
    # in the run log below as rung_drafts_held. Empty means silent,
    # by design.
    posted = 0
    poster_error: str | None = None
    rung_held = len(rung_drafts)
    if dry_run:
        print(f"DRY RUN: would post {len(complete)} main-line draft(s) to "
              f"#tweet-queue; {rung_held} rung draft(s) held")
        for i, (_pick, draft) in enumerate(complete, 1):
            print(f"----- draft {i} of {len(complete)} -----")
            print(draft.text)
        if complete:
            print("----- end of drafts -----")
    else:
        posted, rung_held, poster_error = post_main_line_only(
            complete, rung_drafts)

    total_evaluated = candidates_evaluated + sum(fam_evaluated.values())
    entry = {
        "ts": gen_ts,
        "slate": slate,
        "dry_run": dry_run,
        "candidates_evaluated": candidates_evaluated,
        "candidates_evaluated_by_family": {
            "rebounds": candidates_evaluated,
            **{fam: fam_evaluated[fam] for fam in ("assists", "threes")},
        },
        "candidates_evaluated_total": total_evaluated,
        "gate_stops_by_family": {
            fam: dict(fam_gate_stops[fam]) for fam in ("assists", "threes")
        },
        "ast3pm_feed": feed_meta,
        "drafts_completed": len(complete),
        "rungs_evaluated": dict(rung_sides),
        "rung_gate_stops": dict(rung_gate_stops),
        "rung_drafts_completed": len(rung_completed),
        "rung_drafts_kept": len(rung_drafts),
        "rung_drafts_held": rung_held,
        "drafts_posted": posted,
        "gate_stops": dict(gate_stops),
        "unevaluable": len(unevaluable),
    }
    if poster_error is not None:
        entry["poster_error"] = poster_error
    with open(RUN_LOG, "a") as f:
        f.write(json.dumps(entry) + "\n")

    mode = "DRY RUN " if dry_run else ""
    print(
        f"{mode}slate {slate}: candidates evaluated {total_evaluated}, "
        f"drafts completed {len(complete)}, drafts posted {posted}, "
        f"gate stops {dict(gate_stops)}, "
        f"rungs evaluated {dict(rung_sides)}, "
        f"rung drafts held {rung_held} of {len(rung_completed)} completed, "
        f"rung gate stops {dict(rung_gate_stops)}"
        + (f", POSTER ERROR: {poster_error}" if poster_error else "")
    )
    return entry


def _render(slate, gen_ts, tallies, fired, unevaluable, price_lag_evidence_met,
            fam_lines, soft_book_other, games, slate_ts, fresh_note,
            box_max_date, candidates_evaluated, gate_stops, complete,
            outcomes_by_candidate, rung_drafts=(), rung_stats=None,
            feed_meta=None, fam_eval=None) -> None:
    def strength(rec: dict, ttype: str) -> float:
        e = rec["evidence"]
        if ttype == "absence_opportunity":
            return (e.get("min_without") or 0) - (e.get("season_min") or 0)
        if ttype in ("stale_price_lineup_change", "soft_book_outlier"):
            return (e.get("panel_prob") or 0) - (e.get("implied") or 0)
        if ttype == "outlier_overreaction":
            return (e.get("max_stat_last10") or 0)
        if ttype == "reputation_vs_production":
            return rec["line"] - (e.get("season_stat") or 0)
        if ttype == "rate_vs_role_mismatch":
            return (e.get("last5_min") or 0) - (e.get("season_min") or 0)
        return 0.0

    out: list[str] = []
    out.append(f"# Sample drafts and thesis evaluations: {slate} slate")
    out.append("")
    out.append(
        "Generated by the analysis-first tweet drafter "
        f"({gen_ts}). Main-line drafts that complete the pipeline "
        "and pass the self-check are posted to the Discord "
        "#tweet-queue for Luc's approval; rung drafts are held "
        "(shown below, never posted). Nothing posts to X "
        "automatically. A day with no complete main-line draft posts "
        "nothing."
    )
    out.append("")
    out.append("## Slate and source freshness (draft metadata)")
    out.append("")
    out.append(f"- Games on the slate: {', '.join(games)} ({len(games)} games).")
    out.append(f"- Prices: BestBook tape, newest slate batch {slate_ts}.")
    if fresh_note is not None:
        out.append(
            f"- Injuries: {fresh_note}. Only players listed Out "
            "on that report count as verified absences."
        )
    out.append(
        f"- Game logs: player_boxscores_master.csv, banked coverage "
        f"through {box_max_date}."
    )
    if feed_meta is not None:
        if feed_meta.get("error"):
            out.append(
                "- Assists/threes feed: the MOD-AST-v2 / MOD-3PM-v2 "
                f"slate scorer did not produce probabilities for this "
                f"slate ({feed_meta['error']}), so assists and threes "
                "candidates stopped at no_sanctioned_probability. No "
                "tape-derived number was substituted."
            )
        else:
            b = feed_meta.get("bridge") or {}
            out.append(
                "- Assists/threes feed: MOD-AST-v2 / MOD-3PM-v2 slate "
                f"scorer; features through {feed_meta.get('features_through')} "
                f"({feed_meta.get('feature_gap_days')} day(s) before the "
                f"slate; stated tolerance "
                f"{feed_meta.get('freshness_tolerance_days')}); "
                f"{feed_meta.get('scored_players')} player-games scored, "
                f"{feed_meta.get('banked_players', {}).get('assists', 0)} "
                "players banked per family; "
                f"identity bridge: {b.get('matched', 0)} matched, "
                f"{b.get('disambiguated', 0)} disambiguated, "
                f"{b.get('ambiguous', 0)} ambiguous and "
                f"{b.get('no_candidate', 0)} with no prior-season "
                "counterpart (those players start from the population "
                "prior, the engine's own cold start)."
            )
    carried = sum((fam_eval or {}).get("carried", {}).values())
    if complete or rung_drafts:
        out.append(
            f"- Probabilities: {len(complete) + len(rung_drafts)} "
            "candidate(s) carried a sanctioned probability from their "
            "lane and completed the pipeline today."
        )
    elif carried:
        out.append(
            f"- Probabilities: {carried} assists/threes candidate "
            "side(s) carried the sanctioned blend from the slate "
            "scorer today; none completed the pipeline. Rebounds "
            "candidates carried no probability in this runner and "
            "stopped at the eligibility gate."
        )
    else:
        out.append(
            "- Probabilities: no candidate carried a sanctioned "
            "probability from its lane today, so every candidate "
            "stopped at the eligibility gate. The thesis verdicts below "
            "are the library's evaluations on today's evidence."
        )
    out.append("")

    out.append("## Complete drafts")
    out.append("")
    if complete:
        for pick, draft in complete:
            out.append(f"### {pick.player} {pick.side.upper()} {pick.line:g} {pick.market}")
            out.append("")
            out.append("```")
            out.append(draft.text)
            out.append("```")
            out.append("")
            out.append("Self-check: PASS")
            out.append("")
    else:
        out.append(
            "None today. The pipeline completed no draft, so the "
            "#tweet-queue received nothing."
        )
        out.append("")

    if rung_stats is not None:
        out.append("## Alt-line ladder")
        out.append("")
        out.append(
            "Every non-main rung on the tape is thesis-evaluated and, "
            "when the owning lane has banked a sanctioned count "
            "distribution for the slate, priced off that distribution "
            "(rung_pricing) under the same gates as the main line. "
            "Completed rung drafts are capped per player, market, and "
            "side: the best rung by edge, plus a second rung only when "
            "its price differs materially from the best (implied "
            "probability at least 3 points apart), and ranked by edge "
            "against each rung's own price."
        )
        out.append("")
        cov = rung_stats["coverage"]
        for fam in ("rebounds", "assists", "threes", "points"):
            c = cov[fam]
            evaluated = rung_stats["sides_evaluated"].get(fam, 0)
            if fam == "points":
                status = ("banned at every rung; coverage counted only, "
                          "no rung evaluated for drafting")
            elif evaluated:
                status = f"{evaluated} rung side(s) evaluated"
            elif c["banked_distributions"]:
                status = ("distributions banked for "
                          f"{c['banked_distributions']} player(s); no "
                          "evaluable ladder rungs for them today")
            else:
                status = ("no sanctioned distribution banked for this "
                          "family today; rungs counted, not evaluated")
            out.append(
                f"- {fam}: {c['player_lines']} player-lines on the tape "
                f"across {c['players']} players ({c['alt_rungs']} alt "
                f"rungs beyond the main lines); {status}."
            )
        out.append("")
        if rung_drafts:
            out.append("### Alt-line drafts kept after the cap, ranked by edge "
                       "(held: not posted to the queue)")
            out.append("")
            for pick, draft in rung_drafts:
                out.append(
                    f"### {pick.player} {pick.side.upper()} {pick.line:g} "
                    f"{pick.market} (alt rung)")
                out.append("")
                out.append("```")
                out.append(draft.text)
                out.append("```")
                out.append("")
                out.append("Self-check: PASS")
                out.append("")
        else:
            out.append(
                f"No alt-line draft completed: "
                f"{rung_stats['completed']} rung candidate(s) completed "
                f"the pipeline before the cap, "
                f"{rung_stats['kept']} kept."
            )
            out.append("")
        if rung_stats["gate_stops"]:
            out.append("Rung gate stops:")
            out.append("")
            for reason, count in sorted(
                    rung_stats["gate_stops"].items(), key=lambda kv: -kv[1]):
                out.append(f"- {reason}: {count} rung side(s)")
            out.append("")
        fired_rungs = rung_stats["fired"]
        if fired_rungs:
            out.append("Thesis fires on rungs (no draft follows without "
                       "a sanctioned probability):")
            out.append("")
            for ttype, recs in fired_rungs.items():
                out.append(
                    f"- **{ttype}**: fired on {len(recs)} rung side(s), e.g. "
                    + ", ".join(
                        f"{r['player']} {r['side']} {r['line']:g} {r['family']}"
                        for r in recs[:3])
                    + "."
                )
            out.append("")

    out.append("## Gate stops")
    out.append("")
    if gate_stops:
        for reason, count in gate_stops.most_common():
            out.append(f"- rebounds {reason}: {count} candidate side(s)")
    if fam_eval is not None:
        for fam in ("assists", "threes"):
            for reason, count in fam_eval["gate_stops"][fam].most_common():
                out.append(f"- {fam} {reason}: {count} candidate side(s)")
    if not gate_stops and not any(
            (fam_eval or {}).get("gate_stops", {}).get(f)
            for f in ("assists", "threes")):
        out.append("- None: every evaluated candidate completed.")
    out.append("")

    out.append("## Thesis verdicts on today's rebounds candidates")
    out.append("")
    uneval_disp = [
        u.replace("(not in the banked game logs)",
                  "(the tape's name form has no match in the banked game logs)")
        for u in unevaluable
    ]
    out.append(
        f"Evaluated {candidates_evaluated} candidate sides (every "
        "rebounds main line on the tape, over and under). "
        + (f"Unevaluable: {'; '.join(uneval_disp)}." if uneval_disp else "")
    )
    out.append("")
    type_order = [t for t, _c, _r in drafter.THESIS_LIBRARY]
    for ttype in type_order:
        recs = fired.get(ttype, [])
        if not recs:
            continue
        best = max(recs, key=lambda r: strength(r, ttype))
        s = best["snap"]
        out.append(f"### {ttype}: fired on {len(recs)} candidate(s)")
        out.append("")
        out.append(
            f"Clearest case: {best['player']} ({best['team']}) "
            f"{best['side'].upper()} {best['line']:g} rebounds, best price "
            f"{s['american']:+d} at {s['book']} "
            f"(implied {fmt_pct(s['implied'])}"
            + (f", tape panel {fmt_pct(s['panel_prob'])} across "
               f"{s['panel_books']} books" if s['panel_prob'] is not None else "")
            + ")."
        )
        out.append("")
        out.append(f"Thesis as it would print: \"{best['text']}\"")
        out.append("")
        evd = {k: (round(v, 3) if isinstance(v, float) else v)
               for k, v in best["evidence"].items()}
        out.append(f"Evidence the check required and found: {evd}.")
        out.append("")
        outcome = outcomes_by_candidate.get(
            (best["player"], best["side"]), "not recorded")
        out.append(f"Pipeline outcome: {outcome}.")
        gap = (s["panel_prob"] or 0) - (s["implied"] or 0)
        if ttype in ("stale_price_lineup_change", "soft_book_outlier") \
                and abs(gap) > 0.25:
            out.append(
                "Caution on the price itself: a gap this wide usually "
                "means the best price is a stale single-book tape row "
                "rather than a tradeable quote. The check's job is to "
                "surface exactly that; no draft resulted either way."
            )
        out.append("")
        others = [r for r in recs if r is not best]
        if others:
            out.append(
                "Also fired on: "
                + ", ".join(
                    f"{r['player']} {r['side']} {r['line']:g}" for r in others)
                + "."
            )
            out.append("")

    if fam_eval is not None:
        out.append("## Thesis verdicts on today's assists and threes candidates")
        out.append("")
        out.append(
            "Assists and threes main lines run through the same "
            "thesis library and the same build_draft + self-check "
            "pipeline as rebounds, priced as the sanctioned blend "
            "from the slate scorer's banked distributions (assists "
            f"at {_blend_weight('assists'):.0%}, threes at "
            f"{_blend_weight('threes'):.0%} model weight, stated in "
            "any draft)."
        )
        out.append("")
        fam_uneval = fam_eval["unevaluable"]
        if fam_uneval:
            out.append(
                "Unevaluable: " + "; ".join(
                    u.replace("(not in the banked game logs)",
                              "(the tape's name form has no match in "
                              "the banked game logs)")
                    for u in fam_uneval) + "."
            )
            out.append("")
        for fam in ("assists", "threes"):
            evaluated_f = fam_eval["evaluated"].get(fam, 0)
            out.append(f"### {fam}: {evaluated_f} candidate sides evaluated")
            out.append("")
            stops = fam_eval["gate_stops"][fam]
            if stops:
                out.append(
                    "Gate stops: " + ", ".join(
                        f"{r} {c}" for r, c in stops.most_common()) + "."
                )
                out.append("")
            for ttype in type_order:
                recs = fam_eval["fired"][fam].get(ttype, [])
                if not recs:
                    continue
                best = max(recs, key=lambda r: strength(r, ttype))
                s = best["snap"]
                out.append(f"#### {ttype}: fired on {len(recs)} candidate(s)")
                out.append("")
                out.append(
                    f"Clearest case: {best['player']} ({best['team']}) "
                    f"{best['side'].upper()} {best['line']:g} {fam}, best "
                    f"price {s['american']:+d} at {s['book']} "
                    f"(implied {fmt_pct(s['implied'])}"
                    + (f", tape panel {fmt_pct(s['panel_prob'])} across "
                       f"{s['panel_books']} books"
                       if s['panel_prob'] is not None else "")
                    + ")."
                )
                out.append("")
                out.append(f"Thesis as it would print: \"{best['text']}\"")
                out.append("")
                outcome = fam_eval["outcomes"].get(
                    (fam, best["player"], best["side"]), "not recorded")
                out.append(f"Pipeline outcome: {outcome}.")
                out.append("")
            for ttype in type_order:
                t = fam_eval["tallies"][fam][ttype]
                if t.get("fired"):
                    continue
                reasons = [(r, c) for r, c in t.items()
                           if r not in ("evaluated", "fired")]
                reasons.sort(key=lambda x: -x[1])
                why = "; ".join(
                    f"{r} ({c} candidate sides)" for r, c in reasons[:3])
                out.append(
                    f"- **{ttype}** ({fam}): evaluated "
                    f"{t.get('evaluated', 0)} candidate sides, fired 0. {why}."
                )
            out.append("")

    out.append("## Thesis types that could not fire today, and why")
    out.append("")
    for ttype in type_order:
        t = tallies[ttype]
        if t.get("fired"):
            continue
        reasons = [(r, c) for r, c in t.items()
                   if r not in ("evaluated", "fired")]
        reasons.sort(key=lambda x: -x[1])
        why = "; ".join(f"{r} ({c} candidate sides)" for r, c in reasons[:3])
        extra = ""
        if ttype == "price_lag_panel":
            extra = (
                f" The price-versus-panel half of its evidence was met on "
                f"{price_lag_evidence_met} candidate sides; only the "
                "probability is missing."
            )
        out.append(f"- **{ttype}**: evaluated {t.get('evaluated', 0)} candidate "
                   f"sides, fired 0. {why}.{extra}")
    out.append(
        f"- **soft_book_outlier** also fired {soft_book_other} time(s) on "
        "points main lines in a tape-only tally; points is banned from "
        "claimed model probability and produces no draft here."
    )
    if fam_eval is not None:
        out.append(
            f"- Family coverage on today's tape: assists "
            f"{fam_eval['evaluated'].get('assists', 0)} candidate sides "
            f"thesis-evaluated, threes "
            f"{fam_eval['evaluated'].get('threes', 0)}, points "
            f"{fam_lines.get('points', 0)} players tape-tallied only "
            "(main lines)."
        )
    out.append("")

    (HERE / f"samples-{slate}.md").write_text("\n".join(out))
    print(f"samples-{slate}.md written")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Daily tweet-drafter queue run.")
    ap.add_argument("--slate", default=None,
                    help="slate date YYYY-MM-DD (default: today, America/Chicago)")
    ap.add_argument("--dry-run", action="store_true",
                    help="print what would be posted; never call the webhook")
    args = ap.parse_args(argv)
    slate = args.slate or datetime.now(ZoneInfo("America/Chicago")).date().isoformat()
    entry = run(slate, args.dry_run)
    return 2 if entry.get("poster_error") else 0


if __name__ == "__main__":
    sys.exit(main())
