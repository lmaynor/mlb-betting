# Pricing Diagnosis — What Actually Makes Our Combo NO Quotes Too Cheap (Nov 29, 2026)

## Headline

The zero fills have two separate causes, and they split cleanly.

First, on most combos the market agrees with our probability almost exactly, and we lose anyway, because our bar price carries a fixed demanded edge of about 6.5 cents that the market's clearing price does not leave us. Outside the two dominant longshot tickers, the median gap to the market is +6.79c against the bar (about +2.8c against the price we actually submit), and the median probability disagreement inside that gap is +0.02c. The rest is the edge.

Second, on deep same-game parlays whose legs cluster in one stat family (five players' assists and rebounds in one NBA game is the archetype), our joint probability is genuinely and badly wrong. Our consensus joint prices those combos as if the legs were correlated at about 0.66; the combo market prices the same joints at an effective correlation of about 0.10, and for legs that compete for a fixed pool of rebounds or assists the market is the one that has the sign and size right. That error is worth about +8 to +9 cents of the gap on that population, and it is why the pooled median gap reads +14.43c.

Leg fairs are not the problem in anything the tape can measure: the pricer's leg probabilities are the book consensus, copied exactly, with no adjustment layer. Whether the consensus itself is biased against the sharp close cannot be measured from what is on disk (the BettingPros library ends Nov 26, 2026; these legs are Nov 28–29 games). Unpriced-leg handling contributes nothing measurable: Tier A combos, which have no unpriced legs, show the identical gap structure to Tier B.

All tape numbers below are the recorder proxy sample (same pricer family and admission filter as the fill test; the recorder's bar price standing in for ours), labeled PROXY. The only DIRECT numbers are from our 103 banked quotes. Provenance is stated per section.

## 1. How the bar price is actually built (exact identities, PROXY, all fires)

Two identities hold per row across all 21,356 clean-window fires (verified to 0.0c):

- bar NO = 1 − p_yes_true − ev_per_contract
- ev_per_contract ≈ (p_yes_cons − p_yes_true) + ~6.4c (median residual 6.37c Tier A, 6.50c Tier B; interquartile range about ±0.7c; invariant to family and taper weight)

Substituting the second into the first: **bar NO ≈ 1 − p_yes_cons − ~6.5c.** The "true" joint is charged back into the demanded edge cent-for-cent, so it cancels out of the price to within about ±0.7c. The price we effectively quote is the consensus joint minus a fixed ~6.5c edge, no matter what the second joint estimate says. Our submitted fill-test price is the bar plus the thin uplift (DIRECT: median +4.0c, range +1 to +6c, on the 103 banked quotes), so the submitted price sits about 2.5c under the consensus-fair NO price at the median.

## 2. The gap in cents, decomposed (PROXY, clean 24h, executions)

Identity per execution: gap vs bar = (p_yes_cons − market joint) + (1 − bar − p_yes_cons), i.e. probability disagreement plus the embedded edge constant. Market joint = 1 − first captured trade NO price, 300s window (the tape-join method).

| Cut | n (exec) | Gap vs bar | Probability part | Edge part |
|---|---|---|---|---|
| All executions | 1,043 | +14.43c | +7.73c | +6.65c |
| Excluding top 2 tickers | 478 | +6.79c | +0.02c | +6.77c |
| Cross-game combos | 306 | +6.64c | −0.05c | +6.83c |
| Same-game combos | 737 | +14.59c | +7.95c | +6.64c |
| NBA props | 793 | +14.48c | +7.82c | +6.65c |
| NFL props | 128 | +8.87c | +2.41c | +6.59c |
| Game lines | 119 | +6.19c | +0.01c | +6.17c |
| Tier A (0 unpriced legs) | 951 | +14.42c | +7.72c | +6.65c |
| Tier B (1–3 unpriced legs) | 92 | +14.90c | +8.26c | +6.64c |
| 2–3 priced legs | 50 | +5.9 to +6.8c | +0.8 to +3.1c | +3.9 to +5.1c |
| 4–7 priced legs | ~290 | +6.2 to +7.4c | −0.2 to +0.7c | ~+6.2 to +6.8c |
| 8–10 priced legs | ~650 | +14.6 to +15.7c | +8.6 to +8.9c | ~+6.5 to +6.9c |

Against the submitted price (subtract the +4.0c median thin uplift): pooled +10.4c, ex-top-2 +2.8c, cross-game +2.6c.

Per-ticker cut (148 distinct executed combo tickers, each ticker weighted once): median gap +7.85c, median probability part +1.57c, median edge part +6.41c. 76 of 148 tickers have probability parts within ±2c; 49 tickers (the deep same-game population) carry probability parts above +4c. The print-weighted medians above overstate the typical combo because two tickers contribute 54% of prints; both cuts are reported so the reader can choose.

Overnight spans replicate the structure (PROXY, 223 executions): +14.53c = +7.86c probability + 6.65c edge; ex-top-2 (n=41): +9.40c = +2.54c + 6.38c.

One honest caveat on the "edge part": the executed price is a trade print, not a mid. Combo markets carry their own spread and hold, so part of what I label edge is the market's print premium over its own fair. The tape never observes combo book quotes, only prints, so the split between "our demanded edge" and "their print premium" cannot be separated further from this data. What is certain is that the probability part is measured against the print, so it is, if anything, understated: against a hypothetical mid it would be larger, and the non-probability part smaller.

## 3. Probability space: it is a correlation-regime effect, not a per-leg bias

Implied per-leg factor, (market joint / our consensus joint)^(1/k), Tier A executions (PROXY):

| k | n | Joint ratio (med) | Per-leg factor (med) | Cons joint (med) | Market joint (med) |
|---|---|---|---|---|---|
| 2 | 25 | 0.745 | 0.863 | 0.1355 | 0.1010 |
| 3 | 23 | 0.901 | 0.966 | 0.1900 | 0.0900 |
| 4 | 199 | 2.076 | 1.200 | 0.0017 | 0.0049 |
| 5 | 58 | 0.976 | 0.995 | 0.0099 | 0.0095 |
| 6 | 12 | 0.783 | 0.960 | 0.0558 | 0.0360 |
| 7 | 8 | 0.589 | 0.927 | 0.0661 | 0.0265 |
| 8 | 14 | 0.696 | 0.956 | 0.0094 | 0.0066 |
| 9 | 21 | 0.047 | 0.712 | 0.0843 | 0.0025 |
| 10 | 570 | 0.048 | 0.738 | 0.0835 | 0.0035 |

A constant per-leg bias does not fit: the factor is ~1.00 at k=5, ~0.96 at k=6 and k=8, then collapses to ~0.71–0.74 only at k=9–10, and inverts at k=4. The k=4 inversion is an artifact, not model understatement: those 199 executions sit on 3 cross-game tickers whose consensus joints are ~0.17% while the market prints ~0.49%; at sub-cent joints a 1c NO tick is a 3x ratio swing, and in cents their probability part is −0.18c. Ratio space is the wrong unit at that depth; cents are honest there.

The consensus joint's uplift over the independence product of its own legs (all Tier A fires, n=14,078) grows smoothly with leg count (×1.22 at k=2, ×1.43 at k=6, ×2.02 at k=9, ×2.2 to ×4.5 at k=11–16; same-game median ×1.66 vs cross-game ×1.09), except for one regime: same-game combos at k=9–10 whose legs cluster in a stat family show a median uplift of ×242 (bimodal: about 65% of k=10 same-game fires sit in this regime, the rest near the smooth curve). The two dominant tickers are the archetype: consensus joint 0.0835 against an independence product of 0.00033 (×250), market joint 0.0041 (×12.3 over independence). The market prices real correlation on these combos, just roughly one twenty-fifth of ours in joint terms.

Measured on a standard yardstick (the equicorrelated Gaussian copula that, fed our own leg marginals, reproduces each joint; an instrument, not a claim about the pricer's internals):

- Our consensus joint, same-game k≥8 executions (n=651): implied rho = 0.660, interquartile range 0.658 to 0.663. That tightness across hundreds of distinct leg sets means this class of combo is effectively priced at a fixed correlation of about two-thirds.
- The market's prints on the same 651 rows: implied rho = 0.103, interquartile range 0.046 to 0.158.
- Cross-game consensus joints: implied rho ≈ 0.02 (near independence, as they should be).
- A random sample of same-game fires outside the cluster regime gives implied rho of about 0.05 to 0.35.

The "true" joint does not rescue this. Its haircut against the consensus joint is a median ×0.80 overall but ×0.10 on the cluster regime, landing at 0.0077 against the market's 0.0035 to 0.006 on the dominant tickers: still about 2x the market. And per section 1, the haircut never reaches the price anyway, because it is charged back as edge.

## 4. Leg fairs: no adjustment layer exists; bias vs the close is not measurable here

Across 70,478 priced legs in Tier A clean-window fires, the pricer's leg probability equals the side-adjusted book consensus exactly (log ratio 0.0000 at the 25th, 50th, and 75th percentiles, in every sport/stat family with n≥30). There is no leg-level model layer to be biased: whatever the consensus says is what the pricer uses.

Whether that consensus is itself biased against the sharp closing panel for the same legs cannot be measured from the artifacts on disk. The BettingPros library (~/workspace/beezy/bettingpros-library-v1/) ends Nov 26, 2026 in every CORE series, and the tape legs are for games on Nov 28–29, 2026, so no closing panel exists for these legs. The recorder tape carries no leg-level closing prices either (the Kalshi leg quote fields are null throughout). This is a stated gap, not a null result: a leg-fair bias of a few percent per leg, if one exists, would hide inside the probability parts above and cannot be separated from correlation error without a closing panel for the same legs. Two indirect reads argue it is not the main story: the probability part is ~0 at the median for cross-game and mid-leg-count combos built from the same leg population (a per-leg bias would show up there too, compounded), and neither leg book age nor book dispersion moves the probability part (fresher legs show a larger probability part, +7.82c vs +2.53c across the age split, confounded by the dominant tickers; dispersion halves are +7.83c vs +7.58c).

## 5. Unpriced legs (Tier B): the strict bound is policy, and it is not the driver

- Zero assumed/default-priced legs appear in any priced leg list (48,481 Tier B priced legs checked, clean window; same in the overnight sample). The default-price path never fires in this data.
- Unpriced legs enter the joint at a factor of exactly 1.0 each: the ratio of the true joint to the product over priced legs is 1.16 to 1.19 whether a combo has 1, 2, or 3 unpriced legs (that 1.16–1.19 is the same copula-times-haircut net Tier A shows). The bound can only overstate the YES joint, which is the conservative direction for a NO seller, and it is the ratified policy, not a measurement error.
- Tier B's executed decomposition (+14.90c = +8.26c probability + 6.64c edge, n=92) matches Tier A's structure, and Tier A (951 executions, zero unpriced legs) carries the full effect on its own. Neon's earlier ruling stands on this evidence: the strict bound is not the primary cause.

## 6. Attribution: which component explains how much of the gap

Of the pooled +14.43c median gap against the bar (PROXY, clean 24h):

1. **The fixed demanded edge in the bar: ~6.6c (about 46%).** Present on every combo, including the 146 ex-top-2 tickers where the market's joint matches ours at the median (probability part +0.02c). Net of the thin uplift it is ~2.7c against the submitted price. This component alone is sufficient to produce zero fills wherever the market prices at or near our joint, which is most of the flow. (Subject to the print-premium caveat in section 2: some of this 6.6c is the combo market's own spread, which a corrected pricer still has to beat, because fills happen at prints, not mids.)
2. **Correlation error in the consensus joint on deep same-game stat-cluster combos: ~7.7c pooled (about 54%), ~8–9c on that population, ~0c elsewhere.** An effective correlation of ~0.66 where the market reveals ~0.10, worst exactly where the legs compete for a fixed pool (teammate rebounds and assists; one game's receptions). This is the component that makes the pooled number look like a probability scandal; it is real, but it lives in one regime (k≥8, same game, clustered stats), not across the book.
3. **Leg fairs: 0c attributable in anything measurable.** The legs are the consensus, verbatim. A bias against the sharp close is possible in principle and unmeasurable from the current artifacts (section 4); the cross-game evidence bounds it as small relative to components 1 and 2.
4. **Unpriced-leg handling: 0c attributable.** Tier A replicates the entire gap with no unpriced legs; the Tier B bound is deliberate and conservative.

What this means for a corrected pricer, stated as diagnosis output for the build lane: fixing only the correlation regime still leaves the ~6.6c edge standing between our bid and the print on the median combo; fixing only the edge still leaves us ~8–9c under the market on the deepest SGP flow. Both have to move. The edge question is a quoting-policy question (how much edge to demand, and whether a fixed cents floor makes sense on contracts whose entire YES value is under 1c), and the correlation question is a modeling question (same-game stat-cluster legs need correlations near the market's revealed ~0.05–0.15, with the sign of within-stat competition respected). Neither is a leg-pricing question.

## 7. Provenance and limitations

- PROXY sample: recorder admitted fires from the local tape copies in ~/workspace/beezy/tape-join-work/ (clean 24h: Nov 28 06:58 to Nov 29 06:58 UTC, 21,356 fires, 1,043 executions on 148 distinct combo tickers; overnight spans: 1,564 fires with resolvable leg sets, 223 executions). Extraction and analysis scripts: diag_extract.py and diag_analyze.py in the same directory; joined rows in diag_rows_clean.json and diag_rows_overnight.json. Execution = a captured trade on the same combo market within 300s of the fire; execution rates are floors (4.14% follow-up attach), but this memo uses only executed rows' prices, where the selection caveat is that continuously trading combos contribute ambient prints (median first print 1.6s after creation in the overnight sample).
- DIRECT sample: 103 banked quotes (GCS slices Nov 27 23:48–Nov 28 06:10 UTC and Nov 29 01:25–01:53 UTC), used only for the thin-uplift estimate; they carry no leg data and none executed, so no direct decomposition exists. The fill test's own zero fills across ~1,900+ quotes are consistent with every component above.
- The recorder's bar is the same pricer family's bar, not our submitted price; submitted-price gaps use the median thin uplift as an estimate, per the tape-join memo's method.
- Implied rho is a yardstick (equicorrelated Gaussian copula fit per fire), used to compare our joint and the market's joint on identical marginals. It does not identify the pricer's internal formula.
- Leg-fair bias against the sharp close is explicitly not measured (section 4). If a future capture banks leg-level closing prices for the same legs, that is the first thing to re-run.
