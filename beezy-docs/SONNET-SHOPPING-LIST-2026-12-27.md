# Sonnet Shopping List, Dec 27, 2026

Work picked for a Claude/Sonnet worker: careful long-context reading, verification against evidence, grading against a rubric, synthesis and drafting. Not raw code (agy), not design rulings (Neon/Astra), not live money.

Routes: GIT = github.com/lmaynor/mlb-betting (branch + path). LOCAL = this machine only, NOT on git (~/workspace/beezy is not a repository; a worker on this machine reads the path directly, an outside worker cannot reach it until it is pushed).

## Top group

### 1. Roll-compression root cause (M)
Why: on Dec 27, 2026 the tape rotation compression step silently stopped after the Rust witness cutover; rotations grew uncompressed to 66 GB, 40 GB and 35 GB and filled the disk. Find where the compression step died; agy applies the fix after.
Context:
- LOCAL ~/workspace/beezy/bestbook-witness-rs/ (live_supervisor.sh, live_service_guard.py, live/ state and logs)
- LOCAL ~/workspace/beezy/OPS-232-CUTOVER-2026-12-27.md (what the supervisor inherited: tape rolls, cache mirror, state shim, hourly mapping build)
- LOCAL ~/workspace/beezy/live-odds-measurement/ (the tape store; the nine older .jsonl rotations are the only complete copies of their segments, never treat a .jsonl as a duplicate of its .gz)
- LOCAL ~/workspace/beezy/DISK-QUOTA-REMEDIATION-2026-12-25.md (prior disk incident and retention state)
Deliverable: diagnosis report in ~/workspace/beezy/ naming the dead step, the traced evidence, and the fix spec.

### 2. Witness catch-up verification (M)
Why: the Rust witness cutover (Dec 27, 14:14 CT) projected catch-up closing about 22:10-22:40Z; never confirmed. The mapping build was drowning in Kalshi 429s with its 6h staleness bound passing unconfirmed at about 22:20Z. One soak divergence (20:06Z, different records at the same stream position, not the stamp class) is unexplained.
Context:
- LOCAL ~/workspace/beezy/OPS-232-CUTOVER-2026-12-27.md and OPS-232-SOAK-RESTART-2026-12-27.md
- LOCAL ~/workspace/beezy/bestbook-witness-rs/live/ (follower.log, guard.log, bestbook_state_cache.json)
- LOCAL ~/workspace/beezy/FEED-SOURCES.md (BestBook entry, incl. the v2 section)
Deliverable: verification report: catch-up closed or not (with the lag series), mapping age now, divergence mechanism or an honest unproven, disk state of the live tapes.

### 3. Astra submission 4 packet for S2 (XL)
Why: Astra refused sign-off in rounds 1-3 and has never signed off on S1 or S2. Since R3: the venue evidence build, the seven gate fixes, the venue-derived bound amendment, the tape keying join, and the no-quote trace all landed. Assemble the consolidated packet Astra's format demands, worked examples updated, every R3 objection mapped to its disposition and evidence.
Context:
- LOCAL ~/workspace/beezy/astra-rulings/OPS-225-OPS-226-CONSOLIDATED-ASTRA-R2-2026-12-26.md and -R3-2026-12-26.md (the refusals being answered)
- LOCAL ~/workspace/beezy/R1-FIX-ROUND-2026-12-26.md, R1-DISPOSITION-2026-12-26.md, R2-DISPOSITION-2026-12-26.md
- LOCAL ~/workspace/beezy/OPS-226-S2-PREREG-2026-12-25.md (frozen terms + decisions addendum + Amendment 1)
- LOCAL ~/workspace/beezy/S2-GATE-AUDIT-SEVEN-FIXES-2026-12-26.md, S2-NO-QUOTE-TRACE-2026-12-27.md, TAPE-KEYING-JOIN-BUILD-2026-12-26.md
- GIT branch beezy-ops/ops-223-mak02-nearfair-participation-live (tip 2156057), the live RFQ code; local checkout ~/workspace/mlb-betting-mak02-participation
Deliverable: the packet file, ready for the parent to run through Codex. Disagreements flagged, never averaged; every claim tied to a file or commit.

## Studies the Dec 27 Neon ruling ordered

### 4. PROT P(C) estimation (L)
Why: Neon ruled PROT pricing is F x (1 + P(C)) with P(C) on a starter/bench split estimated from historical NBA box scores / play-by-play (minutes in 1H > 0, minutes in 2H = 0), hard ceiling P(C) > 0.08 unpriced. Nobody has measured P(C) yet; the pricing build cannot start without it.
Context:
- LOCAL ~/workspace/beezy/argon-rulings/2026-12-27-exact-strike-prot-anchored-ladder-NEON-RULING.md (Question 5)
- LOCAL ~/workspace/beezy/RFQ-LEG-BUILD-FALLBACK-ANALYSIS-2026-12-27.md (Fact 5: the PROT definition from the venue rules_secondary)
- Data: NBA masters under ~/workspace/beezy (masters sync was daily; the sync job is paused as of Dec 27 night, data current through Dec 26)
Deliverable: measured P(C_starter) and P(C_bench) with method, sample sizes, and threshold-region stratification or the conservative upper bounds the ruling allows.

### 5. NFL pregame spread ladder measurement (L)
Why: Neon requires one clean pregame NFL spread ladder measurement on held data before the football key-number spec ({3,4,7,10}, gap trigger 0.045, landing-mass split) can ever activate. The Dec 26-27 NFL RFQ capture is banked.
Context:
- LOCAL ~/workspace/beezy/argon-rulings/2026-12-27-exact-strike-prot-anchored-ladder-NEON-RULING.md (Question 3)
- LOCAL ~/workspace/beezy/nfl-rfq-capture/ and NFL-RFQ-CENSUS-2026-12-26.md
- LOCAL ~/workspace/beezy/BESTBOOK-V2-UPGRADE-2026-12-27.md shadow bank for tape shape if needed
Deliverable: the ladder census: bracket gaps at key numbers on pregame spreads, landing-mass table w_k, and whether the data supports the pre-registered trigger.

### 6. LAD-04 anchored re-test design (M)
Why: Neon ruled LAD-04's NO indicted unanchored tails, not anchored shape, but the anchored construction must be re-tested on banked snapshots before any ALT taker lane. Design the test; the run is later cheap compute.
Context:
- LOCAL ~/workspace/beezy/argon-rulings/2026-12-27-exact-strike-prot-anchored-ladder-NEON-RULING.md (ALT section: taker guards, [0.15, 0.85], 4-book anchor, ECE <= 0.015 tail certification)
- Registry rows LAD-04 and MOD-08/MOD-09/MOD-10 in LOCAL ~/workspace/beezy/WORKSTREAMS.md
- GIT: search lmaynor/mlb-betting branches for the LAD-04 alt-rung test code (beezy-ops/lad*); local checkouts ~/workspace/mlb-betting-lad02, ~/workspace/mlb-betting-ladders
Deliverable: preregistration-style test design: population, snapshots, anchored construction as ruled, bars copied from the ruling, grading rubric.

## Framework backfill (checker: 55 of 57 active MOD rows owed)

### 7. Comb inventories for owed MOD rows (XL, per row)
Why: the framework gate (Luc, Dec 18) requires a GitHub comb inventory (REPORT.md + INVENTORY.md under ~/workspace/research_notes/) or an explicit skip note, per model row. 34 rows owe both comb and ruling, 19 owe comb.
Context:
- LOCAL ~/workspace/beezy/FRAMEWORK-BACKFILL-2026-12-18.md (the backlog and the gate definition)
- LOCAL ~/workspace/beezy/WORKSTREAMS.md (the MOD rows and their cited artifacts)
- Method: ~/workspace/custom-skills/github-model-comb/SKILL.md; worked example ~/workspace/research_notes/bayesratings-comb/
- Hard rule: never contact a repo owner. Prepare briefs; Luc calls.
Deliverable per row: REPORT.md + INVENTORY.md in ~/workspace/research_notes/<model>-comb/, registry row updated.

### 8. Neon packs for NHL-16 and MOD-68 (M)
Why: both borrow builds (from the bayesratings comb) finished their desktop test packages; neither may ship a kept change without a Neon ruling. Assemble the consult packs in the standing format.
Context:
- LOCAL ~/workspace/beezy/BAYESRATINGS-BORROWS-PLAN-2026-12-24.md (bars: NHL-16 paired delta log loss CI entirely below zero; MOD-68 pooled paired delta MAE CI entirely below zero and no season's delta SE CI entirely above zero)
- LOCAL ~/workspace/beezy/WALRUSQUANT-NFL-CLAIM-CHECK-2026-12-24.md
- LOCAL ~/workspace/beezy/retro/neon-queue/ (pack format examples)
Deliverable: two pack files in the neon-queue, ready for the parent's browser route.

### 9. MOD-58 comb (L)
Why: MOD-58 is not promoted and owes comb + Neon. Astra's Dec 24 direction (replacement around executable value) is on record; the comb is the missing outside-model pass.
Context:
- LOCAL ~/workspace/beezy/WORKSTREAMS.md (MOD-58 row)
- Local checkout ~/workspace/mlb-betting-mod58-replacement
- Method as in item 7.
Deliverable: comb REPORT.md + INVENTORY.md; registry row updated.

## Audits and verification

### 10. S1 round-4 gap analysis (M)
Why: S1 (OPS-225) is kill-paused running pre-fix code; a round-4 fix suite (251 tests) exists undeployed. Map every Astra R3 objection for S1 to the code that claims to answer it; report what is genuinely still open.
Context:
- LOCAL ~/workspace/beezy/OPS-225-S1-PREREG-2026-12-25.md (frozen terms; Amendment 1: Jan 20 read is descriptive)
- LOCAL ~/workspace/beezy/astra-rulings/OPS-225-OPS-226-CONSOLIDATED-ASTRA-R3-2026-12-26.md
- GIT branches: feat/kalshi-rfq-quote-more and claude/kalshi-rfq-combo-lay-2b9f5e are money-adjacent S1-era branches (archive-as-tag recommendations already on record; do not land)
Deliverable: objection-by-objection gap table with file/line evidence.

### 11. The 35 DECISION branches (L)
Why: the Dec 26 branch audit left 35 branches needing a per-branch disposition (archive-as-tag or abandon), money-adjacent first. Write them as decision cards, one per branch.
Context:
- LOCAL ~/workspace/beezy/GITHUB-BRANCH-AUDIT-REST-2026-12-26.md (the 35 and their recommendations)
- LOCAL ~/workspace/beezy/GITHUB-BRANCH-CLEANUP-2026-12-26.md
- GIT: lmaynor/mlb-betting; pushes and ref writes go through the Git Data API helper at ~/workspace/custom-connectors/custom.github/bin/gh_api.py (plain git transport cannot authenticate from this machine)
Deliverable: 35 cards with the evidence per branch; no deletions executed (Luc taps).

### 12. 173 checkout-blocked branches triage (XL)
Why: 173 remote branches could not be dispositioned because a local checkout holds each one. Contents triage per checkout: what is in it, what is worth keeping.
Context:
- LOCAL ~/workspace/beezy/GITHUB-BRANCH-CLEANUP-2026-12-26.md (the blocked list)
- LOCAL ~/workspace/beezy/HELD-CHECKOUTS-VERDICTS-2026-12-26.md (the method used for the first 16: 0 live, 3 dormant, 13 dead; patches preserved in ~/workspace/beezy/held-checkout-archives/)
- Local checkouts: ~/workspace/mlb-betting-* (about 200 of them)
Deliverable: per-checkout verdict file in the same format as the first 16.

### 13. mod-02-phase2 dirty checkout (S)
Why: the only held checkout from the identical-content clearances: branch feat/mod-02-phase2, checkout ~/workspace/mlb-betting-ops18, carries 2 modified test files (tests/test_decisions_claim_packaging.py, tests/test_nfl_props_hierarchical.py). Judge whether the modifications are real work.
Context:
- LOCAL ~/workspace/beezy/GITHUB-BRANCH-CLEANUP-2026-12-26.md
- GIT branch feat/mod-02-phase2
Deliverable: keep/discard recommendation with the diff summarized.

## Housekeeping

### 14. Registry front-matter refresh + OPS-231 citation fix (S)
Why: WORKSTREAMS.md front matter and epics rollup are dated Nov 13; one standing checker violation (OPS-231 row, line ~360, cites a NOTES.md that does not exist on disk).
Context: LOCAL ~/workspace/beezy/WORKSTREAMS.md; checker ~/workspace/beezy/text-audit/checks/check_registry.py
Deliverable: refreshed front matter; checker clean except anything Luc must decide.

### 15. Tweet drafter commit package (S)
Why: three Dec 27 fixes (self-check token fix, webhook User-Agent fix, main-line-only queue policy) sit uncommitted in the git working tree.
Context:
- GIT: ~/workspace/mlb-betting-main, path beezy-ops/tweet-drafter/ (selfcheck.py, post_queue.py, run_daily.py, tests)
- LOCAL ~/workspace/beezy/TWEET-DRAFTER-SELFCHECK-FIX-2026-12-27.md and DISCORD-DIAGNOSIS-2026-12-27.md (what changed and why)
- Live copies: ~/workspace/beezy/tweet-drafter/
Deliverable: clean commit set + PR text on a beezy-ops branch via the Git Data API route; parent verifies before any merge (production frozen rule).

### 16. S2 census final append (S)
Why: the census document is owed its Dec 27-28 rows to close.
Context: LOCAL ~/workspace/beezy/OPS-223-S2-CENSUS-2026-12-28.md; S2 journal under the mak02 participation tree (~/workspace/mlb-betting-mak02-participation)
Deliverable: appended rows in the document's existing format.

### 17. Retro source cleanup (S)
Why: the retro job bodies still cite stale MAK-01 figures (303 settled / +$115.49 paper; correct: 375 / +$187.47) and re-ask two questions Luc decided Dec 26-27 (the S2 bound basis; tweet volume main-line only). Fix at the source so the re-asking stops.
Context:
- Cron definitions: ~/workspace/goals/beezy-three-times-daily-retrospective/crons/ (edit via the cron tools, never the files)
- LOCAL ~/workspace/beezy/retro/WRONG-LIST.md
- Correct figures: MEMORY.md maker lanes section; OPS-226 preregistration decisions addendum
Deliverable: updated job bodies (jobs are paused as of Dec 27 night at Luc's order; edits land before any resume), wrong-list entries closed.
