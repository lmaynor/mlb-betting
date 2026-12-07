#!/usr/bin/env python3
"""relaunch_mlb_schedulers.py -- recreate the 57 MLB offseason-park schedulers
that were deleted on 2026-11-16 (OPS-13 cost trim) from their archived
definitions, each recreated in the PAUSED state it was archived in.

The archive is credential-bearing (scheduler httpTarget headers carry API
keys), so it lives in the data bucket, NOT in this repo:
  gs://concrete-crow-445205-m4-mlb-data/OPS/cost-audit-2026-11-16/mlb_schedulers_fresh_2026-11-16.json
(a local copy also sits at ~/workspace/beezy/mlb_schedulers_fresh_2026-11-16.json).

This supersedes deploy/resume_mlb_season.sh for this set: that script resumes
jobs carrying an "[offseason-paused:]" description marker, but a live check on
2026-11-16 found zero markers on the parked jobs, so the marker flow would
have resumed nothing. Recreation from full definitions is the reliable path.
Scheduled run: March 1, 2027 (Luc's chosen date), via the
mlb-scheduler-relaunch-mar1 cron, with --resume so the fleet returns ENABLED,
the state it held in-season before the offseason park.

Usage:
  python3 deploy/relaunch_mlb_schedulers.py [--archive PATH] [--only NAME] [--dry-run] [--resume]

Idempotent: a scheduler that already exists is skipped, never overwritten.
"""
import argparse
import json
import subprocess
import sys
import urllib.request
import urllib.error

PROJECT = "concrete-crow-445205-m4"
LOCATION = "us-central1"
BUCKET_PATH = "gs://concrete-crow-445205-m4-mlb-data/OPS/cost-audit-2026-11-16/mlb_schedulers_fresh_2026-11-16.json"
API = "https://cloudscheduler.googleapis.com/v1"

STRIP_FIELDS = {"state", "status", "lastAttemptTime", "scheduleTime", "userUpdateTime"}


def gcloud(*args):
    return subprocess.run(
        ["gcloud", *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def load_archive(path):
    if path:
        with open(path) as f:
            return json.load(f)
    subprocess.run(
        ["gcloud", "storage", "cp", BUCKET_PATH, "/tmp/mlb_schedulers_archive.json"],
        capture_output=True, text=True, check=True,
    )
    with open("/tmp/mlb_schedulers_archive.json") as f:
        return json.load(f)


def api(method, url, token, body=None):
    req = urllib.request.Request(url, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, data=data) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", default=None, help="local archive path (default: pull from bucket)")
    ap.add_argument("--only", default=None, help="recreate just this scheduler name")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--resume", action="store_true",
                    help="leave recreated jobs ENABLED (in-season state) instead of pausing them")
    args = ap.parse_args()

    jobs = load_archive(args.archive)
    if args.only:
        jobs = [j for j in jobs if j["name"].split("/")[-1] == args.only]
        if not jobs:
            print(f"--only {args.only}: not in archive")
            return 1

    token = gcloud("auth", "print-access-token")
    parent = f"projects/{PROJECT}/locations/{LOCATION}"
    created, skipped, failed = 0, 0, 0
    for job in jobs:
        name = job["name"]
        short = name.split("/")[-1]
        status, _ = api("GET", f"{API}/{name}", token)
        if status == 200:
            print(f"SKIP (exists): {short}")
            skipped += 1
            continue
        body = {k: v for k, v in job.items() if k not in STRIP_FIELDS}
        if args.dry_run:
            print(f"DRY_RUN> would create PAUSED: {short} [{job.get('schedule','')}]")
            created += 1
            continue
        status, resp = api("POST", f"{API}/{parent}/jobs", token, body)
        if status != 200:
            print(f"FAILED create {short}: HTTP {status} {resp.get('error',{}).get('message','')}")
            failed += 1
            continue
        if args.resume:
            # A fresh create lands ENABLED, which is the in-season state.
            print(f"CREATED (enabled): {short}")
            created += 1
            continue
        # Archived state was PAUSED; a fresh create lands ENABLED, so pause it.
        status, resp = api("POST", f"{API}/{name}:pause", token, {})
        if status != 200:
            print(f"FAILED pause {short}: HTTP {status} {resp.get('error',{}).get('message','')}")
            failed += 1
            continue
        print(f"CREATED (paused): {short}")
        created += 1
    print(f"Done. created={created} skipped={skipped} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
