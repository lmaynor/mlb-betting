#!/usr/bin/env python3
"""Desktop wrapper for the MOD-58 frozen-FULL generation job (mod58-fullgen).

Downloads the engine bundle, fit code, dev data and boxscores from the GCS
runner prefixes; runs live-nba-model/generate_full_manifest.py as a
subprocess; syncs per-game outputs to the outputs prefix every 60s while it
runs (resume-safe at game granularity); uploads final artifacts at the end.
Exits with the generator's exit code.
"""
import os
import subprocess
import sys
import threading
import time

BASE = "gs://concrete-crow-445205-m4-mlb-data/desktop-runner"
CODE = BASE + "/code/mod58-fullgen"
FITCODE = BASE + "/code/mod58-replacement"
OUTP = BASE + "/outputs/mod58-fullgen"


def gcp(src, dst):
    cmd = "gcloud storage cp '%s' '%s'" % (src, dst)
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive",
                           "-ExecutionPolicy", "Bypass", "-Command", cmd],
                          capture_output=True, text=True)


def gcp_ls(uri):
    cmd = "gcloud storage ls '%s'" % uri
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive",
                        "-ExecutionPolicy", "Bypass", "-Command", cmd],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return []
    return [l.strip() for l in (r.stdout or "").splitlines() if l.strip()]


def dl(src, dst, required=True):
    os.makedirs(os.path.dirname(dst), exist_ok=True) if os.path.dirname(dst) else None
    r = gcp(src, dst)
    print("download", src, "->", dst, "rc", r.returncode, flush=True)
    if r.returncode != 0:
        print((r.stdout or "")[-300:], (r.stderr or "")[-300:], flush=True)
        if required:
            sys.exit(3)
    return r.returncode == 0


def main():
    import zipfile

    for d in ("engine", "engine/fitcode", "bundle", "out", "out/full_preds.csv.games"):
        os.makedirs(d, exist_ok=True)

    # engine bundle: list and download every .py in the prefix
    engine_files = [u.rsplit("/", 1)[-1] for u in gcp_ls(CODE + "/engine/")
                    if u.endswith(".py")]
    if "generate_full_manifest.py" not in engine_files:
        print("engine bundle incomplete:", engine_files, flush=True)
        sys.exit(3)
    for name in engine_files:
        dl(CODE + "/engine/" + name, os.path.join("engine", name))
    dl(CODE + "/fitcode/fit_dev.py", "engine/fitcode/fit_dev.py")
    dl(CODE + "/ablation_config.json", "ablation_config.json")
    dl(FITCODE + "/games.jsonl", "bundle/games.jsonl")
    dl(FITCODE + "/plays.jsonl", "bundle/plays.jsonl")
    dl(CODE + "/raw.zip", "raw.zip")
    with zipfile.ZipFile("raw.zip") as z:
        z.extractall("bundle")
    n_raw = sum(len(fs) for _, _, fs in os.walk("bundle/raw"))
    print("boxscore files extracted:", n_raw, flush=True)

    # resume: pull any per-game outputs from a previous attempt
    for uri in gcp_ls(OUTP + "/games/"):
        name = uri.rsplit("/", 1)[-1]
        dl(uri, os.path.join("out/full_preds.csv.games", name), required=False)

    stop = threading.Event()
    uploaded = {}

    def uploader():
        while not stop.is_set():
            try:
                gdir = "out/full_preds.csv.games"
                for name in sorted(os.listdir(gdir)):
                    if not name.endswith(".csv"):
                        continue
                    path = os.path.join(gdir, name)
                    size = os.path.getsize(path)
                    if uploaded.get(name) != size:
                        if gcp(path, OUTP + "/games/" + name).returncode == 0:
                            uploaded[name] = size
                if os.path.exists("out/manifest_keys.csv"):
                    gcp("out/manifest_keys.csv", OUTP + "/manifest_keys.csv")
            except Exception as e:  # never let the uploader kill the job
                print("uploader error:", e, flush=True)
            stop.wait(60)

    t = threading.Thread(target=uploader, daemon=True)
    t.start()

    gen_cmd = [sys.executable, os.path.join("engine", "generate_full_manifest.py"),
               "--manifest", "bundle", "--config", "ablation_config.json",
               "--output", os.path.join("out", "full_preds.csv"),
               "--work-dir", os.path.join("out", "full_preds.csv.games")]
    print("running:", " ".join(gen_cmd), flush=True)
    with open("gen.log", "w") as logf:
        proc = subprocess.Popen(gen_cmd, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        for line in proc.stdout:
            sys.stdout.write(line)
            sys.stdout.flush()
            logf.write(line)
            logf.flush()
        rc = proc.wait()
    stop.set()
    t.join(timeout=5)

    # final sync of everything
    gdir = "out/full_preds.csv.games"
    if os.path.isdir(gdir):
        for name in sorted(os.listdir(gdir)):
            if name.endswith(".csv"):
                gcp(os.path.join(gdir, name), OUTP + "/games/" + name)
    for name in ("full_preds.csv", "manifest_keys.csv", "generate_full_manifest.run.json"):
        p = os.path.join("out", name)
        if os.path.exists(p):
            gcp(p, OUTP + "/" + name)
    gcp("gen.log", OUTP + "/gen.log")
    print("GENERATOR rc", rc, flush=True)
    if rc != 0:
        sys.exit(rc)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
