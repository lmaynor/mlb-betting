# Predictitrage adoption set: build report (Dec 29, 2026)

Spec: Neon ruling 2026-12-29-predictitrage-adoption-build-set-NEON-RULING.md.
Code: branch beezy-ops/predictitrage-adoption in lmaynor/mlb-betting, tip 9c38d4e6
(pushed via the Git Data API route, ref read back and verified). Lane directory:
beezy-ops/predictitrage-adoption/. Code hand: agy (gemini-4-hydrogen-high) for the
four core modules; every diff reviewed; 39 lane tests pass. Nothing in this lane
touches a live price, a gate, a serving path, or the frozen S2 code. No Predictitrage
scraping was done or needed.

## Outcome in plain words

All four build priorities landed except the last, which stops at a readiness report
for a stated reason. The Jan 1 MAK-01 gate read has its required input: Novig's real
fee and settlement rules confirm MAK-01's maker-fee math, and the one real defect
(did-not-play rows left unsettled) is now measured and bounded at about $12 worst
case on a +$187.47 paper cohort, so no gate conclusion can flip on it. Kalshi's fees
are now verified per series from Kalshi's own schedule: S2's only traded series
carries a combo maker fee half what the frozen code reserves, and the Jan 20 read's
dual-line accounting is specified. The two join disciplines (known-non-equivalence
registry, denominator headers) are built and tested. The cross-venue witness run
(W-P1) cannot be graded until a line-level pairing harness exists and a synchronized
manual capture is scheduled through the browser route.

## The four pre-build verifications (zero assumed, all measured)

1. MAK-01 fee/DNP logic. Maker fee coded $0 (correct). No Novig taker-fee path exists
   and none is needed: the paper venue places post-only resting bids, so every fill is
   a maker fill (all 388 settled bank records: fee_model novig_maker, PREGAME window,
   $0.00 fees assessed). A LIVE-window maker credit is coded but never exercised
   (lane is pregame-only). DNP rows are never settled: the resolver abstains
   (UNRECONCILED, "venue void rules unobservable from box score"). The bank pins the
   ruling's "7 archived NBA DNP rows" exactly: 7 NBA did-not-play rows in the 383-fill
   cohort (the 8th unreconciled row is an NHL missing-box-score row). Full detail:
   WP2-NOVIG-FEE-FVS-VERIFICATION-2026-12-29.md.
2. Kalshi series and fill receipts. S2's funnel holds exactly one series,
   KXMVECROSSCATEGORY (combo maker-fee series). S2 journal: 602,719 decisions, 15
   quotes all unsent, 0 executions; OPS-223 journal: 0 quotes, 0 executions. There
   are no Kalshi fills anywhere, so the fill-fee reconciliation target set is empty.
   S2's frozen code reserves fees at the 0.07 taker coefficient, 2x the verified 0.035
   combo maker coefficient for its only series.
3. Cross-venue matcher. Exists and runs at event-identity level (PMUS-Kalshi
   crosswalk in mlb-betting-pmus-stage1, 7 tests pass), keyless both sides. It does
   not pair ladder lines and has no Novig leg. Detail: WP1-READINESS.md in the lane.
4. Ad-hoc rules exclusions census (pre-B-J1): (a) the Novig mapper already rejects
   markets whose voids rule is not FMV/PUSH; (b) Novig *_PROTECTED markets are
   deliberately left unmapped in three places; (c) the Kalshi RFQ taker replay carries
   a hardcoded excluded-series pair (KXNBA1Q, KXNCAAFGAME) with a per-record flag;
   (d) MAK-01's DNP abstention; (e) the crosswalk's fail-closed alias discipline.
   Items (a), (b) and (d) are now first-class B-J1 entries or documented defaults.

## Per-item outcome against the amended bars

- W-P2 (Priority 1, before Jan 1): DONE. Novig fee schedule and FVS documents
  archived with hashes (venue-archive/). Legacy cohort +$187.47 paper; FVS-corrected
  +$187.54 at midpoint estimates, +$186.43 to +$188.65 under ±5c stress, +$176.59 to
  +$199.63 at absolute bounds. Verdict invariant; HOLD_PENDING_FVS_RECONCILIATION not
  triggered. Gate bar untouched. Report: WP2-NOVIG-FEE-FVS-VERIFICATION-2026-12-29.md.
- W-P3 (Priority 2, before Jan 17/20): DONE. Kalshi's schedule archived (July 7, 2026
  PDF snapshot + full live series-API capture, 18,509 series): taker 0.07 coefficient;
  maker $0 on standard series; maker 0.0175 (25% of taker) on 160 listed non-standard
  series including the NBA/NFL/NHL game, spread and total series; maker 0.035 (50% of
  taker) on exactly 3 combo series including S2's KXMVECROSSCATEGORY, quoter pays on
  combo RFQs; centicent round-up. Versioned venue-fee ledger instantiated
  (venue-archive/venue-fee-ledger.yaml) with the monthly + event-driven cadence.
  Dual-line accounting for the Jan 20 read specified in WP3-DUAL-LINE-ACCOUNTING.md
  (Line A frozen-spec, Line B verified net-of-fee binding). Fill-fee reconciliation:
  no fills exist; discrepancy set empty. Forward wiring is a spec note only; frozen
  S2 code untouched.
- B-J1 (Priority 3): BUILT AND TESTED. Versioned YAML registry with the ruling's exact
  schema; thin deterministic policy module consulted before any pair is emitted as
  equivalent; fail-closed UNKNOWN_RULE_CLASS for any family without an audited
  mapping; PMUS kept distinct from Polymarket international everywhere. Settling test
  all three parts pass: 100% of seeded-class fixtures blocked/flagged with exact
  class_id, 100% of verified rule-equivalent controls pass clean, unknown-class
  injection fails closed. Governance (tighten by PR with primary source + fixture;
  loosen only with Neon review + Luc sign-off) documented in the lane README.
  REVIEWER AMENDMENT, disclosed: the first seed grouped Kalshi and Novig into the
  postponement class over full-game markets, which would have blocked standard
  Kalshi-Novig pairs and contradicted the ruling's own negative controls. During diff
  review the entry was split into two classes (Polymarket-Kalshi and
  Polymarket-Novig, both BLOCK), recording that Kalshi-Novig is excluded because both
  settle the postponement branch on a fair-value basis. B-J1 governance normally
  requires Neon review + Luc sign-off to loosen an entry; this was a pre-merge
  scoping correction to a seed that was never live, made to satisfy the ruling's
  negative controls, and it is flagged here for Neon/Luc to reverse if they read the
  class differently.
- B-J2 (Priority 3): BUILT AND TESTED. DenominatorHeader schema enforcing the
  conservation identity, plus lint_report.py, which hard-fails a join-derived report
  missing any count group or failing conservation; the pre-filter annotation is
  additive (a report printing post-filter qualifiers alongside the full denominator
  lints clean). The beezy.fyi display exemption is documented with its condition (the
  backend audit report must enforce B-J2).
- W-P1 (Priority 4): READINESS REPORT ONLY (WP1-READINESS.md in the lane). The event
  matcher is runnable; the comparison harness (line-level pairing, Novig leg, B-J1
  hookup, disagreement coder) is not built, the PMUS meta tape is stale (Dec 1), and
  the run's synchronized Predictitrage capture is live-browser work outside this
  lane. No result is claimed against the amended bar.

## Contradictions and surprises

- The ruling cites Kalshi combo fee terms effective August 20, 2026. No separate
  August 20 Kalshi document could be located on Dec 29, 2026; the July 7, 2026
  schedule already carries the KXMVE multiplier-2 row, and the live API fee types
  agree with it. Recorded in WP3-DUAL-LINE-ACCOUNTING.md; the monthly capture is the
  guard against a superseding schedule.
- MAK-01's shared settlement module rounds Kalshi fees up to the whole cent; Kalshi's
  official rule rounds to the centicent. The verified implementation is venue_fees.py;
  MAK-01/MAK-03 code was not changed by this lane.
- The sweep's expectation of 7 NBA DNP rows was exact. Memory's "8 unreconciled DNP
  fills" resolves to 7 NBA DNP + 1 NHL missing-box-score row.
- Novig publishes FVS summaries per market on its website, but no public archive of
  the Nov 29 to Dec 2, 2026 markets' Fair Value Prices is retrievable; the W-P2
  recompute therefore uses the ruling's own fallback (banked midpoints ± 5c stress,
  plus absolute bounds), which is sufficient for verdict invariance.

## Registry step notes filed with this report

MAK-01 (W-P2 verdict inputs), MAK-02 (W-P3 fee lines + reconciliation state),
OPS-226 (dual-line accounting for the Jan 20 read), OPS-69 (W-P1 readiness for the
Stage 3 aligned shadow).
