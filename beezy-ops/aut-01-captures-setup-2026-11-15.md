# AUT-01 step c: measurement captures setup — Nov 15, 2026

Luc approved Nov 15, 2026 ("Set up the captures and send the CLV question to Argon"). This record covers the two
captures the AUT-01 step-b backtest (aut-01-execution-backtest-2026-11-15.md) named as missing, plus a step-d
extension folding in Argon's RUL-20261115-autopilot-clv-definition requirements. Paper/shadow only throughout:
no real-money anything, no live signal or card path touched.

**Review/disable date for every scheduler created here: Nov 29, 2026.**
(The NOV-03 maker-study scheduler `novig-maker-study-30m` has its own separate Nov 28, 2026 disable obligation.
It was not touched.)

## Capture 1 — scheduled executor passes (fills/slippage at real latency + real closes)

### What was created

| Scheduler | Schedule | Target job | State |
|---|---|---|---|
| `novig-paper-executor-nhl-30m` | `5,35 * * * *` America/Chicago | Cloud Run job `novig-paper-executor-nhl` | ENABLED |
| `novig-paper-executor-nba-30m` | `5,35 * * * *` America/Chicago | Cloud Run job `novig-paper-executor-nba` | ENABLED |

Both are HTTP POSTs to `https://run.googleapis.com/v2/projects/concrete-crow-445205-m4/locations/us-central1/jobs/{job}:run`
with OAuth token for `scheduler-invoker@concrete-crow-445205-m4.iam.gserviceaccount.com` (cloud-platform scope),
attempt deadline 180s, and the default house retry config — the exact shape of the NFL executor's schedulers
(`novig-paper-executor-sweep-weekly` `10 */2 * * 1-6`, `-sun-am` `10,40 6-11 * * 0`, `-sun-rest`
`10 0,2,4,12-20,22 * * 0`, all America/Chicago) and of the NOV-03 precedent (`novig-maker-study-30m`,
`0,30 * * * *`). The `:05/:35` marks fire 10 minutes after the boards republish (`daily-projections-30m` at
`:25/:55`), the cadence pre-registered for the NBA job in nov-02-build-2026-11-13.md. `roles/run.invoker` for
scheduler-invoker was added on both jobs (idempotent, mirroring deploy/setup_novig_shadow.sh).

The NBA job question is settled: `novig-paper-executor-nba` **exists** (created unscheduled under NOV-02 on the
tagged image `nba-novig-20261113`; rebounds + threes wiring merged Nov 13, PR #281). It was scheduled the same
way as NHL. No new executor job was built and none was needed. Both jobs still run their tagged images
(NHL: `mlb-betting-feeds:nhl-novig-20261112`; NBA: `mlb-betting-feeds:nba-novig-20261113`), service account
`mlb-betting-sa`, maxRetries 0, task timeout 1800s.

### Overlap safety (checked before scheduling)

- The bank (`ev/novig/shadow_bank.py`) is append-only and create-only: chunks are named by run id + content
  hash and written with `if_generation_match=0`, and restore dedupes rows on natural keys (orders by intent_id,
  `INSERT OR IGNORE`). Concurrent or repeated runs cannot clobber or double-bank a row.
- Each run restores the shared ledger (prior orders, fills, and the `grp:*` position-hold markers) before its
  pass, so a later pass sees what earlier passes hold; paper `client_order_id` is a deterministic uuid5 of the
  intent (ev/novig/paper_orders.py), so a duplicated mirror order carries the same client id.
- Cadence vs runtime: an in-window pass takes ~3 minutes (Nov 12 NHL run: ~2.5 min) against a 30-minute
  cadence. The 1,500s snapshot wait only elapses when no game is in window, in which case the job exits 3
  having run no pass and banked nothing — the shipped NFL-pattern behavior. Off-window firings therefore cost
  runtime only, never rows.

### Verification (banked rows, not scheduler existence)

Both schedulers were force-run once, and their first natural `:35` fires also landed during verification.
Executions: NHL `novig-paper-executor-nhl-mhz9x` (triggered; succeeded, completed 2026-11-15T23:35:03Z) and
`novig-paper-executor-nhl-t5fsv` (the scheduler's own fire, created by scheduler-invoker at 23:35:01Z);
NBA `novig-paper-executor-nba-wpwwk` (triggered; succeeded, completed 23:33:01Z) and
`novig-paper-executor-nba-j7ql2` (natural fire). New chunks banked under `Novig/shadow_ledger/2026-11-15/`
(baseline that evening was 136 chunks of NFL Sunday traffic; NHL/NBA chunks are attributable by the
`nhl:`/`nba:` game_pk prefixes in their decision rows):

| Chunk | Source | Rows banked |
|---|---|---|
| `20261115T233258Z-1_40c0690b.jsonl.gz` | NBA (wpwwk) | 72 = 64 decisions, 4 orders, 2 fills, 2 kv |
| `20261115T233500Z-1_a00b2451.jsonl.gz` | NHL (mhz9x) | 162 = 97 decisions, 32 orders, 17 fills, 16 kv |
| `20261115T233700Z-1_07fbd0db.jsonl.gz` | NBA (j7ql2, natural fire) | 62 decisions |
| `20261115T233705Z-1_224b32da.jsonl.gz` | NHL (t5fsv, natural fire) | 85 = 81 decisions, 2 orders, 1 fill, 1 kv |

The NHL pass executed 16 intents and banked 17 fill rows — the capture is already producing the fill/slippage
population the backtest could not measure.

## Capture 2 — banked NHL/NBA closing panel

### Artifact and rule

**Location:** `gs://concrete-crow-445205-m4-mlb-data/ClosingPanel/{nhl|nba}/{ET day}.json.gz`, one file per
sport per ET day, produced daily with no manual intervention.

**The rule ("closing"):** for every event whose `commence_time` falls on the ET day, at two marks — close
(commence_time) and T-15m (commence_time − 15 min) — per (market, player, point) and per book, the panel banks
the book's prices from the **latest OddsAccum snapshot at or before the mark** in which that book quoted that
line (a per-book last quote, not one snapshot for all books), together with the snapshot timestamp used.
Novig's quote at each mark is lifted out separately (over/under American prices, snapshot ts, staleness in
minutes). Consensus at each mark is the leave-Novig-out median of the per-book two-way devigged over
probabilities from those last quotes, with the contributing book count — the backtest's Design B definition.
Source: the DEC-08 accumulator's raw snapshots `OddsAccum/{icehockey_nhl,basketball_nba}/raw/{ET day}/props_{HHMM}.json`
(snapshot timestamp = folder ET date + HHMM filename in America/New_York, verified against object creation
times); the extractor scans the day−1 and day folders, which is where an event's pre-commence snapshots live.
The rule text is also embedded in every panel file's metadata.

### Machinery

- Code: `ev/closing_panel.py` (new), branch `feat/aut-01-closing-panel`, **PR #308**
  (https://github.com/lmaynor/mlb-betting/pull/308), open and unmerged — merging is Luc's call. The job runs
  the branch's tagged image per the house pattern (Cloud Build `117680b1`, SUCCESS,
  `gcr.io/concrete-crow-445205-m4/mlb-betting-feeds:closing-panel-20261115`); `:latest` was not moved.
- Job: `closing-panel` (us-central1, SA `mlb-betting-sa`, 2 GiB / 1 CPU, task timeout 1800s, maxRetries 0,
  args `-m ev.closing_panel`, env `MLB_GCS_BUCKET` as a plain value, NBA-job precedent).
- Scheduler: `closing-panel-daily`, `0 6 * * *` America/Chicago, ENABLED, same HTTP/OAuth shape as Capture 1.
  The job's default day is yesterday ET, complete and fully commenced by 06:00 CT.

### Verification (proof day ET 2026-11-14, a completed game day)

A local proof run and then the deployed job (execution `closing-panel-mc7nq`, succeeded, completed
2026-11-15T23:59:36Z) produced identical counts; both panel objects were rewritten by the deployed run
(23:59:30Z NHL, 23:59:33Z NBA):

| Panel | Events | Rows | Novig close | Novig T-15m | Consensus close |
|---|---|---|---|---|---|
| NHL 2026-11-14 | 22 | 4,520 | 3,281 (73%) | 3,250 (72%) | 2,084 (46%) |
| NBA 2026-11-14 | 7 | 3,271 | 1,995 (61%) | 1,948 (60%) | 1,880 (57%) |

Eligible-market coverage (the markets the CLV question is about): NHL shots-on-goal + saves — 1,727 rows,
Novig close 1,110, Novig T-15m 1,100, consensus close 1,129. NBA threes + rebounds — 1,200 rows, Novig close
818, Novig T-15m 796, consensus close 583. Sampled Novig T-15m staleness on eligible rows: 3–5 minutes (the
accumulator's ~5-minute in-window cadence lands close to the mark).

## Step-d extension — Argon RUL-20261115-autopilot-clv-definition requirements

The ruling landed while these captures were being set up. The executor bank schema was already locked (the
jobs run fixed tagged images), so the requirements are folded in here as an audit of what the two captures
bank, plus the named gaps.

### 1. Three-way CLV decomposition inputs — banked

All three components (Entry Dislocation = P_cons,entry / P_fill − 1; Post-Entry Consensus Drift =
(P_cons,close − P_cons,entry) / P_fill; Same-Book CLV = P_novig,close / P_fill − 1) are computable per signal,
per consensus-age bucket (0–15m, 15–25m, 25–45m), from what is now banked:

- **P_cons,entry** — banked per decision (`decisions.p_cons`; `inputs_json.p_cons_side`). Verified on the
  Nov 12 NHL chunk (182 decisions).
- **P_fill** — banked (`orders.limit_price` / `filled_cost`, `fills.price`).
- **Consensus age at firing** — banked per decision (`inputs_json.cons_age_min`; Nov 12 sample: 16.4 min),
  so the three age buckets are a downstream grouping, no new capture needed. `book_age_s`, `disp`, and
  `shrink_h` ride along in the same record.
- **P_cons,close** — supplied by Capture 2 (`close.cons_p_over`, and `t15.cons_p_over` for the T-15m mark).
- **P_novig,close at T-15m** — supplied by Capture 2 (`t15.novig`), a genuine T-15m quote (last snapshot at
  or before commence − 15 min), **not** merely the last pre-commence quote. No deviation from the ruling's
  definition; observed staleness 3–5 min on the proof day.

Join key between the captures: (event, market, player, point, side) — executor decisions carry game_pk +
market + line + side; panel rows carry event + market + player + point. Note the ruling's decomposition
divides by P_fill (a probability), while the house `clv_gate` primary uses decimal-price ratios; both forms
compute from the banked raw inputs.

### 2. Depth / hold fields for the stickiness audit — partial, with a named gap

- **The feed exposes depth; the executor does not bank it.** Novig's book endpoint
  (`GET /v3/public/catalog/markets/{market_id}/book?depth=10`, ev/novig/client.py) returns price **and qty**
  per level, and the executor fetches depth-10 books at decision time — but no size is written into the
  decision rows or `inputs_json` (verified field-by-field on the Nov 12 chunk). L1 ask size ($) and top-3
  cumulative ask size at firing are therefore **not banked**; banking them is an executor change (record the
  already-fetched book sizes into `inputs_json`), named here as a gap, not built under this setup.
- **Banked at firing today:** the ask and limit prices, plus `inputs_json.yes_spread` and `wide_book` — a
  firing-time spread state from which a hold proxy is derivable, short of a true two-way hold.
- **At T-15m:** the closing panel banks Novig's two-way quote (over + under), so the **true two-way hold at
  T-15m is computable** from Capture 2. Depth at T-15m is **not available from any banked feed** — The Odds
  API snapshots carry no size anywhere (the backtest's finding stands). The depth half of the stickiness
  audit stays open until the executor banks book sizes.

### 3. Depletion probe — specified as Phase 1 instrumentation (AUT-01 step d), not built

Not capturable with the existing jobs: the executors are single-pass (no post-firing book re-reads), and
`post_sweep_ask` needs the firing-time depth-10 book state banked. Specified for Phase 1 instrumentation:
(i) at firing, bank L1 ask size, top-3 cumulative ask size, and `post_sweep_ask` (the residual ask after a
simulated sweep of the top-3 ask levels) into the decision's `inputs_json`; (ii) re-read each fired market's
book at +5m and +15m and bank the ask state for replenishment checks (the T-15m ask state already comes from
Capture 2). Partial proxy available today, analysis-time only: the OddsAccum ~5-minute snapshots can be
joined on fire time for approximate +5m/+15m Novig ask states on accumulator-covered markets.

## What is live now

- NHL + NBA paper executors pass every 30 minutes on fresh boards, banking decisions/orders/fills to the
  shared shadow ledger — the fill/slippage-at-real-latency population accrues from Nov 15, 2026.
- A closing panel for every completed ET day from Nov 14, 2026 forward, at close and T-15m marks — the
  price-CLV question is now settleable with real closes instead of proxies.
- All three new schedulers (`novig-paper-executor-nhl-30m`, `novig-paper-executor-nba-30m`,
  `closing-panel-daily`) carry the Nov 29, 2026 review/disable date in their descriptions and in this record.
