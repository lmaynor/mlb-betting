# OPS-28 — Trading-lane migration to kalshi-quoter-1

Owner decision: Luc, Nov 30, 2026, 22:07 CT ("Move the trading lanes to the quoter VM").
Executed: Nov 30 22:08 CT – Dec 1 ~04:30Z, by a subagent lane under the parent agent.
Report date: Dec 1, 2026.

## Headline

1. **One family is fully migrated and proven banking on the quoter: the Polymarket US
   recorder.** One family is staged and parity-proven with its cutover sequenced to the
   06:00Z executor lock-back: the NBA Kalshi pollers.
2. **The BestBook family is BLOCKED on one IAM grant** (details below). Everything that
   consumes the BestBook tape — witness, staleness screener, panel-fair shadow quoter,
   props desk + bridge + liquidity recorder, OPS-25/OPS-26 evaluators — is staged on the
   quoter but cannot cut over until that grant lands, because their producer cannot read
   its API key there.
3. **Safety finding that contradicts the standing record:** the Nov 27 SPEED PACKAGE
   unit on the quoter was enabled and *had run the RFQ fill-test quoter live*. It is now
   disabled. No reboot of the quoter can auto-start a submit path.

## Access method (established and verified)

- Host: `kalshi-quoter-1`, project `concrete-crow-445205-m4`, zone `us-central1-a`,
  e2-small (2 vCPU, ~2 GB RAM + 2 GB swap), 30 GB disk (11 GB free at inventory),
  NAT 34.171.133.24, RUNNING.
- **SSH/SCP work only through IAP:** `~/google-cloud-sdk/bin/gcloud compute ssh
  kalshi-quoter-1 --zone=us-central1-a --project=concrete-crow-445205-m4
  --tunnel-through-iap` (and `gcloud compute scp` with the same flag). Direct SSH to the
  NAT IP fails through this VM's egress proxy (ssh exit 255), the same pattern as other
  direct-SSH targets from this VM. SSH lands as root.
- Uptime at inventory: **3 days 22 hours, one boot (Nov 27 06:05 UTC)** — the always-up
  contrast to this dev VM's 12 boots on Nov 30 is real.
- Python: system Python 3.12.3; per-family venvs were built under `/opt/beezy/venvs/`.
- Service account: `kalshi-quoter@concrete-crow-445205-m4.iam.gserviceaccount.com`
  (cloud-platform scope). Project-level role: `roles/logging.logWriter` only.
  Per-resource grants verified:
  - `roles/secretmanager.secretAccessor` on `kalshi-prod-api-key-id` ✔
  - `roles/secretmanager.secretAccessor` on `kalshi-prod-private-key` ✔
  - `roles/storage.objectAdmin` on `gs://concrete-crow-445205-m4-mlb-data` ✔
  - **No grant of any kind on `bestbook-api-key`** ✘ (see Blocker)

## Safety finding: the "never run" quoter had run live

The standing record said kalshi-quoter-1's units were "installed but disabled, never
run." Ground truth on the box:

- `kalshi-quoter.service` (the SPEED PACKAGE RFQ fill-test quoter; its wrapper exports
  `KALSHI_PROD_QUOTES_ARMED=1` and `KALSHI_RFQ_LIVE=1`) was **enabled**, was started
  Nov 27 17:22Z, Nov 27 23:47Z, and Nov 28 06:12Z, accumulated **14h 50m CPU**, and was
  stopped Nov 29 21:53:59Z (SIGTERM timed out, SIGKILL). Its decision log
  `/var/log/kalshi-quoter/fill_test_decisions.jsonl` is **1.62 GB** and its ledger
  `/var/lib/kalshi-quoter/fill_test_ledger.sqlite` is 18 MB. This is consistent with the
  RFQ fill test that was closed Nov 29 with zero acceptances all-time; the point is the
  run happened *from this host*, and the unit stayed enabled afterward.
- `kalshi-quoter-secrets.service` ran successfully Nov 27 15:22Z: it fetched the Kalshi
  prod key ID (36 bytes, length check passed) and private key (1,674 bytes, PEM shape
  passed) into tmpfs `/run/kalshi-quoter/` via the instance SA. Those tmpfs files are
  still present. The SA's Kalshi secret access works exactly as provisioned.
- **Action taken:** `systemctl disable kalshi-quoter.service` — verified `disabled`
  (state remains `failed`/stopped; no process running). The unit, its wrapper, and the
  tmpfs secrets were otherwise left untouched. Re-enabling it is an owner decision via
  the quoter-host swap procedure, as its own documentation requires.

## Lane inventory and tape dependencies (from fleet/registry.json)

Producers (tape writers):
- **bestbook-recorder** → raw BestBook stream bank + normalized `bestbook_books.jsonl`
  (two homes: `live-odds-measurement/` and `live-sniper-signals/nba/`). Needs
  `bestbook-api-key` from Secret Manager at each restart. No hard stop (standing).
- **bestbook-witness** → consumes the recorder's bank on the same host.
- **nba-kalshi-poller-v2** → `nba_kalshi_books.jsonl` + market meta. Keyless public API
  (`api.elections.kalshi.com`), stdlib + `requests`. Hard stop 2026-12-02T08:00:00Z.
- **nba-kalshi-fastml-poller** → `nba_kalshi_books_fastml.jsonl`. Keyless. Same hard stop.
- **nba-kalshi-props-poller** → `nba_kalshi_prop_books.jsonl` + prop meta. Keyless.
  Same hard stop.
- **polymarket-us-recorder** → `polymarket_us_books.jsonl` + market meta. Keyless public
  gateway, `httpx`. Internal hard stop 2026-12-16T08:00:00Z.

Consumers and what they read:
- **kalshi-staleness-screener** — reads the Kalshi books bank + the BestBook normalized
  tape (via `bestbook_query`) from local files. No API key of its own. Depends on
  bestbook-recorder AND the Kalshi pollers being co-located (or fed).
- **panel-fair shadow quoter** (`panel-fair/`, deliberately not fleet-registered) —
  reads the *raw* BestBook bank via `bestbook_query` from `~/workspace/beezy/bestbook-eval`
  (path is hardcoded to the dev-VM home; needs a path adaptation wherever it lands).
  Paper-only; its `quoter.py` contains no order-placement calls (grep-verified).
- **nba-props-taker-desk + nba-props-bridge + nba-props-liquidity-recorder** — desk and
  liquidity recorder consume the BestBook tape + Kalshi props tape; the bridge crawls
  BettingPros live and reads the Kalshi public API (no key). Desk hard stop
  2026-12-16T08:00:00Z; bridge hard stop 2026-12-02T06:00:00Z. `desk.py` imports
  `canary_sizing` from its `order_path` package — the desk code is entangled with the
  (locked) order path, so the order path was deliberately NOT copied to the quoter.
- **OPS-25 / OPS-26 shadow evaluators** (`game_line_canary/`, `game_line_canary_st/`) —
  consume the fastml tape + BestBook tape. OPS-25's live authorization ended tonight;
  OPS-26 shipped locked.
- **NBA in-play executor (stays here tonight, hard constraint)** — reads the ESPN tape
  and `nba_kalshi_books.jsonl` from this VM. This is why the Kalshi books poller cannot
  stop here before 06:00Z.

Excluded per the tasking: NFL live-model shadow, CBB live-model shadow, feed shootout
NBA/NHL (all end 2026-12-01T06:00:00Z), NHL props canary (stopped outright per
RUL-20261201). Also left here, outside the tasked families: `kalshi-singles-capture` and
`novig-singles-capture` (forward-capture daemons, hard stop Dec 3), `novig-offset-ladder`
(MAK-01, paper maker), `homefeed-ingest` (Luc's home-PC feed lands here; its Step 1 is
still pending his return home).

## Per-family status

### (a) BestBook recorder + witness — BLOCKED (permission gap), staged

- The quoter SA cannot read `bestbook-api-key`. Evidence, three ways: (1) the secret's
  IAM policy has no bindings for the quoter SA (no per-secret bindings at all were
  returned); (2) the SA's only project-level role is `roles/logging.logWriter`;
  (3) a live access attempt from the quoter using the instance SA token returned
  **HTTP 403 Forbidden** from Secret Manager.
- **Exact fix (owner/IAM action, one command):**
  `gcloud secrets add-iam-policy-binding bestbook-api-key --project=concrete-crow-445205-m4 --member=serviceAccount:kalshi-quoter@concrete-crow-445205-m4.iam.gserviceaccount.com --role=roles/secretmanager.secretAccessor`
- Staged on the quoter so the grant is the only remaining step: recorder + witness +
  `bestbook_query` code in `/opt/beezy/bestbook-eval/`, venv `/opt/beezy/venvs/bestbook`
  (websockets + requests verified importable), wrapper `/usr/local/bin/run-bestbook-recorder.sh`
  (fetches the key via the SA metadata-token REST pattern, env-only, never on disk;
  syntax-checked), and unit `beezy-bestbook-recorder.service` installed and **disabled**.
  The witness unit was not written yet; it follows the same pattern once the recorder
  runs there. Path note: the recorder also writes a normalized tape copy under
  `live-sniper-signals/nba/` here; the quoter layout mirrors `/opt/beezy/...` and the
  writer paths need the same one-time adaptation the panel-fair path needs — flagged,
  not silently changed.
- The dev VM remains the BestBook producer until the grant lands. No gap in the tape.

### (b) Kalshi books/fastml/props pollers + staleness screener — pollers STAGED + PARITY-PROVEN; screener STAGED (dependency-blocked)

- Pollers are keyless (public API), so no secret work was needed. Code + run scripts
  copied to `/opt/beezy/live-sniper-signals/nba/`, venv `/opt/beezy/venvs/nba-pollers`
  (requests verified), run scripts patched in the quoter copies only to call the venv
  python. Systemd units `beezy-kalshi-v2`, `beezy-kalshi-fastml`, `beezy-kalshi-props`
  installed, **disabled**.
- **Parity run (Dec 1 ~04:18–04:25Z, ~7 min of dual capture into quoter-local files —
  different output files from the dev VM's, so no same-file double-running):** the
  quoter banked fastml 168 rows vs 144 here, props 1,488 vs 739 here, books ~458 vs 340
  here over the same window, with identical row schemas (`{t, ts, tk, ev, series, ob}`).
  The quoter copies keep up at least as well as the dev-VM copies under this VM's CPU
  contention. Quoter units were stopped again after the parity window.
- **Cutover is sequenced, not skipped:** the dev VM stays the producer until the
  executor's 06:00Z hard stop, because the LIVE executor reads `nba_kalshi_books.jsonl`
  from this VM (hard constraint). At/after 06:00Z the cutover is: stop the three run
  scripts here (and remove their fleet registry entries, as was done for the Polymarket
  recorder), then `systemctl enable --now beezy-kalshi-v2 beezy-kalshi-fastml
  beezy-kalshi-props` on the quoter. The pollers' own hard stop (2026-12-02T08:00:00Z)
  is baked into their run scripts and travels with them; the Dec 2 slate generation of
  these supervisors should be written against the quoter layout directly.
- Screener: code + config copied to `/opt/beezy/kalshi-staleness/`. It cannot cut over
  until its BestBook tape input exists on the quoter — i.e., until family (a) is
  unblocked and the pollers have cut over. No unit written yet (deliberately; it would
  only fail against missing tapes).

### (c) Panel-fair shadow quoter — STAGED (dependency-blocked)

- Code copied (`panel_fair.py`, `kalshi_shadow_quoter/quoter.py`, run script) to
  `/opt/beezy/panel-fair/`. No unit; it was deliberately not fleet-registered here and
  stays a manually run shadow. Blocked on the raw BestBook bank existing on the quoter
  (family (a)) plus the hardcoded `~/workspace/beezy/bestbook-eval` path adaptation.

### (d) Polymarket US recorder — MIGRATED, banking proven on the quoter

- Cut over in order: project copied to `/opt/beezy/polymarket-us/` (code only; fresh
  venv with `httpx` + `polymarket-us==2.4.1`; launcher patched to the quoter venv);
  **LIVE.LOCK verified present** in the copied `venue/order_path/` and no keys exist on
  the quoter (none were ever stored in Secret Manager; the wrapper stays dark).
- Here: recorder process stopped and its fleet registry entry removed (registry now 29
  entries, with a migration note appended) so the fleet cannot relaunch it here.
- There: `beezy-pmus-recorder.service` **enabled and active**. Banking proof (new rows
  on the quoter, the required standard): 375 book rows within ~60 s of start; **3,172
  book rows by 04:26Z** with the freshest row 2 seconds old at check time. The recorder's
  internal hard stop (2026-12-16T08:00:00Z) is unchanged.

### (e) Props desk + bridge + liquidity recorder — NOT COPIED (documented), dependency-blocked

- All three consume the BestBook tape (family (a), blocked) and the Kalshi props tape
  (family (b), cutover at 06:00Z). The desk code is entangled with its locked
  `order_path` package (`desk.py` imports `canary_sizing` from it), and the tasking
  forbids submit-capable paths running on the quoter tonight — so no desk code was
  copied. Once (a) is granted and (b) has cut over, this family moves as one: desk +
  bridge + liquidity recorder with the order path copied only in its shipped-locked
  state (LIVE.LOCK present, no arming env), or not at all if the parent prefers the
  order path to exist only here. The Dec 1 13:25Z bridge admission verdict runs here
  regardless; nothing about tonight's staging touches it.

### (f) OPS-25 / OPS-26 shadow evaluators — STAGED (locked), dependency-blocked

- Code copied to `/opt/beezy/live-sniper-signals/nba/game_line_canary/` and
  `.../game_line_canary_st/`. **LIVE.LOCK verified present in both quoter copies**
  (OPS-25's lock was absent on the dev VM because its live instance is armed here until
  06:00Z; a fresh lock file was created in the quoter copy only — the dev-VM instance
  and its lock-back are untouched). No systemd units, no arming env, nothing runnable
  as a submit path. Cutover follows (a) + (b) (they consume fastml + BestBook tapes).

## Tape flow back to this VM (step 4) — built and verified

- Mechanism: `/usr/local/bin/beezy_tape_sync.py` on the quoter (stdlib only; instance SA
  metadata token; the SA holds `roles/storage.objectAdmin` on the bucket), run by
  `beezy-tape-sync.timer` every 5 minutes. It uploads changed tape files to
  `gs://concrete-crow-445205-m4-mlb-data/quoter-tapes/<family>/<file>` and keeps a
  size/mtime state file so unchanged files are skipped.
- Configured pairs: both Polymarket tapes (`polymarket-us/`) and all five NBA Kalshi
  tapes (`nba/`: books, fastml, prop books, both meta files). Adding a family is a
  one-line pair entry.
- Verified end to end: all six configured objects pushed with HTTP 200 and listed in the
  bucket; the quoter-written Polymarket books tape (rows timestamped after the dev-VM
  recorder was stopped) was downloaded to the dev VM with `gcloud storage cp` and read
  back — 495 rows at first read, schema identical.
- Research/backtests here can read the GCS objects directly, or a small puller can
  mirror them into the local layout; no puller was stood up tonight because the only
  fully migrated family's consumers (crosswalk/audit) are batch jobs that read GCS
  fine. Post-cutover, here-side *live* consumers of the NBA tapes need either the pull
  step or a move of the consumer — that choice belongs with the 06:00Z sequencing.
- Retention note: quoter disk has 11 GB free and the tapes grow; the sync pushes full
  current files (append-only JSONL, MB-scale per day at current rates). A roll-and-prune
  policy for quoter-local tapes should ride along with the Dec 2 poller generation —
  flagged, not built tonight.

## What deliberately stays here

- The NBA in-play executor and its directory/processes (hard constraint; LIVE on
  NOP@SAC until 06:00Z, lock-back handled separately here).
- All building, research, backtests, and the deploy work.
- BestBook production (until the IAM grant), the screener, panel-fair, props family,
  and OPS-25/26 evaluation (until their tape inputs exist on the quoter).
- The singles forward-capture daemons (end Dec 3), MAK-01 Novig offset ladder,
  homefeed ingest, and everything expiring at 06:00Z tonight.

## Owner action needed

1. **Grant the BestBook secret to the quoter SA** (one command, in the Blocker section
   above). This single grant unblocks families (a), (c), (e), (f) and the screener half
   of (b); everything else for those families is already staged.
2. Nothing else. The 06:00Z poller cutover commands are listed in family (b) for
   whoever runs the executor lock-back step; the disabled RFQ unit stays disabled
   unless the owner directs the quoter-host swap procedure.
