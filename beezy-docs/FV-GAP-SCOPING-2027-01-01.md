# FV-Gap Scoping (OPS-226, S2): Jan 1, 2027

Luc's question, Dec 31, 2026: "Why can't we build our own fair value for the gaps." Follow-up the same night: "That was the point of the models" and "So we don't need odds always."

Read-only scoping. Nothing in production code or the live arm was changed. State retained in ~/workspace/beezy/fv-gap-state/ (extraction script, population summary, worked-sample script and output).

## Bottom line, in plain words

We can build our own fair value for almost all of the gaps. Almost nothing in the pile is genuinely unpriceable. What stops us differs by category, and only one category is a real "we cannot":

- **About a quarter of the failing legs (25.4%) need no building at all.** The rebounds, assists, and threes models are finished, graded, and already wired into the live runner as an unanchored fair-value source. They produced nothing on Dec 31 for one operational reason: nobody generated that night's player-input file. The builder exists and ran by hand on Dec 29 and Dec 30. Scheduling it is a decision Luc already has open, not a research problem.
- **About two thirds of the failing legs (65.1%) belong to models we own that have not passed their own tests.** The biggest single block is moneylines (41.5% of all failing legs): the only fair-value source for a moneyline with no tape price is our game engine, and that engine's totals claim failed its grade and its refinement has never been fitted or graded. Points, points-rebounds-assists combos, double-doubles, steals, blocks, and triple-doubles sit in the same posture, each with its own failed or unfinished gate on record. Serving them live is a promotion decision against failed evidence, not a build.
- **About 6% need small things that do not exist yet** (first-half and first-quarter markets, race-to markets, steals-plus-blocks combos). The period-market piece is a two-parameter construction, the cheapest unbuilt item in the inventory.
- **0.7% are legs on games that were already over.** No fair value fixes those; the request itself is stale flow.

One-sentence answer: nothing technical stops us from pricing the gaps from our own fair value; the biggest block is an ungenerated nightly file, the second is that most of our models have not passed the tests we set for them, and the funnel's habit of treating a market price as a precondition is a policy choice that Luc's Dec 29 orders already reversed for the three finished prop families.

## Population and method

Population: every S2 journal decision stamped S2_ABSTAIN_FV_MISSING with decision time from 2026-12-31T18:00Z to 2027-01-01T06:00Z (the full Dec 31 slate's decided flow): **15,533 baskets**. Failing legs per basket by the triage's reproduction method (funnel raw legs minus journal built legs, multiset difference on ticker): **60,570 failing leg instances** across 15,499 baskets; 34 baskets have no funnel row and their failing legs are unattributed (excluded from leg counts, included in basket totals where noted).

Bridge to the triage's 4,961: the triage counted Lakers-touching candidates in the pilot harness's diagnostics, which include candidates that died at the fast screen. In the decided population used here, pilot-window baskets with a failing Lakers-game leg number 3,301. The two frames measure the same failure at two depths of the funnel; all shares below are computed on the decided population (15,499 baskets / 60,570 legs) and the triage sample's composition (60.2% prop legs of 334 sampled instances) is directionally consistent with it (49.2% prop legs at full-slate scale, because moneyline legs dominate cross-game baskets slate-wide).

"Priced later" below means the same ticker was built with a price in a later journal decision that night. The journal samples the tape at decision times, so priced-later is a lower bound on true tape availability.

## The bucket table

| Bucket | What it is | Failing legs | Share | Baskets recovered if only this bucket served | Priced later that night |
|---|---|---:|---:|---:|---:|
| A1 | Rebounds / assists / threes props (incl. PROT): sanctioned serving models, missing nightly input file | 15,414 | 25.4% | 1,537 | 4,176 (27%) |
| A2 | Alternate spread / total strikes: rung interpolation from the priced main line | 1,703 | 2.8% | 296 | 877 (52%) |
| A3 | Team totals: construction from game total + spread | 81 | 0.1% | 12 | 14 (17%) |
| B1 | Moneylines with no tape price: MOD-39 / MOD-65 game engine | 25,134 | 41.5% | 5,739 | 16,893 (67%) |
| B2 | Points props: MOD-46 | 10,467 | 17.3% | 865 | 3,745 (36%) |
| B3 | Points+rebounds+assists props: MOD-36 | 2,040 | 3.4% | 252 | 335 (16%) |
| B4 | Double-double props: MOD-48 | 941 | 1.6% | 132 | 129 (14%) |
| B5 | Steals props: MOD-28 (incumbent) / MOD-49 | 394 | 0.7% | 33 | 30 (8%) |
| B6 | Blocks props: MOD-50 / MOD-29 | 286 | 0.5% | 23 | 69 (24%) |
| B7 | Triple-double props: MOD-54 | 143 | 0.2% | 29 | 29 (20%) |
| C1 | First-half / first-quarter game markets | 2,417 | 4.0% | 468 | 49 (2%) |
| C2 | Race-to-N-points markets | 1,029 | 1.7% | 196 | 0 (0%) |
| C3 | Steals+blocks combo props | 122 | 0.2% | 7 | 0 (0%) |
| D | Legs on games already final (Dec 29/30 dates circulating Dec 31) | 399 | 0.7% | 17 | 0 |

Grouped: **A = 17,198 legs (28.4%), B = 39,405 (65.1%), C = 3,568 (5.9%), D = 399 (0.7%).**

Basket recovery is cumulative in serving order: serving A alone fully prices **1,863 baskets (12.0%)**; A+B fully prices **14,067 (90.8%)**; A+B+C fully prices **15,349 (99.0%)**. The remaining 150 baskets each contain at least one settled-game leg and should never be priced. Single biggest lever by baskets: the game engine (B1) at 5,739 baskets, then the prop input file (A1) at 1,537, then points (B2) at 865.

## Bucket A worked sample (the verification the brief required)

Method for A2: for each alternate-rung leg the tape priced later that night, take the first later print of the demanded strike; at that same moment take the main line's own tape fair (main line = the strike with at least 20 prints whose median fair sits closest to 0.50; anchor print at most 1,800s old); fit the distribution mean to the main line and derive the demanded strike with the estate's rung-interpolation method (Normal CDF; sd 18.0 totals / 12.0 margin, the ev fair book's league-typical values; sensitivity with MOD-39's fitted 18.2134 / 13.6863 changes errors by under 1c in most rows). Error = derived minus the tape's own price for the demanded strike at that moment, so later line movement does not contaminate the measurement. 93 leg instances were eligible; the sample is 10 distinct tickers in hash order, 5 totals and 5 spreads.

| Leg | Main line fair | Derived | Tape | Error |
|---|---|---:|---:|---:|
| TOTAL LAL@NOP over 208.5 (main 226.5) | 0.377 | 0.754 | 0.901 | -14.78c |
| TOTAL LAL@NOP over 206.5 (main 226.5) | 0.192 | 0.595 | 0.873 | -27.82c |
| TOTAL LAL@NOP over 238.5 (main 226.5) | 0.509 | 0.259 | 0.252 | +0.73c |
| TOTAL SAS@CHA over 193.5 (main 205.5) | 0.259 | 0.508 | 0.832 | -32.40c |
| TOTAL LAL@NOP over 232.5 (main 226.5) | 0.504 | 0.373 | 0.371 | +0.20c |
| SPREAD LAL -7.5 (main -10.5) | 0.521 | 0.619 | 0.630 | -1.12c |
| SPREAD OKC -3.5 (main -2.5) | 0.495 | 0.462 | 0.461 | +0.10c |
| SPREAD OKC -7.5 (main -2.5) | 0.483 | 0.323 | 0.328 | -0.54c |
| SPREAD OKC -12.5 (main -2.5) | 0.495 | 0.199 | 0.219 | -2.02c |
| SPREAD LAL -9.5 (main -10.5) | 0.522 | 0.555 | 0.562 | -0.77c |

What the full eligible set (n=93) shows, split the way a serving rule would split it:

- **Spreads within 1.0 sd of the main line (n=31): median error 1.12c, p95 2.26c, max 2.99c.** Comparable to the midpoint construction already live (measured Dec 29: median 0.37c, p95 2.60c). The derivation claim holds for spreads.
- **Within 0.5 sd, all game lines (n=25): median 0.28c, p95 2.26c, max 2.99c.** Holds.
- **Totals at 0.5 to 1.0 sd: fat tail.** Totals within 1.0 sd overall (n=41): median 3.33c, p95 14.78c. The normal curve with sd 18 mis-shapes the totals ladder past half a standard deviation. The claim does not hold for totals at that range on this evidence.
- **Moved-line anchors are disqualifying.** When the main line's own fair at derivation time sat outside [0.35, 0.65] (the line had moved away from the strike the books still quoted most), median error was 27.82c and every case missed by more than 2c (n=11). The two strikes' prints are not simultaneous in those cases, the same non-simultaneity disease as the Dec 5 ProphetX tape defect in milder form. A serving rule must refuse those anchors outright.

So bucket A2 is real but narrower than the machinery's own 1.0 sd emission cap: spreads to 1.0 sd, totals to 0.5 sd, anchor fair inside [0.35, 0.65], anchor age bounded like the last-known class (1,800s). One more honest limit: at basket-arrival time, the decision-sampled index shows a usable main-line anchor print within 1,800s for only a minority of A2 instances; the index understates tape availability (it samples at decision times), so the true at-arrival coverage sits somewhere above that floor and cannot be pinned from the journal alone.

A3 (team totals) could not be given the same verification: only 14 instances were priced later, and the construction needs a margin-total correlation that exists nowhere on record. The A3 claim is therefore stated as construction arithmetic (team mean = (total mean ± margin mean) / 2, exact) with an unverified dispersion. Treat A3 as provisional A: 81 legs, 12 baskets; the verification is a one-evening shadow exercise, not a build.

A1 needs no derivation check: its prices come from the models' own distributions, graded on settled outcomes (below).

## Per-bucket detail

### A1: Rebounds, assists, threes props (15,414 legs, 25.4%; 1,537 baskets alone)

What blocks it: one missing file. There is no serving_2026-12-31.json in prop_serving (only Dec 29 and Dec 30 exist), so the serving store returns nothing and every one of these legs fails before any pricing code runs. The machinery is otherwise complete and live: prop_models.py's sanctioned generators (MOD-REB-v2 / MOD-08, MOD-AST-v2 / MOD-09, MOD-3PM-v2 / MOD-10), the anchored path, the PROT adjustment, and the unanchored model-FV fallback (price_source model_fv_prop, live since the Dec 29 FV-first build, exempt from the book-count gate by design). The builder exists (~/workspace/beezy/prop-model-serving/prop_forward.py; the Dec 30 file was built by hand with it: 6 games, 178 players, all three families). Two open Luc decisions gate it, both already on record: scheduling the nightly build, and the trunk top-up (player-form inputs currently run through Dec 1, 2026; the injuries feed inside the builder is current, which covers part of the staleness, and where a tape anchor exists the price re-anchors to the live line; for unanchored legs the month-old form inputs are unmitigated).

Latency: precompute per slate, already the design. The builder is a pregame batch job (minutes). In-path cost is the tail evaluation only: measured 0.8 to 1.2 ms per leg on this machine, affordable inside a ~29s median venue lifetime and small next to the ~100 ms per item the intake path already spends under load (Step 2b measurement).

Adverse selection: a requester asking for a rebounds line on a player the tape does not cover is often asking because the market is thin, and our model disagrees with the market by a median of 12 to 15c on the legs where a witness exists (fuzzy-odds soundness demonstration, Dec 29, Stage 2). Fills will concentrate where the model is most wrong relative to the market. That is the known price of FV-first on these families; the controls are the tail band (no pricing outside 0.08 to 0.92), the 10c divergence flag already journaled per leg, and outcome calibration (next paragraph). It is not a reason the legs are unpriceable; it is the reason position sizing and the Jan 20 markout read matter.

FV-first reading: this bucket already is the FV-first design, and it is defensible on outcome grading rather than witness agreement. The three models cleared every Tier-2 calibration bar (REB on both folds: ECE 0.0146, slope 0.890, bias -0.32pp; AST: ECE 0.0087, slope 0.997; 3PM: ECE 0.0086, slope 0.969). A divergence bound against the witness cannot be the gate here: the measured median disagreement is 12 to 15c, which no bound compatible with a 1c margin floor would pass, and that disagreement is the model having a view, not an error measurement. The defensible standard is the one already coded: calibration on settled outcomes, tail band, divergence flagged (not vetoed) at 10c, and markout grading once fills exist. Policy change needed: none. The Dec 29 split policy already sanctions exactly this for these families.

### A2: Alternate spread and total strikes (1,703 legs, 2.8%; 296 baskets alone)

What blocks it: the rung-interpolation machinery exists (ev/kalshi_game_legs.py, built for the OPS-223 fair book: mean fitted to the books' de-vigged prices at the quoted lines, Normal CDF, emission capped at 1.0 sd, dispersion growing with distance) but it is not wired into S2, whose only construction is the midpoint bracket between two tape-keyed neighbors. When the neighbors are dark, S2 has nothing. Wiring it in is a build inside the fixes-only freeze, so it needs Luc's exception like the Dec 29 builds had.

Latency: derivation is two Normal CDF evaluations, measured 0.0003 ms per pair. It runs inside the decision path off the tape state the runner already holds. No precompute, no fetch.

Adverse selection: the requester chose a non-standard strike. Benign flow wants a line the books quote thinly; informed flow knows the ladder's true shape (key-number clustering, a line that just moved) better than a normal curve fitted to one anchor. The measured failure mode is exactly that: moved-line anchors missed by a median of 27.8c. The guardrails in the worked-sample verdict (distance caps by market, anchor fair inside [0.35, 0.65], anchor age bound) are the controls, and the residual exposure is a median ~1c pricing error on served legs against a 1c margin floor, which is why this class should carry the same per-leg journaling the other approximation classes carry.

FV-first reading: the witness is the main line itself, so FV-first here means the construction leads and the anchor acts as the sanity check. Defensible divergence bound: serve only when the anchor's own fair sits inside [0.35, 0.65] and the rung sits within 1.0 sd (spreads) or 0.5 sd (totals); grading evidence is this report's contemporaneous measurement (spreads median 1.12c / p95 2.26c within cap). Policy: this fits the current fuzzy game-leg anchor reading if classed as a construction, with one honest stretch. Midpoint interpolates between two contemporaneous tape prices; rung derivation extrapolates from one anchor through a parametric curve. It should be named as its own approximation class (with its own soundness cell in any future fuzzy-odds re-grade), not smuggled in as midpoint.

### A3: Team totals (81 legs, 0.1%; 12 baskets alone)

What blocks it: nothing structural; the mean is exact arithmetic on two priced main lines. The dispersion needs a margin-total correlation that is not on record anywhere, so the tail shape is unverified (see the worked-sample note). Latency: arithmetic, in-path, negligible. Adverse selection: team-total requesters are trading a team-specific scoring view (pace matchup, one team's injury) that a (total ± spread)/2 split cannot see; the leg count is small enough that this is a rounding exposure. FV-first: defensible for the mean with the same anchor guards as A2 once the dispersion is shadow-verified for one evening; until then it fails the evidence standard, not the concept. Policy: same construction class as A2.

### B1: Moneylines (25,134 legs, 41.5%; 5,739 baskets alone)

What blocks it: there is no non-model source for a moneyline fair value, and the model has not earned it. A moneyline has no rungs to interpolate and no anchor class in code ("the code has no model-implied path for game legs" is still true). The candidate is the estate's game engine: MOD-39's fitted margin and total distributions (sigma margin 13.6863, total 18.2134) and its refinement MOD-65. MOD-39's totals claim failed its paired grade (gain -0.00203, verdict REVERT_TO_REFINEMENT; only the spread non-degradation prong passed). MOD-65 is light phase only: its heavy phase has been held on the memory gate since Dec 17, it has never been fitted or graded, and its registry line reads "TAKING STAYS CLOSED; maker-fair only." Live w_model = 0.00. Two thirds of these legs (16,893) were priced later that night, so most moneyline failures are tape gaps at the build instant, where a witness-retention fix (the last-known path already covers gaps up to 1,800s when the tape holds two books in memory) competes with the model route and is cheaper. The other third (8,241) includes whole games the tape never keyed (SAS@CHA's moneyline appears in 1,219 pilot-window baskets, priced in none); for those, and only those, a model or nothing is the honest statement. Note the ParlayAPI fallback cannot help here: tickered KXNBAGAME legs have no keyed identity, so the wired reference path covers keyed legs only (Dec 29 re-aim report).

Latency: not the blocker. Engine means and sigmas are per-game precomputed payloads; in-path cost would be a CDF evaluation. The blocker is that the payload for Dec 31 does not exist because the engine's current phase never produced a serving artifact for S2.

Adverse selection: a moneyline RFQ on a game the odds tape is not carrying is the most informed-looking flow in the inventory. The requester can see prices we cannot (another venue, a direct book feed) or knows why the tape is dark (a late scratch that also explains missing constituents). Our engine's view is a pregame team-strength number with a failed totals grade attached; quoting it into flow that selected a dark game is how a maker donates. The 67% gap-leg majority is the exception: there the requester is probably ordinary and the tape blinked, which is why the retention fix, not the model, is the right first answer for most of this bucket.

FV-first reading: fails today. Not because a witness is missing, but because the grading evidence is negative or absent: the parent engine's totals arm lost its paired grade and the refinement is ungraded. What would make it defensible: MOD-65's heavy phase run and passed on its preregistered bars, or a narrower claim graded on its own (moneyline-only calibration on a forward window, since the spread prong of MOD-39 did pass non-degradation), then the same standard as A1 (calibration evidence, divergence flagged at 10c where a witness exists, markouts after fills). No divergence bound substitutes for the missing grade.

### B2: Points props (10,467 legs, 17.3%; 865 baskets alone)

What blocks it: MOD-46 (nba-points-thick) exists and prices all rungs 4.5 to 44.5, but its paired holdout grade came back BELOW BAR on Dec 11, it awaits a Neon review that has not happened, and there is no points family in the serving code at all (prop_pricing's family map covers rebounds, assists, threes only; a points leg has no model path to call even if the model were promoted). Serving needs three things: the Neon review, a refinement that clears the bar on a fresh window, and a serving generator built to the v2 pattern. Latency: same shape as A1 once a generator exists (precomputed rows, ~1 ms tail). Adverse selection: points is the most heavily traded prop family and the one where the requester's information (usage, matchup, blowout script) is richest; a below-bar points model is the worst leg in the portfolio to quote blind, and 64% of these legs were never priced by the tape at all that night, so there is often no witness to flag divergence against. FV-first: fails on the model's own grade; the path is the family's preregistered bar on a fresh forward window, then A1's standard.

### B3: Points+rebounds+assists (2,040 legs, 3.4%; 252 baskets)

MOD-36 graded BELOW BAR on two of three bars (B1 gain +0.00061 against a +0.0008 bar; B3 slope 0.631 against [0.88, 1.12]) and is recorded weight-ineligible; its pricing scheduler was deleted Dec 27. A PRA fair value could in principle be composed from the three sanctioned family distributions plus a correlation structure, but that composition does not exist as a serving artifact and the direct model that does exist failed. Bucket B on the strength of MOD-36 existing; the composition route is a C-flavored build on A1 parts and is the more promising of the two. FV-first: fails on MOD-36's grade; the composition route would need its own calibration grade before it means anything.

### B4: Double-doubles (941 legs, 1.6%; 132 baskets)

MOD-48 is the closest call in the estate: dev gate passed, holdout B1 and B3 passed, B2 failed on the bias sub-clause only, -0.766pp against a -0.74pp floor, a 0.03pp miss. It is still a fail under the preregistered bar, and MOD-17's record states the DD/TD family has no approved serving candidate. What it needs is the named bias repair and a fresh forward window, not a new model. Latency and adverse selection: standard prop shape; double-double requesters are trading a joint-distribution view (a player near the 10/10 boundary) where a 0.77pp bias is exactly the kind of error that gets harvested. FV-first: fails on a technicality that is not a technicality; the bar was preregistered and it missed. The refinement path is short and named, which makes this the most promotable B bucket after B1's retention fix.

### B5: Steals (394 legs, 0.7%; 33 baskets) and B6: Blocks (286 legs, 0.5%; 23 baskets)

Steals: the thick model MOD-49 was never fitted (heavy phase held, design final); the incumbent MOD-28 STL-v2 graded as a shadow blend candidate with w_model = 0.00 live and failed the priced slice (K>=3 slope 0.731, bias -1.08pp). Blocks: MOD-50's heavy phase ran Dec 31 and failed all four bars (paired gain -0.03845 with the interval entirely below zero; slope 0.818; ECE 0.0397); MOD-29 v2 sits at 0.14 shadow by owner override. Both families also lack serving generators. FV-first fails for both on their own evidence; blocks is the weakest model claim in the inventory after Dec 31's run. These are small leg counts; nothing about them is urgent, and both are refinement-queue items, not builds to rush.

### B7: Triple-doubles (143 legs, 0.2%; 29 baskets)

MOD-54 failed its dev calibration gate outright (raw slope 0.446 against [0.85, 1.15]); its sealed holdout was never graded and causal climatology beat the model on dev. A triple-double price is a deep joint tail; the estate's own record (MOD-17) puts the certification requirement at n>=10,000 graded player-games for this family. FV-first fails; this is the B bucket closest to C in effort.

### C1: First-half and first-quarter game markets (2,417 legs, 4.0%; 468 baskets alone)

What it would take: a construction, not a model program. First-half total = full-game total mean times a first-half share, with a period sigma; first-half spread likewise from the margin distribution; quarter markets one step further. The inputs (full-game lines) are already in the runner; the share and sigma parameters exist nowhere on record and would need a one-time fit from the banked play-by-play and historical lines, then a derivation-error grade by this report's worked-sample method against the tape's own later period prices (the tape does carry these markets, just thinly: 49 of 2,417 legs were priced later). Scope: days of work, one fit, one grade. The estate has twice noted the gap (the Dec 29 re-aim report names first-half legs as the residual FV_MISSING core of that night; thick-model slot 21 skipped period props by rule). Latency once fitted: in-path arithmetic. Adverse selection: period requesters trade pace and rotation views (starters' first-quarter minutes, teams that front-load scoring) that a flat share of the full-game line cannot see; the error will concentrate in exactly the games where the share deviates, which is why the grade, not the fit, is the gate. FV-first: defensible only after that grade passes a stated bar (suggested: median error at most 1c and p95 at most 3c against contemporaneous tape period prices, the standard the A2 spreads cell roughly meets). Fails until then because there is currently no FV to be first with.

### C2: Race-to-N-points (1,029 legs, 1.7%; 196 baskets) and C3: Steals+blocks combos (122 legs, 0.2%; 7 baskets)

Race-to needs a scoring-process model (possession-level pace and run distribution) that does not exist in any form; play-by-play inputs are banked, so it is buildable, but it is a real model lane through the full framework gate, for 1.7% of legs. Steals+blocks needs the joint of two uncleared models (B5, B6) plus their correlation; it cannot be scoped honestly until its components clear. Both fail FV-first trivially: no fair value exists. Adverse selection for race-to is the sharpest in C: the requester is explicitly trading run dynamics, the thing the missing model is about.

### D: Settled-game legs (399 legs, 0.7%; 150 baskets contain at least one)

Legs on Dec 29 and Dec 30 games still circulating inside Dec 31 cross-game baskets (the triage named examples: BKNPOR, HOULAL, PHISAC moneylines from prior slates). These games are final. There is no uncertainty to price, the counterparty knows the score, and any quote is a donation the venue's own staleness should have filtered. This bucket fails even the FV-first reading by definition: fair value is not the question, flow hygiene is, and the timing and slate gates own it. No policy change and no build applies.

## What the Dec 29 split policy would need to change, by bucket

- **A1: nothing.** Already sanctioned, already wired; the blocker is an ungenerated file and two standing Luc decisions (schedule the build; trunk top-up).
- **A2 / A3: a new named approximation class for game legs** (rung-derived construction), with the guardrails measured here written into it. This fits the fuzzy game-leg anchor reading as a construction, with the one stretch named in the A2 section. No model gate is involved, but it is a pricing change inside the fixes-only freeze and needs Luc's exception.
- **B1: a model-implied path for game legs does not exist in code or policy.** Serving the engine means building that path and making a promotion call against a failed totals grade and an ungraded refinement. That is the largest single decision in this inventory (5,739 baskets) and it should not be bundled with the cheaper witness-retention fix that addresses two thirds of the same legs.
- **B2 to B7: family-by-family promotion under the framework gate** (Neon review where owed, refinement, fresh forward grade, serving generator, w_model decision). The split policy's exact-only stance for prop legs is not the binding constraint for these families; their own grades are. B4 (double-doubles) is the shortest path.
- **C1: a scoped construction lane** (fit two parameters, grade by derivation error, then the same class decision as A2). **C2 / C3: full model lanes**, not policy changes.
- **D: nothing.** Hygiene belongs to the timing and slate gates.

## Records

No registry change: this is a scoping inventory and no existing row's state changes because of it (MOD-65 stays light-phase-held, MOD-46 stays below-bar awaiting review, and so on). The registry already carries every status cited here; inventing a new row for a read-only scoping would violate the numbering rule. Push: this report goes to beezy-ops/reference-docs-2026-12-27 (beezy-docs/) via the Git Data API route, read-back verified, as part of this lane's definition of done.

Method artifacts: ~/workspace/beezy/fv-gap-state/extract_population.py, population_summary.json, worked_sample.py, worked_sample.json, rung_candidates.json.
