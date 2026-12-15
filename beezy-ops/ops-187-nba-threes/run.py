"""OPS-187 pipeline. Stages: panel / fit / grade.
GRADE IS OWNER-DEFERRED: `--stage grade` is the one locked command in
PREREG.md. It refuses to run below the 1.5 GB memory gate."""
from __future__ import annotations
import argparse, json, subprocess, sys
from pathlib import Path
import config

def mem_available_mb():
    out = subprocess.check_output(["free", "-m"]).decode()
    for line in out.splitlines():
        if line.startswith("Mem:"):
            return int(line.split()[-1])
    return 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["panel", "fit", "grade"], required=True)
    a = ap.parse_args()
    if a.stage in ("fit", "grade"):
        avail = mem_available_mb()
        if avail < config.MEMORY_GATE_MB:
            print(f"BLOCKED: MemAvailable {avail} MB < gate {config.MEMORY_GATE_MB} MB. "
                  "Fit/grade not started; no fleet process touched.")
            return 2
    if a.stage == "panel":
        import panel_build  # built panel parquet under outputs/ (not in git)
        return panel_build.main()
    # fit + grade implementation lives in fit_grade.py (locked with this file)
    import fit_grade
    return fit_grade.main(stage=a.stage)

if __name__ == "__main__":
    sys.exit(main())
