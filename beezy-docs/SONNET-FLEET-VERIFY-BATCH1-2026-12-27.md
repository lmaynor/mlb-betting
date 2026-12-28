# Sonnet fleet verification, batch 1 (items 5, 6, 8a, 8b, 9, 15, 16, 17)

Dec 27, 2026. Independent verification of the Mac Sonnet fleet's first batch. Every deliverable was read from its branch on GitHub and checked against the ruling text, the registry, the live code, or the live data schema named in its item. Nothing was taken at face value; where a claim could not be checked, it is named as unchecked.

## Outcome in plain words

All eight deliverables are real, on their branches, and substantively sound. No item failed. Six carry notes, and two of the notes matter beyond cosmetics:

1. **Item 15's headline is right and its detail is wrong in one place that matters.** None of the three Dec 27 tweet-drafter behaviors is on committed main; that verdict is confirmed three ways. But the self-check fix does not live in the mlb-betting-main working tree at all. It exists only in the live copy under ~/workspace/beezy/tweet-drafter/. Committing the working tree tomorrow would still leave the self-check fix off git. The worker's proposed patch, or a straight copy of the live selfcheck.py and test_selfcheck.py, is the only route.
2. **Item 17's Block C did not need Luc's confirmation.** The worker labeled the tweet queue decision "not on git" and left its time blank. The decision is recorded in the OPS-37 registry row, on the docs branch as well as locally: Luc's card decision, Dec 27, 2026, 11:21 CT. The block's wording matches the record. The worker's search missed it; the block itself is correct.

The rest of the notes are citation and naming blemishes, each named under its item.

## Verdicts

| Item | Branch | Tip read | Verdict |
|---|---|---|---|
| 5, NFL ladder spec | beezy-ops/sonnet-nfl-ladder-spec | 507e5f5882652def750003f4b2478bdfbed905ec | VERIFIED |
| 6, LAD-04 anchored re-test design | beezy-ops/sonnet-lad04-anchored-retest | e134bd4bea384004b633d7a3b343c71f64c42c9c | VERIFIED WITH NOTES |
| 8a, Neon pack NHL-16 | beezy-ops/sonnet-neon-pack-nhl16 | 88b5c07495e2676283eada48852d7f66a1460d10 | VERIFIED WITH NOTES |
| 8b, Neon pack MOD-68 | beezy-ops/sonnet-neon-pack-mod68 | 55c3cf3cd12bb79e494fe22f272c7041da967c4c | VERIFIED WITH NOTES |
| 9, MOD-58 comb | beezy-ops/sonnet-mod58-comb | 5ce060dd5a45b04729e11cad69e1cf356d127915 | VERIFIED WITH NOTES |
| 15, Tweet drafter verification | beezy-ops/sonnet-tweet-drafter-verify | 4d8c0d96805d9cfd85ea8359450b9b72a9b6b721 | VERIFIED WITH NOTES |
| 16, S2 census append spec | beezy-ops/sonnet-s2-census-spec | 438820407caa3c54c215a5d4b2beaf20d91eafbc | VERIFIED WITH NOTES |
| 17, Retro source cleanup | beezy-ops/sonnet-retro-cleanup | f4accb8cce3104ee8a4bafbe267e1e803a27b71d | VERIFIED WITH NOTES |

## Item 5: NFL pregame spread ladder measurement spec. VERIFIED

Deliverable read: beezy-docs/NFL-SPREAD-LADDER-MEASUREMENT-SPEC-2026-12-27.md (the brief's filename dropped the word SPREAD; cosmetic).

Checked against the ruling (argon-rulings/2026-12-27-exact-strike-prot-anchored-ladder-NEON-RULING.md, Question 3): the key list {3, 4, 7, 10} and the secondary monitor {6, 14} match the ruling's line 59 verbatim; the trigger G = P(over N − 1.5) − P(over N + 0.5) > 0.045 matches line 61; the landing-mass split P̂ = P(over N + 0.5) + G · w_N / (w_{N−1} + w_N) with w_k the empirical pre-game landing frequency matches lines 65 to 69; the NBA noise figures the spec cites (median gap 0.023, 90th percentile 0.050) are the ruling's own. The spec keeps the one-clean-pregame-ladder requirement (a single primary snapshot at kickoff minus 60 minutes, clean tier of 2+ books) and excludes the TEN@LV in-game ladder as the ruling requires. Bracket validity standards from Questions 1, 2 and 6 (120-second synchronization, 8.5% overround rejection, monotonicity) are carried in, with the honest flag that the live tape reader does not enforce the 8.5% bound.

Checked against the census (NFL-RFQ-CENSUS-2026-12-26.md): the spec's characterization is accurate. The census measures RFQ flow against Neon's bar of at least 25 clean requests per slate and its verdict section still reads PENDING; it says nothing about ladders, so the spec was needed. The spec's citation of a prior partial on branch beezy-ops/sonnet-nfl-spread-ladder-census at c3fd99d9 is real: that branch's tip is c3fd99d99581. The spec's own additions (verdict rules R1 to R5, the control set {2, 9, 12, 13}, the 30-game minimum) are labeled as the worker's proposals for Luc, not as Neon's text. That labeling is correct and matters.

## Item 6: LAD-04 anchored re-test design. VERIFIED WITH NOTES

Deliverable read: beezy-docs/LAD-04-ANCHORED-RETEST-DESIGN-2026-12-27.md (brief's filename omitted the hyphens in LAD-04; cosmetic).

The follow-up commit exists: the branch holds exactly two commits over the docs base, 7d1401daf9 (the design) and e134bd4bea (the correction). Diffing the file across the two commits shows exactly three changed lines, each replacing the LAD-04 fired-slice range "98 to 264" with "74 to 264" (executive summary, the ECE discussion, the ROI discussion). No instance of the old 98 figure remains anywhere in the final file, and the corrected 74 is the number the design's noise-floor argument uses throughout.

The bars match the ruling's ALT section unchanged (design section 6.1): probability band [0.15, 0.85]; anchor of at least 4 two-sided books on the main line or at least 3 two-way books at the rung itself; tail calibration ECE at or below 0.015 in the fired slice out of sample.

Notes. (1) The design proposes a dual reading of the ECE bar (the literal bar plus a noise-adjusted variant) and asks Neon which governs. That is a flagged proposal, not a silent change, and the literal bar stays in the document as B3. But it means the re-test cannot be scored on B3 until Neon answers; the design is complete, the bar question is open by the design's own showing. (2) The design drops the Beta calibration layer after the hard anchor and flags that as Question 1 for Neon. Again flagged, not silent.

## Item 8a: Neon pack for NHL-16. VERIFIED WITH NOTES

Deliverable read: beezy-docs/retro/neon-queue/2026-12-27-neon-pack-nhl-16-goalie-quality-covariate.md.

The bar is carried accurately against BAYESRATINGS-BORROWS-PLAN-2026-12-24.md: paired delta log loss, with covariate minus without, walk-forward, day-clustered bootstrap 95% interval, and the interval must be entirely below zero for the covariate to be kept. The plan's own wording ("the interval must exclude zero (entirely below zero)") matches. The pack follows the standing pack format of the existing queue files (verified state, facts, the decision it unblocks, numbered questions, what is not being asked, what was not checked).

Notes. (1) The landed-grade table is blank, deliberately: nothing on git shows the desktop run's numbers, and the pack refuses to invent them, with a READ FIRST instruction to fill the table from the desktop output before submitting. Correct behavior; it means the pack is not submittable until the parent fills the grade in. (2) The pack flags that the plan's "about 5,177 games" does not reconcile with the plan's own game counts. The discrepancy is in the source plan, not introduced by the worker, and flagging it is the right call.

## Item 8b: Neon pack for MOD-68. VERIFIED WITH NOTES

Deliverable read: beezy-docs/retro/neon-queue/2026-12-27-neon-pack-mod-68-nba-pace-efficiency-totals.md.

The bar is carried as the item states it: pooled paired delta MAE interval entirely below zero AND no season's paired delta squared-error interval entirely above zero, n = 3,687. Format matches the standing pack shape, and the pack discloses the accidental VM smoke run and its direction, per Luc's instruction, without letting it reword the bar.

Note. The plan document words the second conjunct with RMSE ("ΔRMSE not worse (interval not entirely above zero) in any single season"), where the item and the pack use squared error. The pack itself surfaces exactly this discrepancy and puts it to Neon as Question 1. The pack is faithful to its brief; the underlying wording conflict between the plan and the preregistration tradition is real and now has a named owner (Neon's answer). Nothing else in the pack depends on which statistic is chosen, since the landed table records both.

## Item 9: MOD-58 comb. VERIFIED WITH NOTES

Deliverables read: beezy-docs/research_notes/mod58-live-nba-winprob-comb/REPORT.md and INVENTORY.md.

Format matches the bayesratings-comb example in structure: a headline verdict up top, grading against walk-forward honesty (the report's evaluation-discipline section: split type, what is graded, intervals, band reporting), baselines (including the market comparisons), license treated as a first-class field, a borrow list with a settling test per borrow, and an inventory that lists everything seen, rejects included, with stars, license, last push and a verdict per repo.

Repo spot-checks against the GitHub API, all three exact: sportsdataverse/sportsdataverse-py is 141 stars, MIT, pushed 2026-12-28, as the inventory states; dakshtiwari-max/nba-win-probability exists with 0 stars, no license, created and pushed 2026-12-20, as stated; tirthsuba15/nba-winprob is 0 stars, MIT, pushed 2026-07-25, as stated. The report and inventory both state plainly that no repo owner was contacted, and the borrow list needs no owner's permission (four reimplementations from method, one MIT library used as a benchmark only). Section 6 of the report is "Briefs for owner contact: None."

Notes. (1) The directory is named mod58-live-nba-winprob-comb rather than the brief's mod58-comb; the registry citation, when the row is updated, must use the real path. (2) The comb grades a field of repos rather than the single-repo deep dive of the example; that is the right adaptation for a model with no incumbent outside candidate, and the method follows the comb skill. (3) Contamination is graded at README level only, which the report discloses; no feature code was read.

## Item 15: Tweet drafter verification. VERIFIED WITH NOTES

Deliverable read: beezy-docs/TWEET-DRAFTER-DEC27-VERIFICATION-2026-12-27.md (brief's filename differed; cosmetic). The worker's three verdicts are each correct: committed main (tip 6f90a2cc) carries none of the three behaviors. Confirmed independently against the local copies:

- Self-check: the git-tracked selfcheck.py in mlb-betting-main is byte-for-byte the main version in the relevant places (structural constants {5.0, 8.0, 10.0, 36.0} at line 145, signed add(price.get("american"), 0) at line 187, no test_selfcheck.py). MISSING on main: confirmed.
- User-Agent: main's post_queue.py sends only Content-Type; the declared Beezy agent string is absent. MISSING on main: confirmed.
- Queue policy: main's run_daily.py queues rung drafts with the main-line ones. MISSING on main: confirmed.

The note that matters: the report says all three changes "live only in an uncommitted working tree on the VM". For behaviors 2 and 3 that is exactly right (post_queue.py and run_daily.py are modified in mlb-betting-main, test_run_daily_queue.py untracked). For behavior 1 it is not: the self-check fix exists only in the live copy at ~/workspace/beezy/tweet-drafter/ (constants {2.0, 3.0, 5.0, 8.0, 10.0, 36.0} at its line 150, the magnitude line allowed.add(abs(round(float(price["american"]), 0))) in its token scan, and test_selfcheck.py present). The registry's own OPS-37 note corroborates the split ("that copy has no test_selfcheck.py", said of the git copy). Consequence: committing the mlb-betting-main working tree, which the report recommends as the cleanest PR, would still leave the self-check fix uncommitted. The PR needs the live selfcheck.py and test_selfcheck.py as well, or the worker's reconstruction patch for that file. Second, smaller note: the report's behavior-3 reconstruction invents a release mechanism (a TWEET_QUEUE_RUNGS environment flag) that appears in no record; the worker flags this itself, and the recorded policy has no such flag (the hold is unconditional at the posting step).

## Item 16: S2 census append spec. VERIFIED WITH NOTES

Deliverable read: beezy-docs/OPS-223-S2-CENSUS-APPEND-SPEC-2026-12-27.md (brief's filename omitted the OPS-223 prefix; cosmetic).

Every field the spec names was checked against the live store and the live code. The funnel_rfqs table in ~/workspace/beezy/mak02-participation/funnel.sqlite3 carries first_seen_ts, resolved_quantity, quantity_status, cross_game, tts_bin, consensus_coverage, hypothetical_price, band_hypothetical, audit_sample, target_cost_dollars and target_cost_excludes_fees, exactly as the spec's definitions require; funnel_class_counts and funnel_minutes exist as the spec describes; funnel.py on the live code branch carries all of these identifiers including the retention_protected rule the spec quotes. The spec's central news is true: the target-cost dollar amount is now banked per row, so the completion pass can replace the composite budget figures for post-fix rows. Its reproduction targets (9,909,619 rows; 316,523 covered cross-game; 175,313 primary, 71,480 secondary, 69,730 out) match the published census.

Notes. (1) The spec correctly flags the item text's premise mismatch: the census population is the funnel store, not S2's decision journal, and the spec reads the funnel. The brief for this verification repeated the word "journal"; the worker's correction stands. (2) One citation is dressed up: the spec attributes the banking fix to commit bf7da20a with the quoted message "funnel target_cost banking fix (census 3.1)". The commit is real, dated Dec 26, 2026, 04:02Z exactly as stated, and it does modify funnel.py and add tests/test_funnel_banking.py. Its actual subject is "OPS-225 S1 wide-window arm: own process/journal/funnel/CLV store on the fixed enablement la..." The quoted message appears to be a paraphrase presented as a quote. Hash, date and substance are right; the quotation is not.

## Item 17: Retro source cleanup. VERIFIED WITH NOTES

Deliverable read: beezy-docs/RETRO-SOURCE-CLEANUP-2026-12-27.md.

Block A (MAK-01 figures) is exact against the MAK-01 registry row: 375 settled of 383 filled, 188W / 187L, net realized +$187.47 paper, 8 unreconciled, repair re-run banked 2026-12-19T04:24:55Z, superseding 303 / +$115.49 and 313 / +$164.33. Every number in the block is in the row.

Block B (bound basis) is exact against Amendment 1 of the OPS-226 preregistration: Luc's decision of Dec 26, 2026, 19:04 CT ("Adopt the venue-derived count as the bound basis"), the formula C_plan = trunc2(T / (p + fee_term)) with fee_term = max(0.07 · p · (1 − p), $0.01), and the $25 cap and every other frozen term unchanged. The block's account of the separate freshness-guard finding matches the no-quote trace.

Block C (tweet queue policy) is correct in substance against the OPS-37 registry note: Luc's card decision of Dec 27, 2026, main-line drafts only to #tweet-queue, rung drafts built and held, the hold at the posting step in run_daily.py (post_main_line_only), held rungs counted under rung_drafts_held. The note the worker got wrong: it labeled the decision "NOT on git" and left the decision time blank for Luc to confirm. The decision is on git: the docs branch's registry blob (tip ffc3a38) contains the full QUEUE POLICY note in the OPS-37 row, as does the local registry, and it supplies the time the block leaves blank: Dec 27, 2026, 11:21 CT. The worker's search missed the row. The caution did no harm (the block was flagged rather than asserted), but Block C can be pasted as written once the time is filled in from the registry; it does not need a fresh decision from Luc.

## What this verification did not do

No worker branch was edited and nothing was merged. The comb's remaining 21 inspected repos were not individually re-checked (3 of 24 spot-checked, all exact). Item 5's and item 16's VM-side data claims (tape contents, funnel row counts) were checked against documents and schemas, not against the stores themselves; both deliverables are specifications whose own first step is a reproduction pass, which is the right place for those checks. Item 6's simulation numbers and item 9's reported repo metrics were read as reported, not recomputed.
