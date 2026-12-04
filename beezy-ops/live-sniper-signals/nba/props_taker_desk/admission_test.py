#!/usr/bin/env python3
"""ADMISSION TEST for the same-day probability bridge + capacity read.

Standard (stated in BRIDGE.md before any test ran; do not loosen):
compare the bridge's probabilities for a slate against the validated
path's probabilities for the same slate (the desk provider,
probabilities.build_probabilities, on the true BettingPros daily
panel), row-for-row:
  PASS     iff the evaluated player-game sets are identical AND no
           open_line mismatches on shared rows AND
           max |p_over_bridge - p_over_validated| <= 0.001 over every
           shared player-game x every Kalshi strike the desk banked
           pregame for that player-game AND max |dp_glm| <= 0.001.
  MARGINAL iff sets identical AND max strike |dp_over| <= 0.005.
  FAIL     otherwise. Missing/extra rows are always enumerated.

The bridge side uses, per player-game, the LAST bridge computation
strictly before that game's tip (bridge/banked/). The validated side
is the desk's own probs/probabilities_<date>.jsonl when present, else
it is built on the spot into bridge/validated_tmp/ (same provider,
same daily panel; nothing about the validated path changes).

Strike probabilities use the desk's own repricer
(desk_core.p_over_at_strike) for BOTH sides, so the comparison tests
the bridge's inputs (open line, p_glm, phi), not two repricers.

CAPACITY (also in this file, --capacity-only): from the desk's banked
pregame KXNBAREB books (props_taker_books.jsonl), per market take the
LAST book strictly before the game's tip (ESPN scoreboard tip times),
read depth at the touch with desk.py's book_touch semantics (depth at
the YES ask = dollars resting at the best NO bid; depth at the NO ask
= dollars at the best YES bid), and report the distribution plus the
canary capacity sum_i min($10, max-side touch depth_i): the dollars a
slate could absorb at <= $10 per market without walking the book.

Usage:
  python admission_test.py --date 2026-11-30
  python admission_test.py --date 2026-11-30 --capacity-only
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

DESK_DIR = Path(__file__).resolve().parent
BRIDGE_DIR = DESK_DIR / "bridge"
MODEL_DIR = Path("/home/hatch/workspace/mlb-betting-modeling")
sys.path.insert(0, str(MODEL_DIR))
sys.path.insert(0, str(DESK_DIR))

from modeling.build1 import rebounds_shadow as RS  # noqa: E402
from modeling.build1.crosswalks import canon_nba_team  # noqa: E402
import desk_core  # noqa: E402
import probabilities as P  # noqa: E402

PHI_TABLE = RS.load_frozen_model_artifact(
    "/home/hatch/workspace/mlb-betting-modeling/docs/analysis/"
    "modeling_build1/rebounds_shadow_model_20261128.json")["phi_table"]
UA_ESPN = "Mozilla/5.0 (compatible; BeezyResearch/1.0)"
PASS_TOL = 0.001
MARGINAL_TOL = 0.005


def load_bridge_rows(day: str) -> dict[tuple, dict]:
    """Per (event_id, player_id): the last bridge computation strictly
    before that game's tip."""
    path = BRIDGE_DIR / "banked" / f"bridge_probabilities_{day}.jsonl"
    out: dict[tuple, dict] = {}
    if not path.exists():
        return out
    for line in open(path):
        r = json.loads(line)
        if not (r["computed_utc"] < r["tip_utc"]):
            continue
        key = (int(r["event_id"]), int(r["bp_player_id"]))
        if key not in out or r["computed_utc"] > out[key]["computed_utc"]:
            out[key] = r
    return out


def load_validated_rows(day: str) -> dict[tuple, dict]:
    path = P.DESK_DIR / "probs" / f"probabilities_{day}.jsonl"
    if not path.exists():
        out_dir = BRIDGE_DIR / "validated_tmp"
        res = P.build_probabilities(day, out_dir=out_dir, refresh_assets=True)
        if not res.get("n_rows"):
            return {}
        path = out_dir / f"probabilities_{day}.jsonl"
    out = {}
    for line in open(path):
        r = json.loads(line)
        out[(int(r["event_id"]), int(r["bp_player_id"]))] = r
    return out


MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}


def event_slate_date(event_ticker: str) -> str | None:
    """KXNBAREB-26NOV30WASCHA -> 2026-11-30."""
    import re
    m = re.match(r"^KXNBAREB-(\d{2})([A-Z]{3})(\d{2})", event_ticker or "")
    if not m:
        return None
    yy, mon, dd = m.groups()
    return f"20{yy}-{MONTHS[mon]:02d}-{int(dd):02d}"


def event_teams(event_ticker: str) -> tuple[str, str]:
    """KXNBAREB-26NOV30WASCHA -> (canon away, canon home): the last
    segment is <YY><MON><DD><AWAY3><HOME3>."""
    tail = (event_ticker or "").split("-")[-1]
    teams = tail[7:]
    return canon_nba_team(teams[:3]), canon_nba_team(teams[3:])


def banked_strikes(day: str) -> dict[str, list[float]]:
    """kalshi_event -> sorted unique strikes from the desk's banked
    pregame books for the slate (books rows carry abbreviated keys:
    ev=event ticker, tk=market ticker, t=epoch, ob=orderbook)."""
    out: dict[str, set] = {}
    path = DESK_DIR / "props_taker_books.jsonl"
    if not path.exists():
        return {}
    for line in open(path):
        r = json.loads(line)
        if event_slate_date(str(r.get("ev") or "")) != day:
            continue
        try:
            out.setdefault(r["ev"], set()).add(float(r["floor_strike"]))
        except Exception:
            continue
    return {k: sorted(v) for k, v in out.items()}


def p_over(row: dict, strike: float) -> float:
    return desk_core.p_over_at_strike(row, strike, PHI_TABLE)


def run_admission(day: str) -> dict:
    bridge_rows = load_bridge_rows(day)
    try:
        validated_rows = load_validated_rows(day)
    except Exception as exc:
        return {"date": day, "run_utc": datetime.now(timezone.utc).isoformat(),
                "verdict": "NOT_READY",
                "reason": f"validated-path build failed (daily panel not landed?): "
                          f"{type(exc).__name__} {exc}"}
    verdict: dict = {"date": day, "run_utc": datetime.now(timezone.utc).isoformat(),
                     "tolerance": {"pass": PASS_TOL, "marginal": MARGINAL_TOL}}
    if not bridge_rows:
        verdict["verdict"] = "NOT_READY"
        verdict["reason"] = "no pre-tip bridge rows banked for this slate"
        return verdict
    if not validated_rows:
        verdict["verdict"] = "NOT_READY"
        verdict["reason"] = "validated-path probabilities unavailable (daily panel not landed yet?)"
        return verdict
    bkeys, vkeys = set(bridge_rows), set(validated_rows)
    shared = sorted(bkeys & vkeys)
    def label(rows, key):
        r = rows[key]
        return {"event_id": key[0], "player_id": key[1], "player": r.get("player"),
                "kalshi_event": r.get("kalshi_event")}
    verdict["n_bridge"] = len(bkeys)
    verdict["n_validated"] = len(vkeys)
    verdict["n_shared"] = len(shared)
    verdict["missing_from_bridge"] = [label(validated_rows, k) for k in sorted(vkeys - bkeys)]
    verdict["extra_in_bridge"] = [label(bridge_rows, k) for k in sorted(bkeys - vkeys)]
    strikes_by_event = banked_strikes(day)
    line_mismatch, dglm, dcal, strike_diffs = [], [], [], []
    n_strike_pairs = 0
    for key in shared:
        b, v = bridge_rows[key], validated_rows[key]
        if float(b["open_line"]) != float(v["open_line"]):
            line_mismatch.append({"player": b.get("player"), "event_id": key[0],
                                  "bridge_line": b["open_line"], "validated_line": v["open_line"]})
        dglm.append(abs(float(b["p_glm"]) - float(v["p_glm"])))
        dcal.append(abs(float(b["p_calib"]) - float(v["p_calib"])))
        for s in strikes_by_event.get(b.get("kalshi_event") or "", []):
            strike_diffs.append(abs(p_over(b, s) - p_over(v, s)))
            n_strike_pairs += 1
    verdict["open_line_mismatches"] = line_mismatch
    verdict["n_strike_pairs"] = n_strike_pairs
    verdict["max_abs_dp_glm"] = max(dglm) if dglm else None
    verdict["max_abs_dp_calib"] = max(dcal) if dcal else None
    if strike_diffs:
        sd = pd.Series(strike_diffs)
        verdict["strike_diff"] = {"max": float(sd.max()), "mean": float(sd.mean()),
                                  "p50": float(sd.quantile(0.5)), "p90": float(sd.quantile(0.9)),
                                  "n_gt_0.001": int((sd > 0.001).sum()),
                                  "n_gt_0.005": int((sd > 0.005).sum())}
    else:
        verdict["strike_diff"] = None
    sets_equal = (bkeys == vkeys)
    max_strike = verdict["strike_diff"]["max"] if verdict["strike_diff"] else None
    if (sets_equal and not line_mismatch and max_strike is not None
            and max_strike <= PASS_TOL and verdict["max_abs_dp_glm"] <= PASS_TOL):
        verdict["verdict"] = "PASS"
    elif sets_equal and max_strike is not None and max_strike <= MARGINAL_TOL:
        verdict["verdict"] = "MARGINAL"
    else:
        verdict["verdict"] = "FAIL"
    return verdict


# ---------------------------------------------------------------------------
# Capacity
# ---------------------------------------------------------------------------
def book_touch(ob: dict) -> tuple[float, float, float, float]:
    """Verbatim semantics of desk.py book_touch: (yes_bid, yes_ask,
    depth_at_yes_ask, depth_at_no_ask) from orderbook_fp resting bids."""
    def best(levels):
        vals = [(float(p), float(q)) for p, q in (levels or []) if float(q) > 0]
        return max(vals) if vals else (float("nan"), 0.0)
    yb, yb_q = best(ob.get("yes_dollars"))
    nb, nb_q = best(ob.get("no_dollars"))
    yes_bid = yb if math.isfinite(yb) else float("nan")
    yes_ask = (1.0 - nb) if math.isfinite(nb) else float("nan")
    return yes_bid, yes_ask, nb_q, yb_q


def espn_tips(day: str) -> dict[tuple, float]:
    """(canon away, canon home) -> tip epoch from the ESPN scoreboard."""
    ymd = day.replace("-", "")
    r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={ymd}",
                     headers={"User-Agent": UA_ESPN}, timeout=30)
    r.raise_for_status()
    out = {}
    for ev in r.json().get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        teams = {}
        for c in comp.get("competitors", []):
            teams[c.get("homeAway")] = (c.get("team") or {}).get("abbreviation")
        if teams.get("away") and teams.get("home"):
            tip = datetime.fromisoformat(str(ev["date"]).replace("Z", "+00:00")).timestamp()
            out[(canon_nba_team(teams["away"]), canon_nba_team(teams["home"]))] = tip
    return out


def run_capacity(day: str) -> dict:
    tips = espn_tips(day)
    path = DESK_DIR / "props_taker_books.jsonl"
    n_rows = 0
    per_market = []
    # last row per market ticker with t strictly before the game's tip
    best: dict[str, dict] = {}
    if path.exists():
        for line in open(path):
            r = json.loads(line)
            if event_slate_date(str(r.get("ev") or "")) != day:
                continue
            n_rows += 1
            tip = tips.get(event_teams(str(r.get("ev") or "")))
            if tip is None:
                continue
            if float(r["t"]) < tip and (r["tk"] not in best or float(r["t"]) > float(best[r["tk"]]["t"])):
                best[r["tk"]] = r
    for ticker, r in sorted(best.items()):
        yb, ya, d_yes, d_no = book_touch(r.get("ob") or {})
        per_market.append({"ticker": ticker, "event": r["ev"],
                           "strike": r.get("floor_strike"), "book_ts": r["ts"],
                           "yes_bid": yb, "yes_ask": ya,
                           "depth_at_yes_ask_usd": d_yes, "depth_at_no_ask_usd": d_no,
                           "depth_max_side_usd": max(d_yes, d_no)})
    res = {"date": day, "as_of_utc": datetime.now(timezone.utc).isoformat(),
           "n_book_rows": n_rows, "n_markets_with_pretip_book": len(per_market),
           "per_market": per_market}
    if per_market:
        dm = pd.Series([m["depth_max_side_usd"] for m in per_market])
        dy = pd.Series([m["depth_at_yes_ask_usd"] for m in per_market])
        dn = pd.Series([m["depth_at_no_ask_usd"] for m in per_market])
        res["depth_max_side"] = {"median": float(dm.median()), "p25": float(dm.quantile(0.25)),
                                 "mean": float(dm.mean())}
        res["depth_at_yes_ask"] = {"median": float(dy.median()), "p25": float(dy.quantile(0.25))}
        res["depth_at_no_ask"] = {"median": float(dn.median()), "p25": float(dn.quantile(0.25))}
        res["canary_capacity_usd_max_side"] = float(sum(min(10.0, x) for x in dm))
        res["canary_capacity_usd_yes_side"] = float(sum(min(10.0, x) for x in dy))
        res["canary_capacity_usd_no_side"] = float(sum(min(10.0, x) for x in dn))
        res["n_markets_zero_depth"] = int((dm <= 0).sum())
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--capacity-only", action="store_true")
    args = ap.parse_args()
    BRIDGE_DIR.mkdir(parents=True, exist_ok=True)
    cap = run_capacity(args.date)
    (BRIDGE_DIR / f"capacity_{args.date}.json").write_text(json.dumps(cap, indent=2))
    print(json.dumps({k: v for k, v in cap.items() if k != "per_market"}, indent=2))
    if args.capacity_only:
        return 0
    verdict = run_admission(args.date)
    (BRIDGE_DIR / f"admission_{args.date}.json").write_text(json.dumps(verdict, indent=2))
    print(json.dumps(verdict, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
