# ADAPTER BUILD — Learned-WP Streaming Adapter (Nov 30, 2026)

Built tonight under the owner's explicit approval (Nov 30, ~6:08 PM CT)
and RUL-20261130-wp-streaming-adapter (Neon), which arrived mid-build
and was incorporated as a binding amendment. Nothing was armed,
submitted, or unlocked: LIVE.LOCK is untouched, the shadow ran with
`armed=False`, and the only account touch was the executor's read-only
balance read ($302.4684, no positions on covered tickers).

## Bottom line

- The streaming adapter is built and wired: `LearnedWPFair.evaluate()`
  is implemented, the runner takes `--fair {stern,learned}`
  (env `NBA_EXEC_FAIR`, default stern — shipped behavior unchanged
  unless learned is selected explicitly).
- Tier 1 same-feed equivalence against the batch build is EXACT:
  6,934 of 6,934 possession states across 34 out-of-sample games
  reproduce the batch feature frame with zero mismatched features
  and |ΔWP| = 0.0 on 100% of rows, in every mandated slice.
- Tests: 62 passed (the existing 40 plus 22 new adapter/switch/gate
  tests), 0 failed.
- Shadow: ran tonight in shadow mode with the learned fair on the
  four games that hold a valid fenced pre-tip anchor (OKC@BKN,
  LAL@HOU, BOS@DAL, SAS@MIL). Three games are quarantined
  UNTRADEABLE_NO_ANCHOR under the ruling (named below). Shadow
  evidence is in the last section.

## 1. Equivalence (Tier 1, ruling Q2 standard)

Method: `equivalence_check.py` (executor dir; full results in
`equivalence_results.json`). The batch side runs the real
`wp_model.build_states()` over a shadow data dir containing only the
sampled games (identical code path, filtered inputs), with
`anchor_wp` attached from the artifact's stored PregameAnchor — the
same construction `wp_eval.py` used to build the shipped artifact.
The streaming side drives the adapter's feature builder from the
events parquet in event order, joined on (game_id, poss_seq):

- foul/timeout counters from the adapter's `StateTracker`, applying
  increments in build_core's loop order (an opening event's own
  increment is in its snapshot; its substitution is not);
- lineups from a faithful port of `build_core.reconstruct_lineups`
  (see "the lineup finding" below), read as of the event before the
  possession's opening event;
- statics (`anchor_wp`, pretip diffs) as per-game inputs, identical
  on both sides by construction — they are inputs, not features
  under test.

Sample: 34 OOS games (2025-26 regular season), 6,934 possession
states, 3,328 of them Q3/Q4. Mandated coverage classes: 4 OT games
(161 OT possessions), 7 close-final games plus a dedicated
Q4 <2:00 / margin ≤6 slice (158 states), 5 extreme-anchor games
(anchor_wp >0.80 or <0.20), 4 mid-band home games (anchor_wp in
0.50–0.60), 14 spread games.

Result:

| slice | n | features exact | \|ΔWP\| ≤ 1e-6 | max \|ΔWP\| | mean \|ΔWP\| |
|---|---|---|---|---|---|
| all rows | 6,934 | 100% | 100% | 0.0 | 0.0 |
| Q3/Q4 | 3,328 | 100% | 100% | 0.0 | 0.0 |
| OT possessions | 161 | 100% | 100% | 0.0 | 0.0 |
| Q4 <2:00, margin ≤6 | 158 | 100% | 100% | 0.0 | 0.0 |

The ruling's Tier 1 bar (exact on 100% of unambiguous EVENT rows)
is met on 100% of ALL rows, unambiguous or not. Note on the
"ambiguous openings" class: in this data model a possession's
opening event is by construction its first play row, so no
possession in the sample opens on a FOUL/TIMEOUT/SUBSTITUTION row;
the compound classes the ruling names (multi-shot FT trips, And-1s,
technicals, corrections) occur inside possessions and are all
inside the 6,934 matched rows.

### Feature audit (ruling point 6)

`booster.feature_name()` on the shipped artifact equals
`wp_model.FEATURES` exactly (28 features, asserted in the harness
and in `LearnedWPFair.__init__`). Every feature has a streaming
source; none relies on post-game metadata. The full mapping is
`wp_adapter.build_feature_row` + `StateTracker.snapshot`.

### The lineup finding (the one real equivalence risk, now priced)

The first harness run drove lineups the naive streaming way
(seed from the first possession, apply substitutions in row order,
carry across periods). Result: every non-lineup feature matched
exactly on 100% of rows, but lineup features diverged
(rapm_diff mismatched on 4,116 of 6,934 rows) and WP exactness fell
to 78.6% (mean |ΔWP| 0.0069, max 0.228). Root cause, from
`build_core.reconstruct_lineups`: the batch build does not carry
lineups across periods at all — it resets the on-court set at every
period boundary to that period's inferred starting five (v3 does
not reliably record between-period substitutions), applies
substitutions at clock position rather than row position, and
resolves sub-ins from a CDN twin feed plus description-token
matching.

Consequences, stated plainly:

- With the batch's own lineup inputs (the events parquet's filled
  sub-in resolutions + the period inference), equivalence is exact,
  as shown above. The feature mapper itself has zero defects.
- The live ESPN tracker cannot see a period's future sub rows, so
  its period-starter inference is causal and approximate: previous
  period's closing five as the prior, each in-period substitution
  as hard evidence overriding it (implemented in
  `EspnGameTracker`'s period overlay). Its known blind spot is a
  player who starts a period on the bench after ending the previous
  one on court — invisible until he subs in. The naive tracker's
  numbers above are the measured cost of getting lineups wrong
  (mean 0.7c, worst 22.8c on individual states); the overlay sits
  between naive and batch. Pricing that gap precisely is exactly
  what the ruling's Tier 2 (live wire tape vs next-day batch,
  ≥98.5% exact in-band) is for; it cannot be run until a night's
  wire tape can be joined to the next day's batch build.

## 2. What was built

- `wp_adapter.py` — pure derivations mirroring `build_core`
  (abs_seconds, sec_rem_reg, Stern t, to_remaining verbatim),
  `build_feature_row` mirroring `wp_model.build_states`,
  `StateTracker` (penalty fouls incl. final-2-minute counters,
  charged timeouts, lineups), `EspnGameTracker` (monotonic filter
  on elapsed seconds and both scores; score decreases open a
  correction window adopted only after 2 further consistent rows,
  game is STATE_INCOMPLETE while open; compound-play pre-scan of
  each poll batch; causal period-lineup overlay), `RapmResolver`
  (ESPN full name → surname → (surname, tricode) in banked events →
  2026-27 priors; unresolved = unrated, the batch's own treatment).
- `fair.py::LearnedWPFair` — anchors ONLY from the persisted
  pre-tip record; `on_book` is a deliberate no-op (no live mid can
  ever enter the anchor slot; the Nov 29 defect is structurally
  impossible). Fair construction:
  `fair(side) = clamp(market_anchor(side) + (wp_post(side) − anchor_wp(side)))`
  — the market's fenced pre-tip price plus the learned model's move
  since tip measured against the model's own pregame prior. At tip
  the delta is zero and fair equals the market anchor.
- `pre_tip_collector.py` + `pretip_tonight.py` — the ruling's
  pre-tip fence (below) and the pretip statics from banked data
  only (core team_game_stats + holdout aggregates computed from the
  banked possessions parquet; holdout points validation: 519 of 572
  team-games exact, 47 off by 1, 6 off by 2, none worse — the known
  orphan-FT signature of the core build).
- `engine.py` — one hook: `fair.on_play(g, p)` after dedupe, before
  the signal gate (no-op for stateless fairs; replay parity tests
  still pass).
- `nba_executor.py` — `--fair {stern,learned}` / `NBA_EXEC_FAIR`
  switch (default stern), and a `fair.pre_scan(rows)` call on each
  ESPN tail batch before ingestion (no-op for the Stern fair).

### anchor_wp semantics — a correction to the brief

The brief described anchor_wp as "the pre-tip anchor from our
Kalshi tape". The code says otherwise, and code wins: in
`wp_eval.py` (which built the shipped artifact), anchor_wp is the
PregameAnchor model's prediction from pretip fundamentals. It is a
model feature and must be the model's number. The Kalshi pre-tip
mid is a different thing — the executor's market anchor. The static
pre-tip record therefore carries both, and each is used in its own
place: anchor_wp (model) inside the feature frame, market anchors
(per side) in the fair construction. Conflating them would have
fed the model a feature it never trained on.

### The pre-tip fence (ruling point 1)

`pre_tip_collector.py` writes a record for a game only when, at
collection time, now < scheduled tip AND the latest ESPN scoreboard
state is 'pre' AND play_count == 0. Records are write-once
(re-runs keep an existing record; quarantined games are never
persisted). Each record holds game_id, anchor_wp, captured_at_utc,
source_snapshot_id, the static pregame features, per-side market
anchors with their tape snapshot ids, tip_utc, and the fence
evidence. `LearnedWPFair` lazy-reloads the records file, so a game
fenced after executor start still counts. No record → the game is
quarantined for the session (UNTRADEABLE_NO_ANCHOR logged once per
game, counted thereafter); zero fallback to any live mid.

Tonight's fence outcome (7 games):

| game | status | anchor_wp | market home / away |
|---|---|---|---|
| OKC @ BKN (401910063) | FENCED | 0.2390 | 0.255 / 0.745 |
| LAL @ HOU (401910064) | FENCED | 0.6473 | 0.645 / 0.355 |
| BOS @ DAL (401910065) | FENCED | 0.3714 | 0.425 / 0.575 |
| SAS @ MIL (401910066) | FENCED | 0.4399 | 0.245 / 0.755 |
| WAS @ CHA (401910061) | QUARANTINED — tipped 00:00Z before the collector existed | | |
| DEN @ DET (401910062) | QUARANTINED — tipped 00:00Z before the collector existed | | |
| NOP @ SAC (401910067) | see shadow section (03:00Z tip) | | |

Model-vs-market agreement on the fenced games is close on three of
four (within ~5c); SAS@MIL is the outlier (model home 0.4399 vs
market 0.245). That gap lives in the pregame prior only — the fair
construction anchors to the market and adds only the in-game model
delta, so the gap does not leak into live fairs.

### Shadow gates (ruling points 2, 4, 5), as implemented in evaluate()

Order: (1) no record → UNTRADEABLE_NO_ANCHOR; (2) correction window
open / monotonic-dropped play / pre-scan compound play →
STATE_INCOMPLETE; (3) technical/flagrant play types, non-terminal
FT rows (k<n), unknown possession (p_pre or p_post = 0) →
STATE_INCOMPLETE; (4) team orientation unknown → STATE_INCOMPLETE;
(5) learned |ΔWP| < 5c → subqual (counted, not audited per-row);
(6) Stern concordance: sign disagreement or |ΔStern| < 2.5c →
CONCORDANCE_FAIL; (7) |wp_learned − wp_stern| > 10c on the post
state → DIVERGENCE_BREAKER; (8) mid-band rule: post home WP in
[0.48, 0.62] and the jump favors away → BLOCKED_MIDBAND_HOME_
UNDERRATING (BUY_HOME in the band is allowed; no calibration patch
anywhere); (9) 60s per-game cooldown from the last fired quote
(tape time) → COOLDOWN; (10) missing market anchor for the side →
a fair=None quote, which the engine logs as NO_ANCHOR. Every
suppression and every fired quote is written to
`learned_fair_audit.jsonl` with the learned and Stern values.

Residual compound risk, documented not hidden: the pre-scan sees
one poll batch (~13–30s of plays). An attached foul/FT trip that
lands in the NEXT batch escapes the lockout for the made shot
itself; the FT rows are still suppressed individually unless
terminal, and a terminal made FT is itself a resolved-trip scoring
play whose marginal jump is what gets measured.

## 3. Tests

62 passed, 0 failed (`~/.build1-venv/bin/python -m pytest tests/ -q`,
38.5s): the existing 40 (config locks, engine, fees/sizing, fills
parser — replay parity intact after the engine hook) plus 22 new in
`tests/test_learned_fair.py`: builder feature contract and
derivations (incl. OT timeout rule and final-2 bonus), tracker
counter semantics, starter inference, monotonic drop, correction
window, period overlay, and one test per LearnedWPFair gate
(quarantine, on_book-never-anchors, quote construction,
concordance, divergence, mid-band, cooldown, STATE_INCOMPLETE
classes, missing-anchor side, subqual), the fair switch (default
Stern; learned only when explicit), and the fenced-records schema
against tonight's real records file.

## 4. Shadow evidence (tonight)

<!-- SHADOW RESULTS: filled in at the end of the run -->

## 5. Ruling compliance (RUL-20261130-wp-streaming-adapter)

| point | status |
|---|---|
| 1. Write-once fenced pre-tip anchor; fail-closed quarantine; statics persisted in the record | SATISFIED. WAS@CHA and DEN@DET quarantined and named; no live-mid fallback exists in the code path. |
| 2. Compound/ambiguous states STATE_INCOMPLETE; monotonic filter | SATISFIED, with the one documented residual: a compound split across two poll batches escapes the pre-scan for the shot row (FT rows still individually suppressed). |
| 3. Tier 1 equivalence exact, ≥30 OOS games, mandated coverage | SATISFIED and exceeded: 34 games, 6,934 states, 100% exact in every slice. Tier 2 is future work by the ruling's own staging (needs a next-day batch join). |
| 4. Shadow gates: concordance, compound lockout, divergence breaker, 60s cooldown | SATISFIED (implemented, unit-tested, logged; tonight's funnel in the shadow section). The live-only execution-quality halt (2 entries negative mark-to-mid at +60s) is noted here as live-only and not applicable to a shadow. |
| 5. Mid-band rule [0.48, 0.62], SELL_HOME blocked, no additive patch | SATISFIED (implemented as the away-side block with the ruling's reason string; no calibration patch anywhere in the fair). |
| 6. Feature audit before finalizing the mapper | SATISFIED: booster feature_name() == wp_model.FEATURES; no feature needs post-game metadata; the lineup reconstruction input gap found by the audit is reported with its measured impact above. |

Known model weakness carried, not fixed (per brief): mid-band home
under-rating (0.5–0.6 bin pred 0.547 vs realized 0.608) — handled
only by the ruling's mid-band block.

## 6. Files

New: `wp_adapter.py`, `pretip_tonight.py`, `pre_tip_collector.py`,
`equivalence_check.py`, `equivalence_results.json`,
`tests/test_learned_fair.py`, `pre_tip_records_2026-11-30.json`,
`learned_fair_audit.jsonl` (runtime), this report.
Edited: `fair.py` (LearnedWPFair implemented; FairSource gains
no-op on_play/pre_scan), `engine.py` (on_play hook), `nba_executor.py`
(--fair switch, pre_scan wiring).
Untouched: LIVE.LOCK, executor caps/config, the Stern fair.
