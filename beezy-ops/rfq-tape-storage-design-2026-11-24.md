# RFQ Recorder Tape — Storage & Retrieval Design

**Date:** Nov 24, 2026
**Directive (Luc, Nov 24, 2026, verbatim):** "Think about how you can store the data in a way that is cheaper to retrieve, e.g. precomputing things at ingestion time that you know you'll need later, vs having to recalculate it each time you need it. Also indices for searching and filtering on fields."
**Scope:** DESIGN ONLY. No code changes, no provisioning, no PRs. The production recorder (`deploy/setup_kalshi_rfq_recorder.sh`) is not yet provisioned — Luc's production read-only keys are still pending — so this design lands before the first production record is written and costs nothing to adopt now. It would be expensive to retrofit later (§4).
**Inputs:** the Nov 24 recorder field audit (`rfq-prelock-staging-2026-11-24.md`, item 1); the pre-registration addendum of Nov 24, 2026 (ratified: item 10 denominator exclusion, item 4 settled-fires weighting, $10 preview exclusion, items 13/16, item 12 V2 shadow-only); `rfq-flow-intel-2026-11-24.md` (spam threshold ratified by Luc Nov 24: ≥60 requests per rolling 10-min window per creator, sustained across 2 consecutive windows); the tape writer as built (`mlb/execution/kalshi/rfq_maker.py`, `RFQTape` / `RFQRecorder`); the decision-time leg object (`ev/kalshi_rfq_pricer.py`, `LegFairValue` and `_snap`).

---

## 0. Where the tape stands today (verified in code)

- **Write path.** `RFQTape` is append-only JSONL. In production mode it buffers 30 s and flushes immutable chunk objects to `Kalshi/rfq_tape/production/{UTC day}/{HHMMSS}_{seq}.jsonl` (GCS objects are not appendable; create-only is the right discipline and stays). The recorder job is a daily Cloud Run job (10:00 UTC scheduler, 24 h task timeout).
- **Record shape.** One `kind:"rfq"` record per RFQ: receipt `ts`, the **raw Kalshi message nested verbatim** (`rfq.legs`, `rfq.target_cost_dollars` as the string `"10.0000"`, `rfq.contracts_fp`, `rfq.creator_id`, `rfq.created_ts` when present), our would-be quote (`plan`, `reason`, `yes_bid`, `no_bid`), combo-level `p_yes_true` / `p_yes_cons` / `ev_per_contract` / `roi`, per-leg snapshots from `_snap()` — `{ticker, game_key, player_norm, side, p_leg, p_true_yes, n_books}` — and free-form `notes` (per-leg gate status, the `bounded` flag buried inside). A second record kind, `kind:"followup"`, lands ~15 s later carrying the public trades for the combo's traded ticker(s), joinable only by `rfq_id`.
- **What decision time knows that the tape drops.** `LegFairValue` carries, per leg, at the moment of decision: `disp` (book dispersion), `p_max` (highest de-vigged book probability), `updated_ts` (so fair-value age), `p_model_yes`, `pooled`, `is_hot_scratch`, `protected`, `team`, `stat`, `strike`, `market_class`, `sport`. None of these reach `_snap()`. Kalshi's own single-leg price (`q_kalshi`) is never captured at all. No field identifies which fair-book snapshot/feed vintage produced the prices.
- **Scale.** Demo day (Oct 26): 5,443 records across 4 executions; prime-time slice measured ~34 RFQs/min. A full production day plausibly banks 10⁴–10⁵ records at ~1–3 KB each — order 10–300 MB/day of JSONL, so a 14-day Window 1 is order 0.15–4 GB. **Storage is not the cost** (even 300 MB/day is under a cent/day on GCS standard). The cost is that every consumer below currently pays its own full scan of nested JSON plus a full re-derivation of every classification, bucket, and join — repeatedly, once per question, forever.

---

## 1. Retrieval inventory — every known read pattern, and what it costs today

Cost basis: "full scan" = download + JSON-parse every chunk in the window and re-derive the pattern's fields from the nested raw message. Python JSONL parsing runs ~30–60 MB/s/core, so one full-window pass is minutes at demo scale and tens of minutes at the high end of production scale — multiplied by how often each pattern runs and by every ad-hoc re-ask.

| # | Read pattern | Filters / joins on | Cadence | Cost under today's raw JSONL |
|---|---|---|---|---|
| R1 | **Window 1 judgment / scoring** — fires grouped by ET day, family, tier; pass/fail bars on the evaluable denominator with the ratified exclusions (KXNBA1Q / KXNCAAFGAME class out; `preview_10` out) | `is_fire`, ET day bucket, weakest-link family, tier, excluded-series class, settled outcome | Daily during the window + the frozen final scoring | Full scan per run; ET day re-derived from epoch `ts` per record; series class re-derived by parsing every leg ticker; exclusion applied by re-reading the nested raw message. The denominator — the number the whole window is judged on — is recomputed from scratch every time anyone asks. |
| R2 | **Calibration fits** — EB calibrator fit on **all evaluated rows** (ratified item 4: weights count settled fires; k_0 = 100 / min_rows = 30 in fires) | All rows (not just fires), family, `roi_claimed` on the **fee-corrected** denominator, settled flag/outcome | At window boundaries, pre-window fits, any re-fit | Full scan; worse, `roi` on the tape is the value the decision carried — the Q5 lesson (§4) is that a formula correction turns into a bespoke recompute script over every banked row. Fit inputs must be re-assembled per fit. |
| R3 | **V2 grading** (ROTTEN_LEG_V2, shadow-only per ratified item 12; revisited only on tape that carries `q_kalshi`) — per-leg stress: Condition A padded edge from `disp`, fair-value `age_sec`, `p_max`, `q_kalshi`; tune/holdout split by day | Leg-grain join: every leg of every evaluated combo, day split | Per validation cycle (9-day tune / 6-day holdout protocol) | **Impossible today, at any cost** — the fields were never written (audit gaps 1–2). Where fields exist, the leg-grain explosion (one row per leg) must be rebuilt from nested lists on every run. |
| R4 | **Settlement / outcome joins** — fires settled against realized outcomes, per leg and per combo | Canonical leg identity: player, team, stat, strike, side, game | Once per day per cohort + at window close | The RES-17 lesson, paid once already: banked names are dialect (`"Jabari Smith"` vs `"Jabari Smith Jr."`; `LA` vs `LAK`, also NJ/NJD, SJ/SJS, TB/TBL). 11 of 14 unresolved settlements in the Nov 15–17 measurement were pure dialect, and unresolved rows are *excluded*, biasing family n downward toward the floors. On this tape the join keys would be re-derived from raw `player_norm` / ticker strings per run, with the alias logic re-applied (or forgotten) per consumer. |
| R5 | **$10-preview exclusion** (ratified) — tag `target_cost_dollars == 10.00`, exclude from quoting population and from the judgment denominator; still recorded for flow composition | Exact decimal equality on a field that (a) lives nested in the raw message, (b) is a string (`"10.0000"`), and (c) is *absent* on contract-sized requests — absence is a different class, not a preview | Every scoring/coverage read (R1, R7) + Day-1 burn-in | Full scan + nested parse + string-to-decimal compare per record, per read. A float-compare bug here silently moves the denominator. |
| R6 | **Creator spam flag** (ratified threshold) — rolling 10-min count per `creator_id`; flag at ≥60 sustained across 2 consecutive windows; flagged creators recorded, not quoted | Self-join: for each record, count that creator's records in the trailing 600 s; then a sustain test across windows | At intake (live, per RFQ, once the quoting path exists) and retrospectively for measurement | The most recompute-hostile pattern on the tape: a naive read-side implementation is a windowed self-join over the whole day per evaluation — quadratic in a creator's volume, and the worst spammers (100+ requests/10 min on the demo slice) are exactly the expensive ones. At read time this is effectively un-runnable as a routine check; at write time it is one in-memory counter in a single-process recorder. |
| R7 | **Day-1 burn-in checks** — live $10-preview share, top-creator request rates, coverage denominators on the excluded-denominator basis; PR-A shadow-logging liveness | Counts by class/family/series; `preview_10` share; group-by `creator_id` | Hourly-to-daily during the first days of Window 1 | Three full scans of a growing day per check round, on the days when the answer is most time-sensitive (the clock-start decision waits on these). |
| R8 | **Ad-hoc forensics** — one combo (by `rfq_id`, or "the same combo re-fired" by leg set), one creator's history, one leg/ticker across the window | `rfq_id`; leg-set identity; `creator_id` + time range; leg `ticker` | Episodic, human-driven, often mid-incident | Full scan per question, plus a set-compare per record to recognize a re-fired combo (the demo slice already shows creators re-firing the identical combo 5–6 times in 30 s). The item-9 forensic (which admission order made the 188?) is the standing example of a one-off question that cost a dedicated reproduction script. |
| R9 | **Follow-up / markout reads** — what traded on the combo after our would-be quote (the FOLLOWUP_TRADED_YES_PRICE basis) | Join `kind:"followup"` records to `kind:"rfq"` records on `rfq_id`; traded ticker ≠ RFQ ticker for combos (resolved at record time by `_combo_trade_tickers`) | Per grading / markout pass | A cross-record join re-executed per read, over two interleaved record kinds in time-ordered chunks; the traded-ticker resolution (an exchange lookup) must never be re-done at read time. |

**The three most expensive patterns today:** R6 (quadratic self-join if done at read; free at write), R1+R2 (the judged numbers of the whole program, re-derived from nested raw JSON on every ask), and R3 (not expensive — *impossible*: the fields do not exist on the tape).

---

## 2. Precompute-at-ingestion spec — fields materialized at write time

Principle: the recorder is a single process that already holds every decision-time value in memory. Anything it can compute in O(1) per record at write time, no reader should ever recompute. All fields below are **additive** — the raw message stays on the record verbatim (evidence), the materialized fields sit beside it. Every record carries `tape_schema: 2` so readers can tell eras apart. A `kind:"run"` header record at daemon start carries `git_sha`, config hash, and `book_build_id` (below), so any record can be traced to the exact code and book that produced it.

### 2a. Hoisted scalars (out of the nested raw message)

| Field | Source at decision time | Serves |
|---|---|---|
| `rfq_id` | `rfq_msg` id (already the followup join key) | R8, R9 |
| `creator_id` | `rfq_msg.creator_id` (hashed, as received) | R6, R7, R8 |
| `created_ts` | Kalshi's timestamp when present (else null — absence is recorded, not backfilled with ours) | R8, latency checks |
| `target_cost_dollars_num` | Decimal parse of `rfq.target_cost_dollars`; **null when the field is absent** (contract-sized class) | R5, R7 |
| `contracts_fp_num` | Numeric parse of `rfq.contracts_fp` | R1, R5 |
| `n_legs`, `is_combo`, `collection_ticker` | Parsed RFQ legs / `mve_collection_ticker` | R1, R8, R9 |
| `combo_id` | Hash of the sorted (ticker, side) leg set | R8 — "same combo re-fired" becomes a stored key, not a per-read set-compare |

### 2b. Classification flags (the ratified population definitions, applied once)

| Field | Source | Serves |
|---|---|---|
| `preview_10` | `target_cost_dollars_num == 10.00` (exact decimal compare at write) | R1, R5, R7 |
| `excluded_series_class` | Leg tickers → `none` / `KXNBA1Q` / `KXNCAAFGAME` / `both` (ratified item 10) | R1, R7 |
| `in_denominator` | `not preview_10 and excluded_series_class == none` — the judgment-population membership, stored as one boolean so the denominator is a filter, not a derivation | R1, R7 |
| `family` | The engine's weakest-link `combo_family()` label (the label trust accrual already uses) | R1, R2 |
| `tier` | Tier A / B as decided | R1 |
| `is_fire` | Decision outcome (fire vs evaluated-only) — the calibrator's fit population and the item-4 fires count both key on it | R1, R2 |
| `bounded` | Hoisted out of `notes.bounded` (record-mode `p_yes_true` is an upper bound on bounded combos; consumers must respect it — today they must know to look inside free-form notes) | R1, R3 |
| `timing_approx` | Synthetic game-start flag (ratified item 13/16 semantics) | R1, R3 |
| `assumed_leg` (per leg) + `pricing_source` (per leg: `book` / `model` / `cross_venue` / `default`) | Luc's Nov 18 doctrine: assumed-leg fires are graded as their own class — that grading is only possible if the assumption is marked when it happens | R1, R4 |

### 2c. Day buckets (three, labeled, never re-derived)

| Field | Definition | Serves |
|---|---|---|
| `day_utc` | UTC date of receipt — the storage partition (already the folder) | layout |
| `day_et` | ET calendar date of receipt `ts` — the Window 1 scoring bucket | R1 |
| `w2_day` | ET date of the **earliest leg's game start** — the Window 2 pool bucket (engine semantics, item 8 of the pre-lock staging) | R1 (W2 shadow) |
| `earliest_commence_ts`, `mins_to_tip_min` | Min over legs at decision time | R1, R3 |

Two engines bucket the same record differently; storing both buckets, labeled, ends the recurring "which day does this combo belong to" ambiguity that item 8 had to fix in the harness.

### 2d. Per-leg enriched snapshot (extends `_snap()`)

Everything in this block exists on `LegFairValue` at decision time except `q_kalshi` (see §5, decision 1). Cost at write: copying fields already in memory.

| Field | Source | Serves |
|---|---|---|
| `q_kalshi` | Kalshi's own single-leg market price for this leg at decision time (+ `q_kalshi_ts`) | R3 — V2 cannot be graded without it; **unrecoverable later at any price** |
| `disp` | `LegFairValue.disp` | R3 Condition A |
| `age_sec` | `recv_ts − LegFairValue.updated_ts`, computed once (storing the difference, not just the input, because the pad bands key on age brackets) | R3 staleness pads |
| `p_max` | `LegFairValue.p_max` (null where the source retains no per-book values — null means "component missing", never 0) | R3 |
| `p_cons_yes`, `p_model_yes` | Per-leg consensus / model probabilities (today only combo-level values are taped) | R2, R3 |
| `pooled`, `is_hot_scratch`, `protected` | `LegFairValue` flags | R3, audits |
| `sport`, `market_class`, `stat`, `strike`, `team` | `LegFairValue` (several are currently recoverable only by re-parsing the ticker) | R1, R4, R8 |
| `feed_source`, `feed_published_ts` | The feed the leg's fair value came from and its published epoch (the loaders already return a published ts) | staleness audit (audit gap 3) |
| `book_build_id` | Run-level fair-book build identifier, also on the `kind:"run"` header | R3, forensics — which book priced this |

### 2e. Money fields — store components, not just results (the Q5 rule)

| Field | Note | Serves |
|---|---|---|
| `ask_no` | The NO ask the ROI was computed on | R1, R2 |
| `taker_fee_per_contract` | Canonical fee (`mlb/execution/kalshi/fees.py`) at decision time | R2 |
| `roi_claimed` | Computed on the **fee-inclusive** denominator `ask_no + fee` — the ratified corrected formula, applied at write from day one | R1, R2 |

Storing `ask_no` and the fee beside the result means any future formula correction is arithmetic on stored columns. §4 is what happens when only the result is stored.

### 2f. Creator rolling state (kills R6)

The recorder process already sees RFQs in arrival order; a per-creator deque is a few lines of in-memory state.

| Field | Definition | Serves |
|---|---|---|
| `creator_count_10m` | That creator's request count in the trailing 600 s **including this record**, as of this record | R6, R7 |
| `creator_flagged` | Flag state as of this record under the ratified rule (≥60 in a window, sustained across 2 consecutive windows) | R6 — the flag becomes a recorded, auditable fact |
| `creator_flag_since_ts` | When the current flag episode began (null when unflagged) | R6, R8 |

### 2g. Settlement join keys (the RES-17 rule: canonicalize at write, not at settle)

| Field (per leg) | Definition | Serves |
|---|---|---|
| `player_norm_canon` | `player_norm` with generational suffixes stripped (jr/sr/ii/iii/iv/v — the exact token set the RES-17 fix uses) | R4 |
| `team_canon` | Team code mapped through the alias table (LA→LAK, NJ→NJD, SJ→SJS, TB→TBL, …) | R4 |
| `settle_key` | One canonical string per leg: series \| game_key \| player_norm_canon \| team_canon \| stat \| strike \| side | R4 — the join becomes an equality on a stored column; the raw forms stay on the record for audit, and an `alias_rescued`-style counter remains possible at settle time |

### 2h. Follow-up, pre-joined in the derived layer

The `kind:"followup"` record stays as written (append-only evidence), but the derived build (§3) attaches its result onto the RFQ's derived row: `followup_traded_yes_price`, `followup_trade_count`, `traded_tickers` (the resolved combo tickers — an exchange lookup done once at record time, never repeated). Serves R9.

### 2i. Per-day aggregate sidecar

At day rollover the recorder (or the next day's job, before starting — §3) writes one small `day_summary` object per UTC day: record counts by kind; fires / evaluated / `in_denominator` counts; counts by family, tier, and `excluded_series_class`; `preview_10` count and share; flagged-creator list with counts; top-20 creators by count; follow-up attach rate. R7's burn-in checks then read **one small object per day** instead of scanning a growing day — on the days when the clock-start decision is waiting on them.

---

## 3. Index and layout spec

### 3a. Two layers, one rule: the raw tape is evidence, the derived layer is for reading

**Layer 1 — raw tape (unchanged layout, extended schema).** GCS JSONL chunks exactly as built: `Kalshi/rfq_tape/production/{UTC day}/{HHMMSS}_{seq}.jsonl`, create-only, raw message verbatim, now with the §2 materialized fields and `tape_schema: 2`. This layer is never mutated, never re-written, and is the court of record for any dispute about what was seen and decided. Keeping it byte-stable is what made the §8 audit's exact reproduction (2,068 of 2,068 values) possible on the harness population.

**Layer 2 — derived Parquet (new, built by batch, rebuildable from Layer 1 at any time).**

```
Kalshi/rfq_tape/production_derived/
  dt={UTC day}/
    combos.parquet      # one row per RFQ: all §2a/2b/2c/2e/2f fields + follow-up results (§2h)
    legs.parquet        # one row per leg: §2d + §2g fields, keyed by rfq_id
    day_summary.json    # §2i
  index/
    rfq_index.parquet   # rfq_id -> (dt, chunk key, line offset in chunk) across all days
```

- **Grain split is the point.** Scoring and calibration (R1, R2) are combo-grain; V2 and settlement (R3, R4) are leg-grain. One exploded table forces combo reads to re-aggregate; one nested table forces leg reads to re-explode. Two tables, joined on `rfq_id` when a question genuinely spans grains.
- **Build cadence — no new standing infrastructure.** The derived build is one batch pass over *that day's* chunks (incremental, never a whole-history rescan). It rides the existing recorder job lifecycle: the recorder writes `day_summary` at shutdown, and a finalize step in the same daily job (or the next morning's job, before it starts recording) builds yesterday's Parquet. Added cost: minutes of CPU per day on a job that already exists. No new scheduler, no new service.
- **Format: Parquet, because the stack already proved it.** BNK-14 banks `snapshot.parquet` daily in this same bucket layout (`Futures/kalshi/dt=YYYY-MM-DD/`), so pyarrow read/write is a known quantity here. Against JSONL, Parquet buys: ~5–10× smaller on this record shape, column pruning (a scoring read touches ~10 of ~60 columns), and partition pruning by `dt=` — a one-day question reads one day.

### 3b. Query layer: DuckDB over the Parquet partitions (recommended)

- **Shape:** DuckDB (embedded, in-process, no server) reading the GCS Parquet partitions directly with hive partitioning on `dt`. Every inventory pattern becomes a filtered aggregate over the derived layer: R1/R2 read `combos.parquet` for their days and columns only (seconds, not tens of minutes); R3/R4 read `legs.parquet`; R6/R7 read stored columns / `day_summary.json`; R8 uses `rfq_index.parquet` to land on the exact raw chunk and line for evidence, and the derived layer for everything else.
- **Cost case:** $0 standing. No cluster, no warehouse, no per-seat anything; compute is the batch jobs' own CPU, which the cost discipline already budgets. The alternative — BigQuery external tables over the same Parquet — is technically fine (partitioned Parquet scans run to pennies per query at this volume) but adds a new governed surface, a second SQL dialect in the codebase, and a billing line whose only benefit is browser-side ad-hoc SQL. **Recommendation: DuckDB now; BigQuery external table later only if Luc wants ad-hoc SQL access himself (§5, decision 2).** A SQLite sidecar was considered and rejected: it duplicates the Parquet data into a second format with weaker column pruning and a single-writer bottleneck, buying nothing DuckDB doesn't already provide over the same files.
- **What stays off the table:** the live quote path is untouched. Nothing here fetches, joins, or queries at quote time (standing speed rule); the derived layer is recorder/tape-side only, built after the fact, for measurement.

### 3c. Fields indexed / filterable (the search surface Luc asked for)

| Field | Where | Access pattern it serves |
|---|---|---|
| `dt` (UTC day) | Partition key, both tables | Every read prunes to its days first |
| `day_et`, `w2_day` | Columns, sorted within partition | R1's two bucket definitions without re-derivation |
| `creator_id` | Column in `combos` (low cardinality per day) + Parquet row-group statistics | R6 audit, R7 top-creator, R8 creator history |
| `rfq_id` | Key in both tables + `rfq_index.parquet` | R8 single-combo evidence lookup in O(1) chunk+offset |
| `combo_id` | Column in `combos` | R8 re-fired combo grouping |
| `family`, `tier`, `is_fire`, `in_denominator`, `preview_10`, `excluded_series_class`, `bounded`, `timing_approx` | Columns in `combos` | R1/R2/R5/R7 filters — the ratified population definitions as stored booleans/classes |
| `ticker`, `series`, `settle_key`, `player_norm_canon`, `team_canon` | Columns in `legs` (series derived from ticker prefix at write) | R3 leg filters, R4 settlement equality joins, R8 single-leg history |
| `settled` / outcome fields | Columns in a window-close `fires_settled` extract built by the grading step from `combos` + settlement records | R1/R2/R4 final reads without re-joining |

Within each day partition, `combos.parquet` is written sorted by (`day_et`, `family`, `ts`) so row-group statistics prune the common scoring slices; `legs.parquet` sorted by (`settle_key`, `ts`) for settlement passes.

---

## 4. Migration note — old rows stay old

- **The demo tape (Oct 26, 2026; 5,443 records) and the banked harness population (2,068 evaluated rows) stay byte-as-is.** They are evidence: the pre-registration §8 audit reproduced every banked `roi_no_taker` value exactly, and that reproducibility is worth more than schema uniformity. Nothing in this design rewrites a banked byte.
- **Schema v2 applies from the first production record.** The derived builder reads v1 (demo) records with missing-fields-as-null semantics, so cross-era queries run over one derived shape without forking code paths — nulls honestly mean "not captured in that era," never zeros.
- **Worth backfilling (one read-only batch pass, outputs only):** the derived Parquet + `day_summary` for the demo day, including `combo_id`, `preview_10`, and the creator counters — all computable from what the demo tape did record. Reason: the Day-1 burn-in checks compare live production flow against the demo baseline ($10 share, top-creator rates), and the comparison is only cheap if both eras sit in the same derived shape.
- **Not worth backfilling, because it cannot be done honestly:** `q_kalshi`, `disp`, `age_sec`, `p_max`, fair-book identity for any pre-v2 row. They were never captured; decision-time state cannot be reconstructed after the fact (even in replay sources, `p_max` existed for only 28.8% of banked legs). Any "backfill" of these would be fabrication wearing a schema's clothes. V2's live-tape revisit (ratified item 12) is therefore necessarily a production-era-only analysis.
- **The cautionary example, stated once so it is not repeated:** the `roi_no_taker` denominator bug (Q5) was a *derived* field stored without its components. Correcting it cost a dedicated script, a coordinator verification pass, and a pre-registration §8 audit over 2,068 rows — and it was only possible at all because the (p_cons, ask_no) pairs happened to be banked. At production volume the same correction costs 10–50× more, and for decision-time fields (`age_sec`, `q_kalshi`, book vintage) no correction is possible at any price. That asymmetry — cheap at write, impossible later — is the entire argument for §2.

---

## 5. What needs Luc's call

1. **`q_kalshi` capture (the one real behavior change).** V2 grading needs Kalshi's own per-leg price at decision time; the daemon does not currently fetch single-leg market prices for RFQ legs. In record mode this is a read-only public-data lookup at intake (the recorder already does one for the +15 s follow-up), but it is still added intake work and a definition to fix: which price *is* `q_kalshi` — leg YES bid, ask, mid, or last trade? Recommendation: store bid and ask (mid is derivable; the components rule of §2e applies). Needs Luc's go-ahead at provisioning, alongside the keys.
2. **Query surface.** DuckDB-over-Parquet is recommended and needs no decision (zero standing cost, batch-side only). BigQuery external tables are the only alternative with a (small) bill and a new surface — raised here so it is a choice, not a default; defer unless Luc wants ad-hoc SQL himself.
3. **Flag-as-fact.** §2f stores `creator_flagged` on the tape, making the ratified spam flag an auditable recorded fact rather than a read-time opinion. When a live quoting path exists, the same stored state is what intake would consult. No new decision needed — the threshold is already ratified — but the storage choice is flagged here because it makes the flag part of the permanent record.

**Not needing a call:** schema v2 field additions (purely additive, raw message preserved), the two-layer layout, the derived build riding the existing daily job, the demo-day derived backfill, and everything in §2b–§2e/§2g (each field implements a definition Luc has already ratified or a lesson already paid for).

---

*Design only — no code was changed in producing this memo. Implementation is a provisioning-time step, sequenced with Luc's production keys and the Day-1 burn-in checks.*
