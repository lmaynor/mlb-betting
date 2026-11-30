# kalshi-quoter-1 — SPEED PACKAGE quoter host

Dedicated GCE host for the Kalshi RFQ fill-test quoter, provisioned
2026-11-27 (see PROVISION.md for the as-built record). It exists to fix the
two measured bottlenecks of the dev-VM runner: the egress proxy dropping
the Kalshi websocket roughly every 30 seconds, and the dev VM's reboots.
This host has direct internet egress (no proxy) and GCE live migration.

## Layout

| Piece | Where |
|---|---|
| VM | `kalshi-quoter-1`, us-central1-a, e2-small, 30 GB pd-standard, Ubuntu 24.04 (Python 3.12, the repo pin) |
| Service account | `kalshi-quoter@concrete-crow-445205-m4.iam.gserviceaccount.com` (scoped; see PROVISION.md) |
| App releases | `/opt/kalshi-quoter/releases/<full-git-sha>/`, `current` symlink flipped atomically by deploy.sh |
| Ledger | `/var/lib/kalshi-quoter/fill_test_ledger.sqlite` |
| Decision log | `/var/log/kalshi-quoter/fill_test_decisions.jsonl` (also banked to GCS prefix `Kalshi/rfq_fill_test/decisions`) |
| Secrets | fetched at service start by `kalshi-quoter-secrets.service` into tmpfs `/run/kalshi-quoter/` (mode 600); key ID length-checked at 36 chars; values never logged |
| Units | `kalshi-quoter-secrets.service` (oneshot), `kalshi-quoter.service` (the quoter; installed DISABLED) |
| Startup | instance metadata `startup-script` = `startup-script.sh` in this folder (idempotent; stops units before rewriting any file, writes atomically, never starts the quoter) |

## Deploy a release (install only, never starts anything)

```bash
~/workspace/beezy/quoter-host/deploy.sh <git-sha> [worktree]
# default worktree: ~/workspace/mlb-betting-gatefix
```

Builds a `git archive` tarball from the local worktree (the fill-test
release commits are local-only), copies it to the VM, unpacks into
`releases/<sha>`, builds the venv from the repo's `requirements.txt`,
smoke-checks that the runner's `--help` loads, flips `current`, and
leaves the service stopped and disabled.

## THE SWAP PROCEDURE (dev VM → kalshi-quoter-1) — do not improvise the order

Two quoters on one account split the RFQ flow and double the exposure
bookkeeping. The swap is strictly sequential: the dev-VM runner must be
verified DOWN before the VM quoter starts.

1. **Deploy the verified SHA** (above) and confirm the deploy script ends
   with the service `inactive / disabled`.
2. **Check for open exposure on the dev-VM runner**: read its decision
   log / ledger for any quote in `open` state. If a quote is open, decide
   explicitly: let it lapse (quotes die with their RFQ, ~3 h) or wait.
   Never swap with an open quote unaccounted for.
3. **Stop the dev-VM runner**: SIGTERM the
   `kalshi_rfq_fill_test.py live` process on the dev VM, then disable its
   supervisor cron (`fill-test-supervisor`) so it cannot restart, and
   verify with `pgrep -f "[k]alshi_rfq_fill_test.py live"` that nothing
   is running. (The supervisor restarts the runner whenever the GCS
   ENABLE flag exists and STOP is absent, so stopping the process alone
   is NOT enough.)
4. **Verify the flags**: GCS object `Kalshi/rfq_fill_test/ENABLE` exists
   and `Kalshi/rfq_fill_test/STOP` does not. Do not create, delete, or
   rename either flag as part of the swap; they carry over as-is.
5. **Start the VM quoter**: `gcloud compute ssh kalshi-quoter-1 ... --
   command="sudo systemctl enable --now kalshi-quoter.service"`.
   The secrets oneshot runs first; if the key ID is not exactly 36
   chars the unit fails and the quoter never starts (fail closed).
6. **Verify posture from the VM decision log** (local file or the banked
   GCS chunks): a `SESSION_START` record with `enabled: true`,
   `stopped: false`, and the expected balance; then evaluations flowing.
   Confirm the balance by shard while you are there: combo quoting draws
   on shard 1 (see PROVISION.md; the Nov 26 shard lesson).
7. **Rollback** (any doubt): `systemctl stop kalshi-quoter.service` on
   the VM, verify it is down, then re-enable the dev-VM supervisor cron
   and let it restart the dev runner under the same flags.

## Standing rules on this host

- Never run two quoters against the account at once (flow partitioning +
  split exposure books). The recorder (`kalshi-recorder-1`) is a separate
  read-only system and is never touched from here.
- Never edit files inside a release directory in place; deploy a new SHA.
- The startup script stops the units before rewriting their files on
  every boot (the recorder's Nov 26 rewrite-while-executing lesson). Do
  not remove that guard.
- Secret values are never printed, logged, or copied off Secret Manager;
  the only sanctioned path is `kalshi-quoter-secrets.service` → tmpfs.
