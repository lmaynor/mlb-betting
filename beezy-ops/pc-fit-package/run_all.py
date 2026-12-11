#!/usr/bin/env python3
"""Beezy PC fit package runner (v2, pure Python).

Replaces the v1 .bat/.ps1 runners, which Windows Defender heuristics
commonly flag in downloaded zips. This file does exactly what they did:

    python run_all.py [--smoke]

On first run it creates a local .venv, installs requirements.txt into
it, then runs the three fit jobs in order, forwarding any arguments
(for example --smoke). Job outputs land in the package's results
locations exactly as described in README.md.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"

JOBS = [
    "job1_blend_refit.py",
    "job1b_shrink_fit.py",
    "job2_mask_threshold_fit.py",
]


def venv_python() -> Path:
    if sys.platform.startswith("win"):
        return VENV / "Scripts" / "python.exe"
    return VENV / "bin" / "python"


def main() -> int:
    py = venv_python()
    if not py.exists():
        print("Creating virtual environment in .venv ...")
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
        print("Installing requirements ...")
        subprocess.run(
            [str(py), "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")],
            check=True,
        )
    for job in JOBS:
        print(f"\n=== {job} {' '.join(sys.argv[1:])} ===")
        result = subprocess.run(
            [str(py), str(ROOT / "scripts" / job), *sys.argv[1:]],
            cwd=str(ROOT),
        )
        if result.returncode != 0:
            print(f"{job} failed with exit code {result.returncode}")
            return result.returncode
    print("\nAll jobs finished. See README.md for where the results land.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
