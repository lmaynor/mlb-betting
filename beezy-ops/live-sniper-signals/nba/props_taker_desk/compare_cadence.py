#!/usr/bin/env python3
"""OPS-87 Trim 1 — shadow-vs-live cadence comparison.

Reads the live desk's decision bank and the fast-cadence shadow's
decision bank over the SAME window and answers the three questions
the shadow run exists for:

  (a) Price age at decision time, new vs old (book_age_s carried on
      every written row).
  (b) Decision agreement on fire-class signals: episodes are
      (date, ticker, side) signal clusters; episodes only one desk
      produced are adjudicated against the freshest tape (the
      shadow tape, ~25 s granularity): the signaling row's own
      recorded model probability is repriced against the freshest
      book at the signal time. A signal whose edge survives at
      fresh prices was real; one whose edge is gone (or negative)
      at fresh prices was a stale-price phantom. Shadow-only
      episodes are additionally checked for persistence to the
      live desk's next decision time (a real edge the slow desk
      never saw vs a fleeting print).
  (c) Failure modes by cadence: witness misses (FIRE_NO_WITNESS
      share of trigger-passing rows), verification outcome mix,
      and the cycle-log counters (witness_none, PASS_STALE_BOOK,
      cycle errors, fetch failures).

Nothing here writes to either desk's files; it only reads.
"""
from __future__ import annotations

import argparse
import ast
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

DESK_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DESK_DIR))
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")

import desk as desk_mod  # noqa: E402
from mlb.execution.kalshi.fees import taker_fee  # noqa: E402

TRIGGER = 0.025          # desk_core.TRIGGER_NET_EDGE
EPISODE_GAP_S = 600.0    # signals closer than this are one episode
MATCH_TOL_S = 300.0      # cross-desk episode matching tolerance


def parse_ts(row: dict) -> float:
    if row.get("t"):
        return float(row["t"])
    return datetime.fromisoformat(
        str(row["ts"]).replace("Z", "+00:00")).timestamp()


def load_rows(path: Path, start: float, end: float) -> list[dict]:
    rows = []
    if not path.exists():
        return rows
    with open(path) as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if "ticker" not in r or "reason" not in r:
                continue
            t = parse_ts(r)
            if start <= t <= end:
                r["_t"] = t
                rows.append(r)
    return rows


def pct(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return float("nan")
    i = min(len(sorted_vals) - 1, int(len(sorted_vals) * q))
    return sorted_vals[i]


def age_stats(rows: list[dict]) -> dict:
    ages = sorted(r["book_age_s"] for r in rows if "book_age_s" in r)
    if not ages:
        return {"n": 0}
    return {"n": len(ages), "median": ages[len(ages) // 2],
            "p95": pct(ages, 0.95), "max": ages[-1], "min": ages[0]}


def is_fire_signal(r: dict) -> bool:
    """The contract triggered FIRE before verification/exposure
    rewrote the reason (verification rows) or stayed a fire."""
    if "verification" in r:
        return True
    return r["reason"] in ("FIRE", "FIRE_CAPPED_EXPOSURE",
                           "FIRE_BLOCKED_EXPOSURE",
                           "FIRE_SUPPRESSED_COOLDOWN")


def is_trigger(r: dict) -> bool:
    """The contract passed the desk's trigger edge bar (before the
    witness, blend, Kelly, verification, and exposure gates split
    the outcomes). Trigger-level agreement answers 'did both desks
    SEE the opportunity'; fire-signal agreement answers 'did both
    carry it to verification'."""
    if "verification" in r:
        return True
    return r["reason"] in ("FIRE", "FIRE_CAPPED_EXPOSURE",
                           "FIRE_BLOCKED_EXPOSURE",
                           "FIRE_SUPPRESSED_COOLDOWN",
                           "FIRE_BLOCKED_BLEND", "FIRE_NO_WITNESS")


def episodes(rows: list[dict], classifier=is_fire_signal) -> dict[tuple, list[dict]]:
    by_key: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        if classifier(r):
            by_key[(r["date"], r["ticker"], r["side"])].append(r)
    out: dict[tuple, list[dict]] = {}
    for key, rs in by_key.items():
        rs.sort(key=lambda r: r["_t"])
        clusters: list[list[dict]] = [[rs[0]]]
        for r in rs[1:]:
            if r["_t"] - clusters[-1][-1]["_t"] <= EPISODE_GAP_S:
                clusters[-1].append(r)
            else:
                clusters.append([r])
        for i, c in enumerate(clusters):
            out[key + (i,)] = c
    return out


class TapeIndex:
    """Freshest book per ticker from a books tape (rows carry the
    full orderbook). Lookup = last row at or before t."""

    def __init__(self, path: Path):
        self.rows: dict[str, list[tuple[float, dict]]] = defaultdict(list)
        if path.exists():
            with open(path) as f:
                for line in f:
                    try:
                        r = json.loads(line)
                    except Exception:
                        continue
                    self.rows[r["tk"]].append((float(r["t"]), r["ob"]))
        for tk in self.rows:
            self.rows[tk].sort(key=lambda x: x[0])

    def touch_at(self, tk: str, t: float):
        import bisect
        rows = self.rows.get(tk)
        if not rows:
            return None
        times = [x[0] for x in rows]
        i = bisect.bisect_right(times, t) - 1
        if i < 0:
            return None
        ts, ob = rows[i]
        yb, ya, d_yes, d_no = desk_mod.book_touch(ob)
        return {"t": ts, "yes_bid": yb, "yes_ask": ya,
                "d_yes": d_yes, "d_no": d_no}


def fresh_net_edge(row: dict, touch: dict | None) -> float | None:
    """The signaling row's recorded model probability repriced at
    the freshest book: net edge in probability points, or None if
    it cannot be computed."""
    if touch is None or row.get("p_model_side") is None:
        return None
    side = row["side"]
    ask = touch["yes_ask"] if side == "yes" else 1.0 - touch["yes_bid"]
    if not (math.isfinite(ask) and 0.0 < ask < 1.0):
        return None
    fee = taker_fee(ask, 1.0, multiplier=1.0)
    return row["p_model_side"] - ask - fee


def cycle_log_counts(path: Path, start: float, end: float) -> Counter:
    counts: Counter = Counter()
    if not path.exists():
        return counts
    for line in open(path):
        if "cycle:" not in line or "decisions=" not in line:
            continue
        try:
            ts = datetime.fromisoformat(
                line.split(" ", 1)[0].replace("Z", "+00:00")).timestamp()
        except Exception:
            continue
        if not (start <= ts <= end):
            continue
        try:
            d = ast.literal_eval(line.split("decisions=", 1)[1].strip())
        except Exception:
            continue
        for k, v in d.items():
            counts[k] += v
        counts["_cycles"] += 1
    return counts


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", required=True,
                    help="window start, ISO UTC")
    ap.add_argument("--end", required=True, help="window end, ISO UTC")
    ap.add_argument("--live-decisions", default=str(
        DESK_DIR / "shadow_decisions.jsonl"))
    ap.add_argument("--shadow-decisions", default=str(
        DESK_DIR / "shadow_fastcad" / "decisions.jsonl"))
    ap.add_argument("--shadow-tape", default=str(
        DESK_DIR / "shadow_fastcad" / "books.jsonl"))
    ap.add_argument("--live-log", default=str(
        DESK_DIR / "props_taker_desk.log"))
    ap.add_argument("--shadow-log", default=str(
        DESK_DIR / "shadow_fastcad" / "desk.log"))
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    start = datetime.fromisoformat(
        args.start.replace("Z", "+00:00")).timestamp()
    end = datetime.fromisoformat(
        args.end.replace("Z", "+00:00")).timestamp()

    live = load_rows(Path(args.live_decisions), start, end)
    shadow = load_rows(Path(args.shadow_decisions), start, end)
    tape = TapeIndex(Path(args.shadow_tape))

    report: dict = {
        "window": {"start": args.start, "end": args.end},
        "rows": {"live": len(live), "shadow": len(shadow)},
        "book_age_s": {"live": age_stats(live),
                       "shadow": age_stats(shadow)},
    }

    # (b) episode agreement + adjudication
    live_eps = episodes(live)
    shadow_eps = episodes(shadow)

    def ep_key(ep_id):
        return ep_id[:3]

    def ep_span(cluster):
        return cluster[0]["_t"], cluster[-1]["_t"]

    # Matching is per-episode overlap, NOT one-to-one: the fast
    # desk signals every ~35 s while an edge persists, so one
    # shadow episode routinely spans several live episodes of the
    # same contract (the live desk's own 600 s clustering splits
    # them at its sparse cadence). An episode counts as matched
    # when ANY episode of the other desk for the same contract
    # overlaps it within MATCH_TOL_S. (A one-to-one version of
    # this matcher mislabeled live episodes as "shadow missed"
    # when the shadow was in fact signaling the same contract at
    # the same time; spot checks against the banks caught it.)
    def overlaps(a0, a1, b0, b1):
        return b0 - MATCH_TOL_S <= a1 and a0 - MATCH_TOL_S <= b1

    shadow_only, live_only = [], []
    matched_shadow_eps = 0
    for sid, cluster in shadow_eps.items():
        s0, s1 = ep_span(cluster)
        if any(ep_key(lid) == ep_key(sid)
               and overlaps(s0, s1, *ep_span(lc))
               for lid, lc in live_eps.items()):
            matched_shadow_eps += 1
        else:
            shadow_only.append((sid, cluster))
    matched_live_eps = 0
    for lid, cluster in live_eps.items():
        l0, l1 = ep_span(cluster)
        if any(ep_key(sid) == ep_key(lid)
               and overlaps(l0, l1, *ep_span(sc))
               for sid, sc in shadow_eps.items()):
            matched_live_eps += 1
        else:
            live_only.append((lid, cluster))
    both = {"shadow_episodes_matched": matched_shadow_eps,
            "live_episodes_matched": matched_live_eps,
            "shadow_episodes_total": len(shadow_eps),
            "live_episodes_total": len(live_eps)}

    adjudicated = {"shadow_only": [], "live_only": []}
    for sid, cluster in shadow_only:
        row = cluster[0]
        t = row["_t"]
        edge_now = fresh_net_edge(row, tape.touch_at(row["ticker"], t))
        # persistence: edge at the freshest touch 150 s later
        edge_later = fresh_net_edge(
            row, tape.touch_at(row["ticker"], t + 150.0))
        if edge_now is None:
            verdict = "ungradeable_no_tape"
        elif edge_now < TRIGGER:
            verdict = "shadow_signal_not_real_at_fresh_prices"
        elif edge_later is not None and edge_later >= TRIGGER:
            verdict = "real_and_persistent_live_missed"
        else:
            verdict = "real_but_fleeting"
        adjudicated["shadow_only"].append({
            "ticker": row["ticker"], "side": row["side"],
            "at": row["ts"], "fresh_edge_pp": (
                round(edge_now * 100, 2) if edge_now is not None else None),
            "verdict": verdict})
    for lid, cluster in live_only:
        row = cluster[0]
        t = row["_t"]
        edge_now = fresh_net_edge(row, tape.touch_at(row["ticker"], t))
        if edge_now is None:
            verdict = "ungradeable_no_tape"
        elif edge_now >= TRIGGER:
            verdict = "real_at_fresh_prices_shadow_missed"
        elif edge_now >= 0:
            verdict = "below_trigger_at_fresh_prices_live_stale"
        else:
            verdict = "negative_at_fresh_prices_live_stale_phantom"
        adjudicated["live_only"].append({
            "ticker": row["ticker"], "side": row["side"],
            "at": row["ts"], "fresh_edge_pp": (
                round(edge_now * 100, 2) if edge_now is not None else None),
            "verdict": verdict})

    report["episodes"] = {
        "both_desks": both,
        "shadow_only": len(shadow_only),
        "live_only": len(live_only),
        "adjudicated": adjudicated,
        "verdict_counts": {
            "shadow_only": dict(Counter(
                a["verdict"] for a in adjudicated["shadow_only"])),
            "live_only": dict(Counter(
                a["verdict"] for a in adjudicated["live_only"])),
        },
    }

    # Trigger-level agreement (both desks SEEING the opportunity,
    # before downstream gates split outcomes).
    live_trig = episodes(live, is_trigger)
    shadow_trig = episodes(shadow, is_trigger)

    def unmatched(src_eps, other_eps):
        n_match, n_only = 0, 0
        for eid, cluster in src_eps.items():
            a0, a1 = ep_span(cluster)
            if any(ep_key(oid) == ep_key(eid)
                   and overlaps(a0, a1, *ep_span(oc))
                   for oid, oc in other_eps.items()):
                n_match += 1
            else:
                n_only += 1
        return n_match, n_only

    sm, so = unmatched(shadow_trig, live_trig)
    lm, lo = unmatched(live_trig, shadow_trig)
    report["trigger_episodes"] = {
        "shadow_total": len(shadow_trig), "shadow_matched": sm,
        "shadow_only": so,
        "live_total": len(live_trig), "live_matched": lm,
        "live_only": lo,
    }

    # (c) failure modes
    def failure_block(rows: list[dict]) -> dict:
        trig = [r for r in rows if is_fire_signal(r)
                or r["reason"] == "FIRE_NO_WITNESS"]
        fnw = sum(1 for r in rows if r["reason"] == "FIRE_NO_WITNESS")
        outcomes = Counter(
            r["verification"]["outcome"] for r in rows
            if "verification" in r)
        return {
            "trigger_passing_rows": len(trig),
            "fire_no_witness_rows": fnw,
            "fire_no_witness_share": (
                round(fnw / len(trig), 4) if trig else None),
            "verification_outcomes": dict(outcomes),
            "reason_counts": dict(Counter(r["reason"] for r in rows)),
        }

    report["failures"] = {
        "live": failure_block(live),
        "shadow": failure_block(shadow),
        "live_cycle_log": dict(cycle_log_counts(
            Path(args.live_log), start, end)),
        "shadow_cycle_log": dict(cycle_log_counts(
            Path(args.shadow_log), start, end)),
    }

    text = json.dumps(report, indent=1)
    if args.out:
        Path(args.out).write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
