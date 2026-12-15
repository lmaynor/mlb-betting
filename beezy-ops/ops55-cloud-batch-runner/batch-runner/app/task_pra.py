"""Runner task: PRA replay through the OPS-55 path (acceptance C).

Triggers the existing OPS-50 Cloud Run job `nba-pra-pricing` with a
pinned slate and a verify output prefix (Run API override), waits for
the execution, then verifies the produced family_probs file against
the banked local generation with the stage-1 verifier
(pra-pricing/verify_probs.py, mirrored unedited): strike_probs and
pra_cdf must be bit-identical (max abs diff 0.0) and every exact
field must match.
"""
import ast
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "/app")
import cloud_cache as cc  # noqa: E402
import entrypoint as ep  # noqa: E402

PROJECT = "concrete-crow-445205-m4"
REGION = "us-central1"
BUCKET = ep.BUCKET
LOCAL_BANK = Path("/home/hatch/workspace/beezy/live-sniper-signals/nba/"
                  "props_taker_desk/family_probs")


def run(params, log: cc.StateLog) -> dict:
    date = params["date"]
    out_prefix = params.get(
        "out_prefix", f"Models/nba-pra/verify/ops55-{date}")
    from google.cloud import run_v2
    client = run_v2.JobsClient()
    job = f"projects/{PROJECT}/locations/{REGION}/jobs/nba-pra-pricing"
    override = run_v2.RunJobRequest.Overrides(
        container_overrides=[run_v2.RunJobRequest.Overrides
                             .ContainerOverride(env=[
                                 run_v2.EnvVar(name="SLATE_DATE",
                                               value=date),
                                 run_v2.EnvVar(name="OUT_PREFIX",
                                               value=out_prefix)])])
    op = client.run_job(request=run_v2.RunJobRequest(
        name=job, overrides=override))
    log.stamp("pra_job_triggered", f"date={date} prefix={out_prefix}")
    execution = op.result(timeout=1500)
    if (execution.succeeded_count or 0) < 1:
        raise RuntimeError(
            f"nba-pra-pricing execution failed for {date}: "
            f"succeeded={execution.succeeded_count} "
            f"failed={execution.failed_count}")
    log.stamp("pra_job_done", f"execution={execution.name}")

    fname = f"probabilities_KXNBAPRA_{date}.jsonl"
    work = Path("/tmp/pra_replay"); work.mkdir(parents=True, exist_ok=True)
    cloud_file = ep.download(f"gs://{BUCKET}/{out_prefix}/{fname}",
                             work / "cloud.jsonl")
    LOCAL_BANK.mkdir(parents=True, exist_ok=True)
    ep.download(f"gs://{BUCKET}/Models/ops55/inputs/pra_ref/{fname}",
                LOCAL_BANK / fname)
    proc = subprocess.run(
        [sys.executable, "/app/verify_probs.py", date, str(cloud_file)],
        capture_output=True, text=True)
    out = proc.stdout + proc.stderr
    m = re.search(r"max abs diff by field: (\{.*\})", out)
    worst = ast.literal_eval(m.group(1)) if m else {}
    m2 = re.search(r"\((\d+) total\)", out)
    exact_bad = int(m2.group(1)) if m2 else -1
    detail = {"date": date, "out_prefix": out_prefix,
              "max_abs_diff": worst, "exact_field_mismatches": exact_bad,
              "verify_exit": proc.returncode,
              "strike_probs_diff": worst.get("strike_probs"),
              "pra_cdf_diff": worst.get("pra_cdf")}
    if not (worst.get("strike_probs") == 0.0
            and worst.get("pra_cdf") == 0.0 and exact_bad == 0):
        raise RuntimeError(f"PRA replay not value-exact: {detail}")
    log.stamp("pra_replay_verified", str(detail))
    return detail
