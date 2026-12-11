# Tape Join Results — Why 1,900+ Quotes Got Zero Fills (Nov 29, 2026)

## Headline verdict

The combos do trade, just not with us. On the combos our pricing admits, executions print at NO prices a median of about 14 cents above the price our fair value supports (about 10 cents above the thin price we actually submit), and that holds in every cut of the data. Under the RUL-20261129 bands this is the "outpriced beyond a cheap fix" outcome, not dead flow and not a visibility problem: the flow is alive, and it clears far above our bid, worst of all on the many-leg longshots where the combo market prices NO near 99 cents against a leg-implied fair near 85 cents.

One honesty note up front: the direct join on our own submitted quotes could not be run, because neither log kept enough of the evidence (details in section 4). The numbers below come from the strongest join the data honestly supports, a same-pricer proxy sample, labeled as such wherever it matters.

## 1. What the tape can and cannot prove about our own quotes

The plan was to take each RFQ we quoted, find it in the recorder tape, and check whether that combo executed afterward and at what price. Two coverage failures killed that plan:

- The banked decision log holds only 103 of our quotes. The GCS copy under `Kalshi/rfq_fill_test/decisions` contains three slices (Nov 27 23:48 to Nov 28 06:10 UTC with 92 quotes, and Nov 29 01:25 to 01:53 UTC with 11 quotes), roughly 5% of the ~1,900+ quotes on the host log. The local copy is older still and predates the price fields. All 103 banked quotes do carry our submitted price, tier, and release record, and they are the freshest read-only source available.
- The recorder tape contains only 1 of those 103 RFQs. The recorder's intake dropped the other 102 before recording (its own counters for those minutes show queue-full drops dominating, e.g. at Nov 29 01:25 UTC roughly 60 drops against 10 to 31 processed per 15-second chunk). With no tape record there is no leg identity and no follow-up for those RFQs, so no RFQ-level join exists for them. The one matched quote (Tier A, Nov 29 01:25 UTC, our NO at 70c) had no follow-up attached and its combo never appears with a captured trade, which by itself proves nothing either way.

So the direct answer is: the tape schema supports RFQ-level execution attribution in principle (follow-up records are keyed by rfq_id and carry trade prices), but the recorded data does not cover our quotes. What it does support, and what the rest of this memo reports, is a combo-market-level join on the recorder's own admitted-fire RFQs: the same admission filter and the same pricer family the fill test runs, with the recorder's bar NO price standing where our fair-minus-edge price stands.

## 2. The proxy join: method in one paragraph

For every tape record where the recorder's pricer admitted the RFQ as a fire (disposition ADMITTED_FIRE, bar NO price above zero), I resolved the combo's traded market ticker(s) from the legs, using tickers learned from follow-up trade records with the identical leg set. A fire counts as executed if at least one captured trade printed on its combo market within the quote's live window, measured from RFQ creation over the 300-second TTL (a 120-second window, close to our quotes' actual median life of 105.5 seconds, was run as a sensitivity and changes nothing). The price difference is the first captured trade's NO price minus the bar NO price, in cents. Our live submitted price runs above the bar by the thin uplift, measured on the 103 banked quotes at a median of +4.0c (mean +3.52c, range +1 to +6c), so differences against the submitted price are estimated by subtracting that 4.0c.

## 3. Numbers

### Clean 24h window (Nov 28 06:58 UTC to Nov 29 06:58 UTC, the v5 tape; primary sample)

| Stratum | Fires | Combo resolved | Executed | Rate (of resolved) | Rate floor (of all fires) | Own-followup exec rate | Median diff vs bar |
|---|---|---|---|---|---|---|---|
| All | 21,356 | 2,571 | 1,043 | 40.6% | 4.9% | 2.5% | +14.43c |
| Tier A (0 unpriced legs) | 14,078 | 2,213 | 951 | 43.0% | 6.8% | 3.4% | +14.42c |
| Tier B (1 to 3 unpriced legs) | 7,278 | 358 | 92 | 25.7% | 1.3% | 0.8% | +14.90c |

Price differences, all executions pooled: median +14.43c, 25th percentile +6.8c, 75th +14.8c. 100% of executions cleared more than +2c above the bar; 0% cleared at or below +1c. Against the estimated submitted price (bar + 4.0c median uplift), the median gap is about +10.4c.

Concentration check: the top 2 combo tickers account for 565 of 1,043 executions (54%). Both are extreme 9 to 10 leg NBA same-game longshots whose markets print NO near 99.4c against an ~85c leg-implied bar. Excluding them, the remaining 478 executions across 146 tickers still show a median gap of +6.79c vs bar (about +2.8c vs the estimated submitted price), with 99% above +2c. The gap is not one combo's artifact; it is merely largest there.

120-second window sensitivity: 921 executions, floor 4.3% overall and 6.0% for Tier A, price differences unchanged.

### Overnight spans (Nov 27 23:48 to Nov 28 06:45 UTC and Nov 29 01:00 to 03:00 UTC; secondary sample)

1,624 fires; 301 resolved; 223 executed (74.1% of resolved, 13.7% floor over all fires). Median diff vs bar +14.53c (Tier A +14.50c on 193 executions; Tier B +15.65c on 30). First captured trades print a median of 1.6 seconds after RFQ creation, which says these combo markets trade more or less continuously rather than only when an RFQ lands.

### Our banked quotes (context, no join possible)

103 quotes, Tier A 91 and Tier B 12 (tier is the unpriced-leg stratum by construction: A means zero unpriced legs, B means one to three). Submitted NO prices run 60c to 99c, median 79c, the same range the proxy fires occupy. Median live window 105.5 seconds before the venue-gone or TTL release.

## 4. Mechanical read (RUL-20261129 bands, applied literally)

- Execution rate at or above 5%: met for Tier A on the floor alone (6.8% at 300s, 6.0% at 120s), and effectively met overall (4.9% floor at 300s). These floors are hard lower bounds, because a trade only counts if a follow-up happened to capture it, and the follow-up attach rate on Nov 28 was just 4.14% (29,244 follow-ups against 705,934 recorded RFQs). The true execution rate is above the floor. This is not the below-5% dead-flow band for the tier that carries 78% of our quotes. Tier B's floor (1.3%) sits under 5%, on a thin resolved sample of 358 combos; its captured executions show the same price gap as Tier A.
- Median price difference above +2.0c: met decisively on every cut. +14.4c against the bar pooled, about +10.4c against the estimated submitted price, and +6.8c / +2.8c respectively with the two dominant longshot tickers excluded. Zero executions cleared at or below +1c, so the flow/visibility band (median at or below +1.0c) is excluded by the data.
- Verdict: OUTPRICED BEYOND A CHEAP FIX. Executions happen on admitted combos at NO prices far above our bid. The mechanism is visible in the concentration data: the combo market prices many-leg longshots far richer on the NO side than the leg books imply (NO near 99c against an ~85c leg-implied fair on the dominant SGPs), and our fair is built from those leg books, so our bid lands 10-plus cents under the clearing price exactly where the flow is thickest.

## 5. Tape continuity (Step 0 verification)

The clean 24h tape is continuous for practical purposes. Across Nov 28 06:58 UTC to Nov 29 06:58 UTC there are 5,753 chunk objects; sequence numbers run 1 through 5,754 with exactly one missing chunk, sequence 3790, which would have flushed between 23:01:34 and 23:02:29 UTC on Nov 28, a hole of about 55 seconds. Flush cadence is a median of 15 seconds; eight inter-chunk gaps of 63 to 77 seconds occur with no missing sequence numbers (batching pauses, not lost data). The recorder health log at Nov 29 06:17 UTC shows the container up 23 hours at ~508 of 512 MiB. The one material caveat is not continuity but sampling: the follow-up executor shed most of its load (the health journal shows dropped_followup_full at ~928k cumulative), which is why only 4.14% of RFQs carry trade follow-ups and why every execution rate in this memo is a floor.

## 6. Sources and coverage windows

- Our quotes: GCS `Kalshi/rfq_fill_test/decisions`, downloaded Nov 29 ~06:20 UTC. Slices present: Nov 26 22:51 to 23:16 UTC (no quotes), Nov 27 00:45 to 01:39 UTC (no quotes), Nov 27 23:48 to Nov 28 06:10 UTC (92 quotes), Nov 29 01:25 to 01:53 UTC (11 quotes). The host decision log (not read; no SSH per instructions) holds the full ~1,900+.
- Tape: GCS `Kalshi/rfq_tape/production`, copied locally to `~/workspace/beezy/tape-join-work/tape/` (quote spans: Nov 27 hour 23, Nov 28 hours 00 to 06, Nov 29 hours 01 to 02; 740 chunks, 357 MB) and `~/workspace/beezy/tape-join-work/tape2/` (clean window: Nov 28 hours 07 to 23 and Nov 29 hours 00 to 06; 5,852 chunks, 3.7 GB).
- Recorder health: `deploy-logs/kalshi-recorder-1/health.txt`, snapshot Nov 29 06:17 UTC. Day summary sidecar for 2026-11-28 (follow-up attach rate).
- Working files (quotes extracted, join outputs): `~/workspace/beezy/tape-join-work/` (`quotes.json`, `join_results.json`, `proxy_rows.json`, `proxy_rows_clean.json`, `proxy_rows_clean120.json`, scripts `join*.py`).

## 7. Limitations, stated plainly

1. The headline rests on a proxy. The recorder's admitted fires are priced by the same pricer family and admission filter as the fill test, but they are not our submitted quotes, and their price field is the bar (pre-thin) price. Submitted-price gaps use the measured median thin uplift (+4.0c) as an estimate, not per-quote values.
2. "Executed" means a trade printed on the same combo market during the window. It does not prove that specific RFQ executed; continuously trading combo markets contribute ambient prints. Attribution is combo-market level, exactly the fallback the task specified.
3. Execution rates are floors with an upward-biased conditional figure beside them (40.6% of resolved). A combo counts as resolved only if some follow-up ever captured a trade on it, which selects for trading combos. The truth lies between the floor and the conditional rate; for Tier A both bounds sit in the same Neon band.
4. Tier B's execution-rate evidence is weak (358 resolved combos, 92 executions). Its price evidence (median +14.90c on captured executions) matches Tier A's.
5. Executions concentrate in a few popular longshot SGP combos (top 2 tickers = 54% of clean-window executions). The ex-top-2 cut is reported alongside so the verdict does not rest on them, and it lands in the same band, though closer to the line against the submitted price (+2.8c vs the +2.0c threshold).
6. One ~55-second tape hole (missing chunk 3790, Nov 28 23:01 to 23:02 UTC). Immaterial to every number here.
7. The 92 pre-window quotes (Nov 27 evening) sit in the older recorder's hours, when intake recording was sparsest; nothing in the headline depends on them beyond the failed direct join.

---

## Correction note (Nov 29, 2026, per RUL-20261129 third follow-up, Neon check)

Two framing corrections from the Neon review of this memo, which cleared the numbers as final:

1. Mechanism direction. The headline's observation stands (combo markets print NO far above our leg-implied bar), but the causal story runs the other way from a "lottery premium": when a deep same-game parlay prints NO at 99.4c against our ~85c bar, the market is pricing the parlay's chance of hitting roughly 15 times LOWER than our model does. Our leg-book pricer overstates the joint probability that all legs hit, worst on many-leg same-game parlays, so our NO fair comes out too low and our bid lands under the clearing price. The gap is not confined to those extremes: excluding the top 2 tickers, the market still clears above our fair value itself across 146 tickers.
2. Hygiene: the "99% above +2c" figure for the 478 ex-top-2 executions is measured against the bar price, parallel to the pooled "100% above +2c vs bar."

Also ruled in the same follow-up: the planned 72-hour combo tape read is CANCELED (recorder coverage, 99% intake loss on our own quotes and a 4.14% follow-up attach rate, cannot support quantitative grading; it remains valid for coarse floors like this one). Do not repair the combo recorder on Monday; if the process is reused for Kalshi singles, upstream subscription filtering plus at least 90% targeted intake capture and 80% follow-up capture are the preconditions for trusting any tape-based singles grade.
