"""Cloud Run entrypoint for the NBA PRA daily pricing job (second mover
of the cloud model migration; see ../DESIGN.md section 4).

The frozen MOD-36 forward generator (mod-pra-refinement/code/
pra_forward_generator.py) and its dependency chain hardcode paths under
/home/hatch/workspace. The image mirrors that tree for code; this
entrypoint downloads the data inputs from GCS into the same paths, runs
the unmodified generator for SLATE_DATE, applies the MOD-37 rung
calibration generator-side (RUL-20261207 Set C, OPS-72:
mod37_calibration.py writes p_raw + p_calibrated +
calibration_layer "MOD-37" into every row and its post-write
validator must pass), and uploads the produced family_probs file to
GCS. No frozen model file is edited.

Env:
  SLATE_DATE   YYYY-MM-DD slate to price (optional; default is today in
               America/Chicago, the generator's own default)
  OUT_PREFIX   GCS prefix for the output file (default
               Models/nba-pra/family_probs; verification runs use
               Models/nba-pra/verify/<run-id>)
  BUCKET       data bucket (default concrete-crow-445205-m4-mlb-data)
"""
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from google.cloud import storage

ROOT = Path("/home/hatch/workspace/beezy")
BUCKET = os.environ.get("BUCKET", "concrete-crow-445205-m4-mlb-data")
SLATE_DATE = os.environ.get("SLATE_DATE") or datetime.now(
    ZoneInfo("America/Chicago")).strftime("%Y-%m-%d")
OUT_PREFIX = os.environ.get("OUT_PREFIX", "Models/nba-pra/family_probs")
IN_PREFIX = "Models/nba-pra/inputs"

DESK = ROOT / "live-sniper-signals/nba/props_taker_desk"
LANE = ROOT / "mod-pra-refinement"

# (gcs name under IN_PREFIX, local destination file) single-file inputs
FILE_INPUTS = [
    ("trunk/player_game_repaired.parquet",
     ROOT / "refit-program/duck02/player_game_repaired.parquet"),
    ("tables/team_game.parquet",
     ROOT / "engine-build/tables/team_game.parquet"),
    ("tables/t1_game_priors.parquet",
     ROOT / "engine-build/tables/t1_game_priors.parquet"),
    ("tables/t2_minutes_mixture.parquet",
     ROOT / "engine-build/tables/t2_minutes_mixture.parquet"),
    ("tables/priors_v2_snapshots.parquet",
     ROOT / "engine-build/tables/priors_v2_snapshots.parquet"),
    ("engine-outputs/t1_metrics.json",
     ROOT / "engine-build/outputs/t1_metrics.json"),
    ("engine-outputs/t2_metrics.json",
     ROOT / "engine-build/outputs/t2_metrics.json"),
    ("person_map.parquet", ROOT / "mod03e/data/person_map.parquet"),
    ("lane-data/forward_state.json", LANE / "data/forward_state.json"),
    ("lane-data/shares_b.parquet", LANE / "data/shares_b.parquet"),
    ("lane-outputs/params_lane.json", LANE / "outputs/params_lane.json"),
]

# (gcs prefix under IN_PREFIX, local destination dir) tree inputs
TREE_INPUTS = [
    ("injury-official",
     DESK / "cache/injuries/NBA/injuries/official"),
]


def main():
    client = storage.Client()
    bucket = client.bucket(BUCKET)
    for name, dest in FILE_INPUTS:
        dest.parent.mkdir(parents=True, exist_ok=True)
        blob = bucket.blob(f"{IN_PREFIX}/{name}")
        blob.download_to_filename(dest)
        print(f"input: gs://{BUCKET}/{IN_PREFIX}/{name} -> {dest}",
              flush=True)
    for prefix, dest in TREE_INPUTS:
        n = 0
        for blob in bucket.list_blobs(prefix=f"{IN_PREFIX}/{prefix}/"):
            rel = blob.name[len(IN_PREFIX) + len(prefix) + 2:]
            if not rel:
                continue
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            blob.download_to_filename(target)
            n += 1
        print(f"input: gs://{BUCKET}/{IN_PREFIX}/{prefix}/ -> {dest} "
              f"({n} files)", flush=True)

    family_dir = DESK / "family_probs"
    family_dir.mkdir(parents=True, exist_ok=True)
    gen = LANE / "code" / "pra_forward_generator.py"
    print(f"running pra_forward_generator.py {SLATE_DATE}", flush=True)
    proc = subprocess.run(
        [sys.executable, str(gen), SLATE_DATE],
        capture_output=True, text=True)
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    if proc.returncode != 0:
        print(f"generator failed rc={proc.returncode}", flush=True)
        sys.exit(proc.returncode)

    name = f"probabilities_KXNBAPRA_{SLATE_DATE}.jsonl"
    local = family_dir / name

    # MOD-37 generator-side calibration (RUL-20261207 Set C). Runs on
    # the generator's raw output only; calibrate_file validates every
    # row post-write and raises on any violation, which fails the job
    # before anything is uploaded.
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import mod37_calibration
    maps = mod37_calibration.Mod37Maps.load(
        mod37_calibration.default_maps_path())
    n_cal = mod37_calibration.calibrate_file(local, local, maps)
    print(f"mod37: calibrated + validated {n_cal} rows in {local}",
          flush=True)

    blob = bucket.blob(f"{OUT_PREFIX}/{name}")
    blob.upload_from_filename(local)
    print(f"output: {local} -> gs://{BUCKET}/{OUT_PREFIX}/{name}",
          flush=True)
    print("done", flush=True)


if __name__ == "__main__":
    main()
