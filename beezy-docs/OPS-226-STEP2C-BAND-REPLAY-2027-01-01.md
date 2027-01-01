# OPS-226 Step 2c: offline fair-value replay of the Dec 31 arrived-stale 15-45s band

Lane: Step 2c of Neon ruling RUL-20261231-s2-readback-restart.md (Q4), on the
evidence of OPS-226-STEP1-PLUMBING-AUDIT-2026-12-31.md. Offline and read-only
throughout: the live arm, T_fresh, and every production setting were untouched.
Window: Dec 31, 2026 20:00Z to Jan 1, 2027 01:00Z (the settling measurement's
slate). Arrival age = (ws_recv_ts - created_ts) + clock_offset_s, the
production-recorded fields Step 1 used.

## Bottom line

The band is real flow, not dead flow. It fails evaluation for the same reason
fresh flow fails (legs the witness tape does not cover: FV_MISSING), at the
same rate, and where its legs are covered it prices at the same rate as fresh
flow. The settling measurement's "0 of 32,534 passing fair value" was an
artifact, exactly as the ruling suspected: 32,464 of the 32,534 were never
evaluated at all. Had the 31,447 intake-shed band arrivals been evaluated at
arrival, the same night's rates say roughly 290 would have reached candidate
pricing (range 214-308) and roughly 224 would have passed fair value, band,
and margin with only the per-quote cap left to clear (range 143-236), against
the night's actual 86 candidates and 1 quote from all other flow combined.

But the capture is cap-bound, not freshness-bound, at the current canary.
Re-scored through the current production cap code (ceil2 bound), those ~224
quotable-track candidates convert to about 3 quotes under the $5 canary and
about 37 quotes under the $25 standing bound. A T_fresh amendment on its own
mostly manufactures per-quote-cap abstains, which is the Jan 2 gate's Branch B
canary-sizing-deadlock signature; the band's value unlocks at the $25 bound.
Quotes are not fills: no fill has ever been observed (the night's one quote
was deleted by the read-back guard), so no fill-rate conversion is claimed.

## 1. Why this is not a tape replay, and what replaced it

The brief asked for a sample of band arrivals re-run through the production
pricing path against the tape state at arrival. That replay is impossible on
the recorded data, for two independent reasons, both verified:

1. The witness tape for the window no longer exists. Tape retention (Luc's
   Dec 30, 2026 ruling) keeps the live file plus the newest roll per store.
   The surviving BestBook files begin after the window closes:
   live-sniper-signals roll at 2027-01-01T01:54:17Z, live-odds-measurement
   roll at 02:01:45Z, the two live files at 02:13:59Z and 02:16:15Z. Nothing
   covering 20:00Z-01:00Z survives in any store checked (live-odds-measurement,
   live-sniper-signals, bestbook-witness-rs live/shadow; the witness board
   base/delta and state cache are current-state only).
2. Shed RFQs' payloads were never recorded. An intake-shed RFQ leaves only a
   minimal funnel drop record (no legs, no target cost). Of the 32,534 band
   arrivals, exactly 70 have any full funnel record, and those exist only
   because the RFQ was re-delivered and processed later. There is no
   defensible sample of band payloads to replay.

Replacement design (a census, not a sample): every production verdict the arm
itself rendered that night at the relevant ages, plus a re-score of the
night's complete pricing-reached set through the current production cap code.
The at-arrival verdicts are true production verdicts, not reconstructions:
s2_runner.fast_screen calls the identical leg builder
(_build_leg_inputs_partial) and the identical decide_s2 as the main path, at
intake time, and records every definite abstain; anything it passes goes to
the main thread and is decided there. Dec 31 decisions were rendered under
the pre-Step-0 bound and the $5 canary, but the bound enters decide_s2 only
at the cap stage; fair-value, band, and margin verdicts are bound-independent,
and the cap stage is precisely what section 5 recomputes with current code.

Analysis ran against sqlite .backup snapshots of the live journal and funnel
(journal 2027-01-01T02:33Z, funnel 02:49Z), read-only; scripts retained in
~/workspace/beezy/step2c-state/ (legs_analysis.py, cap_rescore.py).

## 2. The band population

32,534 arrivals in the window at arrival age 15-45s (the settling
measurement's population; Step 1's 31,447 is the STALE_AT_INTAKE subset
below, the same number in both reports).

| Outcome | n |
|---|---|
| shed_stale, STALE_AT_INTAKE | 31,447 |
| shed_stale, RESTART_STRANDED_CLAIM | 941 |
| evicted_deleted | 76 |
| fast_abstained (evaluated at arrival) | 68 |
| decided (evaluated at arrival) | 2 |

By sub-band: 15-25s: 17,085 arrivals, all 70 at-arrival evaluations sit here;
25-35s: 9,424 arrivals, 0 evaluations; 35-45s: 6,025 arrivals, 0 evaluations.
Direct at-arrival evidence therefore covers the 15-25s sub-band; the 25-45s
estimate in section 6 is a transfer, supported by the flat age gradients in
sections 3 and 4.

## 3. At-arrival verdicts by arrival age (the night's evaluated flow)

All claims in the window that production evaluated at arrival (fast screen or
main path), joined to their recorded decisions. Pricing-reached = QUOTE +
S2_ABSTAIN_PER_QUOTE_CAP + S2_ABSTAIN_OUT_OF_BAND (the funnel ruling's
candidate definition). Quotable-track = QUOTE + PER_QUOTE_CAP (passed fair
value, band, and margin; only the cap stage remained).

| Arrival age | Evaluated | Pricing-reached | Quotable-track | FV_MISSING |
|---|---|---|---|---|
| 0-5s | 4,315 | 45 (1.04%) | 36 (0.83%) | 3,822 (88.6%) |
| 5-15s | 4,398 | 41 (0.93%) | 30 (0.68%) | 3,744 (85.1%) |
| 15-45s | 70 | 0 (0%) | 0 (0%) | 65 (92.9%) |

The band's 0/70 is statistically consistent with the fresh ~1% rate (0.69
expected; the 70 are all 15-25s arrivals). Nothing in the at-arrival record
shows an age effect between 0 and 25s: the pricing rate is flat while the
FV_MISSING share is flat, because both are set by tape leg coverage, not by
RFQ age.

Corroboration from the only 70 band RFQs with any recorded arrival-time tape
evaluation (funnel full records, re-delivery artifacts, non-random): leg
coverage was 0 for 65 of 70; of the 5 with full coverage, 4 priced in the
primary band on the funnel's hypothetical fair. When band legs are covered,
band RFQs price; they are usually not covered, exactly like fresh flow.

## 4. Decision-age gradient and the hour confounder

All 8,805 decisions recorded in the window, by the venue age at which the
decision was rendered (decision ts - created_ts + offset):

| Decision age | n | Pricing-reached | Quotable-track |
|---|---|---|---|
| 0-5s | 178 | 0 (0%) | 0 (0%) |
| 5-15s | 708 | 3 (0.42%) | 2 (0.28%) |
| 15-45s | 2,200 | 15 (0.68%) | 10 (0.45%) |
| 45-120s | 2,043 | 2 (0.10%) | 2 (0.10%) |
| 120-300s | 2,244 | 59 (2.63%) | 47 (2.09%) |
| 300s+ | 1,432 | 7 (0.49%) | 5 (0.35%) |

No cliff at 15s or 45s. The 120-300s spike is a wall-clock artifact, and the
hour cut is the one that matters: candidate flow is a final-hour phenomenon.
Pricing-reached among evaluated flow by arrival hour: 20:00Z 0/1,589;
21:00Z 0/1,537; 22:00Z 4/1,820 (0.22%); 23:00Z 1/2,612 (0.04%); 00:00Z
81/1,225 (6.6%, quotable-track 61/1,225 = 5.0%). All 86 pricing-reached
decisions are cross-game combos of the three late games (LAL@NOP, MIA@OKC,
NYK@PHX). Any honest counterfactual must be hour-matched (section 6).

ESPN gate: the 274 S2_ABSTAIN_ESPN_SNAPSHOT_STALE decisions were each
re-run through decide_s2 by the runner's own s2_espn_block_audit at the time;
would_quote was false for all 274 (235 FV_MISSING, 12 STALE_INPUT, 9
SAME_GAME, 8 LEG_BUILD_FAILED, 5 QUANTITY_OUT_OF_RANGE, 3 TIMING, 2
BOOK_COUNT). The snapshot gate blocked zero quotable flow that night, so the
counterfactual takes no ESPN adjustment.

## 5. The pricing-reached set and the cap re-score

The night's 86 pricing-reached decisions: 85 of 86 are pure game-leg combos;
1 carries a prop leg. Legs (209): direct_2book 195, lastknown_tape 8,
direct_1book_corroborated 5, midpoint_bracket 1. Fair NO: the QUOTE at
0.716; the 65 cap rows 0.612-0.898 (all inside the [0.603, 0.90] primary
band); the 20 out-of-band rows 0.554-0.603 (all just under the floor). All 86
are target-cost shape; target costs: QUOTE $1.00; cap rows $6-$350, median
$10; out-of-band rows $1-$202, median $10.

Re-scored with the current production code imported unmodified from the live
checkout (s2_risk.pre_quote_check / bound_contracts / worst_case at
per_quote_cap 5.00, the exact replace() main() applies for the canary, and
25.00 standing; ceil2 bound in both):

| Set | Passes cap at $5 | Passes cap at $25 |
|---|---|---|
| QUOTE (1) | 1 (WC $2.2529) | 1 |
| PER_QUOTE_CAP (65) | 0 | 10 |
| OUT_OF_BAND (20) | 1 (band-blocked anyway) | 15 (band-blocked anyway) |

Decision distribution of the 86 under current code: at $5, QUOTE 1 /
cap abstain 65 / band abstain 20. At $25, QUOTE 11 / cap abstain 55 / band
abstain 20. Under the corrected bound the cap wall is steeper than the one
the night actually hit: at the cap rows' prices (0.59-0.88), a $10 target
cost derives worst cases of $14.60-$56.97, so even the $25 bound refuses
most of the flow the old estimator would have sized under it.

## 6. Counterfactual: the full Dec 31 band, evaluated at arrival

Addressable population: the 31,447 STALE_AT_INTAKE band shed (the 941
restart-stranded claims are a restart artifact, not freshness flow; the 76
evicted and 70 evaluated are counted in the actuals already).

Pricing-reached candidates:
- Hour-matched (band arrivals per hour x that hour's evaluated pricing
  rate): 22:00Z 11,579 x 0.22% = ~25; 23:00Z 5,572 x 0.04% = ~2; 00:00Z
  3,950 x 6.6% = ~261; earlier hours ~0. Total ~288.
- Pooled at-arrival rate (86/8,783 = 0.98%): ~308.
- Decision-age 15-45s rate (0.68%): ~214.
- Estimate: ~290, range 214-308. The night's actual from all other flow: 86.

Quotable-track (pre-cap) candidates:
- Hour-matched: ~224 (00:00Z 3,950 x 5.0% = ~197; 22:00Z ~25; 23:00Z ~2).
- Pooled (66/8,783 = 0.75%): ~236. Floor (0.45%): ~143.
- Estimate: ~224, range 143-236. The remaining ~64 of the ~288 are
  out-of-band abstains.

Would-be decision distribution for the band under current production code
(applying the night's re-scored conversion, 1/66 quotable at $5 and 11/66
at $25; the band's recorded target-cost mix, median $10 on the 36 full
records, matches the evaluated flow's, which is what the conversion is
measured on):

| Scenario | Quotes | Cap abstains | Band abstains |
|---|---|---|---|
| $5 canary, ceil2 | ~3 (range 2-4) | ~221 | ~64 |
| $25 standing, ceil2 | ~37 (range 24-39) | ~187 | ~64 |

Caveats that bound these numbers: (a) the hour-matched transfer assumes band
arrivals in each hour resemble that hour's evaluated arrivals in game and
leg mix; band payloads are unrecorded, so this cannot be checked directly,
and it is the estimate's main assumption; (b) the 25-45s sub-band (15,449
arrivals) rests on the transfer alone, with no direct evaluations; (c)
venue survival is unrecorded for shed RFQs (0 of 32,534 carry a deleted_ts),
so the counterfactual assumes a quote posted seconds after arrival finds
the RFQ still open; a post against a closed RFQ returns 409 rfq_closed, the
Jan 2 gate's Branch B metric; (d) quotes are not fills, and no fill rate
exists to apply.

## 7. Input-staleness hazard

The witness inputs are minutes old for all flow, by market nature, and the
band's 15-45s adds nothing material to that:

- Newest book quote age per leg at evaluation: pricing-reached legs median
  193s (p90 392s), 24.9% over 300s; main-path decided legs median 246s,
  44.7% over 300s; band-evaluated legs median 407s, 73.4% over 300s.
- 49.8% of pricing-reached legs (and 99.7% of main-path decided legs) priced
  on a newest quote that predates the RFQ's own creation: RFQs ask for
  prices on markets that already exist, and pregame NBA books update on a
  minutes cadence.
- Production's own leg-staleness bound is 600s on the conservative source
  stamp (decide_s2, S2_ABSTAIN_STALE_INPUT). The band delay contributes at
  most 45s against a ~200-400s median witness age and a 600s bound.
  Evaluating band RFQs at arrival would not price off inputs stale in any
  sense production does not already accept for fresh flow.

The genuine hazard is pre-existing and age-independent: a quarter to a half
of legs price on witness quotes over 300s old, and lastknown_tape legs
(375 of 1,111 main-path decided legs; 8 of 209 pricing legs) price on the
last-known fallback rather than a current two-sided market. A T_fresh
amendment neither creates nor worsens this; it is a witness-cadence property
of the market, and it applies to the fresh flow the arm already prices.

Prop legs are a separate dead end: 21 of the 70 evaluated band RFQs carried
prop legs and all failed on missing fair value (exact-only serving match);
across all evaluated flow, prop-carrying RFQs were 21% and produced 1 of the
86 pricing rows. The band's capturable flow is game-leg flow. A T_fresh
change does not rescue prop flow; its blocker is serving coverage, not age.

## 8. Answer to the ruling's question

Real, priceable flow. The 15-45s arrived-stale band holds roughly 3.3x the
Dec 31 slate's entire realized candidate flow (~290 vs 86 pricing-reached;
~224 vs 66 quotable-track), concentrated in the final hour and in game-leg
combos of the late games, failing and passing at the same rates as fresh
flow for the same recorded reasons. It only looked dead because it was never
evaluated: 32,464 of 32,534 band arrivals received no evaluation of any
kind, and the settling measurement's fair-value denominator silently
included them.

What a T_fresh amendment would actually buy on a Dec 31-shaped slate,
under current production code: ~290 more candidates reaching pricing, of
which ~3 become quotes while the $5 canary stands and ~37 become quotes at
the $25 standing bound. The freshness bound is not the binding constraint
on quote count today; the canary cap is, and after the canary the $25 cap
still refuses ~83% of quotable-track candidates at the corrected bound
because the flow's target costs (median $10) derive worst cases above $25
at its prices (0.59-0.88). That interaction is the input this lane owed the
parent's Neon consult: T_fresh relief and the canary/bound question are
one decision, not two.
