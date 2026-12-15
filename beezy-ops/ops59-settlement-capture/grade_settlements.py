#!/usr/bin/env python3
"""OPS-59 settlement grader.

Reads the settlement bank (never verification/) and grades resolved
fires on settlements: net return per dollar at the verified ask net of
the banked fee_per_contract, using the shard hunt's exact return
formula and interval method (slice_engine.stats, imported by path).

    cost = verified_ask + fee_per_contract
    WIN  -> (1 - cost) / cost
    LOSS -> -1
PUSH_VOID rows are stake-back voids: counted, excluded from returns.

Modes:
  --date D            grade one slate date, print counts + stats
  --reproduce-dec1    acceptance 4: rebuild the hunt's A1/A2 Dec 1
                      grades from the bank alone and compare to the
                      digit (A1: n=12, +13.31%, hit 0.500;
                      A2: n=93, -9.77%, hit 0.387)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

BANK = Path("/home/hatch/workspace/beezy/settlement-bank")
_spec = importlib.util.spec_from_file_location(
    "slice_engine",
    "/home/hatch/workspace/beezy/shard-hunt-2026-12-05/work/"
    "slice_engine.py")
slice_engine = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(slice_engine)

TARGETS = {
    "A1": {"n": 12, "mean": 0.1331, "hit": 0.5,
           "pop_tag": "verification_audit_verified"},
    "A2": {"n": 93, "mean": -0.0977, "hit": 0.387,
           "pop_tag": "challenger_b1_fires"},
}


def pop_tag_of(row: dict) -> str:
    for part in (row.get("notes") or "").split(";"):
        part = part.strip()
        if part.startswith("seed_population="):
            return part.split("=", 1)[1]
    return ""


def load_latest() -> dict[tuple[str, str, str, str], dict]:
    latest: dict[tuple[str, str, str, str], dict] = {}
    if not BANK.exists():
        return latest
    for day_dir in sorted(BANK.iterdir()):
        path = day_dir / "settlements.jsonl"
        if not path.exists():
            continue
        with open(path) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                r = json.loads(line)
                key = (r["date"], r["ticker"], r["side"], pop_tag_of(r))
                latest[key] = r
    return latest


def grade_rows(rows: list[dict]) -> tuple[list[float], list[bool], int]:
    rets, wins, pushes = [], [], 0
    for r in rows:
        if r["outcome"] == "PUSH_VOID":
            pushes += 1
            continue
        if r["outcome"] not in ("WIN", "LOSS"):
            continue
        ask = r["verified_ask"]
        fee = r["fee_per_contract"] or 0.0
        cost = ask + fee
        won = r["outcome"] == "WIN"
        rets.append((1.0 - cost) / cost if won else -1.0)
        wins.append(won)
    return rets, wins, pushes


def grade_date(date: str, latest: dict) -> dict:
    rows = [r for (d, *_), r in latest.items() if d == date]
    resolved = [r for r in rows if r["outcome"] in
                ("WIN", "LOSS", "PUSH_VOID")]
    unresolved = [r for r in rows if r["outcome"] == "UNRESOLVED"]
    rets, wins, pushes = grade_rows(resolved)
    out = {"date": date, "fires": len(rows), "resolved": len(resolved),
           "unresolved": len(unresolved), "pushes": pushes,
           "stats": slice_engine.stats(rets, wins)}
    reasons: dict[str, int] = {}
    for r in unresolved:
        reasons[r["unresolved_reason"]] = \
            reasons.get(r["unresolved_reason"], 0) + 1
    out["unresolved_reasons"] = reasons
    return out


def reproduce_dec1(latest: dict) -> dict:
    results = {}
    all_pass = True
    for label, tgt in TARGETS.items():
        rows = [r for (d, *_), r in latest.items()
                if d == "2026-12-01" and pop_tag_of(r) == tgt["pop_tag"]]
        rets, wins, pushes = grade_rows(rows)
        s = slice_engine.stats(rets, wins)
        ok = (s is not None and s["n"] == tgt["n"]
              and s["mean"] == tgt["mean"] and s["hit"] == tgt["hit"])
        all_pass = all_pass and ok
        results[label] = {"target": {k: tgt[k] for k in ("n", "mean",
                                                         "hit")},
                          "got": s, "pushes": pushes, "pass": ok}
    results["ALL_PASS"] = all_pass
    return results


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--date")
    ap.add_argument("--reproduce-dec1", action="store_true")
    args = ap.parse_args()
    latest = load_latest()
    if args.reproduce_dec1:
        res = reproduce_dec1(latest)
        print(json.dumps(res, indent=1))
        return 0 if res["ALL_PASS"] else 1
    if args.date:
        out = grade_date(args.date, latest)
        print(json.dumps(out, indent=1))
        st = out["stats"]
        if st:
            print(f"{args.date}: {out['resolved']} resolved "
                  f"({out['unresolved']} unresolved), n={st['n']}, "
                  f"net {st['mean']:+.2%} per dollar "
                  f"[{st['lo']:+.2%}, {st['hi']:+.2%}], "
                  f"hit {st['hit']:.3f}")
        else:
            print(f"{args.date}: {out['resolved']} resolved "
                  f"({out['unresolved']} unresolved), nothing graded")
        return 0
    ap.error("one of --date or --reproduce-dec1 is required")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
