"""Generate samples-2026-12-02.md: tonight's slate through the upgraded
drafter.

What this does, honestly:
- Scans tonight's (2026-12-02) BestBook tape for the prop families the
  drafter speaks, builds newest-batch snapshots, and evaluates the
  full thesis library on every rebounds candidate (the desk family),
  with evidence assembled from the banked game logs (coverage through
  2026-11-28) and the desk's banked official injury reports.
- Records the pipeline outcome for each candidate. Tonight that
  outcome is a gate kill for every candidate: no lane has banked a
  sanctioned probability for tonight's slate (the bridge daemon hit
  its hard stop at 2026-12-02T06:00Z, the desk's probability slates
  are empty today, and the Dec 2 refit lanes have no live slate
  scorer; their first live use is the Dec 7-12 shadow race). The
  thesis verdicts below are the library's real evaluations on
  tonight's evidence; the drafts cannot complete without a
  probability, and this file does not pretend otherwise.
- Demonstrates the completed anatomy on the Dec 1 Eason pick, which
  carries a sanctioned bridge probability and a sourced price of
  record, re-run through the upgraded pipeline.
- Demonstrates the projection line exactly as the drafter now renders
  it, on a real MOD-REB-v2 graded row (its mu is the lane's published
  projection), labeled as a format demonstration, not a draft.

Run with ~/workspace/.minutes-venv/bin/python. Before running, the
operator syncs today's injury reports with the desk's own sync
(~/.build1-venv/bin/python, modeling.build1.rebounds_shadow).
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import drafter
import evidence as ev_mod
import selfcheck

HERE = Path(__file__).parent
SLATE = "2026-12-02"
TAPE_MARKETS = {
    "player_rebounds": "rebounds",
    "player_assists": "assists",
    "player_threes": "threes",
    "player_points": "points",
}


def name_maps() -> tuple[dict, dict, dict]:
    """lower-name -> box-master name, player_id -> name, name -> team."""
    lower2name: dict[str, str] = {}
    id2name: dict[int, str] = {}
    team_by_player: dict[str, tuple[str, str]] = {}
    cols = ["name", "player_id", "team_abbr", "date", "season_year"]
    for chunk in pd.read_csv(ev_mod.BOX_CSV, usecols=cols, chunksize=400_000,
                             low_memory=False):
        for row in chunk.itertuples(index=False):
            lower2name.setdefault(str(row.name).lower(), str(row.name))
            try:
                id2name[int(row.player_id)] = str(row.name)
            except Exception:
                pass
            if int(row.season_year) == 2026:
                cur = team_by_player.get(str(row.name))
                if cur is None or str(row.date) > cur[0]:
                    team_by_player[str(row.name)] = (str(row.date), str(row.team_abbr))
    return lower2name, id2name, {k: v[1] for k, v in team_by_player.items()}


def tape_scan() -> tuple[dict, str, list[str]]:
    """Newest-batch snapshots for tonight's slate, keyed
    (player_lower, market, line, side) -> TapeSnapshot, plus the slate
    batch timestamp and the game list."""
    raw_rows: dict[tuple, list[dict]] = defaultdict(list)
    batch_t: dict[tuple, float] = {}
    games: set[str] = set()
    slate_ts = ""
    with open(ev_mod.TAPE) as f:
        for raw in f:
            if f"nba:{SLATE}-" not in raw:
                continue
            try:
                row = json.loads(raw)
            except Exception:
                continue
            if row.get("market") not in TAPE_MARKETS or row.get("american") is None \
                    or row.get("removed"):
                continue
            ev = str(row.get("bb_event") or "")
            if not ev.startswith(f"nba:{SLATE}-"):
                continue
            games.add(ev.replace(f"nba:{SLATE}-", ""))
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


def fmt_pct(p: float) -> str:
    return f"{p * 100:.1f}%"


CACHE = HERE / "scan_cache_2026-12-02.json"


def _snap_dict(s) -> dict:
    return {
        "american": s.best.american, "book": s.best.book,
        "implied": s.best.implied, "panel_prob": s.panel_prob,
        "panel_books": s.panel_books,
    }


def main() -> None:
    gen_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lower2name, id2name, team_by_player = name_maps()

    if CACHE.exists():
        cache = json.loads(CACHE.read_text())
        tallies = {k: Counter(v) for k, v in cache["tallies"].items()}
        fired = cache["fired"]
        unevaluable = cache["unevaluable"]
        price_lag_evidence_met = cache["price_lag_evidence_met"]
        fam_lines = cache["fam_lines"]
        soft_book_other = cache["soft_book_other"]
        games = cache["games"]
        slate_ts = cache["slate_ts"]
        fresh_note = cache["fresh_note"]
        _render(gen_ts, tallies, fired, unevaluable, price_lag_evidence_met,
                fam_lines, soft_book_other, games, slate_ts, fresh_note,
                id2name)
        return

    snaps, slate_ts, games = tape_scan()

    # Injury contexts per team on tonight's slate, cached.
    inj_cache: dict[str, ev_mod.InjuryContext] = {}

    def inj_for(team: str) -> ev_mod.InjuryContext:
        if team not in inj_cache:
            inj_cache[team] = ev_mod.injury_context(team, "__no_pick__", SLATE)
        return inj_cache[team]

    teams_tonight = sorted({t for g in games for t in g.split("-")})
    for t in teams_tonight:
        inj_for(t)
    fresh = max(
        (c for c in inj_cache.values() if c.covered),
        key=lambda c: c.report_ts or "",
        default=None,
    )

    # Rebounds candidates: every player with a main line, both sides.
    players = sorted({p for (p, m, _l, _s) in snaps if m == "rebounds"})
    tallies: dict[str, Counter] = defaultdict(Counter)
    fired: dict[str, list[dict]] = defaultdict(list)
    unevaluable: list[str] = []
    price_lag_evidence_met = 0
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
        rotation_out = drafter._rotation_out(inj, SLATE) if inj else []
        log = ev_mod.load_game_log_full(
            name, SLATE, watch=tuple(n for n, _ in rotation_out))
        if log.n_games < 8:
            unevaluable.append(f"{name} ({log.n_games} banked games)")
            continue
        for side in ("over", "under"):
            snap = snaps.get((player_l, "rebounds", line, side))
            if snap is None:
                continue
            ev = ev_mod.assemble_evidence(
                log, "rebounds", line, side,
                absentees=tuple(n for n, _ in rotation_out))
            pick = drafter.Pick(
                player=name, market="rebounds", line=line, side=side,
                probability=None, projection=None,
                lane="props taker desk (rebounds bridge)", game_date=SLATE,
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

    # Tape-only tallies for the other families.
    fam_lines: dict[str, int] = {}
    soft_book_other = 0
    for market in ("assists", "threes", "points"):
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

    fresh_note = fresh.coverage_note if fresh is not None else None
    CACHE.write_text(json.dumps({
        "tallies": {k: dict(v) for k, v in tallies.items()},
        "fired": fired,
        "unevaluable": unevaluable,
        "price_lag_evidence_met": price_lag_evidence_met,
        "fam_lines": fam_lines,
        "soft_book_other": soft_book_other,
        "games": games,
        "slate_ts": slate_ts,
        "fresh_note": fresh_note,
    }, indent=1))
    print("scan cached:", {k: dict(v) for k, v in tallies.items()})
    _render(gen_ts, tallies, fired, unevaluable, price_lag_evidence_met,
            fam_lines, soft_book_other, games, slate_ts, fresh_note,
            id2name)


def _render(gen_ts, tallies, fired, unevaluable, price_lag_evidence_met,
            fam_lines, soft_book_other, games, slate_ts, fresh_note,
            id2name) -> None:
    # --- writeups: clearest fired candidate per thesis type -----------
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
    out.append(f"# Sample drafts and thesis evaluations: {SLATE} slate")
    out.append("")
    out.append(
        "Generated by the upgraded analysis-first tweet drafter "
        f"({gen_ts}). Nothing here posts anywhere; drafts are for "
        "Luc's approval."
    )
    out.append("")
    out.append("## Slate and source freshness (draft metadata)")
    out.append("")
    out.append(f"- Games tonight: {', '.join(games)} ({len(games)} games).")
    out.append(f"- Prices: BestBook tape, newest slate batch {slate_ts}.")
    if fresh_note is not None:
        out.append(
            f"- Injuries: {fresh_note}. Only players listed Out "
            "on that report count as verified absences."
        )
    out.append(
        "- Game logs: player_boxscores_master.csv, coverage through "
        "2026-11-28 (the Nov 29 to Dec 1 games are not in the banked "
        "log yet, so season and recent-form numbers run through Nov 28)."
    )
    out.append(
        "- Probabilities: no lane has banked a sanctioned probability "
        "for tonight's slate. The bridge daemon hit its hard stop at "
        "2026-12-02T06:00Z after banking the Nov 30 and Dec 1 slates, "
        "the desk's probability slates are empty today, and the Dec 2 "
        "refit lanes (assists and threes blends, the rebounds rebuild) "
        "have no live slate scorer yet; their first live use is the "
        "Dec 7-12 shadow race. Every candidate below therefore stops "
        "at the eligibility gate, and the thesis verdicts are shown "
        "because the library's evaluations on tonight's evidence are "
        "the deliverable that can honestly exist tonight."
    )
    out.append("")
    out.append("## Thesis verdicts on tonight's rebounds candidates")
    out.append("")
    uneval_disp = [
        u.replace("(not in the banked game logs)",
                  "(the tape's name form has no match in the banked game logs)")
        for u in unevaluable
    ]
    out.append(
        f"Evaluated {tallies['absence_opportunity']['evaluated']} candidate "
        "sides (every rebounds main line on the tape, over and under). "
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
        out.append(
            "Pipeline outcome: killed at the eligibility gate, no "
            "sanctioned probability banked for tonight's slate."
        )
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

    out.append("## Thesis types that could not fire tonight, and why")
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
        "assists, threes, and points main lines in a tape-only tally; "
        "those families produce no draft tonight either (assists and "
        "threes have no live scorer to supply the model half of their "
        "blend; points is banned from claimed model probability)."
    )
    out.append(
        f"- Family line counts on tonight's tape: assists "
        f"{fam_lines.get('assists', 0)} players, threes "
        f"{fam_lines.get('threes', 0)}, points {fam_lines.get('points', 0)} "
        "(main lines)."
    )
    out.append("")

    # --- anatomy demo: the Dec 1 Eason pick through the new pipeline --
    demos = json.loads((HERE / "demo_picks.json").read_text())
    eason = next(d for d in demos if d["name"] == "eason_dec1_live")
    raw = dict(eason["pick"])
    if raw.get("sourced_price"):
        raw["sourced_price"] = ev_mod.PriceQuote(**raw["sourced_price"])
    pick = drafter.Pick(**raw)
    draft = drafter.build_draft(pick)
    ok, failures = selfcheck.verify(pick, draft)
    out.append("## Completed draft through the upgraded pipeline (Dec 1 reconstruction)")
    out.append("")
    out.append(
        "Tonight's slate yields no completable draft, so the completed "
        "anatomy is demonstrated on the Dec 1 Tari Eason desk fire, "
        "which carries a sanctioned bridge probability (54.9%) and a "
        "sourced price of record. Note what the upgrade adds: the "
        "thesis is typed (price_lag_panel in the trace), the usage "
        "bullet is computed, the usage caveat fires on the same data, "
        "and the injury context comes from the desk's banked official "
        "reports with its freshness in the trace."
    )
    out.append("")
    out.append("```")
    out.append(draft.text)
    out.append("```")
    out.append("")
    out.append(f"Self-check: {'PASS' if ok else 'FAIL'}"
               + ("" if ok else f" ({failures})"))
    out.append("")
    out.append(
        f"Trace metadata: thesis_type={draft.trace.get('thesis_type')}, "
        f"injuries={draft.trace.get('injuries')}"
    )
    out.append("")

    # --- projection line format demo on a real REB-v2 graded row -----
    graded = pd.read_parquet(
        "/home/hatch/workspace/beezy/mod-reb-v2/outputs/graded_rows.parquet")
    pool = graded[
        (graded["season_start"] == 2025)
        & graded["mu_y"].notna() & graded["p_model"].notna()
        & graded["p_cons"].notna()
        & ((graded["mu_y"] - graded["line"]).abs() >= 1.5)
    ].copy()
    if pool.empty:
        pool = graded[graded["mu_y"].notna() & graded["p_model"].notna()
                      & graded["p_cons"].notna()].copy()
    pool["_d"] = (pool["mu_y"] - pool["line"]).abs()
    pool = pool.sort_values("_d", ascending=False).head(12)
    # The graded rows carry stats.nba.com person ids; the box master
    # keys players by UUID. Resolve the demo row's name by matching
    # the row's date and realized rebounds (y) in the box master.
    want_dates = {str(d)[:10] for d in pool["game_date"]}
    day_rows: dict[str, list[dict]] = defaultdict(list)
    for chunk in pd.read_csv(
            ev_mod.BOX_CSV, usecols=["date", "name", "minutes", "rebounds"],
            chunksize=300_000, low_memory=False):
        for row in chunk.itertuples(index=False):
            if str(row.date) in want_dates:
                mm, _, ss = str(row.minutes).partition(":")
                try:
                    mins = int(mm) + int(ss or 0) / 60.0
                except Exception:
                    mins = 0.0
                day_rows[str(row.date)].append(
                    {"name": str(row.name), "rebounds": float(row.rebounds),
                     "minutes": mins})
    cand = None
    pname = None
    for _, row in pool.iterrows():
        matches = [r for r in day_rows.get(str(row["game_date"])[:10], [])
                   if r["rebounds"] == float(row["y"])]
        if len(matches) == 1:
            cand, pname = row, matches[0]["name"]
            break
        if matches:
            best = min(matches,
                       key=lambda r: abs(r["minutes"] - float(row["exp_minutes"])))
            if abs(best["minutes"] - float(row["exp_minutes"])) < 12:
                cand, pname = row, best["name"]
                break
    if cand is None:
        raise SystemExit("could not resolve a demo row name from the box master")
    demo_pick = drafter.Pick(
        player=pname, market="rebounds", line=float(cand["line"]),
        side="over", probability=None, projection=float(cand["mu_y"]),
        lane="MOD-REB-v2", game_date=str(cand["game_date"])[:10],
        projection_source="MOD-REB-v2 graded row (mu_y)",
    )
    out.append("## Projection line: format demonstration on a real model row")
    out.append("")
    out.append(
        "No lane that prices tonight publishes a stat projection for "
        "tonight, so no tonight draft can carry the projection line. "
        "The line itself is implemented and renders exactly as below, "
        "computed from a real MOD-REB-v2 graded row "
        f"({pname}, game {int(cand['game_id'])}, {str(cand['game_date'])[:10]}; "
        "the name is resolved by matching the row's realized rebounds "
        "for that date in the box-score master, since the lane keys "
        "players by league person id and the master by UUID): "
        f"line {float(cand['line']):g}, model mean (mu) "
        f"{float(cand['mu_y']):.2f}, calibrated probability "
        f"{float(cand['p_model']):.3f} against a consensus "
        f"{float(cand['p_cons']):.3f}. REB-v2's sanctioned role is the "
        "calibrated blend component for the Dec 7-12 shadow race; its "
        "raw probability is never consumed. This is a format "
        "demonstration on a graded historical row, not a draft."
    )
    out.append("")
    out.append("```")
    out.append(drafter.render_projection_line(demo_pick))
    out.append("```")
    out.append("")

    (HERE / "samples-2026-12-02.md").write_text("\n".join(out))
    print("samples-2026-12-02.md written")
    print("tallies:", {k: dict(v) for k, v in tallies.items()})
    print("unevaluable:", unevaluable)


if __name__ == "__main__":
    main()
