# Neon consult pack: MOD-45a (mod-45-outlier-card-shadow), weekly forward SHADOW card for the NFL anytime-TD price-outlier claim

Date: Dec 27, 2026. Registry: MOD-45a (mod-45-outlier-card-shadow). Related, as they appear in the registry: MOD-45 (nfl-anytime-td-v2-thick, the parent model and blend; its own Neon pass is owed), MOD-45b (td-outlier-rule-2024-extension), BNK-27 (the SGP capture the row mentions), PR #468 (branch beezy-ops/ops-183-attd-v2, the row's pushed head ed650ea2d50b93bf8ae3e2a71326d84f29469029).

Decision this unblocks: the framework gate for MOD-45a (comb or skip note, Neon ruling file, build/grade report, registry row; FRAMEWORK-BACKFILL-2026-12-18.md lists MOD-45a as OWED-BOTH). A comb now exists on branch beezy-ops/sonnet-comb-mod45a and the row does not yet cite it. What the Neon item itself could unblock is either (a) closure of the row's Neon half by an explicit skip, or (b) a stated forward bar for the card so the row has something to be graded against. Nothing in this pack changes a model, a threshold, a weight or any order. The card places no orders, arms nothing and stakes nothing.

## READ FIRST (what is and is not on git, and what contradicts what)

1. **Skip question first.** The runner and process (injury screen, price tape, grade step, weekly cron) are infrastructure. Whether the row needs a design ruling at all, or only a forward bar, is Question 0 below. I could not settle it from the text, so this is a full pack with the skip question first, not a one-page skip note.
2. **The row states no bar.** Every other MOD row in this wave quotes a bar. MOD-45a's row states a CLAIM (the frozen-blend shard gain on 2025), a status and a description of the grade step (hit rate, realized log loss blend vs market-median arms, CLV), but no forward threshold, no minimum forward n, no stop rule, no interval criterion. The bar sentence that exists on the parent row (MOD-45) is a standalone-model bar for the 2025 holdout, not a forward-card bar. I quote the claim and the status verbatim in section 1 and do not invent a bar.
3. **Zero graded forward cards exist, per the row's own text.** As of the Dec 27 weekly entry, the prior-week grade reads PENDING (outcomes not yet banked in player_stats_2026). The Dec 13, Dec 20 and Dec 27 weekly runs all carry model_status PENDING (memory gate: forward_predict.py not run), so those three cards carry no blend probabilities and cannot test a blend claim at all. The Dec 20 and Dec 27 runs also used a stale injury snapshot (pre-dating early inactives) and mark their qualifiers UNVERIFIED. The only blend-carrying cards are the first card (6 of its 10 qualifying rows carry blends) and the Dec 12 corrected card (named in the row, contents not on git).
4. **The claim was measured on a blend that is no longer the served blend.** The row's claim (+0.00762 [+0.00185, +0.01315], n=792, 226 games) was graded on the pre-revert frozen blend. On Dec 11 the served blend was changed so RB rows return the cross-book median exactly (frozen_blend.py, rb_revert_results.json). The code comment in outlier_card.py says the claim "stands as graded" and "is NOT re-based". Git does not hold the shard gain under the reverted blend. The MOD-45 row adds that the RB shard that motivated the revert came from the same 2025 fold, so any after-revert 2025 number is not an untouched-holdout claim.
5. **The MOD-45 row (Dec 12 addendum) describes later changes that are not on git.** Branch beezy-ops/ops-183-attd-v2 ends at commit 84073ba3 (Dec 11, 23:56 CT). The MOD-45 row's Dec 12 entry says attd_v2.py defects were fixed (top3_uniform_weight 0.30 to 0.10; a 0.35 x mu_share prior gated by snap share), per-position band recalibration with dev-fold map selection was added, a causally de-vigged witness was added, and the Week 14 card was re-issued. None of that code is on the branch I could read. Whether "frozen blend" in the MOD-45a claim still means the Dec 11 configuration is therefore a question (Question 2), not something git can answer.
6. **The same row's parent reports the served blend on the spent 2025 fold as diagnostic only: +0.00144 vs the raw market, -0.00050 vs the de-vigged market** (from the MOD-45 row, Dec 12 entry; the underlying file is not on git). The MOD-45a claim and the card's grade arm both use the raw, vig-inclusive cross-book median as "market". Whether the outlier shard survives against a de-vigged witness is not stated anywhere on git.
7. **Not on git:** the cards themselves (cards/card_<date>.csv and .json, predictions_2026_w14.parquet), the injury poller snapshots, the BestBook normalized tape, the grade outputs of any forward card, exploratory_shards_2025.json, the MOD-45 build report (MOD-45-NFL-ANYTIME-TD-V2-2026-12-10.md), the agy ruling (argon-rulings/RUL-20261210-MOD-45-attd-v2-agy.md) and the Gemini consult pack (consult-packs/MOD-45-consult-pack.md). All of those are on the desktop/VM. Everything below from those is labeled "row text".
8. **No Neon ruling for MOD-45 or MOD-45a exists on git.** The only per-lane consults the MOD-45 row cites are the agy ruling and the consult pack above, neither on git, and the MOD-45 row says its Neon pass is still owed.

## 1. The row's claim and status, verbatim

Row text (WORKSTREAMS.md, MOD-45a, base beezy-ops/sonnet-registry-refresh), ASCII-fied only where the row uses a long dash:

Status line: "BUILT + FIRST CARD RUN Dec 11, 2026 (owner-directed Dec 11, 2026, 'do both') ... the MOD-45 price-outlier shard as a weekly forward SHADOW card (no orders, no arming, no staking)."

Claim: "Claim carried (exact definition): on rows where the best single-book YES implied probability is at least 5 probability points below the cross-book median, the frozen MOD-45 blend (band-wise recalibration fit on 2024 OOF + blend weight 0.32 fit on 2024, both frozen) gained +0.00762 [+0.00185, +0.01315] on untouched 2025 (n=792, 226 games). The SGP-leg shard CLAIM (+0.00788) stays OUT of this card: proxy evidence only, no SGP menu data banked, stated in every card report."

Grade step as described: "grading step built into the same runner (--grade: hit rate vs blend probability, realized log loss blend vs market-median arms, CLV vs last pre-kickoff tape quote)."

Recurrence: "weekly cron mod45-outlier-card-weekly (goal every-market-on-a-thick-model, Sundays ~11:45 CT after early inactives, through the Super Bowl Feb 14, 2027) runs the card, grades the prior week's card, and reports both to the beezy side chat."

Latest weekly status (Dec 27, 2026, Week 16): "STALE INJURY SNAPSHOT - card run for the record only, NOT post-early-inactives ... qualifier Travis Hunter (Questionable, thumb) marked UNVERIFIED, not live. Card: 9/11 Sunday games priced (CIN@IND and WAS@MIN pending), 455 priced player-games, 3 qualifiers before and after the screen (93 Out/Doubtful exclusions slate-wide, none a qualifier); model_status PENDING (MemAvailable ~1.34 GiB vs the 1.5 GB gate, forward_predict not run, no blends on the card); prior Week 15 card grade PENDING (outcomes not yet banked in player_stats_2026)".

Bar: none stated in the row (see READ FIRST item 2). One bar-like object exists for the claim in the protocol code, not the row: grading_protocol.py (vendored in the package, on git) calls a shard a CLAIM only at n >= 100 rows AND >= 40 distinct games with its game-clustered interval entirely above zero, with Holm step-down across confirmatory shard survivors; "anything else is a LEAD". That is the bar the historical 2025 shard cleared. It is a bar for the historical derivation, not a stated forward bar.

## 2. Landed evidence (as recorded on git, with the label for each number)

All are historical walk-forward results on the NFL anytime-TD panel (BettingPros Yes-only cross-book panel, vig-inclusive raw median as "market"). None is forward. None is a realized bet result.

**2.1 The claim as derived (label: holdout, 2025, but see the spent-fold note).** Source: beezy-ops/ops-183-attd-v2/grade_outputs/hillclimb_results.json (step3_context_shards), commit 3d2630f1.
- Shard "one_sided_price_outlier_best_yes_5pp_below_median": n=792, n_games=226, blend log loss 0.46492 vs market 0.47255, paired gain +0.0076241, 95% game-clustered interval [+0.0018474, +0.0131489], clustered SE 0.0028372, p=0.004, verdict "claim", Holm-rejected true.
- Family: "3 confirmatory shards, Holm step-down across survivors". The other two: SGP-leg proxy (n=1,088 / 272 games, +0.00788 [+0.00217, +0.01361], p=0.008, claim, proxy definition, no SGP menu data banked) and exchange-NO proxy (n=397 / 231 games, +0.01162 [-0.00167, +0.02534], p=0.090, lead).
- The blend used: band-wise monotone recalibration fit on 2024 OOF rows only (bands [0,.10)/[.10,.25)/[.25,.45)/[.45,1]), blend weight 0.32 fit on 2024 band-recalibrated rows, then frozen. The 2025 fold (n=7,024 matched rows, 272 games) is what the shard was derived on.

**2.2 The parent blend on all rows (label: holdout 2025).** Same file, step2_honest_revalidation, as recorded in the MOD-45 row: blend log loss 0.37064 vs market 0.37138, paired gain +0.00073, 95% CI [-0.00086, +0.00227], p=0.352. The interval crosses zero: MOD-45 stays a LEAD overall. The outlier shard is the context-restricted CLAIM carved out of that LEAD.

**2.3 The RB revert (label: holdout 2025, spent for this purpose).** Source: grade_outputs/rb_revert_results.json, commit 84073ba3. RB rows were 1,876 of 7,024 rows (272 games). The RB shard on the frozen blend: -0.00476 [-0.00856, -0.00117], p=0.01. After the revert, all rows: blend log loss 0.36937 vs market 0.37138, gain +0.00201 [+0.00074, +0.00323], p=0.004; non-RB rows (n=5,148): +0.00274 [+0.00101, +0.00442]; RB rows exactly 0 by construction. The file records that the "after" number "is NOT an untouched-holdout claim for the reverted configuration", because the shard motivating the revert came from the same fold. The file does not report the outlier shard's gain under the reverted blend.

**2.4 The 2024 extension (MOD-45b row; label: dev for the blend, out-of-sample for the shard rule).** From the MOD-45b row (artifact backtests-dec11-lane6/td_extension_results.json is not on git; I read the row text only): same frozen rule, 2024 fold, +0.01111 [+0.00549, +0.01701], n=766 / 232 games, p<0.003. The row's own flags: the blend parameters were fit on 2024 rows, so the 2024 magnitude "may be flattered"; combined 2024+2025 +0.00934 [+0.00548, +0.01304], n=1,558 / 458 games, "descriptive only, not a fresh claim test"; flat $1 staking at the best YES price confirms neither fold (2024 EV -10.8% [-27.6, +6.4]; 2025 +13.5% [-12.2, +41.5]), "a probability claim, not a staking claim".

**2.5 Forward card ledger (label: row text only; card files not on git).** Numbers as the MOD-45a row states them:

| Run | Slate | Priced player-games | Qualifiers | Injury screen | Blends on card | Grade |
|---|---|---|---|---|---|---|
| Dec 11 eve (first card) | Sun Dec 13, Week 14, 13 of 13 games priced | 376 (37 priced rows unmatched to a gsis id, excluded) | 10 | snapshot 2026-12-11T07:55:21Z; 4 excluded, all in the Thursday MIN@NE game, none a Sunday qualifier | 6 of 10 (the other 4 players absent from the Week-12 participation universe; no probability fabricated); conditioned on data through Week 12 | pending (games unplayed) |
| Dec 13 re-run | Week 14, 13 of 13 | 400 | 14 before screen, 12 after (Ollie Gordon and Rashod Bateman Doubtful excluded) | snapshot 2026-12-13T07:55:19Z | none (model_status PENDING, 0.6 to 1.1 GB vs 1.5 GB gate); the Dec 12 corrected card is named as the blend-carrying artifact | none (no Week 13 card existed; Dec 13 grade pending) |
| Dec 20 | Week 15, 12 of 12 | 399 | 13 before and after (68 Out/Doubtful exclusions slate-wide, none a qualifier) | STALE: snapshot 2026-12-20T07:55:23Z pre-dates early inactives; qualifiers Ollie Gordon and Carson Beck marked UNVERIFIED | none (PENDING, MemAvailable ~0.31 GB) | Week 14 card grade PENDING |
| Dec 27 | Week 16, 9 of 11 games priced | 455 | 3 before and after (93 exclusions slate-wide, none a qualifier) | STALE: snapshot 2026-12-27T07:55:25Z; Travis Hunter marked UNVERIFIED | none (PENDING, ~1.34 GiB) | Week 15 card grade PENDING |

The row also records BNK-27 captures on Dec 13, Dec 20 and Dec 27 (SGP rows and Anytime TD legs) for the separate SGP-leg question; the SGP-leg shard stays out of the card.

**2.6 Code and tests (label: process, on git).** outlier_card.py, forward_predict.py, test_outlier_card.py at head 84073ba3. The runner's own docstring records a definition difference: the claim's historical per-book statistic was a whole-window median in the Yes-only BettingPros library, while the forward card's per-book statistic is the latest tape quote per book at card time ("same shard definition"). Qualification is best_implied <= median_implied - 0.05 with at least 2 books (CLAIM_GAP 0.05, MIN_BOOKS 2). The grade function reports hit rate, log loss of the raw cross-book median, and, only when every row has a blend, log loss of the blend and the paired gain; plus CLV in probability points (closing best implied minus card best implied) from the last pre-kickoff tape quote. test_outlier_card.py has 6 test functions (frozen band table, nonmonotone corrections, frozen weight, RB revert, qualification boundary, exclusion statuses); the row says 5/5 at the first push and 26/26 package-wide after the RB revert; I did not run any test.

## 3. Comb verdict and borrow list (beezy-ops/sonnet-comb-mod45a, REPORT.md, combed Dec 27, 2026; README-level claims, nothing run)

Verdict, as the report states it: "Pass on every public repo as a model or card. Borrow six process ideas for the card (reimplemented, none from licensed code). No owner contact needed." The public ATTD field was thin and young (almost all repos created in the last 4 months, 0 to 2 stars, no or non-OSI license). No repo tests a cross-book price-outlier pocket, so there is "no public evidence for or against the card's claim; the claim stands or falls on our own forward sample." The report finds no contradiction with the row and flags that the registry note for the comb is owed.

Borrows, each with its settling test (as the report states them):
- B1. Paper-log the neighbors of the 5-point threshold (3-5 and 5-7 point gaps), never counted in the claim. Settling test: after N forward qualifiers, report the blend's log-loss gain by gap band; a monotone pattern supports the threshold, a flat or reversed one flags the 5-point cut as a selected number.
- B2. Immutable, append-only cards with a freeze time; the grader reads only the frozen file. Settling test: an audit returns zero cards whose content hash changed after the freeze time. (The row records re-runs and a "corrected" Dec 12 card.)
- B3. Model-vs-market gap as a diagnostic, not a filter: split the frozen 2025 shard by model-minus-median gap and report gain with a bootstrap interval per band. Settling test: no new data; if big gaps lose, it is a candidate screen to preregister.
- B4. A freshness audit that fails the card instead of annotating it. Settling test: run it against the Dec 20 and Dec 27 cards; it must fail both for the stale snapshot and pass a card built from a post-inactives snapshot.
- B5. Refuse changes inside the noise: a change to qualification (threshold, book minimum, injury screen) is accepted only with a paired interval on the same rows. Settling test: process; the next card-definition change ships with a paired table or does not ship.
- B6. Keep live and backtest boards permanently separate. Settling test: the grade report's headline table carries a mode column and no pooled row.

Separate-row pointer, not part of this row's comb: the MOD-45b comb (beezy-ops/sonnet-comb-mod45b) reports that one public anytime-TD repo claims, on 981 graded player-games in weeks 13 to 15 of 2026, that a no-vig market beat its model and that its own stale-line subset (52 rows) showed nothing (ROI -1.5%). It is a different model, a different outlier definition and a tiny sample, and I did not verify it.

## 4. Questions for Neon

Each question carries the evidence needed to answer it inline. Nothing here states or implies an answer.

**Q0 (skip question). Does the runner and process need a design ruling, or only a forward bar?**
Evidence: the card is a shadow runner. Its mechanics are fixed by the row and code: injury screen first (Out and Doubtful excluded, exclusions recorded), BestBook tape prices (player_tds, 0.5, YES, latest quote per book, at least 2 books), qualification on the exact claim definition (best implied <= cross-book median - 0.05), banked card files, a grade step, a weekly cron through Feb 14, 2027. It places no orders, arms nothing, stakes nothing. The comb found no public evidence on the claim either way. The open items the row carries are not about the runner: no forward bar (READ FIRST 2), blends missing on three of the four weekly runs (READ FIRST 3), and the claim's relationship to the served blend (READ FIRST 4 to 6). Closing the framework gate "by explicit skip" would mean the row is marked as having no Neon design ruling owed and cites a skip note instead of a ruling file; the claim questions would then ride with MOD-45's own pending Neon pass. Question: is the card's process a row where a ruling has nothing to decide, with Q1 to Q4 below routed to MOD-45 instead, or does MOD-45a keep its own Neon item?

**Q1. What forward result confirms or refutes the claim, and on which statistic?**
Evidence: the row names three grade outputs (blend vs market-median log loss, hit rate vs mean blend probability, CLV in probability points) and no threshold. The historical claim is a paired log-loss gain with a game-clustered interval, floors n >= 100 and >= 40 games, interval entirely above zero. The 2025 shard had SE 0.0028372 at n=792 over 226 games; the 2024 extension had n=766 over 232 games. MOD-45b reports flat-stake EV did not confirm in either fold (a probability claim, not a staking claim). The forward cards so far: 10, 12 (14 before screen), 13 and 3 qualifiers on four weekly runs, of which only one blend-carrying card exists with 6 blended rows (row text). The weekly cron runs through Feb 14, 2027. Question: which statistic governs (paired log-loss gain, CLV, hit rate, or a combination), and what minimum forward n (rows and distinct games), interval criterion, and stop or review date should the row carry? Which bar governs is the question because the row has a claim bar in the protocol (floors above), a parent-model bar on MOD-45 (standalone 2025 log loss <= 0.460, >= 0.005 gain over naive, |bias| <= 1.00pp, ECE <= 0.015, w* >= 0.05, quoted from the MOD-45 row), and nothing forward.

**Q2. Which blend does the forward claim refer to?**
Evidence: the claim was derived on the pre-revert frozen blend (global band recalibration + w=0.32). Since then: RB rows serve the cross-book median exactly (Dec 11, on git); per the MOD-45 row, Dec 12 attd_v2.py defect fixes, per-position band recalibration with dev-fold selection and a de-vigged witness (not on git); and the Week 14 card was re-issued. On the grade side, RB qualifiers have blend equal to the market median, so their paired gain is exactly 0 by construction. The outlier shard's gain under the reverted blend is not on git; the all-rows after-revert gain (+0.00201) is not an untouched-holdout claim. Question: does the forward test count as testing the +0.00762 claim, a re-based claim on the reverted/Dec 12 blend (which has no untouched historical number), or a new claim whose only evidence is forward? What must the grader record (blend version, RB handling) per card so the answer is auditable?

**Q3. Which market is the comparison arm: raw or de-vigged?**
Evidence: the claim and the card's grade arm use the raw cross-book median, which includes vig (the banked BettingPros panel is Yes-only, so two-way de-vig could not run; MOD-45 row, deviation 1). The MOD-45 row reports (Dec 12, file not on git) that the served blend on the spent 2025 fold scores +0.00144 vs the raw market and -0.00050 vs the de-vigged market, labeled diagnostic only. The outlier shard under a de-vigged witness is not stated anywhere on git. The forward tape may or may not carry both sides; I did not check. Question: should forward grading use the raw median, a de-vigged witness, or both with a pre-named primary?

**Q4. Does the forward statistic test the same shard, and which runs count?**
Evidence: (a) the historical statistic was a whole-window per-book median in a Yes-only library; the forward statistic is the latest quote per book at card time from the BestBook tape, at least 2 books (outlier_card.py docstring says "same shard definition"). (b) Runs with a stale injury snapshot (Dec 20, Dec 27) have qualifiers marked UNVERIFIED. (c) Runs with no blends (Dec 13, Dec 20, Dec 27) cannot test the blend arm. (d) The first card had 4 of 10 qualifiers with no probability because the player was absent from the Week-12 participation universe. (e) The grade step reports PENDING until player_stats_2026 is banked; as of the Dec 20 and Dec 27 entries Week 14 and Week 15 outcomes were not banked. Question: which cards enter the forward record (blend-carrying only, fresh-snapshot only, both), and how are unblended or unmatched qualifiers treated, so the forward n is defined before any card is graded?

**Q5. Multiplicity and the spent fold.**
Evidence (from the row and files): the shard was one of a confirmatory family of 3 with Holm step-down (Holm-rejected, p=0.004); the MOD-45 row also refers to exploratory shards (exploratory_shards_2025.json, count not on git); the 5-point threshold's own search count is not stated in the row or in the files I could read; the 2025 fold has since been used for the RB revert and the Dec 12 changes, and the 2024 extension is not independent (blend parameters fit on 2024). The forward 2026 season is the only data not yet used for any choice. Question: how many variants (shards, thresholds, blend configurations) should the forward claim be charged for, and does the 2026 forward record stay untouched for tuning (no threshold, weight or blend change graded on it) until the bar in Q1 is read? There is no sealed vault for this row; confirm none is being opened.

## 5. Landed-grade table

Forward grade: BLANK. No forward card has a graded result on git, and the row itself says every grade is PENDING; the card files, grade JSONs and outcomes live on the desktop/VM (not on git). Fill after Neon names the statistic (Q1) and the arm (Q3):

| Card (slate) | Blend-carrying | Qualifiers graded | Hit rate | Mean blend prob | LL market median | LL blend | Paired gain | CLV (prob points) | CLV positive share |
|---|---|---|---|---|---|---|---|---|---|
| Week 14 (Dec 13) | | | | | | | | | |
| Week 15 (Dec 20) | | | | | | | | | |
| Week 16 (Dec 27) | | | | | | | | | |

Historical derivation, filled from git (hillclimb_results.json; labels per section 2):

| Fold / shard | n | Games | Gain vs market median | 95% interval | Label |
|---|---|---|---|---|---|
| 2025, outlier shard (claim) | 792 | 226 | +0.00762 | [+0.00185, +0.01315] | holdout, pre-RB-revert blend |
| 2024, outlier shard (MOD-45b row) | 766 | 232 | +0.01111 | [+0.00549, +0.01701] | blend fit on 2024; row text only |
| 2024+2025 combined (MOD-45b row) | 1,558 | 458 | +0.00934 | [+0.00548, +0.01304] | descriptive; row text only |
| 2025, all rows, pre-revert (MOD-45) | 7,024 | 272 | +0.00073 | [-0.00086, +0.00227] | holdout; LEAD |
| 2025, all rows, post-RB-revert | 7,024 | 272 | +0.00201 | [+0.00074, +0.00323] | not untouched; same fold motivated the revert |

## 6. What is NOT being asked

- Not asked to approve, size, arm or stake anything; the card is shadow and the row's own staking evidence (MOD-45b) is non-confirming.
- Not asked to rule on the SGP-leg shard (stays out; no SGP menu data banked) or on the exchange-NO proxy (a LEAD).
- Not asked to rule on MOD-45's overall model, its recalibration, or the WR/TE program; those belong to MOD-45's own pending Neon pass.
- Not asked to change the 5-point threshold, the 2-book minimum, w=0.32 or the band table.
- Not asked about the memory gate or the cron mechanics except as they bear on which cards count (Q4).
- No ruling is stated or implied by this pack, and I contacted no one.

## 7. What I did not check

- Any card file, grade JSON, prediction parquet, tape or poller snapshot (all not on git); every forward number is the row's text.
- The Dec 12 changes the MOD-45 row describes (not on the branch head I read), the Dec 12 corrected card, and whether the cron has run since the Dec 27 entry.
- exploratory_shards_2025.json, td_extension_results.json, the MOD-45 build report, the agy ruling and the Gemini consult pack (none on git).
- Whether the BestBook tape carries both sides of player_tds (relevant to Q3).
- I ran no tests and no code. The six-function test count is read from the file, not executed.
- Cloud Run or VM cron state, and PR #468's current open or merged state (no GitHub access this session; only the branch head 84073ba3 on origin).
- Whether the card's executable-snapshot statistic selects different rows from the historical whole-window statistic (a measurement, not available on git).
