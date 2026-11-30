# NBC pull packaged for Luc's PC and emailed (Nov 12, 2026)

## Outcome

The NBC Sports prose pull is packaged for Luc's Windows PC and the email is SENT.

- Zip: [nbc-pull-pc.zip](sandbox://workspace/beezy/nbc-pull-pc.zip), 6,532,366 bytes (6.23 MiB), well under the 25 MB Gmail attachment limit.
- Bundle source directory: [nbc-pull-pc-bundle](sandbox://workspace/beezy/nbc-pull-pc-bundle)
- Email route: Gmail connector, from lmaynor21@gmail.com to Lmaynor21@gmail.com (self-send, as Luc asked).
- Subject: "NBC pull for your PC (nbc-pull-pc.zip)"
- Gmail message id: `1a1d356b10a0bc48` (RFC Message-ID `CAEW6CQK-1JUdWUyUzQkeyes90o3FFPsO+=MRfVXgfSWRA1zP_Q@mail.gmail.com`), sent 2026-11-12 23:17:15 America/Chicago.
- The send was approved on the connector card (not left pending), and the sent copy was read back independently: exactly one attachment, `nbc-pull-pc.zip`, application/zip, 6,532,366 bytes, body text as composed, no user edits.

## Bundle contents (zip root)

- `run.ps1` at the root, the single entry point.
- `README.txt` (what it is, the one possible manual step, progress/stop, overlap note).
- `requirements.txt`: `requests==2.34.2`, `pandas>=2.2.3,<3`, `google-cloud-storage==3.17.1`.
- `snapshot.json`: snapshot metadata (below).
- Five shard drivers under `shards\` (details below), plus `shards\shard{1..5}.json` player lists.
- Minimal local modules the drivers import: `nba\__init__.py`, `nba\config.py`, `nba\data\__init__.py`, `nba\data\nbcsports_archive.py`, `mlb_core\__init__.py`, `mlb_core\config.py`, `mlb_core\storage.py`.
- `cases_gap.json` at the root (the 1,318-case population the drivers derive per-player cutoff dates from; on the VM it lives in the separate rotowire-fix-evidence folder).
- State snapshot: `nbc_pull_progress.jsonl`, `ledger_checkpoint.json`, `shards\shard{1..5}_progress.jsonl`, `shards\shard{1..5}_ledger.json`.
- `logs\` folder placeholder (run.ps1 creates it if absent).

## Driver findings (from reading all five drivers and the archive module)

- All five drivers are phase-2 only: player set from their shard list, progress from their own progress file, dedupe ledger seeded from their own ledger file (or the shared checkpoint), banking via `nb.bank_player_pull` into `NBA/news/nbcsports_archive/` on bucket `concrete-crow-445205-m4-mlb-data`.
- Required env: `NBCSPORTS_PULL_ENABLED=1` and `GCS_BUCKET=concrete-crow-445205-m4-mlb-data` are asserted in code; `GOOGLE_CLOUD_PROJECT` and `GOOGLE_APPLICATION_CREDENTIALS` are consumed by the Google storage client (imported lazily inside `mlb_core.storage`).
- Third-party dependencies actually exercised: `requests` (drivers), `pandas` (imported at module load by `mlb_core.storage`, even though the banking path only uses its byte helpers), and `google-cloud-storage` (lazy import in the storage client). The archive parser itself is stdlib-only (regex and html.unescape, no BeautifulSoup). VM venv versions observed: requests 2.34.2, pandas 2.2.3, google-cloud-storage 3.17.1, Python 3.12.3. The bundle pins requests and google-cloud-storage to the VM versions and gives pandas a `>=2.2.3,<3` range so a current Windows Python can always find a wheel; the storage layer uses no version-sensitive pandas API on this path.
- Linux-only assumptions found, all in path constants: the repo path `/home/hatch/workspace/mlb-betting-nbc` in `sys.path.insert`, the evidence-dir constants pointing at `/home/hatch/workspace/beezy/nbcsports-evidence`, and the cases file path pointing at `/home/hatch/workspace/beezy/rotowire-fix-evidence`.
- One more input the task brief did not list but the drivers cannot run without: `cases_gap.json`. It is bundled at the root and the drivers' cases path points at it.

## Windows fixes shipped (bundle copies only; VM originals untouched)

1. Each driver's hardcoded repo path became a bundle-relative root: `ROOT = Path(__file__).resolve().parents[1]` inserted into `sys.path`; the evidence and shards constants became `str(ROOT)` / `str(ROOT / "shards")`; the cases path became the bundle root. Drivers 3 to 5, which live at the evidence root on the VM, were placed under `shards\` in the bundle so all five share the same relative layout.
2. `run.ps1` sets `PYTHONUTF8=1` (and `PYTHONUNBUFFERED=1`) for the drivers, so text files and player names use UTF-8 on Windows instead of the locale default encoding, matching the Linux run. No driver file needed encoding edits.
3. No other driver changes: pacing stays 2.6s + 0.5s jitter, the one transient retry, the HTTP 403/429 immediate abort, and the 5-consecutive-failure abort are byte-identical logic copied from the VM drivers.

## run.ps1 behavior

- Finds Python 3.11+ (prefers the `py` launcher at 3.12/3.11, then 3.13/3.14, then `python`); stops with a clear install message if none.
- Checks for `%APPDATA%\gcloud\application_default_credentials.json` before installing anything; if missing, prints `gcloud auth application-default login` and `gcloud config set project concrete-crow-445205-m4` (plus the Cloud CLI install URL if `gcloud` itself is absent) and exits without launching.
- Creates or reuses `.venv`, pip-installs `requirements.txt`, sets the four env vars for the children with the credentials variable pointed at the standard Windows ADC path.
- Skips any shard whose driver is already running on the PC (checked via process command lines), launches the rest detached with `Start-Process`, each with its own timestamped stdout/stderr logs under `logs\`, saves the launched PIDs to `run-pids.json`, does a 3-second still-running check, and prints the progress-count one-liner and the exact Stop-Process one-liner. It also prints the snapshot count at launch (computed live from the bundled progress files).

## State snapshot

- Taken 2026-11-12T23:12:10-06:00 (America/Chicago).
- 194 of 386 distinct players banked; 46,265 records summed over the latest banked row per player; zero malformed progress lines.
- Consistency method: per shard, the ledger was copied and JSON-validated first, then the progress file. The drivers write a player's progress row before rewriting their ledger, so this order cannot pair a new banked row with a stale progress file; at worst a player is skipped with a slightly stale dedupe ledger. The email discloses that the VM kept pulling after the snapshot and may be a few players ahead.

## Verification done from this VM

- `py_compile` passed on every bundled Python file (drivers and modules), with bytecode directed outside the bundle.
- Import test from the bundle alone (`PYTHONPATH` = bundle root, VM venv): `from nba.data import nbcsports_archive` and `mlb_core.storage` import cleanly and the archive prefix resolves to `NBA/news/nbcsports_archive`.
- Grep of the bundled drivers: no `/home/hatch`, `rotowire-fix-evidence`, or `mlb-betting-nbc` strings remain.
- Zip integrity: Python `zipfile` `testzip()` returned no bad file; the entry listing matches the layout above with `run.ps1` at the root.
- `run.ps1` was reviewed line by line statically. It was NOT executed on Windows: no PowerShell interpreter exists on this VM (checked `pwsh`/`powershell`), so its first real run is Luc's. The script is written to fail with a plain message, not a stack trace, at each external dependency (Python, ADC file, pip).
- Nothing in the live evidence directory was modified; the VM pull and watchdog were left running, per the plan that they stand down only after Luc confirms the PC copy is up.

## Email body (as sent)

Plain text, no em dashes: what the zip is; the snapshot count (194 of 386) and the disclosure that the VM may be a few players ahead with overlap described as wasteful, not corrupting; the exact code block (`Expand-Archive .\nbc-pull-pc.zip -DestinationPath .\nbc-pull-pc`, `cd .\nbc-pull-pc`, `.\run.ps1`); what run.ps1 does; the possible one-time gcloud login step with both commands; and the closing ask to reply when it is running so the VM copy and watchdog can be stood down.
