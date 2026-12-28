# Neon consult pack: MOD-34 mod-nhl-sog-v2-refinement (MOD-NHL-SOG-v2R), gate-failed build, disposition and closure owed

Date: Dec 27, 2026. Registry: MOD-34 (mod-nhl-sog-v2-refinement, MOD-NHL-SOG-v2R). The framework checker lists it OWED-BOTH (FRAMEWORK-BACKFILL-2026-12-18.md, Dec 26 addendum). Related IDs as the registry names them: MOD-35 (mod-nhl-sog-v2-refinement-2, the successor), MOD-24 (mod-nhl-sog-v5), MOD-21 (v3) and MOD-22 (v4), RES-41 (nhl-sog-borrow-lab, the lab finding MOD-34 productionized), RES-48 (github-model-comb), MOD-36 (mod-pra-refinement, renumbered from MOD-34, see READ FIRST item 5).

Decision this unblocks: the Neon item the framework requires for MOD-34 (gate: comb or skip note, Neon ruling file, build/grade report, registry row). A ruling, or an explicit skip, is what lets the row read OK. Nothing is built, served, weighted or traded on the strength of this pack. v2 stays the model of record, the blend band 0.20-0.25 stays board-only, and nothing places money.

READ FIRST, before submitting:

1. **Skip question comes first (Question 1).** MOD-34's gate result was fixed by its own preregistration ("stop, no retune, no freeze, no forward shadow"), the row records that stop as executed, and the follow-on work lives in MOD-35 under its own row and preregistration. Whether a design ruling has anything left to decide on MOD-34, or whether the row should close by explicit skip note, is itself the first question. I did not decide it; Questions 2 to 5 are what a ruling could still settle.
2. **The row's own artifacts are NOT on git.** The row cites nhl-sog-v2-refinement/PREREG.md, BUILD-REPORT.md and outputs/gate_grade.json. None of them exists on git (checked on this base and across the origin beezy-ops branches). Every number below is the registry row's own text, or another row's quotation of it. I could not check any of it against gate_grade.json. The lab it builds on (nhl-sog-borrow-lab/, RES-41) is also not on git; RES-41 is read from its row only.
3. **The row says G2 PASSED, but its interval straddles zero, and the G2 pass rule is not on git.** MOD-34's G2: pooled LL 0.682819 vs v2 0.683115, paired diff -0.000296, CI [-0.000606, +0.000018] (upper end above zero). MOD-35 reports its Variant A as "G2 PASS" with a paired diff of +0.000462 (positive, so worse than v2 on the row's sign convention) and CI [-0.000040, +0.000931], while describing Variant B's G2 as "better past noise" (CI excludes zero). So G2 as preregistered is evidently a non-inferiority style guard, not a "must beat v2" test. The exact G2 rule, and the G1/G4 rules, are in PREREG.md, which is not on git. I quote the row and infer nothing beyond that.
4. **Lab result and production result disagree on ECE, and the row says so.** The lab (RES-41 item 3, fit on 2023-24 only) improved ECE 0.02012 to 0.01952. The production build (full pre-2025-10-01 window, n = 94,445) worsened it from v2's 0.019738 to 0.022450. The row's own wording: the lab's ECE gain "does not survive the production training window". Everything else in the production build improved or held (ranking, bias -1.68 vs -1.78pp, blend uplift). The row leaves "why" as an open question; MOD-35 did not diagnose it, it corrected it with a recalibration map (see Fact 4).
5. **ID collision.** MOD-36's row states that it was "renumbered from MOD-34 after a parallel lane registered MOD-34 the same evening, disclosed in PREREG.md". MOD-36 is the PRA (NBA combo) refinement; it is unrelated to SOG. Any NBA-lane artifact that still reads "MOD-34" refers to MOD-36, not to this row. This pack concerns only the NHL SOG row.
6. **The MOD-34 row cites no comb and no Neon ruling.** The comb exists (branch beezy-ops/sonnet-comb-mod34, report only, Dec 27) but the row does not cite it yet; the comb REPORT itself notes a registry pointer is owed. No Neon ruling file for MOD-34 exists in beezy-docs/argon-rulings/ or beezy-ops/argon-rulings/ on git. I found no contradiction between the row text and the comb.

## Fact 1: the row's bar and status, quoted verbatim from the registry row

Status (verbatim): "GATE FAILED Dec 3, 2026 -- NOT FROZEN, no shadow wired (owner order Dec 3, 21:31 CT: build the SOG-v2 refinement with the RES-41 shot-mix features)."

The build (verbatim): "Production build = v2's exact pipeline with the stage-2 correction extended by trailing slot share, rush share, rebound share, and average shot distance (lab construction verbatim: EW halflife 20, shrinkage K = 150), refit on the FULL pre-2025-10-01 window (n = 94,445; level 1.000000, alpha 0.061147) and graded on the identical 2025-26 outside set (n = 15,515) under the lab protocol. Sanity first: the 8-feature refit on the same window reproduces served v2's outside fit (alpha to 1e-8)."

The gate (verbatim from the row; the bars are "preregistered in nhl-sog-v2-refinement/PREREG.md", which is not on git, so the row text is the only statement I can quote):
- "G1 blend LB95 PASS at both weights (0.0001154 vs served 0.0000559 at w = 0.20; 0.0000925 vs 0.0000012 at w = 0.25)"
- "G2 pooled LL PASS (0.682819 vs 0.683115, paired diff -0.000296 CI [-0.000606, +0.000018])"
- "G4 slices PASS (no slice worse past noise; away improves past noise)"
- "**G3 ECE FAIL: 0.022450 vs served v2's 0.019738, delta +0.002712 against the +0.002 guard**"
- (G3 is the only failed prong; the row has no G-number for the "+0.002 guard" beyond that sentence.)

The disposition (verbatim): "Per the preregistration: stop, no retune, no freeze, no forward shadow; v2 remains model of record, v5 frozen untouched, blend band 0.20-0.25 unchanged. Feb 28, 2027 SOG read stays the family decision point (v2 vs v5); a successor build is a new version with its own preregistration (open question: why full-window decile evenness degrades while ranking improves)."

Only one bar family is stated for this row, so "which bar governs" is not a question here. The row's G3 is a relative guard against v2 (delta ECE vs v2 at most +0.002), not an absolute bar. For reference only, the absolute Tier-2 style bars quoted in the sibling row MOD-24 are "ECE under 0.030, slope [0.85, 1.15], pooled and line-1.5 |bias| at most 1.25pp"; those are MOD-24's forward bars, not MOD-34's gate. I list them so Neon can see that the production arm's ECE 0.022450 is under the 0.030 absolute figure while still failing the relative guard.

## Fact 2: the landed evidence, as recorded in git (all of it from registry rows; label: archive holdout, "outside set" = 2025-26 games outside the fit window, paper, not forward, not live, not realized)

All figures: outside set n = 15,515, fit on the pre-2025-10-01 window n = 94,445 (MOD-34) against served v2. Blend LB95 is the lower 95% bound on the log-loss uplift from blending the model with the market at weight w, game-clustered bootstrap, 2,000 reps (the protocol RES-41 states).

| Quantity | Served v2 | MOD-34 arm | Source |
|---|---|---|---|
| Pooled log loss | 0.683115 | 0.682819 | MOD-34 row |
| Paired LL diff, arm vs v2 | n/a | -0.000296, CI [-0.000606, +0.000018] | MOD-34 row |
| ECE | 0.019738 | 0.022450 (delta +0.002712) | MOD-34 row |
| Pooled bias | -1.78pp | -1.68pp | MOD-34 row |
| Blend LB95, w = 0.20 | 0.0000559 | 0.0001154 | MOD-34 row |
| Blend LB95, w = 0.25 | 0.0000012 | 0.0000925 | MOD-34 row |
| Model fit | not stated for v2 on this window | level 1.000000, alpha 0.061147 | MOD-34 row |

Other v2 outside-set grades, quoted by MOD-22's row (v2 control reproduced "to every digit"): LL 0.6831, ECE 0.0197, slope 0.895, bias -1.78pp, line-1.5 bias -2.57pp. MOD-34 does not record the arm's slope or line-1.5 bias in its row; they are not on git.

The lab finding MOD-34 productionizes (RES-41 item 3, row text, fit on 2023-24 only, same outside set): blend LB95 at w = 0.25 rose 0.0000081 to 0.000136 and at w = 0.20 0.000048 to 0.000153; pooled LL paired -0.000412, CI [-0.000734, -0.0000875]; ECE 0.02012 to 0.01952; "no named slice regresses past noise". RES-41's other items on the same set, per its row: per-player dispersion HARMFUL, arena factor NO IMPROVEMENT, rest/back-to-back NO IMPROVEMENT; item 5 diagnostic only: a prior-window isotonic "absorbs 67% of v2's pooled level bias (-1.91 to -0.63pp on 14,062 adjusted rows) and 48% at line 1.5, ECE improves".

What exists around the row on git: the registry rows for MOD-21, MOD-22, MOD-24, MOD-34, MOD-35, RES-41 and RES-48. Nothing else for this lane: no PREREG, no BUILD-REPORT, no gate_grade.json, no model code, no PR.

## Fact 3: the comb verdict and borrow list (branch beezy-ops/sonnet-comb-mod34, REPORT.md, combed Dec 27, 2026, public inspection only, claims not reproduced)

Verdict, quoted in substance: "Pass. Nothing public beats, or even meaningfully informs, what MOD-34 / MOD-35 / v2 already run." Ten repos inspected in depth; none reports a player-SOG model graded walk-forward against de-vigged closing prices with an honest edge. The closest in discipline (chadcaporaso-lgtm/NHL-Prediction-System, cooperross399/nhl-betting-lab) land where the registry does: the market already prices most of what a count model knows, and a small blend uplift is the most that survives. The comb found no contradiction with the row and requires no owner contact.

Borrows (all reimplementation, ideas only; no frozen model touched):
1. **Predicted-vs-actual zero-shot rate by season and by outside-season month, next to ECE.** Source: chadcaporaso's model card (a repo claim, not our measurement: zero-shot rate 22.7% to 27.1% across seasons, league shots per skater falling from 1.69 to 1.53). Settling test: if MOD-34's decile-evenness loss concentrates in the older-heavy part of the training window or in the early outside months, the level-drift reading is confirmed; if it is flat across season and month, the drift hypothesis is dead and the row's open question stays open. Diagnostic only.
2. **Shot-sequence definitions cross-check** (ejuntan MODEL.md: rebound within 3 s, rush within 5 s and at least 40 ft). Settling test: recompute rebound and rush shares under those thresholds and compare to ours; if materially different, run ONE variant arm on the MOD-34 protocol (same gate, counted against the variant tally) and keep only if G1 to G4 all pass. A mismatch is a robustness note, not a finding about frozen MOD-35.
3. **Same-game leakage tripwire** (chrisShort32 `model_spec.py`, `check_no_same_game_leak`). Settling test: a unit test that passes on the current MOD-34 and MOD-35 feature frames and fails when one same-game column is injected on purpose. The shot-mix features come from the same PBP as the target, which is why the comb lists it.

The comb notes that the already-known borrows (causal season-drift level rescale, hurdle or mixture variant, every-priced-prop forward scorecard; RES-48 (a), (b), (c)) are not re-listed.

## Fact 4: what happened after MOD-34 (registry rows only)

- MOD-35 (same evening, owner order Dec 3, 21:47 CT) reproduced the MOD-34 arm "to the printed digit" (LL 0.682819, ECE 0.022450, both blend LB95s exact), then read two preregistered one-change variants under MOD-34's unchanged gate on the same outside set. Variant A (coefficients x0.5, level/alpha refit): REJECTED on G3 (ECE 0.024325, delta +0.004587 vs MOD-34's arm; worse than MOD-34). Variant B (MOD-34 arm plus one pooled isotonic map cross-fitted by date-split inside the training window, 566,670 out-of-fold pairs): "GATE PASSED IN FULL" (G1 LB95 0.0001338 at w = 0.20 and 0.0001235 at w = 0.25; G2 LL 0.682410, paired diff -0.000705, CI [-0.001304, -0.000105]; G3 ECE 0.013804 vs v2 0.019738; pooled bias -0.38pp). FROZEN Dec 3, forward shadow wired.
- Forward bank, MOD-35 shadow, 11 slates, 1,732 rows, 88 games (grader nhl-sog-v2-refinement-2/code/grade_shadow_bank.py, quoted by OPS-191's row): Variant B cumulative bias -0.24pp, LL 0.67386 vs v2 -1.19pp and 0.67406; "the one reversal vs the gate is ECE (Variant B 0.0291 vs v2 0.0247 on this bank, opposite the outside set)". Label: forward shadow, paper, small n; the row is explicit about its limits.
- Ranking context (OPS-71 digest, Dec 7): "MOD-35 stays a Feb 28 input unless the four-part Jan 18 mid-course gate clears". The ruling file behind that digest (RUL-20261207-live-models-consult.md) is not on git.
- The Feb 28, 2027 SOG read is the family decision point. MOD-34's row says "v2 vs v5"; MOD-35's row says "now v2 vs v5 vs this refinement".

## Landed grade (filled from the row; blank where the row has no number)

The row-recorded numbers are filled below. Everything else a full grade would carry (arm slope, line-1.5 and slice biases, per-slice ECE, ECE confidence interval, G1 to G4 exact rules) lives in gate_grade.json and PREREG.md on the desktop/VM, not on git, so those cells are left blank. I did not estimate any of them.

| Metric | v2 served | MOD-34 arm | Delta | Gate verdict (row) |
|---|---|---|---|---|
| n outside set | 15,515 | 15,515 | | |
| Pooled LL | 0.683115 | 0.682819 | -0.000296 [-0.000606, +0.000018] | G2 PASS |
| ECE | 0.019738 | 0.022450 | +0.002712 (guard +0.002) | G3 FAIL |
| Pooled bias | -1.78pp | -1.68pp | +0.10pp | not stated as a separate prong |
| Blend LB95 w = 0.20 | 0.0000559 | 0.0001154 | +0.0000595 | G1 PASS |
| Blend LB95 w = 0.25 | 0.0000012 | 0.0000925 | +0.0000913 | G1 PASS |
| Slope | 0.895 (MOD-22) | | | |
| Line-1.5 bias | -2.57pp (MOD-22) | | | |
| Slice results (G4) | | "no slice worse past noise; away improves past noise" | | G4 PASS |
| ECE CI / bin count | | | | not on git |

## Questions for Neon

1. **Skip or ruling?** MOD-34's gate result was fixed by its own preregistration and executed as written (stop, no retune, no freeze, no shadow); the successor is MOD-35 under its own row. Does MOD-34 have a design question left that needs a ruling, or does it close by an explicit skip note (gate: comb or skip note, Neon ruling file, build/grade report, registry row)? If it closes by skip, what must the note record so the closure is not silent? Evidence to answer: Facts 1 and 4, READ FIRST items 1 to 6. If the answer is "skip", Questions 2 to 5 fall away for this row (they carry over to MOD-35's own pack, if one is consulted).
2. **Is a point-estimate ECE guard the right binding rule?** The only failed prong was G3, +0.002712 against a +0.002 guard, with absolute ECE 0.022450 under 0.030, while G1, G2 and G4 passed and ranking, bias and blend uplift all improved. The row records the guard as a point-estimate comparison with no interval on the ECE delta, and records G2's paired CI as straddling zero. Evidence Neon has: the table above and READ FIRST items 3 and 4. I did not measure the sampling noise of ECE at n = 15,515 (unproven; not on git). Question: for future SOG preregistrations, should an ECE guard carry an interval or noise allowance, and does the "stop, no retune" rule stand as the correct response to a guard miss of this size? This question is about how to write the gate, not a request to reopen MOD-34's verdict.
3. **The open question (why full-window decile evenness degrades while ranking improves).** Does it remain an open item on this row, does it transfer to MOD-35, or is it moot? Evidence: the lab (2023-24-only fit) improved ECE and the production window (n = 94,445) worsened it; MOD-35's Variant A (amplitude shrinkage) did not help, and Variant B (a pooled isotonic map) removed the damage on the outside set but its forward bank reads ECE 0.0291 vs v2 0.0247 (11 slates, 1,732 rows). Neither MOD-35 variant diagnosed the cause. Comb borrow 1 is the one diagnostic on the table (settling test in Fact 3). Should it run before the Feb 28 read, after, or not at all?
4. **Multiplicity across the MOD-34 to MOD-35 chain.** MOD-35's winning variant was chosen after MOD-34's arm failed G3, on the same outside set, under the same gate. Counting from the registry rows: the set of n = 15,515 has been the grading set for at least these arms after v2: MOD-21 (v3, one build), MOD-22 (v4, ablations A1, A2, A3), RES-41 items 1 to 4 (four experiments, plus a combined arm D), MOD-34 (one arm), MOD-35 (Variants A and B). That is at least 11 arms (my count from the rows; RES-41 and MOD-24's counts may differ in PREREG files not on git). No row states a multiplicity penalty. Question: what counting convention applies, does MOD-34's failed arm count in MOD-35's variant tally, and does MOD-35's "gate passed in full" need a penalty or a fresh holdout before it carries weight? (The forward shadow bank is the only data not used to pick the variant.)
5. **Comb borrows.** Which of the three borrows (zero-shot rate by season/month diagnostic; shot-sequence definitions cross-check; same-game leakage tripwire) run, which wait until after the Feb 28, 2027 read, and which are dropped? Note: borrow 2 adds one more arm to the tally in Question 4 if it is run; borrows 1 and 3 ship nothing and touch no frozen model. Settling tests are in Fact 3.
6. **Row text.** The row cites no Neon ruling, no comb, and names "v2 vs v5" as the Feb 28 comparison where MOD-35's row names three arms; its PREREG assumed a shadow start that MOD-35's row says was blocked by data banks. If a ruling or skip lands, what should the row be amended to cite (ruling file path, comb branch, build/grade report), and should the Feb 28 comparison wording in MOD-34 be corrected to match MOD-35?

What the answers unblock: closing the MOD-34 framework gate; fixing the multiplicity convention that governs how MOD-35's result is cited; and ordering of the comb borrows before the Feb 28 read. Questions 2 and 4 also set the convention for any later SOG successor.

## What is NOT being asked

- No reopening of MOD-34's gate verdict (G3 FAIL stands as recorded unless Neon says otherwise on the rule in Question 2). No retune, no freeze, no shadow for the MOD-34 arm.
- No serving change, no change to the blend band 0.20-0.25 (board-only), no change to v2 as model of record, no change to MOD-24's frozen v5 or its adjudicated kill rule.
- No ruling on whether MOD-35 or v5 wins the Feb 28 read; that is the family decision point and is not before this pack.
- No new build, no spend, no order, no contact with any repo owner (the comb found none needed).
- No questions on other sports or on MOD-36 (the renumbered PRA lane).

## What I did not check

- The row's own artifacts: nhl-sog-v2-refinement/PREREG.md, BUILD-REPORT.md and outputs/gate_grade.json are not on git. Every number above is the registry row's text (or a later row quoting it), unverified against its source.
- The exact G1, G2, G4 preregistered rules, the ECE bin count, and whether "ECE" is the same function used by MOD-22 and MOD-35 (a git branch named beezy-ops/mod48-ece-function-fix exists; I did not read it or check whether it bears on SOG ECE values).
- The lab (RES-41, nhl-sog-borrow-lab/) files; read only from its registry row.
- MOD-35's PREREG, BUILD-REPORT, OUTCOME-GRADE-2026-12-11.md and the forward bank itself; read only from registry rows (MOD-35, OPS-191).
- RUL-20261207-live-models-consult.md and the Astra SOG rulings: not on git. check_framework.py: not on git; whether it credits this row for the comb after the comb branch lands is unproven.
- The comb's own claims about public repos: none were reproduced by me or by the comb worker.
- Whether anything changed on MOD-34 or MOD-35 after the registry-refresh base commit.
- I changed nothing in WORKSTREAMS.md and wrote no code; this file is the only change.
