#!/usr/bin/env python3
"""Desktop wrapper for the MOD-58 s_D fit rerun job (mod58-sd-fit).

Downloads the frozen fit code + dev data (same set as job mod58-replacement-fit),
the generated FULL predictions + manifest keys, the format-only adapter, the
exact scorer, and the frozen candidate OOF artifact. Runs:
  1. full_preds_adapter.py  full_preds.csv manifest_keys.csv full_preds.jsonl
  2. fit_dev.py data code out --full-preds full_preds.jsonl   (unchanged fit args)
  3. compute_s_d.py frozen_results.json full_preds.csv manifest_keys.csv
     data/games.jsonl s_d_result.json
Uploads the rerun results/manifest, the exact s_D result, and logs.
"""
import os
import subprocess
import sys

BASE = "gs://concrete-crow-445205-m4-mlb-data/desktop-runner"
FITCODE = BASE + "/code/mod58-replacement"
GENOUT = BASE + "/outputs/mod58-fullgen"
SDCODE = BASE + "/code/mod58-fullgen/sdfit"
OUTP = BASE + "/outputs/mod58-sd-fit"


def gcp(src, dst):
    cmd = "gcloud storage cp '%s' '%s'" % (src, dst)
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive",
                           "-ExecutionPolicy", "Bypass", "-Command", cmd],
                          capture_output=True, text=True)


def dl(src, dst):
    if os.path.dirname(dst):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
    r = gcp(src, dst)
    print("download", src, "->", dst, "rc", r.returncode, flush=True)
    if r.returncode != 0:
        print((r.stdout or "")[-300:], (r.stderr or "")[-300:], flush=True)
        sys.exit(3)


def run(cmd):
    print("running:", " ".join(cmd), flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(r.stdout[-3000:], flush=True)
    print(r.stderr[-1000:], flush=True)
    if r.returncode != 0:
        sys.exit(r.returncode)


def main():
    for d in ("code", "data", "out"):
        os.makedirs(d, exist_ok=True)
    for rel in ("fit_dev.py", "features.py", "gam.py", "calibration.py", "pbp.py", "priors.py"):
        dl(FITCODE + "/" + rel, os.path.join("code", rel))
    for rel in ("games.jsonl", "plays.jsonl"):
        dl(FITCODE + "/" + rel, os.path.join("data", rel))
    dl(GENOUT + "/full_preds.csv", "full_preds.csv")
    dl(GENOUT + "/manifest_keys.csv", "manifest_keys.csv")
    dl(SDCODE + "/full_preds_adapter.py", "full_preds_adapter.py")
    dl(SDCODE + "/compute_s_d.py", "compute_s_d.py")
    dl(SDCODE + "/frozen_results.json", "frozen_results.json")

    run([sys.executable, "full_preds_adapter.py", "full_preds.csv",
         "manifest_keys.csv", "full_preds.jsonl"])
    run([sys.executable, os.path.join("code", "fit_dev.py"), "data", "code", "out",
         "--full-preds", "full_preds.jsonl"])
    run([sys.executable, "compute_s_d.py", "frozen_results.json", "full_preds.csv",
         "manifest_keys.csv", os.path.join("data", "games.jsonl"), "s_d_result.json"])

    for src, dst in ((os.path.join("out", "results.json"), "rerun_results.json"),
                     (os.path.join("out", "manifest.json"), "rerun_manifest.json"),
                     ("s_d_result.json", "s_d_result.json")):
        r = gcp(src, OUTP + "/" + dst)
        print("upload", dst, "rc", r.returncode, flush=True)
        if r.returncode != 0:
            sys.exit(4)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
