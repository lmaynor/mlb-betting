# MAK-02 gate-relaxation build — RUL-20261126 Ranks 1, 3, 4 (2026-11-26)

Branch: `feat/mak-02-gate-relaxation` in worktree `~/workspace/mlb-betting-gatefix`.
Spec: `~/workspace/beezy/argon-rulings/RUL-20261126-neon-gate-relaxation-verbatim.md`.
Scope: Ranks 1, 3, 4 only. Rank 2 (single-session consolidation) and Rank 5 (per-quote cap
$5 → $10 trigger) were NOT built; Rank 5 is a config decision for Luc, now informed by the
replay numbers below. The running live quoter in `~/workspace/mlb-betting-filltest-live`
was not touched. Nothing was pushed; no PR was opened.

## Field census (Rank 1 evidence)

Sample: 41 tape chunks drawn evenly (every 100th object) from
`gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production/2026-11-26/`
(4,063 chunks on the day; both recorder segments; 03:59Z–22:39Z), yielding 747 raw RFQ
payloads embedded in the banked `rfq` records. Census script and output:
`/tmp/tape-audit/census.py`, `/tmp/tape-audit/census_final.txt`.

- `contracts_fp`: present in 480/747 (64.3%), always a string. Two disjoint shapes:
  - positive in 177 (min 1.33, median 263.15, max 166,666.66; 153 of 177 fractional) —
    and in every one of those, `target_cost_dollars` is absent;
  - exactly `"0.00"` in 303 — and in every one of those, `target_cost_dollars` is present.
- `target_cost_dollars`: present in 570/747 (76.3%), always a string with 4 decimal places
  (`"5.0000"`, `"10.0000"`). Range $0.01–$10,000, median $10.00; 280 payloads (37.5% of all)
  are exactly `"10.0000"`, matching the known $10.00 preview-RFQ pattern that the
  production classifier's `preview_10` check already keys on. Unit = dollars is proven by
  that anchor plus the value range (as cents the median ticket would be $0.10; as
  centi-cents, $0.001).
- `contracts`: 0 occurrences in 747 payloads. `target_cost_centi_cents`: 0 occurrences.
- Every payload carries at least one usable size field; none is sizeless.
- The old code's failure shape: `contracts_fp: "0.00"` with a cash target is 76.3% of all
  payloads (570/747). The old `parse_rfq` kept `contracts = 0.0` for `"0.00"`, and the old
  combo pricer only derived contracts from `target_cost` when `contracts is None`, so cash
  RFQs produced a 0-contract, $0-collateral decision and died as SIZE_UNKNOWN in the
  quoter. That is the whole Rank 1 bug, proven from data.

## What was implemented

### Rank 1 — SIZE_UNKNOWN fix
- `parse_rfq` (`ev/kalshi_rfq_pricer.py`): non-positive `contracts_fp`/`contracts` now
  normalize to `None` (a `"0.00"` placeholder no longer masks the cash path); when
  `target_cost_dollars` is absent, `target_cost_centi_cents` is read and divided by 10,000;
  non-positive target costs normalize to `None`. Fail-closed: a payload with no usable
  field still yields `contracts=None, target_cost=None` and the quoter still skips it as
  SIZE_UNKNOWN.
- Combo pricer cash path: `contracts = floor(target_cost / max(1 - no_bid, tick)) + 1`
  (Neon's conservative rounding: never understate the contract count, hence never
  understate maker collateral). Previously a plain division.
- Tape replay view (`scripts/kalshi_rfq_fill_test.py::_view_from_tape_record`): same
  treatment — `contracts_fp_num == 0` is treated as absent and the cash fallback uses
  floor + 1.
- Decision log: every EVALUATION and QUOTED record from `FillTestQuoter.on_rfq_created`
  now carries `size_fields` — the raw size fields exactly as received
  (`contracts_fp`, `contracts`, `target_cost_dollars`, `target_cost_centi_cents`, raw
  values, only the keys present). This includes the FLAG_UNREADABLE / STOPPED / DISABLED
  and pricer-reject records.
- Tests from real tape shapes (`tests/test_kalshi_rfq.py`): the exact payload shapes from
  the census (positive `contracts_fp` string; `"0.00"` + `"5.0000"`; `"10.0000"` alone;
  centi-cents `"50000"` → $5.00; empty payload → both None) plus an end-to-end combo quote
  on the `"0.00"` + `"5.0000"` shape asserting contracts = floor + 1 and collateral =
  contracts × no_bid > 0.

### Rank 3 — telemetry split, unified leg count, open-quote reservation
- `REJ_COMBO_LEG_UNVALIDATED` split in the combo pricer, attributed from the per-leg
  `why_unmapped` sub-causes (vocabulary verified against `InMemoryFairBook.why_unmapped`):
  - `REJ_COMBO_LEG_LIVE` — any unmapped leg with why `no_game` / `no_game_line` (game
    absent from the pregame book: started, or not on the slate);
  - `REJ_COMBO_LEG_UNCOVERED` — why `sport_not_covered` / `unknown_series` /
    `known_series_unpriced`;
  - `REJ_COMBO_LEG_MISSING_BOOK` — every unpriced leg is an unmapped covered-game leg with
    why `no_rung` / `no_player` / `ambiguous_player` / `team_mismatch` / `no_stat` /
    `no_sport_index` (the covered-pregame-missing-book population Neon asked to measure
    before any Tier B routing; no routing was built — Rank 4 of the ruling's item list,
    rejected for Phase 1);
  - anything else (hot scratch, unknown side, soft leg gates like thin/stale/dispersed
    books, or a mix that does not resolve cleanly) keeps the legacy
    `REJ_COMBO_LEG_UNVALIDATED`. Every split rejection also records
    `notes["legacy_reason"] = REJ_COMBO_LEG_UNVALIDATED` so historical joins still work.
  - Leg-count rejections (below min / above max) emit `REJ_COMBO_LEG_COUNT` with the same
    legacy note.
- Leg count unified: `PricerConfig` gains `min_legs = 2` (its `max_legs = 16` already
  existed); `FilterConfig` gains `min_legs = 2` and its NON_COMBO check uses it;
  `FillTestQuoter` wires the filter's `min_legs` from the pricer's config so the live
  path runs one value. A parity test asserts the defaults agree.
- Open-quote reservation: a test confirms `ExposureBook` counts open unexpired quotes
  against the aggregate cap (an $18 open quote blocks a $4 quote at a $21 cap;
  fill keeps it committed; settlement releases it). The machinery itself pre-existed;
  no code change was needed.

### Rank 4 — `sizing_mode` (kelly default | caps_only_test)
- `FillTestConfig.sizing_mode`, validated in `__post_init__` (unknown values raise).
  CLI: `--sizing-mode` on both `dry-run` and `live` subcommands of
  `scripts/kalshi_rfq_fill_test.py`.
- Kelly mode is byte-for-byte the old decision behavior: same gate order, same reasons
  (including `STALE_ZERO`), same outcomes. The only additions are shadow fields on the
  evaluation/log records.
- `caps_only_test`: the Kelly ceiling no longer blocks; the taper no longer shrinks size;
  the Tier B 0.75 multiplier is not applied (all three are consequences of skipping the
  ceiling check — sizing is the per-quote cap and aggregate headroom alone). A taper
  weight of 0 (worst-leg book age ≥ 45 min; `STALE_ZERO_AGE_SEC = 2700` in the filter)
  becomes an explicit hard skip with its own reason, `STALE_BOOK_45`. Per-quote cap,
  aggregate cap, EV/ROI floor (pricer-side, untouched), and the live-game tip-off blocker
  are unchanged.
- Startup refusal: in `caps_only_test`, `FillTestQuoter.start()` refuses (records
  `SESSION_START_REFUSED` / `CAPS_ONLY_TEST_BANKROLL_LIMIT`, then raises) when the
  aggregate cap or the live balance exceeds $50. The live CLI path calls `start()` before
  any quoting, so the refusal fires there too. Tests cover cap-over, balance-over, and
  the clean-start case.
- Shadow logging in BOTH modes on every post-sizing evaluation and in the decision log:
  `sizing_mode`, `kelly_ceiling` (the full tapered Kelly ceiling, computed identically in
  both modes), `would_pass_kelly`, `kelly_mode_limit`, `caps_mode_limit`,
  `would_quote_other_mode`, and `taper_weight`.

## Replay (new sizer over today's banked tape)

Method: the shipped dry-run (`scripts/kalshi_rfq_fill_test.py dry-run`) over the 41
sampled chunks (747 RFQ records), ESPN scoreboard for 2026-11-26 fetched from
site.web.api.espn.com (the day's three NFL games at their real kickoffs), balance $21,
plus a per-fire pass with committed = 0 to isolate the sizer from aggregate sequencing.
Replay artifacts: `/tmp/tape-audit/replay_caps_stdout.json`, `replay_kelly_stdout.json`,
`replay_detail.py`.

- 25 admitted fires in-sample (3.3% of records; the live day ran 3.9%).
- The new sizer sizes **25 of 25** admitted fires. SIZE_UNKNOWN is eliminated (live today:
  111 of 165 admitted fires, 67%, died there).
- Sequential dry-run: 0 quotes in kelly mode (24 KELLY_CEILING, 1 NON_SPORTS) and 0 in
  caps_only_test (24 PER_QUOTE_CAP, 1 NON_SPORTS). Caps mode converts every Kelly death
  into a per-quote-cap death; it does not manufacture quotes at a $5 cap on this sample.
- Why: admitted-fire collateral under the new sizer runs min $5.95, median $50.40, max
  $592.10. The three smallest are $1.00 target-cost tickets at no_bid 0.85–0.91 needing
  $5.95 / $8.90 / $10.92 — Neon's collateral leverage (a $1 ticket on a ~9:1 parlay needs
  ~$9–$11 of NO collateral) measured on live flow.
- Quotable counts by per-quote cap (per-fire, aggregate ignored): $5 → 0 of 25;
  $10 → 2 of 25; $25 → 7 of 25; $50 → 12 of 25. On this evidence the Rank 5 trigger
  (clean slate yields < 5 eligible quotes → raise the per-quote cap to $10) would fire;
  that remains Luc's call.
- Caveat: the sample is ~1% of the day's chunks. The earlier full-morning-tape dry-run
  (1,174 admitted fires) found 16 sub-$5 quotes, so sub-$5 fires exist in the full flow;
  they are roughly 1% of admitted fires and none fell in this sample.

## Test results

- Targeted: `tests/test_kalshi_rfq.py` + `tests/test_rfq_fill_test.py` —
  157 passed, 0 failed (CI venv).
- Full suite: **5,644 passed, 2 skipped, 0 failed** in 643s (CI venv
  `~/workspace/mod04d-fix/ci-venv`), log at `/tmp/full_suite_gatefix.log`.

## Deviations and gaps found in the prior lane's code

1. **No census artifacts existed.** The task brief pointed at `/tmp/tape-audit`; the
   directory did not exist. The census above was done fresh for this memo. The lane's
   test payload shapes turned out to match the real tape exactly (verified against the
   census), so its tests stand as genuine tape-shape tests.
2. **Centi-cents conversion is name-based, not data-proven.** `target_cost_centi_cents`
   appears in 0 of 747 real payloads, so the /10,000 conversion cannot be proven from
   data; it follows the field name and Neon's spec. It is dead code on current flow. If
   the field ever appears with a different scale, the error would be 100x and the floor+1
   buffer would not cover it — the same residual risk Neon flagged. Mitigation available
   if wanted: drop the centi-cents branch until the field is observed (fail-closed would
   then apply). Left as built, flagged here.
3. **Leg-count unification is partial by design.** The filter gained `min_legs` only; it
   has no `max_legs`, because the ratified filter deliberately carries no upper leg-count
   gate (EX_EXTREME_LEGS was removed Nov 25). Unification therefore means: one shared
   `min_legs` (wired from the pricer in the quoter, parity-tested) and the pricer's
   config-owned `max_legs = 16`. Building a filter-side max would have changed recorder
   classification behavior beyond the ruling.
4. **Duplicate-leg-ticker rejections moved to `REJ_COMBO_LEG_COUNT`.** Previously
   UNVALIDATED. A duplicate ticker is a combo-shape defect, not a leg-validation failure;
   the move is defensible but is a judgment call beyond the letter of the split list.
5. **Pricer behavior change outside the quoter (intended, conservative).** The floor+1
   cash path and the `"0.00"` normalization change `QuoteDecision.contracts/collateral`
   for cash-denominated RFQs everywhere the pricer runs (recorder replay, analysis):
   collateral estimates for those RFQs rise from $0 (broken) to the conservative true
   value. Kelly-mode quoter decisions are otherwise unchanged; the full suite passing is
   the regression evidence.
6. **"Tapered size" shadow field is the ceiling, not a separate number.** The logs carry
   `kelly_ceiling` (which is the tapered, tier-multiplied size limit) and `taper_weight`
   itself; there is no distinct "tapered collateral" field. That covers the ruling's
   intent (the tapered limit is recoverable from the log) without inventing a new metric.

## Incident note (tape prefix)

During this build's first download attempt, a malformed `gcloud storage cp -I`
invocation copied 32 sample chunks into nested paths inside the tape prefix
(`2026-11-26/<chunk>.jsonl/<chunk>.jsonl`). All 32 were identified from the command's own
output and deleted in the same session; the flat tape objects were never modified.
Separately, 22 pre-existing nested directories of the same shape (segment-2 chunk names,
timestamps 15:17Z–17:33Z, i.e. before this build started; none created after 17:33Z) are
present in the prefix and were NOT touched — they look like the same accident from an
earlier process and should be reviewed before the 24h tape verdict consumes the prefix.
