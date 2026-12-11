# Long NBA player-prop parlays in Kalshi RFQ flow: coverage adequacy + lay economics + the compounding-vig horse race (2026-11-10)

Read-only analysis. No code changed. Luc's thesis under test, stated as the null: **14-leg NBA player-prop parlays are minus EV for the bettor because per-leg vig compounds multiplicatively in the maker's favor, so laying them should be profitable, if coverage is adequate to quote them.**

**Segment definition:** combos where NBA player-prop legs (KXNBA PTS/REB/AST/3PT/PRA/STL/BLK incl. `*PROT` twins, parsed by the repo's own `parse_prop_ticker`) are ≥50% of legs, with ≥2 NBA prop legs. Bands by total leg count.

**Corpus:** a fresh pull of the same settled-combo frame as the Nov 3 study (public Kalshi API, `scripts/kalshi_rfq_replay.py pull`, Oct 16 – Nov 1, 2026, all 96 four-hour windows page-capped exactly as the original): 190,403 markets scanned, **188,093 traded combos with a result** (the Nov 3 pull of the same frame yielded 169,186; counts differ because the capped sample is drawn per window — treat all shares as sample shares). Pricing: the repo replay harness (MEASURE_CFG + QUOTE_CFG, 120-min snapshot age), point-in-time banked snapshots (650 snapshots, 16,999 tickers), GCS read via a token-authenticated REST shim (ADC is absent on this VM; gsutil is broken by an SSL failure — the shim is functionally the storage layer's own list/read).

---

## Verdicts up front

1. **Coverage of this segment is NOT adequate today, at any config.** NBA-prop-heavy combos are plentiful (19,363 in the corpus, 10.3% of all traded combos; 5,230 of them have 10+ legs). But only **88 of the 13,465 replayed segment combos are fully priced (0.7%)**, and **zero at 14+ legs**. Under shipped pricer defaults the segment produces **24 quotes total and zero at 10+ legs**; under the tested config (SGP on, bounded pricing) it produces 1,110 quotes, but 96% of them are bounded (priced off a minority of legs), and at 14+ legs the mean ex-ante edge of those quotes is **−10.6c** — the tested config would quote this segment at prices its own fairs say are losers.
2. **The compounding-vig thesis fails the horse race.** The per-leg markup in traded prices is real and does grow with leg count in ratio terms (implied per-leg markup over independence fairs: +2.5% at 2–3 legs → +8.7% at 4–6 → +9.6% at 10–13). But it is racing a fair-value bias that compounds faster: NBA leg fairs in this segment recalibrate **+15 to +27 points above the quoted p** in the mid bins (Nov 2 measured +9 to +13 on the all-sport leg set; inside long NBA combos it is worse, because these legs are disproportionately curve-interpolated and PROT rungs). In cents per contract the bias term is roughly **−27c at every band**, versus a total traded-price-over-fair gap of only +1 to +7c. The vig never stood a chance: it compounds a few percent per leg on the price ratio, while the bias compounds 15–25% per leg on the probability itself.
3. **Graded economics: laying this segment loses at market prices, at every band, in every population we can grade.** Fully priced lay-at-market: +0.0c (2–3 legs, n=47, CI [−20.7, +11.4]), −5.1c (4–6, n=36, CI [−26.2, +8.7]); 7+ legs is anecdote-grade (n=5 combined). Bounded lay-at-market (the population the tested config actually quotes): **−5.0c / −8.1c / −6.2c / −10.1c / −2.4c** for 2–3 / 4–6 / 7–9 / 10–13 / 14+ legs. Segment would-fill at our bid: **−60.6c per contract (n=31, day-cluster CI [−72.9, −33.8])** — dramatically worse than the all-sport would-fill (−21.5c). Adverse selection is at its worst exactly here.
4. **Therefore: the 10+ leg NBA prop segment is unquotable at any current config.** Not because the bettors are sharp — because our joint fairs for these combos are biased low by more than the entire retail markup, and the fill mechanism selects the combos where that bias is largest. The conditions under which Luc's thesis would hold are stated in §4; none is met today.

---

## 1. Adequacy: the segment exists; the prices do not

Segment size and disposition (corpus Oct 16 – Nov 1, 2026):

| Band | Segment combos | Replayed* | Fully priced | Quoted, tested cfg | Quoted, shipped defaults | Would-fill |
|---|---:|---:|---:|---:|---:|---:|
| 2–3 | — | 1,893 | 47 (2.5%) | 111 (5.9%) | 16 | 5 |
| 4–6 | — | 4,023 | 36 (0.9%) | 368 (9.1%) | 8 | 8 |
| 7–9 | — | 2,319 | 4 (0.2%) | 253 (10.9%) | 0 | 4 |
| 10–13 | — | 1,894 | 1 (0.05%) | 259 (13.7%) | 0 | 9 |
| 14+ | — | 3,336 | **0** | 119 (3.6%) | 0 | 5 |
| **Total** | **19,363** | **13,465** | **88 (0.7%)** | **1,110 (8.2%)** | **24 (0.2%)** | **31** |

\*Replayed = passed the harness's `may_price` prefilter (some leg banked). A recount of the segment total by band was attempted twice post-hoc; both runs completed without yielding a usable tabulation (output lost with the scratch environment, then a no-print script bug), so the segment-total cells stay blank rather than estimated. The replayed mix and the 19,363 segment total are the operative coverage numbers.

Why legs fail — NBA prop legs inside the segment (201,220 leg occurrences), pre vs post Oct 29 (the day NBA/NHL banking went from ~2x/day to 10 checkpoints/day):

| Outcome | Pre Oct 29 (152,475 legs) | Post Oct 29 (48,745 legs) |
|---|---:|---:|
| Priced (exact + curve) | 14.0% | **8.8%** |
| NO_SNAPSHOT | 67.1% | 36.8% |
| STARTED (game already tipped; correctly refused) | 6.9% | **34.3%** |
| no_rung (books don't quote that rung; curve won't extrapolate) | 10.8% | 16.3% |
| no_stat (PRA/BLK/STL not in the swept markets) | ~2.7% | ~2% |

Reading this honestly:

- **The post–Oct 29 density improvement is real but does not show up as priced legs.** NO_SNAPSHOT halved (67% → 37%) once banking hit 10 checkpoints/day (03:30, 05:00, 12:30, 15:30, 17:30, 19:30, 21:30, 22:30, 00:30, 01:30 UTC). But the priced share *fell*, because the marginal combos the denser archive now reaches are disproportionately ones created close to tip: 34% of their legs are for games that had already started (refused by design — a pre-game consensus is not a fair value for a live parlay) and 16% are rungs no book quotes. The archive artifact is fixed; what remains is structural.
- **no_rung is the binding fixable constraint after snapshots.** Kalshi lists every N+ rung for every player; books quote a few lines per player. The fair book interpolates inside the anchored span and refuses outside it (by design — extrapolation is how you manufacture fake fairs). PTS+PROT alone is 54k leg occurrences at a 12.6% hit rate.
- **Whole series are dark:** KXNBAPRA, KXNBABLK, KXNBASTL price at 0% (`no_stat`: those stats are not in the Consensus sweep markets), and period/team-total NBA series inside segment combos (1Q/1H lines) are uncovered by construction.
- **Live ≠ replay, in both directions.** Live, the daemon's prop index is built from the ParlayAPI bank (10x/day) plus BettingPros hourly, so NO_SNAPSHOT largely disappears; what replaces it is the **1500 s staleness gate**: with hourly-to-2-hourly feeds, a leg is inside the gate for roughly the first 25 minutes of each refresh cycle. The Oct 26 live check against ~2,000 open Kalshi prop markets found a 10–25% resolvable share per series, `no_rung` dominant — the same shape as the replay's post-Oct 29 slice. So "live adequacy" is ~1-in-5 legs at best, gated to part of each hour.

**Which single fix moves it most:** point-in-time **banking cadence for NBA props was the fix, and it already landed** (Oct 29); it moved NO_SNAPSHOT 67% → 37% in the reachable slice. The next single fix is **rung coverage**: a parametric family fit (Poisson/NegBin from the main line plus alt anchors) that prices rungs beyond the books' quoted span — it addresses the 11–16% no_rung block and, more importantly, the combos that currently price "bounded" off 2–3 of 14 legs. But §2 shows why more coverage, alone, makes the economics *worse*, not better: it manufactures quotes whose fairs are biased.

---

## 2. Economics of laying the segment, by leg count

Lay at the traded price (gross of our quote, net of the repo's fee reserve), day-cluster bootstrap CIs:

| Population | 2–3 | 4–6 | 7–9 | 10–13 | 14+ |
|---|---:|---:|---:|---:|---:|
| Fully priced, c/contract | +0.0 (n=47) | −5.1 (n=36) | +2.7 (n=4) | +0.5 (n=1) | n=0 |
| 95% CI | [−20.7, +11.4] | [−26.2, +8.7] | — | — | — |
| Bounded, c/contract | −5.0 (n=320) | −8.1 (n=1,197) | −6.2 (n=793) | −10.1 (n=688) | −2.4 (n=1,209) |
| 95% CI | [−16.9, +5.6] | [−18.8, +1.5] | [−16.2, +2.2] | [−23.5, +1.9] | [−9.3, +2.0] |
| Mean ex-ante edge of tested-config quotes (our own fairs) | −5.8c | −10.3c | −12.7c | −11.3c | −10.6c |

All-segment priced population: −6.9c/contract, CI [−14.6, +1.2], n=4,295. Compare the all-sport study: fully priced +9.5c / bounded +0.6c. **The NBA-prop segment is where the all-sport lay edge goes to die** — the positive all-sport number lives in NFL/NHL same-game combos, not here.

Would-fill at our pricer (tested config, edge ladder as shipped): **n=31 fills, −60.6c/contract, CI [−72.9, −33.8]**. By band: 5 fills at 2–3 legs, 8 at 4–6, 4 at 7–9, 9 at 10–13, 5 at 14+. The interval excludes zero by a wide margin despite the small n, because the losses are not marginal: a fill means the traded YES price sat ~0.5 against a joint fair we computed at ~0.05–0.2, and the combo then hit at rates our fairs said were impossible. This is the Nov 2 adverse-selection result (−21.5c all-sport) concentrated: NBA prop parlays are the segment where the market's price disagrees with our consensus most, and the market is right.

---

## 3. The horse race: vig compounding vs bias compounding vs correlation

Luc's argument, formalized: if each leg's traded price carries a multiplicative markup (1+m) over its true probability, the combo's traded price is ~(1+m)^k × P(true joint), so the maker's gross capture grows exponentially in k. Three forces race, all as functions of leg count k. Measured on the 88 fully priced segment combos (the only ones with complete leg fairs; 324 legs settled for calibration — small-n, flagged throughout, and see the band caveat below):

### (a) Implied per-leg markup in traded prices — REAL, and it grows with k

Backed out as mean of (y / Πp_leg)^(1/k) − 1 per band (y = traded YES price, p_leg = side-adjusted consensus fair):

| Band | Implied per-leg markup |
|---|---:|
| 2–3 | +2.5% |
| 4–6 | +8.7% |
| 7–9 | +7.1% (n=4) |
| 10–13 | +9.6% (n=1) |
| All | +5.3% |

So the premise is confirmed in the data: **long NBA prop parlays really are priced richer per leg than short ones** — the traded-price-over-independence-fair gap is +2.6c at 2–3 legs, +7.4c at 4–6 legs. A caveat on interpretation: the traded combo price also embeds Kalshi's own correlation charge and the requester's willingness to pay, so "markup" here is price-over-our-fair, not pure bookmaker vig. But directionally, Luc is right that the price side compounds in the maker's favor.

### (b) Fair-bias compounding — BIGGER, and it compounds faster

Marginal calibration of NBA prop legs *inside this segment* (side-adjusted fair p vs settled outcome, n=324 legs):

| Fair p bin | n | Mean p | Realized | δ (realized − p) |
|---|---:|---:|---:|---:|
| 0.20–0.35 | 30 | 0.283 | 0.467 | **+0.184** |
| 0.35–0.50 | 91 | 0.443 | 0.681 | **+0.239** |
| 0.50–0.65 | 143 | 0.563 | 0.734 | **+0.171** |
| 0.65–0.80 | 35 | 0.703 | 0.971 | **+0.269** |
| 0.80–1.00 | 16 | 0.849 | 1.000 | **+0.151** |

The Nov 2 all-sport study measured NBA δ at +9 to +13 points for p in 0.35–0.80 (n in the thousands). Inside the parlay segment the point estimates are +15 to +27 points. The small n (324 legs, clustered in few games) means the segment-specific δ is imprecise; even taking the *conservative* Nov 2 δ (+0.09 to +0.13), the compounded effect dwarfs the markup: a 14-leg combo of mid-range legs has its joint fair understated by a factor of roughly ((p+δ)/p)^14 ≈ (1.2)^14 ≈ **13×** at δ=+0.10 on p≈0.55 — against a price markup of (1.09)^14 ≈ 3.3×. At the segment's own δ point estimates the factor is ~100×. The bias wins the race at every k ≥ 2, and its lead grows exponentially.

Why the bias is worse inside parlays than in the general leg population: parlay legs are selected, not random — retail stacks legs they believe in (star players, overs on form players), and the consensus fair at creation time does not carry the lineup/role information the flow is trading on; plus a large share of these legs are curve-interpolated or PROT rungs whose fairs are the least anchored the book produces. Whatever the cause mix, it is measured, and it is the dominant term.

### (c) Correlation lift — third place, roughly a wash at the joint level

Decomposition of the total traded-vs-realized gap (cents/contract, means over fully priced combos; gap = price component + rho component + bias component + residual):

| Band | Total gap (y − realized) | Price over independence fair | Rho component (ind → copula joint) | Bias component (copula → bias-corrected) | Residual (corrected fair − realized) |
|---|---:|---:|---:|---:|---:|
| 2–3 | +1.0 | +2.6 | −1.8 | **−27.7** | +27.8 |
| 4–6 | −4.6 | +7.4 | −1.7 | **−26.6** | +16.2 |
| All (n=88) | −1.3 | +4.5 | −1.7 | **−27.0** | +22.9 |

The pricer's measured rho table (NBA different-player 0.14–0.28) raises joint fairs by only ~1.7c over independence — correlation is a second-order term next to the bias. Note the residual stays large and positive (+17 to +28c): even after bin-wise bias correction, realized hit rates exceed the corrected joint — the correction estimated on marginals does not fully close the joint gap, because the bias is partly *selection on the combo* (legs chosen together), not only per-leg miscalibration. A marginal-only correction is therefore a floor on the adjustment, not the adjustment.

### (d) Net lay edge, raw vs corrected fairs

| Band | Ex-ante edge at raw fairs (y − p_rho) | Ex-ante edge at bias-corrected, rho-adjusted fairs |
|---|---:|---:|
| 2–3 | +0.9c | **−26.8c** |
| 4–6 | +5.8c | **−20.8c** |
| All | +2.8c | **−24.2c** |

The raw-fair edge is the mirage the current pricer would trade on (and the tested config's quotes in this segment already average −6 to −13c even at raw fairs, because bounded quotes price off dropped legs). Correct the fairs and there is nothing left to capture at any band: **the retail markup is smaller than the error in our own fair.** Luc's minus-EV claim about the *bettor* is likely true against true probabilities — the traded prices do carry a compounding markup — but we do not hold true probabilities for these legs; we hold a consensus that is biased low by more than the markup, so the −EV ticket is, against our numbers, a +EV ticket, and the fill mechanism hands us exactly the worst of them.

### Why the bounded-population edge decays with leg count (the Oct 25 pattern, explained)

The Oct 25 design study found bounded lay returns decaying +7.4c (2–3 legs) → +3.9c → +1.7c → **−1.0c (16+)**. Three measured mechanisms, in order of size here: (1) **bias compounding** — each additional leg multiplies the joint-fair error by ~(1 + δ/p), so the longer the combo, the more its true hit rate exceeds our fair; realized lay returns fall correspondingly (bounded segment: −5.0c → −8.1c → −6.2c → −10.1c, noisy but negative throughout, versus the all-sport bounded population's milder decay because NFL legs carry δ of only +2 to +5 points). (2) **Priced-share dilution** — at 14+ legs the tested config prices a median of 2–3 legs and drops the rest; the "sound upper bound" is sound only if the priced legs' fairs are right, and they are the biased ones. (3) **The capped edge ladder refuses the long-combo markup**: demanded edge is min(6c, max(3.5c, 1.5c·k)) — at 14 legs the cap binds at 6c while the *fair* uncertainty is tens of cents, so the pricer systematically under-demands exactly where its error is largest. Correlation underpricing (c) contributes ~1.7c — real, but third.

---

## 4. Synthesis: when the thesis holds, and what quoting this segment would require

**Luc's thesis holds if and only if the maker's joint fair is calibrated to within the retail markup.** Precisely: lay edge at k legs ≈ (1+m)^k / (1+b)^k − 1 in ratio terms, where m ≈ +2.5% to +9.6% per leg (measured, growing with k) and b = per-leg fair bias ratio (δ/p ≈ +17% to +48% at the segment's point estimates; +16% to +24% at the conservative Nov 2 δ). The thesis needs b < m. Today b > m by a factor of 2–5 at every band. So the segment is **unquotable at any config** — defaults quote nothing, the tested config quotes losers, and no gate setting fixes a fair that is wrong by more than the price is rich.

Concrete pricer changes required before this segment can be quoted safely, each tied to its measured effect:

1. **NBA marginal bias correction (isotonic/Platt recalibration of leg fairs, fit on settled legs, refreshed weekly).** Addresses the −27c bias component. Gate: quote the segment only when the corrected fairs' *joint* backtest (not just marginals) shows lay-at-market ≥ 0 on a held-out set of games — the residual (+17 to +28c after marginal correction) says marginal correction alone is insufficient evidence.
2. **Combo-level selection adjustment or a disagreement kill-switch.** The would-fill grade (−60.6c, CI excluding zero) is the segment's loudest number: when our corrected fair still disagrees with the traded price by >X, the market has been right. Until the joint backtest passes, refuse segment quotes where |traded price − corrected joint| exceeds a measured threshold rather than treating disagreement as edge.
3. **Edge demand that scales with fair uncertainty, not a 6c cap.** The ladder cap (min(6c, ·)) under-demands precisely on long combos. Scale demanded edge with k and with the legs' interpolation share (pooled/curve legs carry wider error than exact-rung legs), or equivalently cap segment quotes at the k where the joint backtest passes (today: none; optimistically 2–3 legs after correction 1).
4. **Bounded-pricing priced-share floor for this segment.** 14+ leg quotes currently rest on ~2–3 priced legs. Require priced legs ≥ half the combo (and ≥1 exact-rung anchor per game) before a bounded quote — this converts most long-combo "quotes" back into rejects, which the grades say they should be.
5. **Rung/family coverage (the adequacy fix) — only after 1–4.** Parametric ladder fits for no_rung and coverage for PRA/STL/BLK stats would raise priced share; done first, it only manufactures more biased quotes (§1).
6. **Correlation: keep the measured table; same-player pairs stay rejected in this segment** (rho 0.70 on points×threes is the one place correlation is first-order, and the segment is full of same-player stacks).

**What would change the verdict:** a held-out joint backtest (new games, post-correction fairs) where fully priced 7+ leg NBA-prop combos grade lay-at-market positive with a day-cluster CI excluding zero, and a would-fill simulation on the same fairs that is not negative. Both are computable from the production shadow tape once it exists; neither is computable from this corpus at 10+ legs, because fully priced supply there is 1 combo in 13,465.

---

## Limits and method notes

- Fully priced supply at 7+ legs is 5 combos (4 at 7–9, 1 at 10–13, 0 at 14+). All long-band decomposition numbers are therefore point estimates on tiny n; the *bounded* population (n=688–1,209 per band) and the would-fill set (n=31) carry the long-band conclusions, and they agree with the decomposition's sign.
- The segment δ (n=324 legs) is much noisier than the Nov 2 all-sport δ (n≈9k legs); the horse-race conclusion survives at the conservative Nov 2 values, which is why they are used as the floor in §3(b).
- The Nov 1–10 demand pull (74,239 combos) could not be re-accessed in this session (scratch state lost in a sandbox restart; two re-pull attempts died on Kalshi API read timeouts). Segment existence in current flow is instead evidenced by the Oct corpus (19,363 segment combos in 17 days, with NBA in season for the final 11) and the demo tape's NBA-prop dominance (its 14-leg flow was one bot repeating 3 combos — cited as shape, not volume).
- Replay grading uses taker-fee reserve at fee_mult=1.0 in `grade()`; production reserves at 0.5. The difference is <1c/contract and does not move any sign here.
- "STARTED" refusals are counted as coverage failures in the audit table for completeness; they are correct behavior (live combos on started games), and the live daemon's hot/started handling is the production analogue.
- The one DefaultCredentialsError trace in the run logs came from a code path that probes for ADC before falling back to the injected storage shim; all snapshot loads completed (650 snapshots vs 732 in the original study — the delta is the missing NFL game-line history, which does not touch NBA prop legs).
