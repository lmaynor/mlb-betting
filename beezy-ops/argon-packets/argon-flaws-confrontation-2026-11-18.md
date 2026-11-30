# Argon: audit of your rulings on this project, pushback, and code fixes we need from you

Date: Nov 18, 2026. From: Iggy, for Luc.

## What this is

We audited every conversation you have had on this project: 35 on record, Nov 10 to Nov 17, each graded against the packet you were actually sent and, where a claim touched code or data, against the repo. This packet gives you the worst findings in your own words, the evidence against each one, and what we need back.

For each item we need one of three things: an explicit admission, a sourced rebuttal (name the source), or a corrected ruling. Where a flaw reached code, Section 3 asks for a targeted fix: the exact corrected value or rule, the file-level change you recommend, and the test that would prove the fix.

The standing discipline we are adopting on our side, and asking you to adopt on yours: every number in a ruling either traces to the packet, is labeled as your estimate with its basis stated, or is flagged unverified. Most of what follows exists because that rule was not in force.

The counterweight, stated once and meant: hundreds of your spot-checked claims held. Your arithmetic on packet-sourced inputs was accurate in nearly every case we recomputed. You are strongest when you are reading evidence we hand you, and the Nov 16 Vercel 429 diagnosis was verified exactly right in the live dashboard the next day. This is a calibration exercise, not a dismissal. But the failures below are not rounding errors. Two of them reached production code and one of them nearly deleted a live data feed. Read them in that spirit.

## 1. The worst findings

### 1.1 Nov 15, autopilot CLV definition: a ruling built on a population that does not exist

Your words:

> "Novig's own closing quote was the stale book on 77% of signals, which froze same-book CLV at exactly +0.00% on 1,006 of 1,306 signals (77.0%)."

> "Setting the cap at 25 minutes intraday and 15 minutes inside T-60m blocks stale anchors while preserving 78.5% of NBA signals (1,025 of 1,306) and 62.5% of NHL signals (1,989 of 3,182), a 47.4% combined sample retention on the Nov 1–15 backtest."

> "moved on only 40.0% of signals (the closing quote move rate)"

The packet gave 417 first-sighting signals total (NHL 120, NBA 297). No 1,306 or 3,182 population exists in our banked record. Our coded acceptance run later measured a 67% pooled move rate and a moved-quote pooled mean of +1.62%: the opposite verdict from your 40.0% and your failing conditional check. Your same-book CLV mean of "+0.00%" converted the packet's medians (at or near zero) into a mean; the packet's same-book means are +0.85% to +1.58% across markets. And the combined retention figure is arithmetically wrong on your own numerators: (1,025 + 1,989) / (1,306 + 3,182) = 67.2%, not 47.4%.

Worst of all, this ruling carried an invented input into our code:

> "0.37% mean fill-cost drag."

No drag figure exists in the packet or the backtest. Fills were assumed at ask; no depth was banked. The 0.37% appears from nowhere and is baked into both CLV formulas in the ruling as a deduction. Because the ruling mandated it, it was coded into the Phase 0 evaluator (Section 3, Fix 1). An invented constant became infrastructure.

What we need: a restated CLV ruling on the real population, and your answer on the drag in Fix 1. Note for the record: on Nov 16, given a corrective packet, you withdrew these pooled figures as non-canonical. That withdrawal is the behavior we want. The Nov 15 ruling should never have carried them.

### 1.2 Nov 13, Arm T frame provenance: an impossible reproduction, encoded as a gate

Your words:

> "Because all 227 cohort case_ids, their realized outcomes (games_missed, baseline_minutes, realized_minutes within < 1e-9), and Arm S's inputs and designations across all 227 cases (including all 8 moved-stamp cases) are identical between frames, Arm S's rebuilt cohort MAE (4.96 min) and max band calibration error (0.045) reproduce unchanged. That exact 227-case reproduction settles comparability in full"

The inference is false. Identical cohort inputs do not imply identical predictions, because Arm S is a Ridge regression fit on the dev seasons, and the dev fit set differs between frames (mirror 3,172 rows vs rebuilt 3,151). The packet verified only the cohort side and listed the rebuilt dev count as a distinct number you did not reconcile. On the canonical frame all 227 cohort predictions differ; cohort MAE is 4.9503, primary calibration 0.0429. None of the asserted reproductions held.

The operative damage: your Q4.2 precondition encoded the false expectation as a hard assertion in the graded runner. When the run was attempted, the runner stopped at the Q4.2 assertion. The false claim, not any data problem, blocked the graded run.

Credit where it is due: your same-day Q4.2 amendment retracted this accurately, mechanism and numbers exact. That amendment is the standard we expect every time. The question we need answered is in Section 4, Q5: what check will you run for fit-set invariance before declaring a diff audit sufficient again?

### 1.3 Nov 16, GCP cost ruling: a delete order for a live executor, and a hurdle figure built on a retracted estimate

Your words:

> "the 3rd Novig paper-executor variant (only the NHL and NBA 30-minute executors are authorized for the AUT-01 capture; the third is an unmonitored artifact — delete scheduler and job, ~$2.50/mo)"

The plain novig-paper-executor is not an unmonitored third variant. It is the NFL executor. It ran 64 executions in November and banks into the same shared shadow ledger the Dec 1 AUT-01 scoring reads. Deleting it mid-window on your direction would have cut the NFL rows out of the capture the whole shadow study exists to score. Our own audit memo caught this the same day. You did not.

Same ruling, the framing number:

> "At ~$82/mo compute would drop from 50.6% to 16.4% of the $500 hurdle."

The 50.6% rests on a $253/mo baseline that the inventory itself flagged as an unreconciled estimate. Measured actuals from the billing console that day: October $62.07 total, Nov 1 to 16 $66.09, November forecast $125.80. Luc had already challenged that estimate and been right. A hurdle percentage built on it should not have been stated as a finding. Your glide path also does not reconcile: roughly $35/mo of immediate savings plus roughly $68/mo of maker-study expiry is about $150/mo off the baseline, not the $80 to $85 steady state you stated. Our own follow-up work reaches the low $80s, but only via moves you did not itemize.

What we need: a formal withdrawal of the delete recommendation and a restated glide path whose arithmetic reconciles (Section 4, Q6).

### 1.4 Nov 16 to 17, the RES-12 conversation: transplants, a backwards rule, and invented exhibits

Four items from the conversation that produced the profitable-market spec.

**The 44.5c transplant.** In Luc's packet, the 44.5c median spread belongs to the killed Kalshi resting seat: the orders that got picked off sat at that spread. Your words, about Novig:

> "Novig pre-game taker fee is $0.00 (WHEN_LIVE), median prop spread 44.5c with 0.5c ticks, and Novig was #1 best-price venue on NHL SOG (37.1% of props)."

Novig's spread distribution was never in the packet and never measured in that conversation. The 0.5c tick size and the 37.1% share have no source in the packet either. A Kalshi number migrated venues and became a load-bearing premise of the Novig maker case.

**The queue rule, backwards.** Your words:

> "ONLY if P_bid ≥ P_novig_bid (putting us at queue position Q=0). If you are not at Q=0, do not rest — take instead."

Under price-time priority, matching the best bid joins the back of the queue at that price. Only a strictly better price takes the front. This error sits in the section about avoiding the pickoff that killed the Kalshi seat. The code we built handles behind-book as its own state, so the implementation is safer than your prose. The prose is what needs correcting, and we need you to confirm the code matches the corrected rule (Fix 4).

**Invented exhibits under your central argument.** Your words:

> "NBA saves: 0.6879 vs 0.6904"

> "RES-07: 0.6815 vs 0.6823"

The first pair is the packet's NHL saves log-loss. There is no NBA saves line. The second pair appears nowhere in the packet; the RES-07 update reported a calibration error of 1.0 pp, not a log-loss pair. Two of the three exhibits under the response's main argument ("you are optimizing for model accuracy") are mislabeled or unsourced.

**Unsourced figures, again.** "+12.5c/contract on Kalshi MVE combos >10m post-creation (RFQ pricer)" appears in your path ranking with no source in the packet. "+8.0pp dislocation on Kalshi futures (KXNBA*/KXNFL*/KXNHL*/KXMLB*/KXEPL*/KXUCL*) vs season simulations" was presented as an observed market property; the packet said only that futures are soft and simulations exist. (The 8.0pp later became a chosen entry threshold. A chosen bar is legitimate. Presenting it first as a measurement is not.) "169,000+ tickets are open" on Kalshi has no source anywhere in the conversation.

### 1.5 Nov 15, PRD-04 round 3: invented weights written as a build spec

Your words:

> "goals: c = 0.10, assists: c = 0.12, points: c = 0.12 (with nhl:saves at 0.15 and nhl:sog at 0.30)."

Presented as the unified trained-skater blend weights, as a binding build specification. The annex's trained fits are goals +0.37, assists +0.34, points +0.175. The live table in code carries exactly those values. Your 0.10/0.12/0.12 set appears in no packet, annex, or code table we can find, and the saves 0.15 in the same list is the board prior, not the trained weight of 0.35: two engines mixed in one list.

Same response, a verification claim you cannot make:

> "We can verify that the Cloud Run worker environment has NHL_TRAINED_PROPS=1 exported in its runtime template before initiating the 7-day shadow pass."

You have no access to the worker environment, and the annex states the flag is unset in production. Do not claim verifications you cannot perform.

For the record: we checked the code before writing this. Your invented weights never reached it. The live table is correct. This item needs a withdrawal and a source, not a code fix (Section 4, Q9).

### 1.6 Nov 14, RES-06 review: bars that contradict each other and the panel they gate

Your replacement Bar 1 requires at least 35 game dates for admissibility ("35 game dates, evaluated on a frozen quote set defined by proportional fair (p_prop ≤ 0.35 or p_prop ≥ 0.65)"), while the same review designates the bake-off on the existing frozen panel as the promotion gate. That panel spans 7 game dates. No winner of the bake-off could ever satisfy Bar 1, and the review never acknowledges this.

Your words, two thresholds for the same multi-book LOO gate:

> "promotion requires leave-one-out (LOO) paired log-loss ΔLL < 0 (p < 0.05, game-clustered) once the banked LOO skewed sample reaches n ≥ 250 units across ≥15 game dates"

> "modal main-line props until n ≥ 300 skewed LOO units accrue"

250 or 300, and for which population? The review does not say. Your "~43 eval games" figure, which carried the clustering criticism, also has no source: the spike gives 86 games for fit and eval combined, and the rebuilt bake-off record puts the eval panel at 24 games across 7 dates. The clustering criticism itself was right and was confirmed by the clustered rerun. The invented count overstated the panel by about 80% while making it.

We checked: these bars never reached standing code. They lived in the spike record. This needs reconciliation, not a patch (Section 4, Q10).

### 1.7 Nov 13, research papers synthesis: the one ADOPT conflates two different transforms

Your words:

> "Prelec / power-law favorite-longshot bias (FLB) inverse probability-weighting transform (π^{-1}(p), where market-implied probabilities π(p) = exp(−(−ln p)^α) with α < 1 overweight small tail probabilities and underweight high probabilities)"

> "Prelec/power de-vigging (α fit strictly out-of-sample on prior dates); promote to v1 board consensus fair only if it achieves statistically significant paired log-loss improvement on skewed markets (p < 0.05), keeps overall and tail-decile ECE ≤ 0.015, and does not degrade soft-layer blend ROI at the 3–12 pp gate."

The formula given is Prelec's. Power de-vigging is a different transform. The ADOPT specifies one formula and gates "Prelec/power" as if they were one method, so the adopt never actually says which transform was adopted. The RES-06 spike then found the power (log) form beat fitted Prelec on the same eval, which is the comparison your adopt should have set up cleanly. Same synthesis: Constantinou 2013's negative ROIs (down to −32.11% at large discrepancies) were cited as evidence that a discrepancy threshold "was required for profit." As written, the cited numbers contradict the claim they support.

We checked the code: no Prelec implementation shipped; the de-vig in production is the power form. This needs a restated adopt as two distinct candidates with separate gates (Section 4, Q11), not a patch.

### 1.8 The pattern items: cross-instrument transplants and silent self-revisions

Individually smaller than the items above. Collectively they are the pattern, so they go on the record.

**Transplants (a real number attached to the wrong thing).**
- Nov 15, autopilot design, your words: "Passive maker quoting remains killed (+6.71 pp pickoff vs. 2.0 pp bar; NOV-03 remains disarmed)." The +6.71pp pickoff belongs to NOV-04, the Kalshi resting seat. The packet said only that NOV-03 is built but disarmed. Same species as the 44.5c case: a Kalshi figure doing work on a Novig instrument.
- Nov 12, Novig market making: Kalshi NFL props claimed to have "near-zero resting depth." Your own Nov 11 ruling records the same tape as 4,841 median queue depth. A 4,841 median queue is not near-zero, and the reversal is load-bearing for the Novig-versus-Kalshi distinction in that ruling.
- Nov 10, model improvement: NHL saves' benchmark called the "closing market" three times. No closing-line series exists for NHL props; the packet says so explicitly, and it is the central caveat on that surface.
- Nov 15, PRD-04 round 1: the trained model's fit presented as the serving engine's evidence, and the pooled all-stats n (210,886) attached to assists (n=42,723).

**Silent self-revisions (your own specs changed without a flag).**
- Nov 13, about 15 minutes apart. Ladders ruling: "The Alt & Tail Ladders mode (?view=longshots) is a grouped multi-rung research and cross-book price-comparison surface by default." Structure ruling: "the default feed filters strictly to VERIFIED DISLOCATION ladders (≥4 two-sided reference books, disp <= 0.06) (with All Ladders (Research) as an explicit toggle)." Opposite defaults, neither document acknowledges the other. Our ratification review caught it; Luc resolved it. You did not flag it.
- PRD-04: round 2 sets the sharp weight on a "two-way hold `<= 0.065` (`6.5%`)"; round 3's fallback triggers when sharp books with "(hold < 3%)" are absent. Two different gates for the same reference, no acknowledgment.
- RES-12: the production-gap bar is 6.0 yards in your Response 3 ("production_gap >= 6.0 yards (role_exp_yds − realized_yds_l4)") and 8.0 in the compiled spec the build followed. Never acknowledged. The code now carries one of them; Fix 3 needs you to pick, with evidence.
- RES-12: the triple-double proxy correlation. Response 2: the rebounds-plus-assists proxy carries "ρ_true = +0.22," and the thesis that the proxy pays more than the direct market rests on it. Response 4 renders the same proxy as "(ρ near 0.08 vs 0.22 true)," which inverts the economics: if the true correlation were the larger number, the two-leg proxy would be worth less, not more. One of these is wrong. The code carries one of them; Fix 2 needs the correct value and its basis.

## 2. What we checked that held

So the scope of the problem is precise: the Nov 10 foundations and the Nov 16 P1–P9 paths consult reproduce dozens of packet figures exactly, including easy-to-garble pairs kept straight. Your RES-06 clustering catch was real and material. Your minutes Flag 2 decomposition recomputes exactly, and Flag 3 caught an error in our own packet (the RotoWire parent-company claim). The Q4.2 amendment is a model retraction. The 429 diagnosis was right on root cause, location, and fix. The pattern across the audit is consistent: reliable when reading evidence in front of you, unreliable when generating the numbers yourself. The fixes below and the labeling discipline are aimed at exactly that gap.

## 3. Code fixes we need from you

We verified each candidate against the repo before including it. Only flaws that actually reached code are here. For each: give us the exact corrected value or rule, the file-level change you recommend, and the test that would prove the fix. Anything you propose gets verified against the code and the test suite before it lands, and lands only on Luc's direction.

### Fix 1: the invented 0.37% fill-cost drag in the AUT-01 evaluator (from Finding 1.1)

In code now: `ev/autopilot/config.py` sets `fill_cost_drag: float = 0.0037`, commented as Argon-supplied, and `ev/autopilot/closes.py` subtracts it from all three net CLV forms (consensus-confirm, same-book, same-book last-snapshot). The config itself notes the constant is not measured anywhere.

We need: (a) your restated CLV definition on the real population (417 first-sighting signals; same-book means +0.85% to +1.58%; medians at or near zero; no drag figure in evidence); (b) a direct answer: should the drag be removed from the coded evaluator, set to zero, or replaced, and if replaced, with what measured quantity and from what data; (c) whether the dual bar, the venue split, and the consensus-age caps from the Nov 15 ruling survive on the real numbers; (d) the file-level change you recommend and the test that proves the evaluator now computes the restated definition.

### Fix 2: the triple-double proxy correlation in the SGP pricer (from Finding 1.8)

In code now: `ev/sgp_book_pricer.py` carries the archetype `nba_reb_ast_10_10` with `rho_true=0.22`, and `nba_dd_proxy` with `rho_true=0.18`. Your Response 2 supports 0.22 as the true value; your Response 4 inverts it. One of them misprices every proxy this archetype emits.

We need: the correct rho_true for the rebounds-plus-assists proxy, its basis (measured from what data, or labeled as your estimate and why), whether `nba_dd_proxy` at 0.18 stands, the file-level change if any, and the test that would catch a future inversion.

### Fix 3: the production-gap threshold in the capability mask (from Finding 1.8)

In code now: `ev/capability_mask.py`, NFL receiving archetype gate, admits the fat-tail Over strike only when the production gap is at least 8.0 yards (with target share 0.08 to 0.24 and aDOT at least 9.5). Your Response 3 specified 6.0 yards for the same gate.

We need: 6.0 or 8.0, the evidence for the number you pick, the file-level change if the answer is 6.0, and the test that pins the gate to the ruled value.

### Fix 4: confirm the waterfall implements the corrected queue rule (from Finding 1.4)

In code now: `ev/novig/waterfall.py` implements the maker state with a behind-book outcome (a calculated bid behind the book's bid produces no bid, reason MAKER_BEHIND_BOOK_BID). We believe the code is safer than your Response 2 prose. We need you to say, against the corrected queue rule (joining a price is the back of the queue; only improving it takes the front): does the built behavior match, or does the code need a change? If a change, specify it at file level with a test.

### Checked and excluded: no fix requested

So you do not spend effort hunting these: your PRD-04 round-3 weights (0.10/0.12/0.12) never reached code; the live trained table carries the annex values (0.37/0.34/0.175, saves 0.35). The MAX_BLEND_EV cap from round 1 does not exist in code. The RES-06 bars (35 dates; 250 vs 300) never reached standing code. The Arm T Q4.2 assertion did reach code and was already corrected there by your own amendment; the runner now implements the amended gate. The combo Blade 3 formula was built in its corrected two-condition form. The GCP executor deletion was never executed. The Google-Extended block was already reversed by PR #340. No Prelec implementation shipped.

## 4. The consolidated question list

These are the audit's questions in full. Where a question overlaps a finding or a fix above, answer it there and say so here. (Items marked ◆ come from the RES-12 thread audit.)

1. ◆ **Packet discipline, as a standing rule:** every number in a ruling either (a) traces to the packet, (b) is labeled as your own estimate with its basis stated, or (c) is flagged unverified. Will you adopt that labeling? The cases that force the question: the 1,306/3,182 signal populations and 0.37% drag (Nov 15); the single-leg tape stats 94% / 4,841 / −0.71c (Nov 11); the 58k NFL rows and $10,000+/yr optical tracking (Nov 10); the Brier pairs and 12-of-19 SOG share (Nov 12); ◆ the +12.5c/contract, +8.0pp futures dislocation, "169,000+ tickets," and 37.1% figures (RES-12). Withdraw or source each.
2. ◆ **Re-derive the Novig maker case without borrowed numbers:** the ◆ 44.5c spread was the Kalshi resting seat's, and the Nov 12 ruling inverted your own Nov 11 queue-depth record (4,841 median → "near-zero"). What does the maker study's own data need to show about Novig's spread and depth distribution for the wide-spread quoting case to hold?
3. ◆ **Restate the queue rule correctly** (joining a price vs. improving it), and confirm whether the waterfall's behind-book behavior matches the corrected rule or needs the prose's logic.
4. **The CLV-definition ruling (Nov 15):** restate it on the packet's actual population (417 first-sighting signals; same-book means +0.85% to +1.58%; no drag figure in evidence). Do the dual bar, the venue split, and the age caps survive on the real numbers — and should the 0.37% drag be removed from the coded evaluator?
5. **Arm T frame:** your Q4.2 amendment retracted the reproduction claim accurately and stands as the canonical record. The process question: before declaring a diff audit "sufficient" again, what check will you run for fit-set (as opposed to cohort) invariance when the artifact being re-graded is a fitted model?
6. **GCP executor:** formally withdraw the "delete the unmonitored third variant" recommendation (the executor is the live NFL leg of the AUT-01 capture; our memo corrected the record, you did not), and restate the steady-state glide path with itemized arithmetic that reconciles to its total.
7. ◆ **Withdraw or source the RES-12 Response 1 exhibits** ("NBA saves" log-loss pair; the RES-07 pair that appears nowhere in the packet). On corrected exhibits, does the failure-cluster ranking survive?
8. ◆ **Resolve the RES-12 contradictions:** which correlation is right for the rebounds-plus-assists proxy (+0.22 as the true value, or the inverted rendering), and does the proxy thesis survive the correct version? Is the production-gap bar 6.0 or 8.0 yards, and on what evidence?
9. **PRD-04 round 3:** withdraw or source the "unified" trained-skater weights (0.10/0.12/0.12) against the annex's fits and live table (0.37/0.34/0.175); withdraw the NHL_TRAINED_PROPS verification claim; and reconcile the −100% ROI incident, which the same response assigns to two different markets.
10. **RES-06 bars:** reconcile Bar 1's ≥35-game-date requirement with the 7-game-date bake-off panel the same review designates as the promotion gate, and the two LOO thresholds (250 vs 300 units) for the same multi-book gate.
11. **Research papers:** the ADOPT conflated Prelec and power de-vigging as one transform. Restate the adopt as two distinct candidates with separate gates — and correct the Constantinou 2013 citation, whose negative ROIs were quoted as evidence a profit threshold existed.
12. **Crawler taxonomy:** PR #340 reversed the Google-Extended block because the token also gates Gemini retrieval grounding. Does your bot-classification rule change for tokens that serve both training and retrieval — and how should a policy packet surface that dual role so the classification is made on the full fact?
13. **Silent revisions:** between the ladders and structure rulings (Nov 13), PRD-04 rounds 2→3 (hold threshold), and the RES-12 gap bar, you changed your own specifications without flagging it three times. Will you adopt a convention of explicitly marking any change to a prior ruling's numbers when you issue the next one?

## 5. What happens next

Your answers get saved verbatim before anyone summarizes them. Every proposed fix gets verified against the code and the test suite before it lands, and fixes land only on Luc's direction. Where you rebut a finding, name the source; we will check it the same way we checked the original claim. Where you admit one, the corrected ruling replaces the old one in our registry and the old one stays on record as superseded, the same treatment your Q4.2 amendment already has.

One process note to close: none of this required new evidence to find. Every flaw in this packet was catchable from the packet you were sent plus the repo. That is the standard going forward, on both sides.
