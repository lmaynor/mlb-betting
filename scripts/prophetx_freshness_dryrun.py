"""scripts/prophetx_freshness_dryrun.py -- MAK-04 four-part freshness dry run.

Runs the measurement the Dec 13, 2026 Neon freshness ruling requires
before the pregame fair-age ceiling can be locked, on banked BestBook
tape (ZERO venue contact; local files only):

  Part 1  Snapshot age vs underlying book age decomposition:
          (eval_ts - cache_write_ts) vs (eval_ts - latest underlying
          book tick ts), p50/p95/p99 across the two-sided main-rung
          candidate markets. Cache writes are emulated at the board-
          cache writer's ruled cadence (at most every 900s, OPS-140 /
          BOARD_CACHE_SAVE_S in bestbook_witness.py).
  Part 2  Age-bucketed pickoff & markout curve: candidate quotes
          bucketed by fair age (0-30s, 30-60s, 60-120s, 120-240s,
          240s+); per bucket: coverage, simulated pickoff breach rate
          at +60s / +5m (fair moving against the quote by more than
          the offset + maker-fee cushion), mean excess adverse move,
          and net closing markout after the 0.01 maker fee. Pass bar
          (ruling): tightest pregame cap keeping >= 75% coverage with
          adverse drift <= +0.50pp and net markout >= +0.50c.
  Part 3  Delta-trigger churn vs protection audit: resting quotes
          replayed under 0.5c / 1.0c / 1.5c drift-pull thresholds;
          replaces per market-hour (checked against the 1.2s ProphetX
          request pacing) vs toxic fills avoided / taken.
  Part 4  In-play latency audit: stream leg (recv_t - freshest
          exchange book_ts in the record) and eval leg (panel query
          wall time) measured from the same replay; the API pacing leg
          is the documented 1.2s constant. The cancel-CONFIRMATION leg
          has no usable banked observation (the one live cancel,
          Dec 13, sat in a reporting store whose watermark was frozen
          35+ minutes), so it is reported as UNMEASURABLE, never
          estimated: the end-to-end total cannot be certified against
          the ruling's 3.0s-5.0s bar.

Fair construction for parts 2-3 (the measurement the ruling asks for):
the production panel service invalidates a fair when any composing
book is older than 30s on its own clock (panel_fair AGE_LIMIT_S), so
service-valid fairs almost never exist at the 120-240s ages the ruling
wants bucketed -- that starvation is itself measured and reported
(share of candidate evals with a service-valid fair). The curve is
therefore built on the service's own per-book devigged output
(devigged_books) with the service's OTHER validity gates kept
(>= 3 Tier 1/2 non-self books, cross-book dispersion <= 3.0c, power
devig, weighted median) and only the 30s age gate relaxed -- the same
construction as the Lane B Pass C diagnostic. Fair age is the ruling's
part-1 clock: eval_ts - latest underlying book tick ts (a book's tick
ts is its price set-time per the panel service: `since`, else
`book_ts`, else receive time, for the older of its two sides).

Candidate markets are the quoter's scope: main-rung full-game Game
Lines (moneyline / spread / total) with a two-sided ProphetX book,
main rung = the rung whose normalized ProphetX mid is closest to 0.5
(the panel adapter's regrouping rule).

Tape: bestbook_stream_seg*.jsonl[.gz] segments whose records fall in
the --window; records are pre-filtered on raw bytes for the slate's
candidate line-id prefixes (plus resync/snapshot control records)
before JSON parsing, which preserves every record that can touch a
candidate line under PanelState's merge semantics.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mlb.execution.prophetx.fees import fee_per_stake  # noqa: E402
from mlb.execution.prophetx.panel_fairs import _load_panel_fair  # noqa: E402

BB_DIR = Path.home() / "workspace" / "beezy" / "bestbook-eval"
CACHE_WRITE_CADENCE_S = 900.0  # bestbook_witness BOARD_CACHE_SAVE_S (at most every 15 min)
QUOTE_OFFSET = 0.01            # quoter default quote_offset (probability points)
MAKER_FEE_COEF = 0.01          # published maker coefficient
API_PACING_S = 1.2             # ProphetX documented request pacing
EVAL_THROTTLE_S = 15.0         # min tape seconds between evals of one market group
QUOTE_SAMPLE_S = 60.0          # min tape seconds between part-2 candidate quotes per market
QUOTE_TTL_S = 3600.0           # quoter default quote_ttl_sec
DISPERSION_MAX_C = 3.0         # panel service validity gate (kept)
MIN_BOOKS = 3                  # panel service validity gate (kept)
AGE_BUCKETS = [(0.0, 30.0), (30.0, 60.0), (60.0, 120.0), (120.0, 240.0), (240.0, math.inf)]
CAPS = [30.0, 60.0, 120.0, 180.0, 240.0]
DRIFT_THRESHOLDS = [0.005, 0.010, 0.015]
GAME_LINE_TYPES = ("moneyline", "spread", "total")


def parse_iso(text: str) -> float:
    t = text.strip()
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    return datetime.fromisoformat(t).timestamp()


def pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    idx = min(len(s) - 1, max(0, math.ceil(q * len(s)) - 1))
    return s[idx]


def summarize(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "p50": None, "p95": None, "p99": None, "mean": None}
    return {
        "n": len(values),
        "p50": pct(values, 0.50),
        "p95": pct(values, 0.95),
        "p99": pct(values, 0.99),
        "mean": statistics.fmean(values),
    }


def bucket_of(age: float) -> int:
    for i, (lo, hi) in enumerate(AGE_BUCKETS):
        if lo <= age < hi:
            return i
    return len(AGE_BUCKETS) - 1


def segment_paths(t_lo: float, t_hi: float) -> list[Path]:
    """Segment files whose mtime window can intersect [t_lo, t_hi]."""
    out = []
    for p in sorted(BB_DIR.glob("bestbook_stream_seg*.jsonl*")):
        try:
            mt = p.stat().st_mtime
        except OSError:
            continue
        # a segment's records precede its close (mtime); segments run ~5 min,
        # so 700s of slack before t_lo covers the straddling segment
        if mt >= t_lo - 700 and mt <= t_hi + 3600:
            out.append(p)

    def segnum(p: Path) -> int:
        name = p.name
        digits = "".join(ch for ch in name.split("seg")[1].split(".")[0] if ch.isdigit())
        return int(digits) if digits else 0

    return sorted(out, key=segnum)


_RECV_T_RE = None


def _recv_t_of(raw: bytes) -> float | None:
    """Cheap recv_t extraction from the record head (records open with
    {"recv_t": ...}); avoids a full JSON parse for out-of-window rows."""
    global _RECV_T_RE
    if _RECV_T_RE is None:
        import re

        _RECV_T_RE = re.compile(rb'"recv_t":\s*([0-9.]+)')
    m = _RECV_T_RE.search(raw[:64])
    return float(m.group(1)) if m else None


def iter_window_records(paths: list[Path], needles: list[bytes], t_lo: float, t_hi: float):
    """Yield bank records in [t_lo, t_hi] whose raw bytes mention a needle."""
    ctrl = [b'"resync"', b'"snapshot"']
    for path in paths:
        opener = gzip.open if path.suffix == ".gz" else open
        try:
            with opener(path, "rb") as fh:
                for raw in fh:
                    rt = _recv_t_of(raw)
                    if rt is None or not (t_lo <= rt <= t_hi):
                        continue
                    if not any(n in raw for n in needles) and not any(c in raw for c in ctrl):
                        continue
                    try:
                        rec = json.loads(raw)
                    except (ValueError, UnicodeDecodeError):
                        continue
                    if rec.get("recv_t") is None:
                        continue
                    yield rec
        except (OSError, EOFError):
            continue


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mapping", default=str(BB_DIR / "bestbook_mapping_2026-12-17.json"))
    ap.add_argument("--window-start", default="2026-12-17T20:05:00Z")
    ap.add_argument("--window-end", default="2026-12-18T03:30:00Z")
    ap.add_argument("--leagues", default="nba,nhl")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    t_lo, t_hi = parse_iso(args.window_start), parse_iso(args.window_end)
    leagues = {s.strip() for s in args.leagues.split(",") if s.strip()}

    with open(args.mapping, "r", encoding="utf-8") as fh:
        mapping = json.load(fh)
    starts: dict[str, float] = {}
    events: set[str] = set()
    for entry in (mapping.get("by_our_code") or {}).values():
        if not isinstance(entry, dict):
            continue
        ev, st = entry.get("bb_event_id"), entry.get("start")
        if ev and st and entry.get("league") in leagues:
            ts = parse_iso(st)
            if t_lo - 4 * 3600 <= ts <= t_hi:  # slate whose pregame/in-play intersects the window
                starts[ev] = ts
                events.add(ev)
    if not events:
        print("no slate events in window", file=sys.stderr)
        return 2

    pf = _load_panel_fair()

    def line_filter(meta) -> bool:
        return (
            meta.get("bb_event") in events
            and meta.get("market") in GAME_LINE_TYPES
            and meta.get("period") == "full"
            and not meta.get("player")
        )

    svc = pf.FairService(line_filter=line_filter)
    for ev, ts in starts.items():
        svc.set_start(ev, ts)

    needles = [f"{ev}/{mtype}/full".encode() for ev in events for mtype in GAME_LINE_TYPES]
    paths = segment_paths(t_lo, t_hi)
    print(f"slate events: {len(events)}; segment files scanned: {len(paths)}", flush=True)

    # ---- replay state ---------------------------------------------------
    last_eval: dict[tuple[str, str], float] = {}
    last_quote_sample: dict[str, float] = {}
    fair_history: dict[str, list[tuple[float, float]]] = {}   # main line -> [(t, fair)]
    part1_snapshot_age: list[float] = []
    part1_latest_age: list[float] = []
    part1_oldest_age: list[float] = []
    part1_markets: set[str] = set()
    evals_total = 0
    evals_service_valid = 0
    quotes: list[dict] = []                                    # part 2 candidates
    resting: dict[tuple[str, float], dict | None] = {}         # part 3, per (market, threshold)
    churn = {thr: {"replaces": 0, "avoided": 0, "taken": 0, "expired": 0, "resting_s": 0.0}
             for thr in DRIFT_THRESHOLDS}
    stream_latency: list[float] = []                           # part 4
    eval_wall: list[float] = []
    n_records = 0
    first_t: float | None = None

    def cache_write_before(t: float) -> float:
        base = first_t if first_t is not None else t_lo
        return base + math.floor((t - base) / CACHE_WRITE_CADENCE_S) * CACHE_WRITE_CADENCE_S

    def px_mid(line_id: str) -> float | None:
        ls = svc.state.lines.get(line_id)
        if ls is None:
            return None
        py = ls["prices"].get(("px", "yes"))
        pn = ls["prices"].get(("px", "no"))
        if not py or not pn or py.get("prob") is None or pn.get("prob") is None:
            return None
        denom = py["prob"] + pn["prob"]
        if denom <= 0:
            return None
        return py["prob"] / denom

    def main_rung(event: str, mtype: str) -> str | None:
        best, best_dist = None, None
        for lid, ls in svc.state.lines.items():
            meta = ls["meta"]
            if meta["bb_event"] != event or meta["market"] != mtype:
                continue
            mid = px_mid(lid)
            if mid is None:
                continue
            dist = abs(mid - 0.5)
            if best_dist is None or dist < best_dist or (dist == best_dist and lid < best):
                best, best_dist = lid, dist
        return best

    def evaluate_group(event: str, mtype: str, t: float) -> None:
        nonlocal evals_total, evals_service_valid
        line_id = main_rung(event, mtype)
        if line_id is None:
            return
        start = starts[event]
        phase = svc.phase_of(event, t)
        wall0 = time.perf_counter()
        books = svc.devigged_books(line_id, "prophetx", t, phase)
        detail = svc.fair("prophetx", event, line_id, as_of=t)
        wall = time.perf_counter() - wall0
        evals_total += 1
        if detail.get("valid"):
            evals_service_valid += 1

        ages_all = [b["age_s"] for b in books.values() if b.get("age_s") is not None]
        usable = [b for b in books.values() if b.get("prob") is not None]
        fair = None
        fair_age = None
        if len(usable) >= MIN_BOOKS:
            probs = [b["prob"] for b in usable]
            if (max(probs) - min(probs)) * 100.0 <= DISPERSION_MAX_C:
                fair = pf.weighted_median([(b["prob"], b["weight"]) for b in usable])
                used_ages = [b["age_s"] for b in usable if b.get("age_s") is not None]
                if used_ages:
                    fair_age = min(used_ages)
        if fair is not None:
            fair_history.setdefault(line_id, []).append((t, float(fair)))

        if phase == "inplay":
            eval_wall.append(wall)
            return

        # part 1: pregame decomposition on the main-rung candidate market
        if ages_all:
            part1_markets.add(line_id)
            part1_snapshot_age.append(t - cache_write_before(t))
            part1_latest_age.append(min(ages_all))
            part1_oldest_age.append(max(ages_all))

        mins_to_start = (start - t) / 60.0
        if fair is None or fair_age is None or not (15.0 <= mins_to_start <= 240.0):
            return

        # part 2 candidate sampling
        if t - last_quote_sample.get(line_id, -1e18) >= QUOTE_SAMPLE_S:
            last_quote_sample[line_id] = t
            drag0 = fee_per_stake(fair)
            drag1 = fee_per_stake(1.0 - fair)
            quotes.append({
                "line": line_id, "event": event, "t": t, "start": start,
                "fair": fair, "fair_age": fair_age, "bucket": bucket_of(fair_age),
                "target0": fair - QUOTE_OFFSET - drag0,
                "target1": (1.0 - fair) - QUOTE_OFFSET - drag1,
                "cushion0": QUOTE_OFFSET + drag0, "cushion1": QUOTE_OFFSET + drag1,
            })

        # part 3 resting simulation
        for thr in DRIFT_THRESHOLDS:
            key = (line_id, thr)
            r = resting.get(key)
            if r is None:
                resting[key] = {
                    "fair_q": fair, "t0": t, "start": start,
                    "cushion0": QUOTE_OFFSET + fee_per_stake(fair),
                    "cushion1": QUOTE_OFFSET + fee_per_stake(1.0 - fair),
                    "breached": False,
                }
                continue
            drift = fair - r["fair_q"]
            age_s = t - r["t0"]
            # pull check first (the cancel races the fill at the same eval)
            if abs(drift) >= thr:
                churn[thr]["replaces"] += 1
                churn[thr]["resting_s"] += age_s
                if not r["breached"]:
                    churn[thr]["avoided"] += 1
                resting[key] = None
                continue
            if (-drift > r["cushion0"]) or (drift > r["cushion1"]):
                if not r["breached"]:
                    r["breached"] = True
                    churn[thr]["taken"] += 1
                    churn[thr]["resting_s"] += age_s
                    resting[key] = None
                    continue
            if age_s >= QUOTE_TTL_S or t >= r["start"] - 900.0:
                churn[thr]["expired"] += 1
                churn[thr]["resting_s"] += age_s
                resting[key] = None

    for rec in iter_window_records(paths, needles, t_lo, t_hi):
        rt = float(rec["recv_t"])
        if first_t is None:
            first_t = rt
        n_records += 1
        msg = rec.get("msg") or {}
        # part 4 stream leg: freshest exchange book_ts carried by this record
        freshest_bt = None
        for line in msg.get("lines") or []:
            lid = line.get("id") or ""
            if not any(lid.startswith(ev + "/") for ev in events):
                continue
            for p in line.get("prices") or []:
                bt = p.get("book_ts")
                if bt and (freshest_bt is None or bt > freshest_bt):
                    freshest_bt = bt
        # attribute the sample to in-play only when any slate game has started
        if freshest_bt is not None and any(rt >= starts[ev] for ev in events):
            lat = rt - freshest_bt / 1000.0
            if 0.0 <= lat <= 120.0:
                stream_latency.append(lat)
        affected = svc.apply_record(rec)
        groups = set()
        for lid in affected:
            ls = svc.state.lines.get(lid)
            if ls is not None:
                groups.add((ls["meta"]["bb_event"], ls["meta"]["market"]))
        for (ev, mtype) in groups:
            if rt - last_eval.get((ev, mtype), -1e18) >= EVAL_THROTTLE_S:
                last_eval[(ev, mtype)] = rt
                evaluate_group(ev, mtype, rt)

    print(f"records folded: {n_records}; candidate markets (main-rung, px two-sided): "
          f"{len(part1_markets)}; evals: {evals_total}; service-valid fairs: {evals_service_valid}",
          flush=True)

    # ---- part 2 aggregation ----------------------------------------------
    def fair_at(line: str, t: float) -> float | None:
        hist = fair_history.get(line) or []
        lo, hi = 0, len(hist)
        while lo < hi:
            mid = (lo + hi) // 2
            if hist[mid][0] < t:
                lo = mid + 1
            else:
                hi = mid
        return hist[lo][1] if lo < len(hist) else None

    def closing_fair(q: dict) -> float | None:
        hist = fair_history.get(q["line"]) or []
        best = None
        for tt, ff in hist:
            if tt < q["start"]:
                best = ff
        return best

    def markout_c(q: dict, cf: float) -> float:
        m0 = (cf - q["target0"]) * 100.0 - MAKER_FEE_COEF * q["target0"] * (1 - q["target0"]) * 100.0
        m1 = ((1.0 - cf) - q["target1"]) * 100.0 - MAKER_FEE_COEF * q["target1"] * (1 - q["target1"]) * 100.0
        return 0.5 * (m0 + m1)

    bucket_rows = []
    for i, (lo, hi) in enumerate(AGE_BUCKETS):
        qs = [q for q in quotes if q["bucket"] == i]
        row = {"bucket": f"{int(lo)}-{int(hi) if hi != math.inf else '+'}s", "quotes": len(qs)}
        for horizon, key in ((60.0, "60s"), (300.0, "5m")):
            breaches, excess, n_h = 0, [], 0
            for q in qs:
                f2 = fair_at(q["line"], q["t"] + horizon)
                if f2 is None:
                    continue
                n_h += 1
                d = f2 - q["fair"]
                adv = max(-d - q["cushion0"], d - q["cushion1"], 0.0)
                if adv > 0.0:
                    breaches += 1
                    excess.append(adv * 100.0)
            row[f"n_{key}"] = n_h
            row[f"breach_rate_{key}"] = (breaches / n_h) if n_h else None
            row[f"mean_excess_adverse_pp_{key}"] = statistics.fmean(excess) if excess else 0.0
        markouts = []
        for q in qs:
            cf = closing_fair(q)
            if cf is not None:
                markouts.append(markout_c(q, cf))
        row["n_markout"] = len(markouts)
        row["mean_net_markout_c"] = statistics.fmean(markouts) if markouts else None
        bucket_rows.append(row)

    cap_rows = []
    total_q = len(quotes)
    for cap in CAPS:
        sub = [q for q in quotes if q["fair_age"] <= cap]
        cov = (len(sub) / total_q) if total_q else 0.0
        excess, n_h, markouts = [], 0, []
        for q in sub:
            f2 = fair_at(q["line"], q["t"] + 300.0)
            if f2 is not None:
                n_h += 1
                d = f2 - q["fair"]
                adv = max(-d - q["cushion0"], d - q["cushion1"], 0.0)
                if adv > 0.0:
                    excess.append(adv * 100.0)
            cf = closing_fair(q)
            if cf is not None:
                markouts.append(markout_c(q, cf))
        adv_pp = statistics.fmean(excess) if excess else 0.0
        mk = statistics.fmean(markouts) if markouts else None
        cap_rows.append({
            "cap_s": cap, "coverage_share": cov, "quotes": len(sub), "n_5m": n_h,
            "mean_excess_adverse_pp_5m": adv_pp, "mean_net_markout_c": mk,
            "passes_bar": bool(cov >= 0.75 and adv_pp <= 0.50 and mk is not None and mk >= 0.50),
        })
    passing = [r for r in cap_rows if r["passes_bar"]]
    chosen_cap = passing[0]["cap_s"] if passing else None

    # ---- part 3 aggregation ----------------------------------------------
    churn_rows = {}
    n_markets = len(part1_markets)
    for thr, c in churn.items():
        hours = c["resting_s"] / 3600.0
        rpm = (c["replaces"] / (hours * n_markets)) if hours > 0 and n_markets else None
        churn_rows[f"{thr * 100:.1f}c"] = {
            "replaces": c["replaces"], "toxic_avoided": c["avoided"], "toxic_taken": c["taken"],
            "expired_unfilled": c["expired"], "resting_market_hours": round(hours, 2),
            "replaces_per_market_hour": rpm,
            "pacing_seconds_per_market_hour": (rpm * 4 * API_PACING_S) if rpm is not None else None,
            "account_request_budget_per_hour": 3600.0 / API_PACING_S,
        }

    # ---- part 4 -------------------------------------------------------------
    stream_s = summarize(stream_latency)
    eval_s = summarize([w * 1000.0 for w in eval_wall])  # ms
    measurable_p95 = None
    if stream_s["p95"] is not None and eval_s["p95"] is not None:
        measurable_p95 = stream_s["p95"] + eval_s["p95"] / 1000.0 + API_PACING_S

    report = {
        "window": {"start": args.window_start, "end": args.window_end},
        "mapping": args.mapping,
        "slate_events": sorted(events),
        "records_folded": n_records,
        "candidate_markets_main_rung": len(part1_markets),
        "candidate_market_ids": sorted(part1_markets),
        "evals_total": evals_total,
        "evals_with_service_valid_fair": evals_service_valid,
        "service_valid_share": (evals_service_valid / evals_total) if evals_total else None,
        "part1_age_decomposition": {
            "cache_write_cadence_s_emulated": CACHE_WRITE_CADENCE_S,
            "snapshot_age_s": summarize(part1_snapshot_age),
            "underlying_latest_tick_age_s": summarize(part1_latest_age),
            "underlying_oldest_book_age_s": summarize(part1_oldest_age),
        },
        "part2_pickoff_markout": {
            "fair_construction": "panel devigged_books, >= 3 Tier 1/2 non-self books, dispersion <= 3.0c, "
                                 "weighted median; only the service's 30s age gate relaxed (see module docstring)",
            "candidate_quotes": total_q,
            "buckets": bucket_rows,
            "caps": cap_rows,
            "pass_bar": "tightest cap with coverage >= 75%, mean excess adverse drift (5m) <= +0.50pp, "
                        "mean net markout >= +0.50c",
            "chosen_pregame_cap_s": chosen_cap,
        },
        "part3_delta_churn": churn_rows,
        "part4_inplay_latency": {
            "stream_leg_recv_minus_freshest_book_ts_s": stream_s,
            "stream_leg_caveat": "book_ts is the exchange set-time of the freshest price in the record; on a "
                                 "poll-aggregated feed this mixes transport latency with time-since-last-"
                                 "change and is an upper bound on transport latency, not a pure measure",
            "eval_leg_panel_query_wall_ms": eval_s,
            "eval_leg_caveat": "measured on the shared, contended build VM during the replay; upper bound",
            "api_pacing_leg_s": API_PACING_S,
            "sum_of_measurable_legs_p95_s": measurable_p95,
            "cancel_confirmation_leg": "UNMEASURABLE: no banked observation exists (the Dec 13 live cancel's "
                                       "confirmation sat in a reporting store frozen 35+ minutes). The end-to-end "
                                       "total therefore cannot be certified against the ruling's 3.0s-5.0s bar; "
                                       "per the ruling, in-play quoting stays off / clock-stopped-only until a "
                                       "live cancel test measures the confirmation leg.",
        },
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=1)
    print(json.dumps({
        "part1_snapshot_p95": report["part1_age_decomposition"]["snapshot_age_s"]["p95"],
        "part1_latest_tick_p95": report["part1_age_decomposition"]["underlying_latest_tick_age_s"]["p95"],
        "part2_quotes": total_q,
        "chosen_pregame_cap_s": chosen_cap,
        "part4_measurable_p95_s": measurable_p95,
    }, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
