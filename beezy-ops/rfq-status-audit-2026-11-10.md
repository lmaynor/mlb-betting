# Kalshi RFQ status audit — 2026-11-10

Scope: lmaynor/mlb-betting at main `3429be50`, plus unmerged branch `fix/soccer-kill-standalone-dc-edges` (commit `64f6535`, worktree `~/workspace/mlb-betting-soccer-dc`). Live GCP state checked Nov 10, 2026 (project `concrete-crow-445205-m4`). Audit only: no code changed.

**Bottom line:** the RFQ system is a complete, well-tested *pricing and recording* engine that has never quoted anything on any exchange and is not running anywhere today. The code for quoting exists end to end but is demo-only by hard guard, was never exercised against even the demo exchange's accept/confirm path, and the production tape recorder that was supposed to generate the calibration evidence was never provisioned. Luc's "not quite there" is generous: what exists is the brain and the tape recorder design; the recorder is unplugged and the hands have never been used.

## 1. Inventory

### Pricing core (ev/)
| File | What it does | Wired? |
|---|---|---|
| `ev/kalshi_rfq_pricer.py` (576 ln) | `InMemoryFairBook` (ticker → `LegFairValue`), `KalshiRFQPricer`: single-leg two-sided quotes and combo LAY pricing (yes_bid = 0 always; padded no_bid), Gaussian-copula joint for same-game legs with realized rho table (NFL/NBA, from 8,881 settled legs), fail-closed leg gates (min 2 books, dispersion ≤ 0.08, staleness ≤ 1500 s, hot-scratch), winner's-curse guard 0.15, fee reserve at maker rate. All `PricerConfig` defaults self-labeled UNVALIDATED. | Only via the daemon (below). Not imported by any scheduled job. |
| `ev/kalshi_rfq_props.py` (252 ln) | `PropFairIndex`: resolves NFL/NBA/NHL player-prop legs from the ticker alone against banked prop feeds (exact rung / curve / ladder), zero ParlayAPI credits. | Daemon only. |
| `ev/kalshi_game_legs.py` (558 ln) | Game ML/spread/total fair rows from a ParlayAPI slate pull (1 credit/market/sport); rung interpolation with league-typical SDs (UNVALIDATED); soccer `soccer_slate_rows` (see §2). | Daemon only. |
| `ev/kalshi_game_banked.py` (153 ln) | Same game rows from free banked feeds (BestBook ladders, else banked ParlayAPI snapshot), so the daemon usually needs no live pull. | Daemon only. |
| `ev/kalshi_props.py` (269 ln) | Prop ticker parser (`parse_prop_ticker`) used by the index and the fair book. | Shared with the board/pricer. |
| `ev/kalshi_rfq_replay.py` (539 ln) + `scripts/kalshi_rfq_replay.py` (127 ln) | Point-in-time replay of real settled Kalshi combos through the pricer; produced the Oct 25 design study and the Nov 3 leg-coverage study. | Offline analysis tool; run by hand. |
| `scripts/kalshi_sgp_rho.py` (239 ln) | Realized same-game correlation estimation feeding `SGP_CORR_TABLE`. | Offline, run by hand. |
| `nhl/game/matrix_pricer.py` (751 ln) | Mentions RFQ only as a consumer of NHL model payload SDs (game-leg interpolation). Not an RFQ module. | n/a |
| `ev/novig/liability.py` (121 ln) | Novig-side liability, not Kalshi RFQ. The Novig execution gate doc (2026-11-05) confirms RFQ caps were left untouched there. | n/a |

### Execution layer (mlb/execution/kalshi/)
| File | What it does | Wired? |
|---|---|---|
| `rfq_client.py` (229 ln) | `RFQClient` (create/confirm/delete quote, WebSocket `communications` stream) with a hard demo-only guard: any env other than `demo` raises `ProductionNotEnabled`. `RFQReadOnlyClient`: production, GET-only, two independent layers prevent any quote. Wire format verified against docs.kalshi.com 2026-10-25. | Daemon only. |
| `rfq_maker.py` (579 ln) | `RFQMaker` stateful loop (price → risk gate → POST quote in live mode), last-look auto-confirmer with abort shield, `RFQRiskGate` with its own kill key `kill_reason:kalshi_rfq`, `RFQLedger` (sqlite quote lifecycle), `RFQTape` (JSONL tape, local or GCS chunk objects), `RFQRecorder` (record-only handler with 15 s trade follow-up). | Daemon only. |
| `client.py`, `ledger.py`, `risk.py`, `fees.py`, others | Shared executor plumbing (RSA-PSS signing, pacing, 429 handling, fee formulas). | Shared with the (separate) order-book executor. |

### Daemon and deployment
| File | What it does | Live state (verified Nov 10, 2026) |
|---|---|---|
| `scripts/kalshi_rfq_daemon.py` (412 ln) | Three modes: `record` (price + tape, never quotes), `shadow` (full pipeline, no sends), `live` (sends quotes to the DEMO exchange; needs `KALSHI_RFQ_LIVE=1`). `production-readonly` env is record-only. | Not running anywhere. No scheduler fires it except the recorder script below. |
| `deploy/setup_kalshi_rfq_recorder.sh` (118 ln) | Provisions Cloud Run Job `mlb-kalshi-rfq-recorder` (production-readonly, record mode) + daily 10:00 UTC scheduler + tape to `Kalshi/rfq_tape/production/`; demo variant provisions `mlb-kalshi-rfq-recorder-demo` (no scheduler). | **Production job: DOES NOT EXIST. Scheduler: DOES NOT EXIST. Demo job: exists** (4+ executions on record, matching the Oct 26–27, 2026 demo tape runs). |
| `deploy/pause_mlb_offseason.sh` | Excludes `mlb-kalshi-rfq-recorder-daily` from the MLB offseason pause (pinned by `tests/test_offseason.py`). | Guards a scheduler that was never created. |
| beezy-vip (website) | No RFQ surface anywhere in lib/app/components. | n/a |

### Docs of record
- `docs/analysis/kalshi_rfq_combo_lay_2026-10-25.md`: design, wire-format deviations, demo tape findings, production recorder runbook (self-labeled "NOT yet done").
- `docs/analysis/kalshi_rfq_leg_coverage_2026-11-03.md`: replay of 169,186 real settled combos / 1,248,194 legs.
- `CONTEXT.md` §RFQ (lines ~3512–3530, 4476): states plainly "code + offline tests only, nothing run on any exchange" and, as of 2026-11-01, only the demo job exists in GCP. Both still true on Nov 10.

## 2. The pricing path

1. **Feeds → fair book.** Three feed families load into `InMemoryFairBook` on different clocks: (a) NFL prop rows from the sweep file `EVSweep/nfl_props/latest.json`; (b) prop indices for NFL/NBA/NHL resolved from banked feeds (`PropFairIndex`, zero credits); (c) game lines from banked feeds first (BestBook ladders, else banked ParlayAPI), with a live ParlayAPI pull only for a sport the banked feeds cannot serve (budget-capped at 120 credits/day).
2. **Leg → fair value.** Each row becomes a `LegFairValue`: leave-Kalshi-out, DFS-excluded de-vigged consensus `p_cons_yes` (median across books), book count, dispersion, timestamp. Blended truth `p_true_yes` = `market_blend_prob(p_cons, p_model)` only where a walk-forward blend weight exists for that (sport, stat) and the model is within 0.15 of consensus; otherwise pure consensus. NHL game rows can carry model probabilities from the NHL payload; NFL/NBA props resolved from tickers carry `p_model_yes = None` (pure consensus).
3. **RFQ → decision.** `parse_rfq` reads single markets and MVE combos (`mve_selected_legs`). Single-leg RFQs: **off by default** (`quote_single_leg=False`, `REJ_SINGLE_LEG_OFF`; passive single-leg making was measured −EV). Combos: LAY only. Every leg must pass the gates (≥2 books, dispersion ≤ 0.08, age ≤ 1500 s, not hot); a hot leg or unknown side rejects the whole combo; up to `max_unpriced_legs` unpriced legs may be dropped as a sound upper bound (default 0 = strict; recorder config used 16). Same-game combos are rejected unless explicitly enabled (`REJ_SGP_DISABLED`); same-player pairs always rejected. Joint probability via independence across games and a Gaussian copula inside a game. Combo must be a longshot (padded joint ≤ 0.35), edge = min(6c, max(3.5c, k × 1.5c)), and net-of-fee collateral ROI ≥ 3.0% or `REJ_LOW_ROI`.
4. **Decision → quote (live mode only).** `RFQMaker` risk-gates the collateral (caps loosened 2026-11-01 as scaffolding: $1,000/quote, $5,000/game, $2,500/player, 100 open), POSTs the quote on the demo exchange, and on `quote_accepted` runs the last-look shield (hot scratch, adverse move > 1.5c, exposure recheck, 2 s budget inside the 3 s HVM confirm window) before PUT confirm.

### Coverage and exclusions (measured, Nov 3 replay)
- Covered price sources: NFL/NBA/NHL only (props + game ML/spread/total). Everything else is dropped by design.
- Of 1,248,194 real combo legs: **14.7% priced**; strip the replay's snapshot-density artifact and the live-addressable base prices **20.6%** of legs, 41% of which are in uncovered sports anyway. Only **4.0% of combos have every leg priced**; 41.3% of combos contain at least one leg from an uncovered sport. NCAA (19.4% of legs) and soccer (14.7%) price at 0% in that replay (pre-soccer-build). **Coverage, not risk, is the binding constraint** (the demo tape said the same: 97% of decisions were `REJ_COMBO_LEG_UNVALIDATED`, 0.6% QUOTE).
- Known holes, verified in code:
  - **Soccer BTTS**: rows are emitted under a placeholder series `{kalshi_prefix}BTTS-{tail}-YES` (`ev/kalshi_game_legs.py`, `soccer_slate_rows`). No Kalshi BTTS series has been verified, so these rows **never match an RFQ leg** (docstring says so explicitly). Still true on the soccer-dc branch.
  - **Soccer spread**: disabled in the adapter (`ev/sports/soccer.py`): "Kalshi soccer margin grammar unverified (2026-11-03); 1X2 and totals only." The adapter's GAME/TOTAL suffix grammar itself is **not yet re-verified against live Kalshi markets**: the module docstring says it "is re-verified against live markets by scripts/probe_soccer_odds.py before the soccer legs are enabled in the RFQ book." The Nov 10 probe ran during the FIFA break and returned 0 EPL/UCL events, so this verification is still outstanding (EPL resumes Nov 21, UCL Nov 24–25).
  - **Soccer legs in the daemon**: `fetch_game_rows` routes soccer only when the daemon's game sports include `soccer_epl/soccer_ucl`; the recorder job config sets game sports to `nfl:nba:nhl` and prop sports likewise. Soccer rows exist in code but no configured daemon run includes them.
  - **NHL totals** are never emitted (shootout counts as a goal on Kalshi; adapter disabled).
  - **MLB props / period totals / team totals / specials**: no price source (37.8% of replay legs were uncovered sport/series by design).
  - **Staleness bind on game lines**: BestBook refreshes hourly; the leg gate rejects anything older than 1500 s, so banked game rows are usable roughly the first 25 of every 60 minutes. The gate was deliberately not widened (owner call, not made).

### What changed on the soccer-dc branch (unmerged, `64f6535`)
`ev/kalshi_game_legs.py`: `_soccer_priced_games()` deleted. Soccer rows no longer carry Dixon-Coles `p_model_yes` anywhere (ML, totals, BTTS), so a soccer leg's blended truth is the consensus itself. Fail-closed anchor added: a match with no complete-book 3-way consensus emits **no legs of any market** (totals/BTTS-only matches previously emitted standalone rows; they now count as `dropped_thin`). Placeholder BTTS ticker and disabled spread are unchanged. This narrows soccer RFQ surface to consensus-anchored 1X2 + totals on anchored matches, per Argon Direction 1/2. The branch is not merged and not deployed, so production behavior is still the main-branch behavior above.

## 3. Execution reality

- **Nothing has ever submitted an RFQ quote anywhere.** CONTEXT.md: "code + offline tests only, nothing run on any exchange." The only runs on record are the demo **recorder** executions (Oct 26–27, 2026), which by construction cannot quote (`RFQRecorder` never touches the client quote methods; record mode on the demo env still used the demo client only for GETs and the trade follow-up).
- **Demo tape exists** (`Kalshi/rfq_tape/demo/`, read 2026-11-01 per the design doc): 2,730 RFQs (2,720 combos), 16 would-be QUOTE decisions, 2,636 `REJ_COMBO_LEG_UNVALIDATED`, 58 `REJ_COMBO_NOT_LONGSHOT`. Its 490 follow-up trade rows are **not usable evidence**: the follow-up matcher keys on market ticker, but the RFQ's combo ticker differs from the traded market's ticker (`KXMVECROSSCATEGORY0-…` vs `KXMVECROSSCATEGORY-…`), and the demo exchange prints flat demo-bot prices. Per-leg diagnostics are present on only 32 records, so no why-histogram can be built from it.
- **Production tape: zero bytes, ever.** The recorder job, its scheduler, and both production secrets were never created (verified live Nov 10, 2026: job NOT FOUND, scheduler NOT FOUND, `kalshi-prod-api-key-id` and `kalshi-prod-private-key` MISSING). No production RFQ has ever been recorded, so there is no calibration dataset for the pricer's UNVALIDATED defaults. (A direct GCS listing of the tape prefixes could not be completed during this audit due to storage API retries; the conclusion rests on the job/secret/scheduler absence, which is dispositive: nothing exists that could have written production tape.)
- **Credentials:** demo Kalshi secrets exist in Secret Manager (`kalshi-demo-api-key-id`, `kalshi-demo-private-key`). Production read credentials were never created (owner decision pending in the runbook: create a production Kalshi API key, read-only if offered). No job env anywhere carries `KALSHI_RFQ_LIVE`; live mode also requires the demo env, so no deployed configuration can quote.
- **Fills / settlements / P&L:** none. There is no RFQ fill, settlement, or banked result anywhere: `RFQLedger` has only ever been a local/test sqlite; `on_quote_executed` has never fired outside tests. The replay studies (§2) are the only P&L-shaped evidence, and they are explicit that fills are *assumed* at our bid with no queue/competition modeling.
- **Never exercised** (design doc's own list, still accurate): `quote_accepted` handling, confirm latency against the 3 s HVM window, `accepted_side` semantics, the Kalshi tick grid. Also unverified: whether Kalshi's CDN accepts Cloud Run egress for the signed API and WS hosts (the recorder's first production execution was designed to answer this; it never ran).
- **Risk caps are scaffolding.** `RFQConfig` defaults were loosened 2026-11-01 ($1,000/$5,000/$2,500/100, from $50/$150/$75/25) explicitly "to be set later, before any production quoting exists." No real caps have ever been chosen.

## 4. Test state (run Nov 10, 2026)

| Suite | Result |
|---|---|
| `tests/test_kalshi_rfq.py` (pricer, maker, client guards, daemon config) | **113 passed, 0 failed** |
| `tests/test_kalshi_rfq_replay.py` | **28 passed, 0 failed** |
| `tests/test_kalshi_game_banked.py` | **13 passed, 0 failed** |
| RFQ core total | **154 passed, 0 failed** |
| `tests/test_novig_exec_gate.py` + `tests/test_offseason.py` (adjacent; offseason pins the recorder-scheduler exclusion) | **44 passed, 0 failed** |
| `tests/test_soccer_vertical.py` (soccer-dc worktree, incl. new fail-closed anchor tests) | **91 passed, 0 failed** |

All tests are offline (injected transports/clocks). No test touches a live exchange, which is precisely the unverified layer in §3.

## 5. Gap list (in order)

1. **[credential/access] Production Kalshi API key never created.** The runbook's step 1 is an owner decision (read-only key if Kalshi offers one). Without it there are no production secrets, and nothing downstream can start. Evidence: Secret Manager check Nov 10, 2026 (both `kalshi-prod-*` secrets missing); `docs/analysis/kalshi_rfq_combo_lay_2026-10-25.md` "Production recorder runbook (NOT yet done)".
2. **[code/infra] Recorder job + scheduler never provisioned.** `deploy/setup_kalshi_rfq_recorder.sh` exists and is complete, but was only ever run for the demo variant. Evidence: `gcloud run jobs describe mlb-kalshi-rfq-recorder` → NOT FOUND; scheduler NOT FOUND (Nov 10, 2026). `deploy/pause_mlb_offseason.sh` already guards the nonexistent scheduler.
3. **[verification] Cloud Run egress to Kalshi unverified.** Kalshi's CDN has 403'd shared Cloud Run IPs elsewhere in this repo; whether the signed API host and WS host accept this egress is unknown, and the recorder's watchdog (fail if no WS connect in 120 s) was designed to answer it on first run. Until the recorder runs, this is open.
4. **[verification] No production tape → no calibration.** Every pricer default (leg gates, edge ladder, ROI floor, copula defaults, interpolation SDs) is self-labeled UNVALIDATED, and the plan was to calibrate on the production shadow tape. Zero production tape exists (§3), so no quote parameter has any measured basis, and the demo tape cannot substitute (broken follow-up matching, demo-bot prices, diagnostics on 32 of 2,730 records).
5. **[verification] The quote/accept/confirm path has never run.** `create_quote`, last-look, and `confirm_quote` are unit-tested against fakes only. `accepted_side` semantics, real confirm latency inside the 3 s HVM window, and the tick grid are explicitly unexercised (design doc). Even a demo-exchange live run (`--mode live` on demo) has never been done.
6. **[code] Production quoting does not exist as a code path.** `RFQClient` refuses any non-demo env (`mlb/execution/kalshi/rfq_client.py`), and the daemon refuses shadow/live on production-readonly. Enabling real quoting is a deliberate build + owner decision, not a config flip.
7. **[data] Leg coverage is the binding constraint.** ~1 in 5 live-addressable legs price; only 4.0% of real combos are fully priced; 41.3% of combos contain an uncovered-sport leg. NCAA and MLB props have no source at all; NBA props were 61% NO_SNAPSHOT in replay (banking density); NFL game lines were never banked historically. Long combos additionally depend on `max_unpriced_legs > 0`, which prices an upper bound, not the combo.
8. **[verification] Soccer Kalshi grammar unverified.** GAME/TOTAL series grammar in `ev/sports/soccer.py` awaits re-verification against live markets via `scripts/probe_soccer_odds.py`; the Nov 10 probe found an empty slate (international break). Until a normal matchweek probe passes (EPL Nov 21, UCL Nov 24–25), soccer legs should not enter the RFQ book even though the row code exists. Soccer is also absent from every daemon job config.
9. **[code] Soccer BTTS can never RFQ-match.** Placeholder `{prefix}BTTS-` series in `ev/kalshi_game_legs.py:soccer_slate_rows` (both main and soccer-dc branch). Needs a verified Kalshi BTTS series before those rows mean anything to the pricer.
10. **[data] Game-line staleness window.** Banked game rows (hourly BestBook) are gate-rejected after 1500 s, leaving ~35 min/hour where game legs cannot price. Widening the gate for game lines is an owner decision that was explicitly not made (Nov 3 doc).
11. **[code] Risk caps are scaffolding values.** Current `RFQConfig` defaults ($1,000/$5,000/$2,500/100) were loosened to exercise demo plumbing. Real caps must be set before any quoting exists (rfq_maker.py header comment).
12. **[code] Follow-up trade matching is broken for combos.** `RFQRecorder._followup` / `fetch_trades_after` match on the RFQ's market ticker, which differs from the combo market's traded ticker (design doc, demo tape findings). Markout measurement on any future tape inherits this until fixed.
13. **[data] Single-leg quoting is off and unmeasured.** `quote_single_leg=False` by default on a prior −EV finding for passive prop making; there is no RFQ-specific single-leg measurement. Any future single-leg flow starts from zero evidence.

## What works today (fair statement)

- A complete, fail-closed pricing engine for NFL/NBA/NHL prop and game legs and combo lays, with realized-correlation SGP pricing, a last-look shield, an isolated kill switch, and 154 green offline tests.
- An offline replay harness that has already produced two honest measurement studies (design economics, leg coverage).
- A demo-exchange tape recorder that ran and produced a real (if flawed) demo tape.
- A complete, unrun provisioning script for the production read-only recorder.

What does not exist today: any production data, any quote ever sent, any fill, any calibration, and the production recorder itself.
