# AUT-01 Phase 0 shadow build — acceptance record (Nov 15, 2026)

Built in worktree `~/workspace/mlb-betting-aut01`, branch `feat/aut-01-phase0-shadow` off main b5c253a8.
Package: `ev/autopilot/` (config, stream, closes, evaluate, ledger) + `tests/test_autopilot_shadow.py` (18 tests, all pass).
Full Python suite on the branch: **4,715 passed / 0 failed** (main b5c253a8 baseline 4,697 + 18 new; collection clean).
Shipped as PR **#309** (open, unmerged, for Luc): https://github.com/lmaynor/mlb-betting/pull/309 — branch `feat/aut-01-phase0-shadow`, snapshot commit e01282fe.
Shadow only: no order-submission code path anywhere in the package (a unit test asserts no venue
client / paper-orders / signing imports or order verbs in the source). Kill switch
`AUTOPILOT_SHADOW_ARMED` defaults OFF; merging changes no live behavior. NOV-01 untouched.

## Acceptance run (coded evaluation over the banked Nov 1–15 accumulator snapshots)

Stream funnel over 33,054 side evaluations: FILLED 381, REJ_DUP_INTENT 184, ANNEX_THIN_ANCHOR 366,
SKIPPED_STALE 3,968, REJ_EV_LOW 8,321, REJ_CONS_THIN 15,596, REJ_GAME_STARTED 4,236, REJ_EV_CAP 2,
MARKET_DISABLED (saves off) 1,126. REJ_CONS_STALE and REJ_CONS_WIDE never fired: every post-regime
fill sits in the 0–15m consensus-age bucket, so the tiered age caps and the MAD gate did not bind
on this feed window (they are unit-tested synthetically).

Dual bar, post-Nov-13 regime only (281 of 381 fills; 100 pre-regime excluded), net of the ruling's
0.37% fill-cost drag, game-day-clustered CIs:

| group | n | cons-confirm net | lo CI | same-book (T-15m) net | lo CI | drift pp | move rate | verdict |
|---|---|---|---|---|---|---|---|---|
| NHL_SOG | 98 | +4.18% | +2.19 | +0.93% | +0.67 | −0.35 | 66% | FAIL (drift) |
| NBA_THREES | 82 | +2.36% | +0.94 | +0.80% | −1.99 | −1.10 | 61% | FAIL (same-book CI, drift) |
| NBA_REB | 101 | +1.94% | +1.46 | +1.10% | −1.46 | −1.28 | 74% | FAIL (same-book CI, drift) |
| ALL | 281 | +2.88% | +0.93 | +0.95% | +0.78 | −0.89 | 67% | FAIL (drift only) |

Moved-quote diagnostic (ruling: diagnostic only): pooled PASSES (n=126, mean +1.62%); per market
SOG passes (n=42, +1.66%), threes and rebounds fail the CI floor (n=35/+1.60%, n=49/+1.59%).
Coverage: consensus CLV computable for 244/281 fills, T-15m same-book for 187/281 (44 Novig-unquoted
at T-15m, 32 no post-entry T-15m snapshot, 26 line moved, rest no later snapshot). Unbanked closes
stay pending in the ledger; nothing is imputed.

## Reconciliation (reported, not smoothed)

- **vs the step-b backtest record** (417 all-regime signals; 309 in Nov 13–15): the coded stream
  fills 381 / 281. The coded funnel adds three things the backtest did not apply: the thin-anchor
  guardrail (366 evaluations annexed; 259 annexed intents never filled — the single largest delta,
  concentrated in exactly-4-book NHL), the ≤5m Novig target-quote freshness rule (3,968 stale skips),
  and the tiered consensus-age caps (never binding here). Same-book CLV: the backtest graded it
  against the last pre-commence snapshot; the coded ledger carries both forms — post-regime net
  +0.89% (last-snapshot form, n=222) and +0.95% (the ruling's T-15m form, n=187) — both consistent
  with the backtest's raw means (+0.78 to +1.58%) once the 0.37% drag is subtracted.
- **Consensus drift is the real divergence**: coded post-regime drift is negative in every market
  (−0.35 to −1.28pp) where the backtest record reported +0.4 to +1.9pp. The coded population is the
  guardrail-filtered, freshness-gated, full-cadence first-sighting population; the backtest's was
  not. Likely mechanism (interpretation, labeled as such): the ≤5m freshness gate removes exactly
  the stale-Novig-quote dislocations whose consensus subsequently drifts up, and denser-cadence
  first-sighting fires earlier entries with more room to mean-revert. The coded numbers stand;
  the drift bar (≥ 0.00pp) is failed by the coded evaluation in all three markets and pooled.
- **vs Argon's ruling figures**: the ruling cited +2.17% pooled consensus mean, a 40% move rate,
  and 1,306 / 3,182 signal counts. None of those counts match any population in our banked record
  (backtest 417 all-regime; coded 381). The coded pooled consensus-confirm net is +2.88% (raw
  +3.25%) on 281 post-regime signals, and the coded T-15m move rate is 67% pooled (the backtest's
  stickiness finding was stated on the last-snapshot form and medians ~0; on the coded T-15m
  definition Novig's quote moves more often than the ruling's 40% figure implies, which also
  flips the pooled venue class to "active" at the 60% threshold — per market: SOG 66%, threes 61%,
  rebounds 74%, all above the sticky cutoff). Argon's figures are not reproduced by the banked
  data under the coded definitions; the discrepancy is recorded here rather than reconciled away.

## Named gaps

- Fill realism: fills are simulated at the banked ask (`fill_basis=assumed_at_ask`); no depth is
  banked anywhere in the feed, so the §5 fill-rate/slippage bars remain untestable until the
  step-c captures bank real closes (in flight in parallel).
- The 14-day live shadow window has not run; this acceptance is the backtest-dataset run the
  build brief specified. The Phase 0 verdict on a live window is still owed, and on this coded
  evidence the drift bar is the one to watch.
- Saves: implemented behind `AUTOPILOT_ENABLE_SAVES` (default off); 1,126 saves evaluations were
  suppressed by the flag in this run's funnel count (market-disabled), consistent with the
  backtest's 3-signals-in-15-days finding and the Dec 21 gate.
