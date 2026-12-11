# kalshi-quoter-1 — provisioning record (SPEED PACKAGE, infrastructure half)

Built 2026-11-27 by the provisioning lane. The host is provisioned and a
verified release is installed, but **the quoter has never run on it**: the
service is disabled and inactive, no secrets have been fetched, and no
GCS flag was touched. Starting it is the swap procedure in README.md,
which requires the dev-VM runner to be verified down first.

## The VM

| Field | Value |
|---|---|
| Name | kalshi-quoter-1 |
| Project / zone | concrete-crow-445205-m4 / us-central1-a |
| Machine type | e2-small (recorder is e2-micro; the quoter prices a copula per RFQ, so one size up) |
| Boot disk | 30 GB pd-standard (same as the recorder) |
| Image | Ubuntu 24.04 LTS (ubuntu-2404-lts-amd64) — chosen because it ships Python 3.12.3, the repo's pinned interpreter, natively; the recorder runs Docker on Debian and has no host-Python constraint |
| Status | RUNNING (verified via `gcloud compute instances list` after creation) |
| External IP | 34.171.133.24 (ephemeral) |
| Service account | kalshi-quoter@concrete-crow-445205-m4.iam.gserviceaccount.com, attached with the cloud-platform scope (same shape as the recorder; IAM does the real scoping) |
| Access | `gcloud compute ssh/scp --tunnel-through-iap` (direct SSH to the external IP is reset by this dev VM's egress proxy; IAP works and the project's IAP firewall path already existed). The recorder was never touched, not even by a describe of anything beyond the reads listed below |

Note on creation: the `gcloud compute instances create` call returned a
proxy 411 error page, but the insert operation completed (verified DONE
in the operations list and the instance present in STAGING, then
RUNNING). The AGENTS.md rule applies: judge by the operations list, not
the exit output.

## IAM — exact bindings granted (the full diff)

Before: the service account did not exist; it held zero bindings.
After: exactly four bindings, nothing else (re-read and verified after
granting):

| Scope | Role | Target |
|---|---|---|
| Secret | roles/secretmanager.secretAccessor | kalshi-prod-api-key-id |
| Secret | roles/secretmanager.secretAccessor | kalshi-prod-private-key |
| Bucket | roles/storage.objectAdmin | gs://concrete-crow-445205-m4-mlb-data |
| Project | roles/logging.logWriter | concrete-crow-445205-m4 (grants logging.logEntries.create) |

Recorder-pattern comparison (recorder SA read-only audited the same day):
- Secrets: identical shape, per-secret secretAccessor on exactly the two
  Kalshi production secrets. No project-level secret access.
- Storage: identical, bucket-level storage.objectAdmin. A
  prefix-conditioned tightening (Kalshi/ + EVSweep/ only) is possible
  later but was deliberately NOT applied: the proven recorder pattern is
  bucket-level, and IAM-condition edge cases on list calls are a risk
  not worth taking during provisioning. Recorded here as the known
  difference between "narrowest possible" and "recorder-proven".
- Project level: the recorder SA holds NO project roles. The quoter SA
  holds exactly one, roles/logging.logWriter, because the task specified
  logging.logEntries.create. That is the only project-level difference.
- No registry, scheduler, or compute roles: the quoter pulls nothing
  from Artifact Registry (deploys arrive as git archives over IAP scp).

## What is installed on the VM

- Metadata `startup-script` = `startup-script.sh` (this folder). Runs
  every boot, idempotent: stops both units before rewriting anything
  (the recorder's Nov 26 rewrite-while-executing lesson), 2 GB swap,
  persistent journald, python3 + venv, directory layout, then installs
  the helper, wrapper, and units via write-then-rename, daemon-reload,
  and forces the quoter unit disabled. First run completed
  2026-11-27T06:06:48Z (marker `/var/lib/kalshi-quoter/startup-done`).
- `/usr/local/bin/quoter_secrets.py`: stdlib-only; fetches the two
  secrets with the instance SA via the Secret Manager API into tmpfs
  `/run/kalshi-quoter/` (mode 600); logs lengths only; refuses (exit 1)
  unless the key ID is exactly 36 chars and the key parses as a PEM.
- `/usr/local/bin/run-quoter.sh`: the quoter's ExecStart wrapper; reads
  the tmpfs key ID, re-checks its length, exports the dev-VM runner's
  env contract (KALSHI_PROD_QUOTES_ARMED=1, KALSHI_RFQ_FILL_TEST_ENABLE=1,
  KALSHI_RFQ_LIVE=1, GCS_BUCKET/MLB_GCS_BUCKET, GOOGLE_CLOUD_PROJECT),
  and execs the release venv's `scripts/kalshi_rfq_fill_test.py live`
  with `--sizing-mode caps_only_test`, the ledger under /var/lib, the
  decision log under /var/log plus GCS prefix
  `Kalshi/rfq_fill_test/decisions`, and
  `--espn-base-url https://site.web.api.espn.com` (dev-VM parity; this
  host's direct egress likely reaches site.api too, unverified and not
  needed).
- Units: `kalshi-quoter-secrets.service` (oneshot, RemainAfterExit,
  RuntimeDirectory tmpfs 0700) and `kalshi-quoter.service`
  (Requires the secrets unit; Restart=on-failure). Checked-in copies in
  this folder; state verified over IAP ssh: **disabled / inactive**, the
  secrets unit has never run, no quoter process exists.
- Release installed by `deploy.sh 3547ae1`:
  `releases/3547ae17d2af841e8931aa231d8876d1ba8e7b43` (the MAK-02
  latency-fix + $100-budget tree the dev-VM runner currently runs),
  venv built from the repo's requirements.txt on Python 3.12.3, runner
  `--help` smoke check passed, `current` symlink flipped atomically,
  service left inactive/disabled. Disk after install: 6.7 GB of 29 GB.

## Cost estimate

e2-small on-demand us-central1 ≈ $12.26/mo; pd-standard 30 GB ≈
$1.20/mo; in-use external IPv4 $0. **Total ≈ $13.50/mo** list price
(e2 gets no sustained-use discount; free tier does not cover e2-small).
For scale: the recorder's e2-micro prices at ~$9.76/mo worst case.

## What remains for the swap (not done here, by design)

1. Luc's go for the swap itself (the fill test's continuation on the new
   host, and the standing question of whether it runs during the
   Nov 27–30 tape read).
2. The sequential swap in README.md: account for any open quote on the
   dev-VM runner → stop the dev runner AND its supervisor cron → verify
   down → verify ENABLE present / STOP absent (flags carry over
   untouched) → `systemctl enable --now kalshi-quoter.service` → verify
   SESSION_START (enabled, not stopped, balance, and the shard-1
   balance that combo quoting actually draws on).
3. After the swap, the code half of the speed package (parallel
   evaluation) deploys to this host via deploy.sh like any release.

## Files in this folder

- `PROVISION.md` — this record
- `README.md` — layout, deploy usage, and the swap procedure
- `startup-script.sh` — the VM's metadata startup script (source of truth for what is installed on boot)
- `deploy.sh` — local: install a git SHA onto the VM (never starts anything)
- `remote-install.sh` — the on-VM half of deploy.sh
- `quoter_secrets.py`, `run-quoter.sh` — installed to /usr/local/bin by the startup script
- `kalshi-quoter.service`, `kalshi-quoter-secrets.service` — checked-in copies of the units
