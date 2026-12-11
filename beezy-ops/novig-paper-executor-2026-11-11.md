# Novig paper trading subaccount and paper executor, Nov 11, 2026

## Bottom line

Done. A new paper trading subaccount ("ev-props-gcp") is open, funded with $1,000 of paper money, and holds a trading key whose private half lives only in Secret Manager. A new Cloud Run job, `novig-paper-executor`, is wired to that trading key on the paper host only and ran its one verification execution on Nov 11, 2026. The pass worked end to end: it planned against the production book, considered 13 candidates, and placed 0 orders and 0 fills because the executor's shipped EV gate rejected all 13 (REJ_EV_LOW). No scheduler was created. Recurring execution is Luc's separate decision.

One defect, fixed in configuration only: the verification execution is marked failed because the container hit its 1 GiB memory limit during the final gate-status step, after the pass had already completed and banked its ledger. The job's memory has been raised to 2 GiB. It was not re-run, per the one-verification-execution instruction, so the 2 GiB setting itself is unverified.

## 1. Existing subaccount: inspected, judged unusable

Read with the management key (job `novig-paper-inspect`, Nov 11, 2026, 20:48 CT):

- Paper wallet balance: $9,000.00000.
- Subaccounts on the account: 1.
- That subaccount: label "ev-props", balance $998.94000. It has a trading key registered (the record carries a keyId).

Judgment: the "ev-props" subaccount is unusable by us. A trading key is registered to it, but its private half is not in our Secret Manager and was never in our possession, so nothing on our side can sign orders for it. No recovery was attempted. Per the task instructions, a new subaccount was opened instead. "ev-props" and its $998.94 of paper money were left untouched.

## 2. New subaccount and trading key

Opened inside a one-off Cloud Run job (`novig-paper-setup`, Nov 11, 2026, 20:51 CT) using the repo's setup flow, so the Ed25519 trading keypair was generated in-job and never passed through any local file, log, or report:

- New subaccount: label "ev-props-gcp", opened at $0.00000.
- Trading keypair generated in-job (PEM, 119 bytes); the public half was registered to the subaccount with the management key.
- The trading key ID and PEM were written directly into two new Secret Manager secrets, names only:
  - `novig-paper-trading-key-id`
  - `novig-paper-trading-private-key`
- Write-back verification inside the job: both secret writes returned HTTP 200, and the read-back matched on hash and length for the PEM and on length for the key ID.
- Access note: the service account `mlb-betting-sa` holds `secretmanager.admin` on exactly those two secrets, because a per-secret version-adder binding was rejected by the API. No other secret's permissions changed.

## 3. Funding

- Amount moved: $1,000.00 of paper money from the paper wallet into "ev-props-gcp" (setup flow, fund direction, status Requested, then settled).
- Balances before: wallet $9,000.00000; "ev-props-gcp" $0.00000.
- Balances after (management-key read at 20:55 CT, after settlement): wallet $8,000.00000; "ev-props-gcp" $1,000.00000; "ev-props" unchanged at $998.94000. Account now has 2 subaccounts.

## 4. Trading-key scope verification

From a one-off job (`novig-paper-verify`, execution `novig-paper-verify-94hv4`, Nov 11, 2026, 20:56 CT) wired with the trading secrets only:

- POST /v3/echo: HTTP 200. Signature valid.
- Own subaccount balance: HTTP 200, $1,000.00000.
- Positions: HTTP 200.
- Account-wide balance: HTTP 403, code SCOPE_INSUFFICIENT.
- Subaccounts list: HTTP 403, scope insufficient.

Verdict: scope separation confirmed. The trading key reads and can act on its own subaccount only, and account-wide reads fail. That failure pattern is the pass signal, and it matches the Novig key model.

## 5. Paper executor job and verification execution

Job: `novig-paper-executor` (Cloud Run, us-central1, project concrete-crow-445205-m4), feeds image pinned at digest sha256:baa92ceb. Wiring mirrors the smoke and verify jobs: `NOVIG_PAPER_TRADING_KEY_ID` from the trading-key-id secret, the trading PEM mounted as a secret volume file at /secrets/novig/paper_trading.pem with `NOVIG_PAPER_TRADING_KEY_PATH` pointing at it. Paper host api.paper.novig.com only; production stays refused in code. No scheduler. The existing `novig-shadow-nfl` job and all other jobs were not touched. No repo code changes were needed or made.

Its driver restores the banked shadow ledger from GCS, loads the sweep consensus, runs the repo executor's pass with the paper venue, and banks the results.

Verification execution: `novig-paper-executor-9mphh`, launched Nov 11, 2026, 21:56 CT, timed against the 22:00 CT NFL sweep:

- Ledger restore: 0 chunks, empty ledger (correct for a first run).
- Paper venue session: OK, trading key live, paper risk gate not killed.
- Snapshot wait: the 20:00 CT snapshot (age about 114 to 119 minutes, 1 game in window) was too old, so the driver waited. The fresh 22:00 CT snapshot appeared at 22:02 CT (age 0.6 minutes) and the pass proceeded.
- Legs loaded: 3,856 production, 3,840 paper.
- Pass result: 13 plans considered, 0 executed. All 13 were rejected by the shipped EV gate (histogram: REJ_EV_LOW 13). The forward-CLV exec gate was disabled in shipped config (exec_gate_enabled false) and no gate defaults were changed.
- Paper orders sent: 0. Fills: 0. Filled units 0, filled cost $0.
- Ledger banked to GCS: 13 decisions, 0 orders, 0 fills, chunk `Novig/shadow_ledger/2026-11-11/20261112T040243Z-1_cf5579bb.jsonl.gz`.
- Execution outcome: marked failed. After banking, the container ran out of memory during the trailing gate-status computation (out-of-memory event 22:06 CT, terminated on signal 9, 1 GiB limit). The pass, the order path, and the banking all completed before that point.
- Correction applied: job memory raised from 1 GiB to 2 GiB. Not re-run (one verification execution per the instruction), so treat the 2 GiB setting as a provisioning fix that still needs its first live confirmation whenever Luc authorizes a run.

## What remains open

- Scheduling: none exists. Whether the paper executor runs on a cadence is a separate decision for Luc.
- Scope of the executor today: NFL player props only, the same universe as the shadow executor. NBA and NHL paper execution are separate work, not wired here.
- First live confirmation of the 2 GiB memory setting happens on the next authorized run.
- The executor has not yet placed a paper order: on its one run, no plan cleared the shipped EV gate. Order placement mechanics (IOC mirror, fill reconciliation) are exercised only when a qualifying plan appears.
- The two Gmail messages that carried the management key are still in Gmail; key-handling hardening was deferred in the smoke test and stays deferred.
- "ev-props" ($998.94 paper) remains on the account, unusable, untouched.
