"""OPS-55 job-batch-runner: generic parallel Cloud Run task runner.

Reads a task manifest JSON from GCS (env MANIFEST_URI), picks the
task for this container via CLOUD_RUN_TASK_INDEX, executes it, and
writes a per-task result JSON plus state-log stamps (OPS-54
instrumentation rule: the lane state log, not scheduler history, is
the duration source of record).

Manifest shape:
  {"run_id": "ops55-acceptance-1",
   "tasks": [{"task_id": "mod41-grade", "kind": "mod41_grade",
              "params": {...}}, ...]}

Task kinds: mod41_grade, pra_replay, ops48_sandbox, panel_fold.
Results land at gs://<BUCKET>/Models/ops55/results/<run_id>/<task_id>.json
and state stamps at .../state/<run_id>/<task_id>.jsonl.
"""
import json
import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, "/app")
sys.path.insert(0, "/home/hatch/workspace")

from google.cloud import storage  # noqa: E402

import cloud_cache as cc  # noqa: E402

BUCKET = os.environ.get("BUCKET", "concrete-crow-445205-m4-mlb-data")
_client = None


def gcs() -> storage.Client:
    global _client
    if _client is None:
        _client = storage.Client()
    return _client


def parse_gs(uri: str):
    assert uri.startswith("gs://"), uri
    bucket, _, name = uri[5:].partition("/")
    return bucket, name


def download(uri: str, dest: Path):
    bucket, name = parse_gs(uri)
    dest.parent.mkdir(parents=True, exist_ok=True)
    gcs().bucket(bucket).blob(name).download_to_filename(str(dest))
    return dest


def download_prefix(uri: str, dest_dir: Path) -> list[str]:
    bucket, prefix = parse_gs(uri)
    out = []
    for blob in gcs().list_blobs(bucket, prefix=prefix):
        if blob.name.endswith("/"):
            continue
        rel = blob.name[len(prefix):].lstrip("/")
        dest = dest_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        blob.download_to_filename(str(dest))
        out.append(rel)
    return out


def upload(local: Path, uri: str):
    bucket, name = parse_gs(uri)
    gcs().bucket(bucket).blob(name).upload_from_filename(str(local))
    return uri


def read_json(uri: str):
    bucket, name = parse_gs(uri)
    return json.loads(gcs().bucket(bucket).blob(name)
                      .download_as_bytes())


def write_json(uri: str, doc):
    bucket, name = parse_gs(uri)
    gcs().bucket(bucket).blob(name).upload_from_string(
        json.dumps(doc, indent=2), content_type="application/json")


def main() -> int:
    manifest_uri = os.environ.get(
        "MANIFEST_URI",
        f"gs://{BUCKET}/Models/ops55/manifests/current.json")
    idx = int(os.environ.get("CLOUD_RUN_TASK_INDEX", "0"))
    manifest = read_json(manifest_uri)
    run_id = manifest["run_id"]
    task = manifest["tasks"][idx]
    task_id, kind = task["task_id"], task["kind"]
    params = task.get("params", {})
    state_uri = (f"gs://{BUCKET}/Models/ops55/state/{run_id}/"
                 f"{task_id}.jsonl")
    log = cc.StateLog(state_uri, f"batch-runner:{task_id}")
    log.stamp("start", f"kind={kind} run_id={run_id} task_index={idx}")
    result = {"run_id": run_id, "task_id": task_id, "kind": kind,
              "task_index": idx}
    try:
        if kind == "mod41_grade":
            import task_mod41
            detail = task_mod41.run(params, log)
        elif kind == "pra_replay":
            import task_pra
            detail = task_pra.run(params, log)
        elif kind == "ops48_sandbox":
            import task_ops48
            detail = task_ops48.run(params, log)
        elif kind == "panel_fold":
            import task_panel
            detail = task_panel.run(params, log)
        else:
            raise ValueError(f"unknown task kind: {kind}")
        result.update({"status": "ok", "detail": detail})
        log.stamp("end", "ok")
    except Exception:
        result.update({"status": "error",
                       "traceback": traceback.format_exc()})
        log.stamp("error", traceback.format_exc(limit=3))
        write_json(f"gs://{BUCKET}/Models/ops55/results/{run_id}/"
                   f"{task_id}.json", result)
        print(json.dumps(result, indent=2))
        return 1
    write_json(f"gs://{BUCKET}/Models/ops55/results/{run_id}/"
               f"{task_id}.json", result)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
