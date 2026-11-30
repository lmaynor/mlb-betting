# MAK-02 — RFQ ingest filter: build + offline proof (overnight, Nov 26, 2026)

Status: BUILD COMPLETE and proven offline. PR #388 OPEN (unmerged):
https://github.com/lmaynor/mlb-betting/pull/388 (push approved by Luc Nov 26, 7:50 AM
CT; commit 2fd644e8 on feat/res-12-rfq-ingest-filter). Full repo suite on the final
tree: 5,454 passed, 2 skipped, 0 failed (405s, pinned CI venv, run overnight by Iggy).
NOTHING deployed to kalshi-recorder-1; the 24h clock is untouched.

## What was built (agy-coder, two passes, reviewed on disk by the lane)

New files:
- ev/kalshi_rfq_filter.py (635 lines) — Window-1 shadow classifier: mutually exclusive
  primary_class in the ratified waterfall order + full overlap bitmask on every record;
  preview keyed on the banked preview_10 flag only; EMPTY_HASH_CREATOR exempt from spam
  counting and dedup; non-sports tag-only (reproduces the census 270 / 212-in-denom
  exactly); UNMAPPED_ALL_LEGS pricer short-circuit; dup tagging with dup_group_id;
  deterministic sha256 1-in-N audit sampler and RAM-tiered shed modes built but ARMED
  OFF (Window-1 storage decision is FULL for every record); ReconciliationLedger with a
  hard identity assert.
- ev/kalshi_rfq_shadow_pricing.py (184 lines) — shadow pricing for unpriceable sports
  combos, disposition SHADOW_PRICED, analysis only, can never admit. Resort order:
  banked book win-probability → Kalshi leg-mid reference (de-vigged, fails on one-sided
  or missing books) → conservative family-frequency default (measured per-series YES
  rates, shaded ×1.10 against the NO quoter, capped 0.99, assumed legs flagged).
  Non-sports and no-reference legs fail closed. Joint = product of side-adjusted leg
  win probabilities (matches the pricer's p_yes semantics).
- scripts/rfq_filter_shadow_proof.py (225 lines) — the offline proof runner.
- tests/test_rfq_ingest_filter.py (771 lines, 21 tests) — waterfall precedence,
  flag-only preview, EMPTY_HASH exemptions vs a real spam/dedup case, cap boundaries
  (3 → Tier B, 4 → over-cap), OPEN-1 strictness split, taper boundaries, non-sports
  tagging, unmapped all/partial, reconciliation identity, sampler determinism/rate,
  W1 storage always FULL, all shadow-pricing paths, tape + finalize integration.

Modified (additive only):
- mlb/execution/kalshi/rfq_maker.py — classifier stamping inside record_rfq (guarded
  so a classifier bug can never break recording); additive by_primary_class /
  by_disposition / fires_deduped summary keys; leg_quotes: q_kalshi (ts/bid/ask)
  banked for EVERY selected leg of every RFQ, mapped or not (the recorder already
  fetched these quotes; they were not banked before). No new live calls.
- scripts/rfq_tape_finalize.py — additive summary keys + opt-in leg-settlement banking
  (finalize_day(..., market_resolver=None); default behavior byte-identical, reports
  "leg_settlements": "skipped_no_resolver"; with --settle-legs, writes
  leg_settlements.parquet, one row per rfq_id+ticker with market_status,
  market_result, leg_won).

## Verification (pinned CI venv, lane's own re-runs)

- RFQ suite on the final tree: 229 passed, 0 failed (pre-existing tape/finalize tests
  unmodified included).
- Full repo suite on the final tree: 5,454 passed, 2 skipped, 0 failed (405s, pinned
  CI venv; run by Iggy overnight Nov 26, log at
  ~/workspace/beezy/rfq-filter-proof/full-suite-final-tree.log).

## Offline proof (tape snapshot; proof JSONs in ~/workspace/beezy/rfq-filter-proof/)

(a) Census reconciliation EXACT (chunks 1–345): observed 6,587; DENOMINATOR 4,840;
    EX_PREVIEW_10 1,512; EX_EXCLUDED_SERIES 235 (142 + 93); overlap cell 93.
    Ledger identity: RECONCILIATION PASS. Dup conventions both reported: 242 extra
    copies census-style, 202 with the ratified EMPTY_HASH exemption.
(b) Fire re-grade (interim window, chunks 1–337): Tier A 66 / Tier B strict 59 /
    over-cap 52 / stale-zero 0 / nonstrict 0 — exact agreement with the analysis
    lane's corrected recount, superseding the interim memo's 66/49/62. The interim
    177 raw fires = 125 ratified-admitted (A+B) + 52 over-cap; deduplicated admitted
    = 120. Census window (1–345): A 71 / B 60 / over-cap 53; admitted raw 131,
    deduped 126; all 184 in-denominator fires accounted for.
(c) Zero records dropped in Window-1 mode: all 6,587 records FULL storage.
(d) OPEN-1 CLOSED: the pricer's bounded mode drops unpriced legs from the joint (each
    contributes exactly ×1.0, the strict p̄_u = 1.0 bound; no softer default exists in
    the path), corroborated by the proof's ratio table (median p_yes_true /
    priced-leg product ≈ 1.06–1.21 at every unpriced-leg count 0–11, no decay). All
    Tier B fires tonight are strict-bound and stand; nonstrict count = 0.
    OPEN-2 is a live-sizing rule (Tier A guard gates scaling capital on Tier B);
    recorded in the spec; no code action.
(e) Shadow-pricing census: 5,248 shadow-eligible sports combos on the census window;
    0 priced, 5,248 fail-closed no-reference — consistent with the analysis lane
    (5 of 29,337 unmapped legs hold any banked two-sided quote; 0 combos covered).
    The new leg_quotes banking closes this gap from the next tape forward.

## Instrumentation verdicts

1. Bank q_kalshi for every selected leg — LANDED (no new live calls).
2. Bank leg settlement results at finalize — LANDED as opt-in (--settle-legs);
   default off so existing finalize behavior is unchanged until deploy wiring.
3. Commence-time hydration — DID NOT LAND. It needs event/market metadata fetches in
   the recording path (quote capture fetches orderbook payloads only, which carry no
   commence field), and new live calls in the recording path were fenced off. It
   remains Neon's blocking pre-live ticket.

## Discrepancy surfaced

Neon's derived "166 unique fires" (177 − 11) double-subtracts: only duplicate copies
inside the admitted set reduce the admitted count. Measured deduplicated admitted =
120 of 125 ratified-admitted (5 dup copies); census window 126 of 131. The classifier
reports raw and deduped side by side so this stays visible.

## Ready to apply on push approval

PR title: "MAK-02 RFQ ingest filter: Window-1 shadow classifier, ratified fire
re-grade, shadow pricing, leg-quote + settlement banking" (the build lane drafted it
under RES-12; MAK-02 is the canonical registry item for this work, RES-12 is an
unrelated existing item).
PR body: proof numbers (a)–(e), test counts (229 RFQ-suite passed in the pinned venv;
full-suite re-run owed), the three instrumentation verdicts, and: "Window-1 shadow
mode: zero records dropped; shed tiers built but armed off. Do not deploy to
kalshi-recorder-1 until the 24h clock verdict (Nov 26, 9:58:51 PM CT) and Luc's go."
