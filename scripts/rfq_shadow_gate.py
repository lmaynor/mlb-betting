"""rfq_shadow_gate.py -- score a Kalshi RFQ shadow tape + settlements against the Dec 20-23 gate bars."""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ev.kalshi_rfq_gate import load_fires, load_settlements, score  # noqa: E402

EXIT_CODES = {"PASS": 0, "FAIL": 1, "INCOMPLETE": 2}


def _expand_tape_paths(entries: list[str]) -> list[str]:
    paths: list[str] = []
    for entry in entries:
        if os.path.isdir(entry):
            paths.extend(sorted(glob.glob(os.path.join(entry, "*.jsonl"))))
        else:
            paths.append(entry)
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Score Kalshi RFQ shadow tape against the gate bars.")
    ap.add_argument("--tape", action="append", required=True,
                    help="Path to a tape .jsonl file or directory of *.jsonl files (repeatable)")
    ap.add_argument("--settlements", required=True, help="Path to settlements .jsonl file")
    ap.add_argument("--json-out", default=None, help="Optional path to write the score dict as JSON")
    args = ap.parse_args(argv)

    tape_paths = _expand_tape_paths(args.tape)
    fires = load_fires(tape_paths)
    settlements = load_settlements(args.settlements)
    result = score(fires, settlements)

    c = result["counts"]
    print(f"counts: fires={c['fires']} admitted={c['admitted']} nfl_admitted={c['nfl_admitted']} "
          f"quoted={c['quoted']} would_fill={c['would_fill']}")
    for name, bar in result["bars"].items():
        val_str = "None" if bar["value"] is None else f"{bar['value']:.4f}"
        print(f"{name}: status={bar['status']} n={bar['n']} value={val_str}")
    ex = result.get("exhibits", {}).get("stale_leg_age")
    if ex is not None:
        def _s(v: float | None) -> str:
            return "None" if v is None else f"{v:.1f}"
        print(f"exhibit stale_leg_age (non-gating): n_fires={ex['n_fires']} "
              f"p50={_s(ex['p50_sec'])}s p90={_s(ex['p90_sec'])}s p95={_s(ex['p95_sec'])}s "
              f"max={_s(ex['max_sec'])}s pct_over_900={_s(ex['pct_over_900'])} "
              f"pct_over_180={_s(ex['pct_over_180'])}")
    print(f"VERDICT: {result['verdict']}")

    if args.json_out:
        out_dir = os.path.dirname(os.path.abspath(args.json_out))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=2, sort_keys=True)
            fh.write("\n")

    return EXIT_CODES[result["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
