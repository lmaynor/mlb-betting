"""Reproduce MOD-PER-v1 on frames rebuilt from GCS, without editing v1 code.

Loads beezy-ops/mod-per-v1/code/build.py as a module, redirects its path
constants (ROOT, PBP_DIR, TABLES) to the rebuilt data, runs main(), and
compares the resulting metrics.json to the committed v1 metrics.json.
Output goes to PERV2_REPRO (scratch), never into the v1 directory.
"""
import importlib.util
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
V1 = HERE.parent.parent / "mod-per-v1"
DATA = Path(os.environ.get("PERV2_DATA", "/private/tmp/claude-501/s/162721301004/scratchpad/perv2/data"))
REPRO = Path(os.environ.get("PERV2_REPRO", str(DATA.parent / "repro")))
(REPRO / "outputs").mkdir(parents=True, exist_ok=True)
(REPRO / "data").mkdir(parents=True, exist_ok=True)

spec = importlib.util.spec_from_file_location("v1build", V1 / "code/build.py")
v1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v1)
v1.ROOT = REPRO
v1.PBP_DIR = DATA
v1.TABLES = DATA
v1.main()

new = json.loads((REPRO / "outputs/metrics.json").read_text())
old = json.loads((V1 / "outputs/metrics.json").read_text())


def flat(d, p=""):
    for k, v in d.items():
        if isinstance(v, dict):
            yield from flat(v, p + k + ".")
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            yield p + k, float(v)


fo, fn = dict(flat(old)), dict(flat(new))
rows = []
for k in sorted(fo):
    if k in fn and "rss" not in k:
        rows.append((k, fo[k], fn[k], fn[k] - fo[k]))
worst = max(abs(r[3]) for r in rows)
print(f"compared {len(rows)} numeric metrics; max abs diff {worst:.3e}")
for r in sorted(rows, key=lambda r: -abs(r[3]))[:8]:
    print(f"{r[0]:55s} v1={r[1]:.6f} rebuilt={r[2]:.6f} diff={r[3]:+.2e}")
print("verdict v1:", old["verdict"], "rebuilt:", new["verdict"])
(HERE.parent / "outputs/repro_v1_compare.json").write_text(json.dumps(
    {"n_compared": len(rows), "max_abs_diff": worst,
     "rows": [{"metric": r[0], "v1": r[1], "rebuilt": r[2], "diff": r[3]} for r in rows],
     "verdict_v1": old["verdict"], "verdict_rebuilt": new["verdict"]}, indent=1))
