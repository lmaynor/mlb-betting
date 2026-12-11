NBC Sports prose pull: Windows bundle
=====================================

What this is
------------
The same five-shard NBC Sports prose pull that has been running on the VM,
packaged to run on this PC. It resumes from the bundled state snapshot and
banks to the same Google Cloud Storage bucket:

  gs://concrete-crow-445205-m4-mlb-data
  prefix: NBA/news/nbcsports_archive/

Snapshot: 194 of 386 players were banked at 2026-11-12 23:12:10 America/Chicago.
The VM pull kept running after the snapshot, so the VM may be a few players
ahead. That overlap is wasteful, not corrupting: the later corpus merge
dedupes. Reply on the email thread when this PC copy is running so the VM
drivers and their watchdog can be stood down.

Run it
------
From this folder in PowerShell:

  .\run.ps1

Pick the folder's final location before the first run. The .venv created on
the first run contains absolute paths; if you move the folder afterward,
delete .venv and run .\run.ps1 again.

The one possible manual step
-----------------------------
run.ps1 looks for Google Application Default Credentials at:

  %APPDATA%\gcloud\application_default_credentials.json

If that file is missing, run.ps1 stops before launching anything and prints
the one-time commands:

  gcloud auth application-default login
  gcloud config set project concrete-crow-445205-m4

Run those, then run .\run.ps1 again. If Windows says gcloud is not
recognized, install Google Cloud CLI first:
https://cloud.google.com/sdk/docs/install

Progress and logs
-----------------
run.ps1 prints the snapshot count at launch, a progress one-liner to rerun,
and the launched process IDs. Per-shard output and errors are timestamped
files under .\logs. Local progress and ledger state lives beside the drivers:

  .\nbc_pull_progress.jsonl
  .\shards\shard*_progress.jsonl
  .\shards\shard*_ledger.json

Do not edit the progress or ledger files while drivers are running.

Stop it
-------
run.ps1 saves the drivers it launched to .\run-pids.json and prints the exact
Stop-Process one-liner. Closing PowerShell does not stop the detached Python
drivers.

Notes
-----
Each shard keeps the original pacing (2.6 seconds plus up to 0.5 seconds of
jitter between requests), the original one-retry rule for transient network
errors, and the original stop rules: HTTP 403 or 429 stops that driver as a
block signal, and five consecutive player failures stop it as systematic.
