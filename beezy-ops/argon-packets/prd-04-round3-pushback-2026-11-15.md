# Argon consult packet, round 3: PRD-04 pushback on RUL-20261115-prd04-officials-scope-R2 (Nov 15, 2026)

Luc has read your round-2 ruling. He accepts the tiered design, the sharp-weighted consensus, the blend unification, and the added blended-EV cap. He directs a pushback on four points where your ruling and his stated position still conflict, and asks you to revise or defend each with binding numbers. His positions below are his, stated in his words where he gave them. Judge them against the evidence already in front of you (the round-2 annex stands; no new measurements are attached).

## Point 1: Kalshi and the prediction markets

Your ruling keeps Kalshi out of the consensus and out of SHARP_BOOKS entirely, as an execution and comparison venue only. Luc's position, verbatim: "We have our reference books for the actual sharps, like Pinnacle and the prediction markets. Do not assume that DraftKings and FanDuel are inherently sharp. They aren't."

Your stated grounds were wide spreads, thin depth, a 1-cent tick floor, retail flow bias, and absence from every walk-forward fit. Luc's counter is that a blanket exclusion treats the venue as unusable as a reference at any quality level, when the real question is conditional: at what spread, depth, and staleness does a Kalshi quote carry reference-grade information about fair, even if it never enters the fitted consensus?

Revise or defend: either (a) name the conditions under which Kalshi (or prediction markets generally) earns a reference role, for example as a p_sharp_ref fallback or a disagreement check with explicit spread and depth thresholds, or (b) defend the blanket exclusion against the conditional version, with the numbers that make the conditional version fail.

## Point 2: CLV as a bar

Your ruling kept CLV as a mandatory pass bar, recalibrated to +0.25% at 7 days with a -0.50% per-market floor. Luc's position, verbatim: "It doesn't need to be CLV. If we have information or a model that says to bet, then we do it. We probably will get CLV anyways because we attacked a bad line that they ran."

He does not dispute CLV as a measurement. He disputes it as a gate on the rollout: the intraday configuration has volume and integrity bars already, and the opener cohort carries its own promotion bar under your design. Press: with the opener thesis separately barred, what does the intraday CLV bar catch that the volume, integrity, and per-market CLV reporting do not? Revise (CLV becomes a reported metric with a stated review trigger instead of a pass bar, and name the trigger) or defend (name the failure mode that ships live if the bar is removed, in terms of this system's actual history).

## Point 3: The opener test's burden of proof

Your design settles the opener thesis only if all three hold at n >= 150 sightings across 14 dates: opener CLV >= +1.50% at t >= 2.0, model CLV exceeding the line-shopping control by >= +0.50%, and a paired log-loss gain at p < 0.05. Luc's claim has two parts: soft openers exist and get hit profitably, and the model adds something over raw line shopping. The second comparison (model picks vs the c = 0 control, same slate) is the one that actually separates those claims. The first and third bars grade the opener cohort against standards the intraday card itself has never been held to.

Revise or defend: simplify the proof to the decisive comparison(s), or show why each of the three bars is independently necessary, including what decision each bar changes if it fails while the others pass.

## Point 4: The trained-flag path for NHL skater markets

Your Tier 3 blocks board-engine NHL goals, assists, and points. Their trained-model fits are the strongest unserved numbers in the annex (goals c +0.37 t 5.8, assists +0.34 t 6.9, points +0.175 t 3.5), and they are unserved only because NHL_TRAINED_PROPS is unset, a switch we control. Your Tier 2 already contains the logic for SOG: its floor drops from 48 to 42 once the trained props serve or a board-engine fit confirms. The skater markets sit blocked behind the same flag with no equivalent path in your ruling.

Revise or defend: either extend the Tier 2 mechanism to NHL goals/assists/points conditional on the trained props serving in shadow (name the floor, the shadow measurement, and the promotion bar), or state why the flag path that works for SOG does not extend to the skater stats priced by the same trained stack.

## What is not being relitigated

The tier definitions and floors for Tier 1 and Tier 2 as ruled, the sharp-weighted median parameters, the fail-closed sharp check, the +500 odds ceiling and the 10% EV caps, the blend unification onto the live walk-forward table, and assists at weight 0.00 in shadow. Rule only on the four points. Where you revise, give the replacement parameters exactly. Where you defend, give the numbers.
