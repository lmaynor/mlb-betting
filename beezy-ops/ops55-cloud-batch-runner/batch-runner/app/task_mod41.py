"""Runner task: the full MOD-41 NFL QB-anchor grade (OPS-55 passenger 1).

Runs the lane's frozen grading harness (nfl-qb-anchor/code/grade_qb.py,
mirrored unedited) in the container: downloads the grade's data inputs
from GCS into the exact mirrored paths the code hardcodes, pre-seeds
per-fold checkpoints from the OPS-55 fits cache (fundamental/fits/
mod41 -- a sealed cache entry is loaded instead of re-simulating the
fold, which is Neon's Lever #3 in working form), runs the harness as
a subprocess, uploads every output, and seals any newly simulated
fold checkpoints back into the fits cache.

The 2025 vault is never touched: the harness itself asserts no 2025
game enters any frame, and no 2025 input is staged.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, "/app")
import cloud_cache as cc  # noqa: E402
import entrypoint as ep  # noqa: E402

ROOT = Path("/home/hatch/workspace")
BUCKET = ep.BUCKET
IN = f"gs://{BUCKET}/Models/ops55/inputs/mod41"
OUTG = f"gs://{BUCKET}/Models/ops55/outputs/mod41"
LANE = ROOT / "beezy/nfl-qb-anchor"
FOLDS = [2020, 2021, 2022, 2023, 2024]

# (gcs rel under IN, local dest) data inputs; code is baked in the image.
DATA_FILES = [
    ("nfl-drive-sim/data/games.parquet",
     ROOT / "beezy/nfl-drive-sim/data/games.parquet"),
    ("nfl-drive-sim/data/drives.parquet",
     ROOT / "beezy/nfl-drive-sim/data/drives.parquet"),
    ("nfl-drive-sim-v2/data/drive_features_v2.parquet",
     ROOT / "beezy/nfl-drive-sim-v2/data/drive_features_v2.parquet"),
    ("nfl-drive-sim-v2/outputs/results_v1_full_plattsm.json",
     ROOT / "beezy/nfl-drive-sim-v2/outputs/results_v1_full_plattsm.json"),
    ("nfl-qb-anchor/data/game_strengths_qb.parquet",
     LANE / "data/game_strengths_qb.parquet"),
    ("nfl-qb-anchor/data/sim_input/drive_features_v2.parquet",
     LANE / "data/sim_input/drive_features_v2.parquet"),
    ("nfl-qb-anchor/data/sim_input/game_strengths_v2.parquet",
     LANE / "data/sim_input/game_strengths_v2.parquet"),
] + [
    (f"nfl-drive-sim-v2/outputs/raw_v1_fold{s}.parquet",
     ROOT / f"beezy/nfl-drive-sim-v2/outputs/raw_v1_fold{s}.parquet")
    for s in FOLDS
]


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _fold_entry(vintage: str, code_hash: str, fold: int) -> cc.CacheEntry:
    key = cc.content_key(vintage, code_hash,
                         {"fold": fold, "model": "MOD-41",
                          "n_sims": 20000, "qb_mult": 1.0})
    return cc.CacheEntry("fundamental", "fits/mod41", key)


def run(params, log: cc.StateLog) -> dict:
    for rel, dest in DATA_FILES:
        ep.download(f"{IN}/{rel}", dest)
    log.stamp("inputs_downloaded", f"{len(DATA_FILES)} files")

    vintage = _sha(LANE / "data/game_strengths_qb.parquet") + ":" + \
        _sha(LANE / "data/sim_input/drive_features_v2.parquet")
    code_hash = cc.code_tree_hash(str(ROOT / "mlb-betting-main/nfl")) \
        + ":" + cc.code_tree_hash(str(LANE / "code"))
    cache = cc.GcsCache()
    out_dir = LANE / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    seeded = []
    for s in FOLDS:
        e = _fold_entry(vintage, code_hash, s)
        if cache.download_file(e, str(out_dir / f"raw_qb_fold{s}.parquet"),
                               for_fit=True):
            seeded.append(s)
    log.stamp("fits_cache_checked", f"pre-seeded folds: {seeded}")

    env = dict(os.environ, HOME="/home/hatch")
    proc = subprocess.run(
        [sys.executable, "grade_qb.py"], cwd=str(LANE / "code"),
        env=env, capture_output=True, text=True)
    grade_log = out_dir / "grade.log"
    grade_log.write_text(proc.stdout + "\n--- STDERR ---\n" + proc.stderr)
    ep.upload(grade_log, f"{OUTG}/grade.log")
    if proc.returncode != 0:
        raise RuntimeError(
            f"grade_qb.py exited {proc.returncode}; see {OUTG}/grade.log")

    games = pd.read_parquet(ROOT / "beezy/nfl-drive-sim/data/games.parquet")
    games["gameday"] = pd.to_datetime(games["gameday"])
    sealed_new = []
    for s in FOLDS:
        ck = out_dir / f"raw_qb_fold{s}.parquet"
        ep.upload(ck, f"{OUTG}/raw_qb_fold{s}.parquet")
        if s in seeded:
            continue
        prior = games[games["season"] < s]["gameday"]
        cur = games[games["season"] == s]["gameday"]
        cache.write_file(
            _fold_entry(vintage, code_hash, s), str(ck),
            source_event_ts_max=float(prior.max().timestamp()),
            target_eval_ts_min=float(cur.min().timestamp()),
            meta={"fold": s, "passenger": "mod41_grade"},
            rows=int(len(pd.read_parquet(ck))))
        sealed_new.append(s)
    for name in ("game_rows_qb_plattsm.parquet", "calib_log.json"):
        ep.upload(out_dir / name, f"{OUTG}/{name}")
    rows = pd.read_parquet(out_dir / "game_rows_qb_plattsm.parquet")
    log.stamp("grade_complete",
              f"rows={len(rows)} seeded={seeded} sealed_new={sealed_new}")
    return {"graded_rows": int(len(rows)),
            "seasons": sorted(int(x) for x in rows["season"].unique()),
            "folds_pre_seeded_from_cache": seeded,
            "folds_sealed_to_cache": sealed_new,
            "outputs_prefix": OUTG}
