# RFQ Interim Tape Read — 2026-11-25 (Wednesday night)

INTERIM READ ONLY. This is a preliminary look at the first ~90 minutes of production tape, taken at Luc's direction. It is NOT the spec's 72-hour decision read and carries NO GO / NO-GO verdict. Where interim numbers are placed next to the spec's GO bars, that is orientation only, clearly not a pass/fail.

Window covered: 2026-11-26 03:58:51Z to 05:29:16Z (Wed Nov 25, 9:58:51 PM to 11:29:16 PM CT), a Wednesday-night mix dominated by Thanksgiving-eve NFL prop flow. Snapshot: 337 chunks downloaded from gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production/2026-11-26/ at ~05:29Z; the recorder kept banking after the snapshot. Working files and the analysis script are in ~/workspace/beezy/rfq-interim-read-data-2026-11-25/.

## Headline findings

1. The tape is clean and the counts reconcile exactly. 6,436 observed RFQs split into 4,727 in-denominator + 1,478 preview-only + 139 excluded-series-only + 92 both = 6,436, with the materialized denominator flag consistent on every record. Zero parse errors, zero duplicate RFQ ids, zero orphan followups, chunk sequence 1–337 complete.
2. There are already 177 admitted fires in 90 minutes, all of them NFL player props, at a pooled ex-ante edge of +8.59¢ per contract (median +7.49¢, range +3.05 to +16.76¢, zero negative). For orientation only: that sits above the spec's +4.0¢ pooled GO bar and the +6.0¢ NFL bar, and the count already exceeds the 72-hour flow floor of 40 total fires. The bars are defined over 72 hours including an NFL Sunday; tonight is Thanksgiving-eve props quoted the night before the games, so none of that is a decision input yet.
3. The priced universe tonight is narrow by construction. The recorder's fair book is one banked feed (EVSweep NFL props). 92.1% of everything Kalshi users requested (5,925 of 6,436) could not be priced at all and was rejected unvalidated: NBA, NHL, college, tennis, soccer legs, and NFL game lines are all in the stream and none of them price against tonight's book. All of tonight's edge sits in one family.
4. Two definitions need pinning before the decision read, or its bars fail mechanically. First, staleness: the fair book rebuilds about every 15 minutes, so 82.5% of fires priced off a book older than the spec's 180-second limit, even though the Kalshi-side leg quotes are fresh (median age 0.6 seconds). Second, bounded fires: 111 of 177 admitted fires (62.7%) were quoted with 1 to 11 legs unpriced, and 62 of them carry 4 or more unpriced legs, past the 2–3 unpriced-leg population where the engine's own record grades bounded pricing.
5. The one soft warning: on the 8 admitted fires where the combo actually printed in the followup window with a usable price, NO changed hands 3.8¢ to 26.2¢ above our bid every time. At our quoted prices we would have filled none of them. That is n=8 and the prints may not be those RFQs' own executions, so it is a lean, not a finding. It points the same way as the fat edge: our bids sit well under where NO clears.

## 1. Population and reconciliation

- Chunks read: 337 (sequence 1–337, none missing). Records: 12,852 total = 6,436 RFQ + 6,415 followup + 1 run header. Parse errors: 0.
- Observed RFQs: 6,436. In-denominator: 4,727 (73.4%). Not in denominator: 1,709 = 1,478 preview-only + 139 excluded-series-only + 92 both. Reconciliation is exact; no mismatch.
- preview_10 total: 1,570 (24.4% of observed). Excluded-series total: 231 (222 KXNCAAFGAME + 9 KXNBA1Q).
- Fires (pricing engine would have quoted): 283 total. Admitted (fire and in-denominator): 177. The other 106 fires sit outside the denominator by the ratified rules, not by quality: 103 are exact-$10 previews and 3 carry an excluded-series leg. Their mean edge (+8.78¢) matches the admitted pool's.
- Fire rates: 4.40% of observed RFQs drew a quote; admitted fires are 3.74% of in-denominator RFQs and 2.75% of all observed.

## 2. Fires and ex-ante edge

Edge is computed with the spec's formula from the banked fields on each fire: ex_ante_edge_cents = (1 − p_yes_true) × 100 − no_bid × 100 − taker_fee_per_contract × 100. All 177 admitted fires carry all three fields; zero were uncomputable. Cross-check: the result is identical to the banked ev_per_contract minus the banked fee on every fire (max difference 0.0000¢), so the banked EV and the spec formula are the same number.

- Pooled admitted: mean +8.59¢, median +7.49¢, min +3.05¢, max +16.76¢, zero negative.
- By league: NFL is the only league priced. NBA, NHL, and everything else produced zero fires (see flow section). There is no non-NFL split to report tonight.
- By family: all 177 are NFL_PROP. Leg series across the fires: KXNFLTD 379 legs, KXNFLTDPROT 215, KXNFLPASSTDS 69, KXNFLRECYDS 64, KXNFLPASSTDSPROT 40, KXNFLREC 36, KXNFLRSHYDS 36, KXNFLRECYDSPROT 33, KXNFLPASSYDS 27, and a small tail. Touchdown and passing-TD props dominate.
- Games referenced: Thanksgiving Nov 26 (173 fires touch it), Fri Nov 27 (27), Sun Nov 29 (11), Mon Nov 30 (1); cross-date combos count once per date.
- Bounded split: bounded fires (111) mean +9.27¢; fully priced fires (66) mean +7.44¢. The headline edge leans on the bounded population.
- Orientation against the demo record: demo admitted fires averaged +12.67¢. Tonight's +8.59¢ is about 32% under demo, a shallower fall than the roughly 68% haircut the spec's GO bar was built on. Not a verdict; the Sunday slate and settlement are still ahead.

## 3. Flow shape

- Combos are 98.4% of observed flow; the 105 singles were all rejected (REJ_SINGLE_LEG_OFF, singles off by configuration).
- League mix of observed RFQs (combo labelled by its leg tickers): MIXED cross-category 2,404 (37.4%), NBA-only 1,857, NFL-only 1,795, NHL-only 50, NCAAF 65, and a long tail of about 380 across NCAAMB, ATP tennis, Liga MX, CS2, women's college basketball, MLS, and others.
- Leg-series volume (appearances across all combos): KXNBAGAME 6,266; KXNBAPTS 5,848; KXNFLGAME 4,385; KXNBAREB 2,289; KXNFLTD 1,837; KXNCAAFGAME 1,583; KXNBAAST 1,494; KXNFLPASSYDS 1,409. The typical request bundles NBA game lines and NBA props with NFL legs, which is exactly why so little of it prices against an NFL-props-only book.
- Rejection reasons: REJ_COMBO_LEG_UNVALIDATED 5,925 (92.1%); REJ_SINGLE_LEG_OFF 105; REJ_COMBO_NOT_LONGSHOT 86; REJ_SGP_SAME_PLAYER 37. Leg-level failure reasons: no_game_line 15,111; no_sport_index 6,306; no_game 3,498; unknown_series 3,427; sport_not_covered 3,022; no_rung 55; known_series_unpriced 14; no_player 2.
- preview_10 share: 24.4% of observed (NFL 598, MIXED 507, NBA 360, NCAAF 30, ATP 24, NHL 6, tail the rest).
- Creator concentration: 5,523 distinct creators. Top creator sent 116 RFQs (1.8% of observed); the top five together are 5.9%. The highest rolling 10-minute count for any creator was 26, against a spam threshold of 60 sustained across two windows. No creator reached 30 in any window; zero creators flagged. The spam rule was never approached.
- Time of day (CT): RFQs 4,264 in the 22:00 hour and 2,064 in the 23:00 hour (the 21:00 bucket holds only the first 69 seconds, 108). Fires: 124 and 51. Peak-hour share of admitted fires is 70.1%, which is mechanical in a 90-minute window and carries no concentration signal yet.

## 4. Competitiveness and staleness (spec measures, interim)

- Competitiveness: 688 of 6,415 followups carry trade prints. Only 9 admitted fires had any print in their followup window, and 8 of those had a usable NO price. In all 8, the print's NO price was above our NO bid, by +3.8¢ to +26.2¢ (examples: bid 0.75 vs print 0.9946; bid 0.77 vs 0.968; bid 0.91 vs ten prints at 0.969). Competitive rate on this tiny sample: 0 of 8. Treat as a lean only: prints land on the combo's traded ticker in the seconds after the RFQ and may not be that RFQ's execution. The spec already names live fill rate as the read-only blind spot; the interim tape leans toward our quotes being too passive to fill, it does not prove it.
- Staleness: Kalshi single-leg quotes captured at intake are fresh (median age 0.6 seconds across 941 fire legs). The fair-value book is the constraint: fv_updated_ts clusters show rebuilds at roughly 15-minute intervals (03:46, 04:01, 04:14–16, 04:31, 04:46, 05:13–14 UTC), including one gap of about 27 minutes. Leg age_sec at fire time (book age): median worst-leg age 455 seconds; 146 of 177 fires (82.5%) priced off a book older than 180 seconds; worst 931 seconds. If the decision read scores staleness as book age, it fails mechanically. The tape cannot separate book-build age from the age of the lines inside the build; the definition, or the build cadence, has to be settled before Friday.

## 5. Data quality

Nothing found that poisons the 72-hour read. Three watch items, none of them tape corruption:

- Clean, verified: 0 parse errors; chunk sequence complete; 0 duplicate RFQ ids; 0 orphan followups; the only RFQs without a followup (21) sit in the snapshot's last 120 seconds, the expected tail effect; the materialized in_denominator flag matches its definition on all 6,436 records; no assumed legs anywhere (all 941 fire legs are pricing_source "book" with a live Kalshi quote attached).
- Watch 1: 52 of the 4,366 entries inside followup trades arrays are in-band error objects ({"error": ...}) from the trade fetch, not trades. Any consumer must skip non-trade entries; this analysis did.
- Watch 2: size fields are sparse on this flow, by payload design. target_cost_dollars is absent on 2,910 observed RFQs (45%, the contract-sized class) and on 49 admitted fires; contracts_fp is absent on 61 admitted fires and exactly 0.00 on 67 more. Harmless in record mode; the decision read should not lean on per-fire size without handling it.
- Watch 3: the two definition gaps in section 4 (staleness measure, bounded-fire standing) plus one config question: the pricer code comments cite a bounded-pricing cap of 3 unpriced legs (Argon Candidate 1), while tonight's tape carries bounded fires with up to 11. Whether the deployed configuration intentionally raised the cap is not knowable from the tape.

## 6. Settlement status

- The tape chunks carry a canonical settle_key on every fire leg (283 distinct across the 177 fires) but no settlement outcome fields; outcomes land through the finalize/settlement path, not the tape.
- Split: settled 0, pending 177. Every admitted fire references games on or after Thanksgiving Day, Nov 26; the earliest slate had not kicked off when the snapshot was taken. Nothing is gradeable yet. The first settlements land after the Thanksgiving games go final on Thursday evening CT, and the Z_cal / realized-edge measures stay empty until then.

## What this read does not say

It does not say GO or NO-GO. The decision read needs the full 72 hours with the Sunday slate, settlement parity on the Thanksgiving and weekend fires, and the two definition calls above made in advance. What tonight establishes is narrower and real: the recorder banks a clean, reconciling tape; live flow is far heavier than the demo's daily average; the engine finds positive ex-ante edge in the one family it can price; and the open risks are quote passivity and definition gaps, not data integrity.
