# AUT-01 Phase 0 live shadow — ARMED (Nov 16, 2026)

Luc authorized arming ("Do what you recommend for all", Nov 16, 2026). The 14-day live
shadow is running. This record is the arming evidence; the acceptance record
(aut-01-phase0-acceptance-2026-11-15.md) remains the backtest-window verdict (FAIL on
drift) that the live window now re-tests on live-captured data.

## What "armed" means mechanically (from the code)

- `ev/autopilot/config.py`: `load_config()` reads `AUTOPILOT_SHADOW_ARMED`; `stream.run_stream`
  raises unless the config loads armed (outside an explicit offline dry-run).
- Before today nothing ran the stream live: no Cloud Run job or scheduler referenced the
  package. A runner was created (below); the flag exists ONLY in that runner's environment.

## What was created

| Piece | Value |
|---|---|
| Runner module | `ev/autopilot/shadow_job.py` (PR #314, branch `feat/aut-01-shadow-runner`, snapshot commit 92694fba; open for Luc's merge — the job runs the branch's tagged image, closing-panel precedent) |
| Provisioning | `deploy/setup_autopilot_shadow.sh` (same PR; PAUSE=1 pauses the scheduler) |
| Image | `gcr.io/concrete-crow-445205-m4/mlb-betting-feeds:autopilot-shadow-20261116` (Cloud Build 48089209, SUCCESS) |
| Cloud Run job | `autopilot-shadow` (us-central1, SA mlb-betting-sa, 4 GiB / 1 CPU, timeout 1800s, maxRetries 0), args `-m ev.autopilot.shadow_job --from-day 2026-11-16`, sole secret MLB_GCS_BUCKET |
| Job env | `AUTOPILOT_SHADOW_ARMED=1` — set here and nowhere else. `AUTOPILOT_ENABLE_SAVES` NOT set (saves stay off, Dec 21 gate) |
| Scheduler | `autopilot-shadow-daily`, `30 6 * * *` America/Chicago, ENABLED, scheduler-invoker OAuth + run.invoker binding; description carries the window and the Dec 1, 2026 review/disable date |

One firing re-derives the whole window ledger from the accumulator bank (snapshot day
folders >= 2026-11-16), attaches closes from the same series, and banks
`Autopilot/shadow_ledger/latest.jsonl.gz` + `latest.thin_anchor_annex.jsonl.gz`
(overwritten derived artifacts) + a create-only summary at
`Autopilot/shadow_ledger/runs/{run_id}.json`. The shadow consumes the DEC-08 accumulator
bank only: NOV-01, the paper-executor schedulers, and the closing panel are untouched.

## Zero order path — re-verified with the runner added

- `tests/test_autopilot_shadow.py`: 18/18 pass on the branch, including
  `test_no_order_path_imports`, which scans every file in `ev/autopilot/` (the new
  runner included) for venue-client / order / signing references. Independent grep for
  the same banned tokens over the package: clean.
- First live ledger read-back: `venue_order_id` null on all 174 rows, `simulated` true
  on all rows. Fills, when they occur, are the stream's simulations at the banked ask in
  this private ledger only.

## First live firing — verified from banked rows, not process state

- Execution `autopilot-shadow-x84mv` (manual first run, Nov 16, 2026): completed successfully.
- Banked objects (all written 2026-11-16T06:36:13Z): `latest.jsonl.gz` (20,475 B),
  `latest.thin_anchor_annex.jsonl.gz` (1,432 B), `runs/20261116T063613Z.json` (summary:
  armed=true, enable_saves=false, from_day=2026-11-16).
- Ledger contents, read back independently: **174 rows**, all fired
  **2026-11-16T05:01:00Z (00:01 ET, Nov 16)**, game_day 2026-11-16. Funnel: 100
  REJ_CONS_THIN, 66 REJ_EV_LOW, 6 ANNEX_THIN_ANCHOR, 2 SKIPPED_STALE. Systems: NBA_REB 86,
  NBA_THREES 80, NHL_SOG 8. **Saves rows: 0.**
- 0 FILLED on this firing, stated plainly: at 00:36 CT the window's bank held only the
  00:01 ET overnight snapshot per sport (thin books — most candidates died at the 4-book
  anchor). This firing proves the live pipeline end to end; the fill population accrues
  from today's intraday snapshots, and each daily 06:30 CT firing re-derives the full
  window with closes attached. A pre-flight local run of the identical code path against
  a mirrored slice of the real bank reproduced the same funnel, and the unarmed
  configuration was verified to refuse and bank nothing.

## The window

- **Start: 2026-11-16 (ET)** — the ET day of the first verified live rows.
- **End: 2026-11-30 (start + 14 days).** Daily firings at 06:30 CT through the window;
  the Dec 1, 2026 firing is the final scoring pass (it re-derives the full window
  including Nov 30's completed series and closes). Scheduler review/disable: **Dec 1, 2026**.
- Window scoring (the dual bar over live-window FILLED rows) is a separate step after
  the window closes; nothing in this arming changes the Phase 0 verdict process or
  authorizes any execution beyond simulated fills. Real-money execution stays refused
  in code.
