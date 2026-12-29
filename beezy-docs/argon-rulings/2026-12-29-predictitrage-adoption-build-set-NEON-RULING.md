Provenance: Gemini web UI, existing "Neon Consult Pack" conversation, model Neon High, thinking level High, "Beezy.FYI" NotebookLM notebook attached; consult run Dec 29, 2026, 18:05-18:10 UTC (runtime-measured); pack submitted in 3 parts. Model selector and thinking level verified at the start, immediately before the final part, and after the ruling was generated; no drift, no limit message. Answers Luc's Dec 29, 2026 order: the Predictitrage sweep's adoptions get a Neon spec first, then an agy build.

---

# Neon Design Review Ruling: Predictitrage Adoption Build Set (W-P1, W-P2, W-P3, B-J1, B-J2)

Date: December 29, 2026

Origin & record scope: beezy-docs/research_notes/predictitrage-sweep/REPORT.md and INVENTORY.md (beezy-ops/reference-docs-2026-12-27, commit 92cbb3cd), local summary ~/workspace/beezy/PREDICTITRAGE-SWEEP-2026-12-29.md, and the 3-part Neon consult pack dated Dec 29, 2026. Ruled under Luc's Dec 29 order (Neon spec first, then agy build). Primary-source venue documentation checks for Kalshi and Novig were spot-checked via public web docs on Dec 29, 2026 as pre-build context only; formal W-P2 and W-P3 archival snapshots against internal lane code remain required deliverables for agy.

External-source boundary: Predictitrage (predictitrage.com) is strictly a manual-read external witness and method pointer. Zero scraping, zero feed-building, zero redistribution, and zero Predictitrage prices, gap rankings, or automatic pairings enter any Beezy price, model input, or gate under any clause of this ruling. Automatic pairings are never equivalence proofs; Beezy's fail-closed join standard stands unchanged.

What this ruling unblocks: Supplies the binding Neon engineering spec, amended bars, schema/governance contracts, and date-bound build order for all five items (W-P1, W-P2, W-P3, B-J1, B-J2), ensuring the MAK-01 Jan 1, 2027 gate read and the S2 Jan 20, 2027 economic read use verified venue rules without touching any live price, gate, or serving path.

Non-authorization notice: Nothing in this ruling authorizes cross-venue arbitrage, two-sided execution, new venue access or keys, scraping Predictitrage, loosening fail-closed joins, altering the MAK-01 gate bar, modifying frozen S2 live code (OPS-226, fixes-only through Jan 17, 2027), or contacting Predictitrage, any exchange, or any external owner.

## Question 0: Skip Question vs. Unified Design Ruling

Ruling: DO NOT skip W-P2 or W-P3. Issue this single consolidated Neon design spec covering all five items (W-P1, W-P2, W-P3, B-J1, B-J2).

1. Why W-P2 and W-P3 require design rulings rather than bare runner skips: While reading Novig's and Kalshi's published schedules is operational legwork, the governance consequences are load-bearing design choices: W-P2 decides whether a fee or DNP mismatch forces a mandatory cohort recomputation before the Jan 1 MAK-01 gate verdict (and excludes volume noise from the gate), while W-P3 decides retroactive vs. forward fee accounting for the Jan 20 S2 read and sets a standing venue re-verification cadence. Moreover, primary-source spot checks already expose two material subtleties Predictitrage's summary omits or compresses: (a) Novig's Fair Value Settlement (FVS) is a pre-scratch market-price settlement rather than an entry-price refund, and (b) Kalshi's published fee schedule charges 50% of taker (up to 0.88c at 50c) as a maker fee on non-exempt combos (where the quoter pays the maker fee), directly affecting MAK-02 beyond Predictitrage's 0.44c single-market summary.

2. Governance clarity: Covering all five items in one Neon spec ensures B-J1 and B-J2 are built in the right order ahead of W-P1 while locking the exact accounting contracts for W-P2 and W-P3.

## Question 1: W-P1 Cross-Venue Pair-Set Agreement Standard

Ruling: AMEND the sweep's symmetric "at least 95% pair-set agreement" bar into an ASYMMETRIC PRECISION + RECALL BAR so fail-closed rules rejections never look like matcher errors and false matches are never tolerated at a 5% error rate.

1. Exact definition of pair agreement (game markets only): Two contracts across a venue pair (Kalshi-PMUS or Kalshi-Novig, graded and reported separately) agree if and only if ALL FOUR match exactly:
a. Canonical event identity: identical teams, league, and scheduled game date/start window;
b. Canonical market taxonomy & period scope: identical market family (full-game ML, spread, total, or matching half/quarter/period scope) with no cross-period conflation;
c. Exact line and side polarity: identical numeric strike/handicap and identical directional orientation (YES/NO or Home/Away polarity verified); zero loose line-tolerance band;
d. Rules compatibility: not blocked as non-equivalent by B-J1.

2. Amended W-P1 Pass Bar (ALL three required per venue pair):
Precision (Zero False Joins): 100% equivalence precision (0 unflagged false matches) across all pairs emitted by our matcher (verified via manual audit of 100% of disagreements plus a random spot-audit of at least 50 agreed pairs). Under a fail-closed standard, even 1% silent false joins is a hard fail.
Recall on Rules-Compatible Witness Pairs: >= 95% recall on Predictitrage's compared game-market pairs after excluding pairs properly blocked by B-J1 (VALID_BJ1_REJECTION) and verified Predictitrage automatic-matching errors (WITNESS_DEFECT).
100% Disagreement Attribution: Every disagreement in the symmetric difference between our matcher and Predictitrage MUST be assigned one of four mutually exclusive codes: IDENTITY_MISMATCH (team/event resolution defect in our matcher); TAXONOMY_GAP (valid market/ladder line our parser missed or mapped inconsistently); RULES_DIVERGENCE_BJ1 (intentional fail-closed rejection; newly discovered divergences become new B-J1 entries); WITNESS_DEFECT (proven automatic-matching error on Predictitrage's page).

3. Decisive Named-Slate Specification (Preventing Anecdotal Checks):
Scope: At least 30 distinct games spanning at least 2 sports (>= 20 NBA games across >= 3 slate dates plus >= 10 NFL games from >= 1 full weekend slate), yielding at least 300 compared game-market contract pairs across full-game ML, spread ladders, and total ladders (and halves/quarters where listed on both venues).
Capture discipline: Manual page reads at research pace (zero scraping), captured inside a tight pre-lock window (within 15 minutes of our matcher's own snapshot of the same slate) so intra-day ladder additions do not pollute the denominator.

4. Authorization on Pass vs. Required Action on Fail:
On Pass: Authorizes trusting our cross-venue matcher strictly for Stage 3 offline shadow preparation and cross-venue witness reporting (once Stage 2 PMUS keys are delivered). Authorizes ZERO live pricing, quoting, or execution.
On Fail: Diagnose via the 4-code taxonomy first. Any IDENTITY_MISMATCH or TAXONOMY_GAP requires matcher/taxonomy repair followed by a fresh re-run on a new, disjoint named slate (never re-scoring solely on the debugged slate). If a fail is driven solely by newly discovered RULES_DIVERGENCE_BJ1 pairs, commit the new B-J1 entries and re-classify those pairs as intentional rejections without claiming a matcher defect.

## Question 2: B-J1 Known-Non-Equivalence Registry Design, Governance, and Scope

Ruling: APPROVE B-J1 as a first-class, fail-closed join dependency with FOUR BINDING AMENDMENTS: (1) implement as versioned declarative data in git read by a thin deterministic policy module in code; (2) expand the seed set with Novig's Protected Markets class and a fail-closed unknown-rule default; (3) strengthen the settling test with negative controls; and (4) apply to cross-venue joins immediately (Phase 1) and internal cross-book sportsbook joins next (Phase 2) under one shared schema.

1. Architecture (Data + Code Split):
Versioned declarative data (in git, e.g., config/known_non_equivalence.yaml): Holds every divergence class entry with strict schema validation: class_id, scope (cross_venue or cross_book), venues_or_books, market_families, rule_summary, action (BLOCK_EQUIVALENCE or FLAG_NON_EQUIVALENT), primary_source_url, verified_date, concrete_example, and owner_pr.
Deterministic policy module (in code): Consulted unconditionally inside the join pipeline before any pair is emitted as equivalent, enforcing the YAML rules and failing closed (UNKNOWN_RULE_CLASS -> FLAG_NON_EQUIVALENT) whenever a new market family lacks an explicitly audited rule mapping.

2. Seeded Classes (Sweep's 5 + 1 Addition): Seed the sweep's five classes: (i) DNP settlement (settle-as-No on Polymarket vs. Fair Value Settlement on Kalshi/Novig/Crypto.com/PMUS vs. entry-price refund on traditional sportsbooks); (ii) tied half (50c both sides on Polymarket vs. void/nothing on Kalshi); (iii) postponement windows (50c by deadline on Polymarket vs. 48-hour reschedule then fair price on Kalshi/Novig); (iv) tennis retirement variants; and (v) divergent crypto settlement feeds (CF Benchmarks vs. Binance).
Seed Class (vi) (Added): In-game injury protection variants - e.g., Novig's Protected Markets on select NFL player props (settling at pregame fair value if a player logs zero second-half snaps and misses the target) vs. standard one-snap-counts props on Novig/Kalshi/Polymarket.

3. Amended Settling Test (Three-Part Verification on a Banked Cross-Venue Slate + Synthetic Fixtures):
Positive suppression check: 100% of pairs matching any seeded class (i)-(vi) are blocked or flagged with the exact class_id (zero silent pass-throughs).
Negative control check: 100% of verified rule-equivalent control pairs (e.g., standard NFL/NBA full-game half-point spreads and totals where both venues include OT and cannot push) pass cleanly with zero false blocks.
Unknown-class fail-closed check: Injecting an unmapped market class triggers FLAG_NON_EQUIVALENT automatically rather than passing silently.

4. Amendment Process (Asymmetric Friction):
Adding or tightening a block/flag entry: Any engineer or automated check (agy, W-P1, or lane retro) may submit a PR containing primary-source venue rule text, capture date, a concrete contract example, and a unit-test fixture. Merges under standard PR review (Luc or Neon) - fast and low-friction because tightening is fail-safe.
Removing or loosening an entry: Requires formal Neon design review + Luc sign-off backed by primary-source rule documentation proving the venue rule changed and equivalence now holds.

5. Cross-Venue vs. Internal Cross-Book Scope:
Phase 1 (Immediate): Bind all cross-venue joins (Kalshi, Novig, PMUS, ProphetX).
Phase 2 (Follow-on, same schema): Extend to internal cross-book sportsbook consensus/witness joins (e.g., DraftKings vs. FanDuel vs. BetMGM divergences on early-exit injury protections, OT inclusion in quarters/halves, and MLB listed-pitcher rules) so rule non-equivalence never lives in informal lane memory anywhere in the stack.

## Question 3: B-J2 Match Denominators Standard and Narrow Exceptions

Ruling: BIND EVERY JOIN-DERIVED REPORT WE PRODUCE - both cross-venue shadow/witness outputs AND internal cross-book consensus, coverage, and model-grading reports. Allow NO silent omission of denominators; handle special output classes via structured annotation rather than exemption.

1. Mandatory Denominator Header Contract (Printed Before Conclusions): Every join-derived report MUST carry an explicit summary block at top level reporting: events_total (N events in the source universe) and events_compared (M events matched across at least 2 venues/books); lines_total (L candidate contract/market lines) and lines_compared (C matched lines); single_venue_or_unmapped (U lines present on only one venue or failing identity/taxonomy join, broken out by cause); blocked_by_BJ1 (B pairs intentionally excluded by the B-J1 non-equivalence registry).
Settling test (sweep bar upheld and tightened): Automated report linter / review check hard-fails any cross-venue or cross-book join report missing any of the four count groups or failing internal conservation (lines_compared + single_venue_or_unmapped + blocked_by_BJ1 = lines_total, accounted cleanly).

2. Narrow Output Classes Requiring Structured Annotation (Not Omission):
Pre-filtered tactical shards (e.g., MOD-45a's 5pp+ outlier card requiring at least 2 books): Raw post-filter counts alone would hide universe coverage. Print the full pre-filter slate denominator (events_total, lines_compared) in the card header alongside the post-filter qualifier count so selection rate and join coverage stay distinct.
High-frequency raw tape/tick logs: Do not duplicate denominator headers on every individual tick row; emit B-J2 denominator rollups on per-slate / hourly summary artifacts.
External user-facing beezy.fyi display cards: Exempt from printing internal join-accounting tables directly in the retail UI, provided every underlying backend witness/consensus audit report enforces B-J2 strictly.

## Question 4: W-P2 Pre-Gate Verification and the Jan 1, 2027 MAK-01 Gate Read

Ruling: RUN W-P2 IMMEDIATELY BEFORE JAN 1, 2027. If any MAK-01 fee or DNP assumption differs from Novig's published rules, a flag alone is INSUFFICIENT - the gate read MUST include a parallel cohort recomputation (and FVS sensitivity bounds on the 7 NBA DNP rows) before declaring any gate verdict. Keep Novig's volume/OI figures strictly out of the gate decision as a non-gating capacity footnote.

1. Primary-Source Pre-Build Context (Checked Dec 29, 2026; agy must still archive exact snapshots and compare against MAK-01 code):
Fees (support.novig.com, updated Dec 26, 2026): Novig's published schedule confirms $0 maker fees across all trade types and straight-trade taker fees of Coefficient * VWAP * (1 - VWAP) * Contracts with 0.03 pregame (0.75c at 50c) and 0.06 live (1.50c at 50c), identical across API and app, rounded to $0.00001. Because MAK-01 is a passive maker offset-ladder runner, agy must verify whether any paper fills in MAK-01 could cross the spread as taker fills (incurring 0.75c / 1.50c at 50c) vs. pure resting maker fills ($0).
DNP Settlement (support.novig.com, Dec 3 & Dec 26, 2026): Novig's published Fair Value Settlement (FVS) rule confirms that a player DNP triggers Void -> Fair Value Settlement, NOT an entry-price refund. Novig computes the Fair Value Price over the 30-minute Calculation Window immediately preceding the Reference Time (the earlier of first public scratch report or trading halt), paying YES the Fair Value Price and NO $1.00 - Fair Value Price.
Critical impact on MAK-01's 7 unreconciled NBA DNP rows: If MAK-01 assumed DNP voids settle at entry price ($0 P&L) or settle as No ($0 / $1), that assumption is wrong under Novig's published rules. Under FVS, a resting maker fill executed at $0.48 whose pre-scratch Fair Value Price was $0.45 realizes a real -$0.03 loss (or +$0.03 gain for the opposite side).

2. Mandatory Contents of the Jan 1, 2027 MAK-01 Gate Read: Do not alter the MAK-01 gate bar itself. Include an explicit W-P2 Verification Table comparing MAK-01's coded fee and DNP assumptions side-by-side against Novig's archived published docs. If any assumption differs, report both the legacy cohort figure AND a mandatory corrected recomputation: For fees: recompute net P&L applying $0 to verified passive maker fills and 0.03 / 0.06 * P * (1 - P) to any aggressive/crossed fills. For the 7 NBA DNP rows: look up Novig's published Fair Value Price (Novig publishes FVS summaries on its site) or, where exact historical FVS prices are unarchived, compute explicit P&L sensitivity bounds using our pre-scratch tape midpoint (30 minutes pre-scratch) plus adverse +/-5c stress bounds.
Gate tie-break rule: If the MAK-01 gate verdict is invariant across the FVS sensitivity bounds (clear pass under worst-case FVS, or clear fail under best-case FVS), declare the gate verdict cleanly. If the gate verdict flips across the FVS bounds, rule HOLD_PENDING_FVS_RECONCILIATION rather than declaring a pass.

3. Treatment of Novig Volume / Open Interest (-24% 30-day volume, ~$19.5M OI): Strictly background, ZERO gate weight. Place in a separate Non-Gating Venue Capacity & Liquidity Context footnote for post-gate sizing/allocation discussions (and verify independently outside Predictitrage before citing in any capital memo).

## Question 5: W-P3 Kalshi Maker-Fee Accounting (S2 / MAK-02) and Re-Verification Cadence

Ruling: APPLY THE VERIFIED KALSHI MAKER FEE BOTH FORWARD AND RETROACTIVELY INTO THE JAN 20, 2027 S2 READ VIA DUAL-LINE ACCOUNTING (frozen-spec Line A for audit continuity; verified net-of-fee Line B binding for any post-Jan-20 promotion or scaling). Expand W-P3 to capture Kalshi's 50%-of-taker COMBO MAKER FEE (0.88c at 50c) in addition to the 25%-of-taker single-market schedule (0.44c at 50c). Enforce a monthly + event-driven venue fee re-verification cadence.

1. Primary-Source Pre-Build Finding (kalshi.com/fee-schedule & PDF effective July 7, 2026; agy must archive exact series tables): Kalshi's official schedule confirms Predictitrage's single-market reading: standard taker is round_up(M * 0.07 * C * P * (1 - P)) ($1.75 per 100 contracts at 50c), standard maker is $0 on most series, and listed non-standard series (including major NFL, NBA, CFB, and NHL game markets) charge 0.0175 * C * P * (1 - P) (25% of taker, up to $0.4375 / 0.44c per contract at 50c).
Critical MAK-02 gap in Predictitrage's summary: Kalshi's official schedule charges maker fees = 50% of taker (0.035 * C * P * (1 - P), up to $0.875 / 0.88c per contract at 50c) on Combos (excluding uncorrelated multi-game NFL combos and Forgive 1 combos), and on combo RFQs the quoter pays the maker fee.
Required W-P3 verification deliverable: agy MUST pull Kalshi's exact per-series fee table (capturing M, single-market maker flag, combo maker flag, effective date, and $0.0001 centicent rounding rules) AND reconcile modeled fees against actual Kalshi fill-fee receipts from our own account history where fills exist.

2. Retroactive vs. Forward Accounting on S2 (Jan 20, 2027 Read) and MAK-02: Do NOT touch frozen S2 live code before Jan 17, 2027. Jan 20, 2027 S2 Read (Dual-Line Reporting): Because Kalshi's July 7, 2026 fee schedule and August 20, 2026 combo fee terms were already in effect throughout the S2 window, the Jan 20 read MUST report:
Line A (Original Frozen-Spec Basis): Net P&L as originally defined when the window opened (fee-unmeasured basis, preserving comparability to frozen terms).
Line B (Verified Net-of-Fee Basis - BINDING FOR CAPITAL / PROMOTION): Retroactively deducts verified per-series maker fees (and reconciles to actual exchange fill fees on live fills). No strategy may advance or scale on gross-of-fee P&L if verified maker fees erase its edge.
Forward (Post-Jan-17 Freeze Lift & MAK-02 Shadow): Wire the verified series-level maker-fee table (including the 50%-of-taker combo maker rate for MAK-02 non-exempt combos) into all S2 and MAK-02 net-EV and quoting models as a concrete per-series cost line.

3. Standing Venue Fee Re-Verification Cadence (Across Kalshi, Novig, PMUS, ProphetX): Scheduled cadence: Monthly (1st business day of each month) - capture official fee schedule URL, effective date, and SHA-256 hash in a versioned venue-fee ledger. Event-driven triggers (immediate re-verification):
a. Automated fill-fee drift canary: Any live or reconciled fill where |actual_exchange_fee - modeled_fee| exceeds 0.05c per contract raises an immediate alert.
b. Exchange changelog / fee notice: Immediate check upon any published schedule update (such as PMUS's Nov 2026 change).
c. Pre-gate lock: Mandatory re-check within 72 hours prior to every formal gate read or promotion review.

## Question 6: Item-by-Item Scope Confirmation and Build Sequence

Item-by-Item Scope Confirmation (OPS-226 S2 Freeze Through Jan 17, 2027 & MAK-01 Gate Bar):
- W-P2 — NO (offline document verification + gate-read accounting check) — NO — Informs and corrects MAK-01 Jan 1 cohort accounting; does NOT move the MAK-01 gate bar.
- W-P3 — NO (offline schedule archival + fill-fee audit + Jan 20 Line B reporting) — NO — Zero code changes to live S2 before Jan 17, 2027; forward model wiring waits until post-freeze.
- B-J1 — NO (new versioned YAML registry + offline join policy module) — NO — Governs offline cross-venue joins first (Phase 1), then internal cross-book joins (Phase 2).
- B-J2 — NO (report header schema + linter on witness/consensus outputs) — NO — Reporting discipline only; zero serving or pricing modification.
- W-P1 — NO (offline manual-capture witness comparison on named slate) — NO — Authorizes Stage 3 offline shadow prep only; zero execution or pricing input.

Prescribed agy Build Order (Order Matters):
1. Priority 1 (HARD DEADLINE - COMPLETE BEFORE JAN 1, 2027): W-P2 (Novig Fee & FVS DNP Verification). Archive Novig's published fee and FVS documents, audit MAK-01's coded fee/DNP assumptions, and prepare the parallel recomputation / FVS sensitivity bounds on the 7 NBA DNP rows ahead of the Jan 1 gate read.
2. Priority 2 (COMPLETE BEFORE JAN 17 / JAN 20, 2027): W-P3 (Kalshi Schedule & Combo Maker-Fee Verification). Archive Kalshi's official per-series maker/taker table (including the 50%-of-taker combo maker rate and $0.0001 rounding), reconcile against actual Kalshi fill receipts, instantiate the monthly venue-fee ledger, and ready Line B accounting for the Jan 20 S2 read.
3. Priority 3 (FOUNDATIONAL PREREQUISITE TO W-P1, IN PARALLEL): B-J1 (Known-Non-Equivalence Registry) + B-J2 (Match Denominators Standard). Build B-J1 (with seeded classes i-vi and its 3-part settling test) and B-J2 (header contract + report linter) before running W-P1, so W-P1 separates intentional B-J1 rejections from matcher bugs natively and emits compliant denominators on its first run.
4. Priority 4 (POST-B-J1 / B-J2, GATED ON MATCHER READINESS): W-P1 (Pair-Set Agreement Witness). First verify whether our cross-venue matcher exists in runnable form; once ready alongside B-J1 / B-J2, run the 30-game / 300-pair manual-capture comparison across Kalshi-PMUS and Kalshi-Novig.

## Off-Record Blanks & Pre-Build Verifications

Unchecked local states agy must verify first (zero assumptions made here): (1) Exact coded fee and DNP settlement logic inside MAK-01's paper runner and whether exact published Novig FVS payouts exist for the 7 archived NBA DNP rows (W-P2); (2) exact Kalshi series tickers traded by S2 and MAK-02 mapped against Kalshi's non-standard and combo maker-fee tables, plus reconciliation against actual Kalshi fill-fee logs (W-P3); (3) whether our cross-venue matcher is currently runnable ahead of Stage 2 PMUS key delivery (W-P1); and (4) census of any ad-hoc rules exclusions already scattered in lane memory or code before seeding B-J1.

## Registry Filing Note

File this ruling at beezy-docs/argon-rulings/2026-12-29-predictitrage-adoption-build-set-NEON-RULING.md and link it on MAK-01, MAK-02, OPS-226 (S2), and the PMUS Stage 3 shadow row:
1. Artifact pointer: beezy-docs/research_notes/predictitrage-sweep/REPORT.md (commit 92cbb3cd); beezy-docs/argon-rulings/2026-12-29-predictitrage-adoption-build-set-NEON-RULING.md
2. Headline disposition: NEON SPEC ISSUED (Dec 29, 2026; authorizes offline agy build in strict order: P1 W-P2 before Jan 1 -> P2 W-P3 before Jan 17/20 -> P3 B-J1 + B-J2 -> P4 W-P1; ZERO live price, gate, or serving touches; OPS-226 S2 freeze untouched; Predictitrage strictly manual-read witness, zero scraping/redistribution/inputs). W-P2: verify Novig $0 maker, 0.03/0.06 taker, and 30-min pre-scratch Fair Value Settlement (NOT refund); any mismatch requires parallel cohort recomputation + FVS sensitivity bounds on 7 NBA DNPs (HOLD_PENDING_FVS_RECONCILIATION if gate flips); volume/OI strictly non-gating footnote. W-P3: verify Kalshi official schedule including 25%-of-taker single-market maker (0.44c at 50c) AND 50%-of-taker combo maker (0.88c at 50c, quoter pays) + fill-fee reconciliation; Jan 20 S2 read uses dual-line accounting (Line A frozen spec, Line B verified net-of-fee binding for capital); monthly + 0.05c-drift-canary + pre-gate venue-fee cadence. B-J1: versioned YAML data + fail-closed policy code, seeded with 5 sweep classes + Novig Protected Markets (6th) + unknown-rule block, 3-part test (suppression + negative controls + fail-closed), PR review to tighten / Neon+Luc to loosen, Phase 1 cross-venue -> Phase 2 cross-book. B-J2: binds ALL join-derived cross-venue and cross-book reports with conservation-checked denominator headers. W-P1: amended to 100% equivalence precision (0 false joins) + >=95% recall on rules-compatible pairs + 100% 4-code attribution on >=30 games (>=20 NBA, >=10 NFL, >=300 pairs); pass authorizes Stage 3 offline shadow prep only.
