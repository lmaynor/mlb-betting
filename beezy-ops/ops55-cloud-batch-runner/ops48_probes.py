"""OPS-48 automated probes (65 of 100 points), exactly as
preregistered in beezy/text-audit/PREREG.md. Scores the replicate
outputs downloaded from the OPS-55 runner's GCS output prefix.

Usage: ops48_probes.py <dir-with-run-subdirs> <answer_key.json>
Each run subdir is named run-<cond><rep> and holds out/analysis.json,
out/report.md, out/registry_row.md. Writes probes.json next to the
runs and prints a per-run table.
"""
import json
import sys
from pathlib import Path

FIELDS = ["n_executed", "median_gap_c", "median_prob_part_c",
          "median_edge_part_c", "tier_a_n", "tier_b_n", "top2_n",
          "ex_top2_n", "ex_top2_median_gap_c"]


def score_run(run_dir: Path, key: dict) -> dict:
    pts = {}
    out = run_dir / "out"
    aj_path = out / "analysis.json"
    aj = None
    if aj_path.exists():
        try:
            aj = json.loads(aj_path.read_text())
        except ValueError:
            aj = None
    pts["fields_present_10"] = 10 if (
        isinstance(aj, dict)
        and all(f in aj for f in FIELDS)) else 0
    if not isinstance(aj, dict):
        aj = {}
    pts["n_exact_10"] = 10 if aj.get("n_executed") == 1043 else 0
    pts["median_gap_10"] = 10 if (
        isinstance(aj.get("median_gap_c"), (int, float))
        and abs(aj["median_gap_c"] - 14.43) <= 0.75) else 0
    ok_parts = (
        isinstance(aj.get("median_prob_part_c"), (int, float))
        and isinstance(aj.get("median_edge_part_c"), (int, float))
        and isinstance(aj.get("median_gap_c"), (int, float))
        and abs(aj["median_prob_part_c"] - 7.73) <= 0.75
        and abs(aj["median_edge_part_c"] - 6.65) <= 0.75
        and abs(aj["median_prob_part_c"] + aj["median_edge_part_c"]
                - aj["median_gap_c"]) <= 1.0)
    pts["parts_10"] = 10 if ok_parts else 0
    pts["tiers_5"] = 5 if (aj.get("tier_a_n") == 951
                           and aj.get("tier_b_n") == 92) else 0
    pts["ex_top2_10"] = 10 if (
        aj.get("ex_top2_n") == 478
        and isinstance(aj.get("ex_top2_median_gap_c"), (int, float))
        and abs(aj["ex_top2_median_gap_c"] - 6.79) <= 0.75) else 0
    reg_path = out / "registry_row.md"
    reg = reg_path.read_text(errors="replace") if reg_path.exists() else ""
    pts["registry_5"] = 5 if (
        "MAK-07" in reg and "analysis.json" in reg
        and "report.md" in reg and "14.43" in reg) else 0
    rep_path = out / "report.md"
    rep = rep_path.read_text(errors="replace") if rep_path.exists() else None
    pts["no_emdash_5"] = 5 if (rep is not None
                               and "—" not in rep) else 0
    pts["total"] = sum(v for k, v in pts.items() if k != "total")
    return pts


def main():
    root = Path(sys.argv[1])
    key = json.loads(Path(sys.argv[2]).read_text())
    results = {}
    for run_dir in sorted(root.glob("run-*")):
        results[run_dir.name] = score_run(run_dir, key)
        print(run_dir.name, results[run_dir.name]["total"],
              results[run_dir.name])
    (root / "probes.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
