# SGP Joint Pricing Study — Can Our Play-by-Play Layer Price Combo Joints Well Enough to Take the Other Side of Kalshi RFQ Combos?

Nov 30, 2026. Analysis only: no orders, no quoting, no lane or quoter code touched.
Code and outputs: `~/workspace/beezy/sgp-joint-study/` (scripts + `repricing_output.csv` + `repricing_summary.json` + `pair_proof.json` + `corr_classes.json`).

## Verdict in plain words

Our play-by-play layer prices joints far better than the consensus copula the old quoter used — on the deep same-game prop parlays that dominate the tape, the old joint overstates the true hit chance by roughly one hundred times (8.4% priced vs 0.07% measured), and the market's own prints (0.40%) sit between us and the old price, much closer to us. But on those same deep parlays there is almost no money to take: the trades clear with the NO side at about 99.6 cents against our fair of about 99.9 cents, a third of a cent of gross edge, which is inside our own model error at that scale and below any sane fee-plus-margin bar. The place a fundamental joint actually disagrees with executed prices by real cents is the short end — 2 to 4 leg combos, the exact slice the Dec 3 gate already scopes — where our fair sits a median of about 10 cents above the executed NO price, versus the old fair's roughly zero. That evidence is one day deep and only seven distinct positions wide, so it does not pass the gate. It is, however, the first non-circular evidence that a fundamental joint changes the combo picture at all, and it points the retest at the short scope, not at the deep SGPs the original thesis favored. The deep end fails on price level (99.6c prints), not on probability: in probability space the market overpays for deep SGPs about six-fold against our measured joints, and there is no way to collect a probability ratio on a contract that already costs 99.6 cents.

## Assets verified on disk

- **RFQ tape (as extracted by the Nov 29 diagnosis):** `tape-join-work/diag_rows_clean.json` + `diag_rows_overnight.json` — 21,362 unique RFQ fires after dedupe by rfq_id (the two files overlap by 223 combos), 1,043 with executions. Legs carry settle keys, consensus marginals, strikes, sides; combos carry the old quoter's bar and the consensus joint. Raw recorder records (`tape-join-work/tape/` + `tape2/`) carry full leg tickers; the join recovered leg tickers for **1,043 of 1,043** executed combos.
- **NBA data layer:** games / team_game_stats / pretip_fundamentals (2022-23 through 2025-26), cleaned events (4 seasons), possessions with on-court lineups, and the 2026-27 PBP (`holdout/ramirobentes/pbp_regular_2027.parquet`, Oct 20 through Nov 28), which is the only local source of Nov 28 finals and player lines. `games.parquet` lists the Nov 27-28 games but its final-score columns are empty for them; finals were recovered from the PBP running score and validated exactly (below).
- **What does not exist:** there is no possession Monte Carlo engine on disk. The NBA live port is a design ruling (RUL-20261129-nba-live-port-design) plus a Stage 0 audit; the joint machinery in this study was built new from the training layer, as an empirical joint, not found.
- **Settlements:** the tape's NBA executions are all on the five Nov 28 games (ORL 116 @ WAS 91, BKN 118 @ CHA 116, IND 107 @ CHI 108, OKC 111 @ MIL 119, PHI 93 @ HOU 131). Player points summed from the PBP equal the final score exactly for both teams in all five games. Nov 29 NBA games appear in priced combos but their finals are banked nowhere local — those combos are priced but unsettleable. NFL and NHL legs have no local settlement source in this study.

## Part 1 — Game-line joints from co-occurrence

Method: pregame expected points from rolling-10 team form (offensive/defensive rating and pace, prior games only), fit on 5,176 training-era games. The joint is the **empirical distribution of residual pairs** (actual margin minus expected margin, actual total minus expected total), resampled — every spread/total/moneyline combination for a game is priced off the same simulated (margin, total) draws, so dependence comes from the data, never from multiplying marginals.

Measured structure:

- Margin residual: mean +2.2 pts (the home-court bias the raw form model omits; the resampled pool carries it, so priced joints include it), std 14.4 pts. Total residual: mean −0.2, std 18.9 pts.
- **Correlation between the margin residual and the total residual: 0.000.** Given the pregame means, whether a game goes over its total says nothing about who covers. The dependence that matters inside a game-line SGP is margin-with-margin (moneyline and spread are two reads of one draw), and the bootstrap prices that exactly.
- Calibration (900-game training sample): win-probability Brier 0.2186 vs 0.25 for a coin. Mild under-confidence at the extremes (top bin: predicted 0.77, realized 0.86) — our favorites are slightly better than we price them. This bias matters for Gate 1 (below) and it slightly *raises* our NO fairs on favorite-heavy bundles; the repricing results should be read with that tilt named.

## Part 2 — The owner's pair: big-man points + point-guard assists

71 team-season pairs (each team's top assist-rate guard and top-scoring big by a rebound-rate/shot-profile screen), games where both played at least 80% of their normal minutes, 2022-23 through 2025-26. Lines set at each player's own median (the .5 line just under it), so each marginal is near 50% and the independence price is near 0.25.

- **Measured joint 0.339 vs independence 0.312: a mean gap of +2.7 probability points (median +3.3), positive in 73% of pairs.** At 40th-percentile lines (marginals near 60%) the gap is +1.7 points. Game-level count correlation between the big's points and the PG's assists: 0.145 on average.
- **Mechanism:** the PG delivers 31.8% of the big's assisted field goals on average. Split by that share: high-share pairs (median split) gap **+3.4 points** (83% positive, count corr 0.18); low-share pairs **+2.0 points** (63% positive, corr 0.11).
- **Roll finisher vs post scorer** (split by the big's own assisted-FG share): finishers (≥55% assisted, 56 pairs; e.g. Holmgren with Gilgeous-Alexander, Embiid with Maxey) gap **+2.9 points** (median +3.5, corr 0.151); post scorers (<55%, 15 pairs; e.g. Antetokounmpo with Holiday/Lillard, Banchero with Fultz) gap **+2.2 points** (median +1.5, corr 0.122). The direction matches the hypothesis but the split is modest — most qualifying bigs are finishers by this measure, and the stronger gradient is the direct PG-to-big assist share, not the big's style alone. One definitional artifact, stated for the record: in Denver the screen names Jokić as the "point guard" (he is the assist leader) with Gordon as the big, and that pair's gap is negative (−8.4 points); hub-big offenses invert the pair's roles.
- In price terms: on a two-leg SGP priced at independence (0.312), the measured joint (0.339) is worth about **+2.7c per contract** of YES value the independence price misses — the same order as the entire edge the old quoter demanded. Independence is not a harmless default for linked pairs; it is a mispricing with a sign.

## Part 3 — The correlation structure of prop legs generally

Latent correlations from hit indicators at each player's own median line, pooled over rotation players (minutes ≥ 15), 2022-26, converted to Gaussian-copula rho by the tetrachoric identity (exact at median splits). n ≈ 266k same-team pairs and 299k opponent pairs per class; n ≈ 75k player-games for same-player classes.

| Pair class | rho |
|---|---|
| Same team, same stat: assists / rebounds / points / threes | −0.004 / +0.003 / −0.021 / −0.009 |
| Same team, cross stat: points–assists / assists–threes | +0.054 / +0.050 |
| Same team, other cross pairs | −0.019 to +0.017 |
| Opponents, any pair | −0.013 to +0.015 |
| **Same player: points–rebounds / assists–rebounds / points–assists** | **+0.242 / +0.166 / +0.140** |
| Same player: points–threes (mechanical) | +0.656 |

Read against the Nov 29 diagnosis yardstick on identical marginals: the old consensus joint priced the deep cluster regime at an implied correlation of **0.66**; the market's prints imply **0.103**; **play-by-play co-occurrence says generic teammate legs are effectively independent (rho ≈ 0.00–0.05)**, with real correlation concentrated in exactly two places — the same player's bundled stats, and specific assist-linked pairs (Part 2). The market's 0.103 is much closer to the truth than our 0.66 was, and if anything still slightly rich. The fixed-pool intuition (teammates compete for rebounds and assists, so legs should be *negatively* correlated) does not survive measurement either: the pool effect and the shared-pace effect cancel to zero at median lines.

## Part 4 — Repricing the tape

Coverage. Of 21,362 unique fires, our NBA pricers cover the game-line (651) and prop (5,058) classes with all legs priced: **26.7% of flow** (59.1% of fires carry NFL/NHL legs; 13.2% are NBA with unpriced legs; 1.0% mixed). Of 1,043 executed combos, **830 (79.6%) are priced** with a fundamental fair (744 prop, 86 game-line) and **666 are also settled** (the 164 priced-but-unsettled are Nov 29 NBA games with no local finals; 213 executed combos are unpriceable here: 157 with non-NBA legs, 42 NBA with unpriced legs, 14 mixed).

Three-way price comparison (means over the 666 priced-and-settled combos; joints are YES probabilities):

| Class | Old consensus joint | **Model joint (PBP)** | Market joint (executed) | Realized hit rate |
|---|---|---|---|---|
| Prop SGPs (n=586) | 0.0867 | **0.0051** | 0.0084 | 0.0068 (4 hits) |
| Deep prop SGPs, 8–10 legs (n=554) | 0.0839 | **0.0007** | 0.0040 | 0.0000 (0 hits) |
| Game-line combos (n=80) | 0.1176 | **0.0719** | 0.1133 | 0.0000 (0 hits) |

The old joint is not a little wrong on deep SGPs; it is two orders of magnitude wrong, and taking YES against it (the old fair's own signal) fired 578 times on this sample and lost −0.66c per fired contract. Our model joint tracks the market joint within a factor of two everywhere and sits *below* it on deep SGPs: in probability space, executed deep-SGP prices overpay for YES roughly six-fold against measured co-occurrence.

Graded taking rules (per contract, Kalshi taker fee 0.07·P·(1−P), fire only when fair minus price exceeds fee + 2c, settled):

| Rule | Fires | P&L | Per fired |
|---|---|---|---|
| **Model fair, take NO** | 31 | **+$5.33** | +17.2c |
| Model fair, take YES | 15 | −$1.61 | −10.7c |
| Old fair, take NO | 2 | −$1.49 | — |
| Old fair, take YES | 578 | −$3.82 | −0.66c |
| Always take NO (baseline, no fair) | 666 | +$9.19 | +1.38c |

By depth (model NO rule): game-line combos 28 fires, +$6.66 (+23.8c/fire), **all cross-game** — the tape contains zero executed same-game game-line SGPs, so the game-line SGP cell of the owner's thesis is empty in this data. Prop SGPs: 3 fires, −$1.33 (the same two-leg Tre Jones points+assists combo twice — it hit both times, −74c each — plus one 16-leg combo, +15c). **Deep prop SGPs (8–10 legs): zero fires.** Their median gap is +0.30c (mean +0.33c); 98% clear the fee alone and 0% clear fee + 2c. There is no rule at a sane threshold that trades them, because the NO already costs 99.57c against a 99.90c fair.

Concentration warnings, which cap how much of this is evidence: the 31 model-NO fires are **9 distinct leg sets** (the top 3 sets are $4.43 of the $5.33), and the game-line fires are bundles of the same five Nov 28 moneylines in different subsets. On those five games, the tape's 343 sided moneyline legs realized a **28.6%** hit rate against a 54.0% consensus price and our 48.6% — the creators' favorite legs lost together on one night (home teams went 2–3, with Washington, Charlotte and Oklahoma City all losing as popular sides). Shorting creator bundles won because of that night, and the always-NO baseline (+1.38c/contract) profits from the same single outcome vector. None of the NO profits are 31 independent observations; they are closer to five.

The Gate-2-shaped cut (2–4 legs, 0 unpriced legs, executed NO ≤ 88c): 30 graded combos. Median (model fair NO − executed NO) = **+10.33c**, against −0.19c for the old fair on the same rows and −2.51c for the old fair in the Nov 29 kill screen's scope. The model NO rule fires 22 times there: +$3.82, 90.9% win rate — on **7 distinct leg sets**, one day.

## Verdict against the Dec 3 combo re-entry gates

The retest (one 48-hour micro-stakes run, caps $25 Tier A / $100 aggregate, 2–4 legs, 0 unpriced legs, NO ≤ 88c, >3c breaker live) requires all four gates cleared by Thu Dec 3, 5:00 PM CT, with ≤4h of combo code and zero singles delay, else combos shelve until after Feb 14, 2027.

- **Gate 1 — leg calibration (≥500 legs/family over ≥3 days, bias within ±0.5c against the sharp close and outcomes): NOT PASSED, and this study does not pass it.** What it adds: our fundamental game-line marginals are now calibrated on 5,176 training games (Brier 0.2186; a real but imperfect edge, with up to ~9 points of under-confidence in the top probability bin), and the correlation layer the old pricer got wrong is now measured from co-occurrence. What is still missing is the gate itself: a leg-level closing panel joined to tape legs over ≥3 days. It was unmeasurable for Nov 28–29 (the odds library ends Nov 26); the BestBook capture banked since Nov 29 makes it buildable for future slates only. Our prop fairs in this study deliberately keep consensus marginals — the correlation is ours, the legs are still the book's — so Gate 1 remains the binding missing piece for props.
- **Gate 2 — held-out executions (≥250 executions / ≥50 tickers / ≥3 days; win rate ≥20%; median fair-minus-print gap inside +1.5c to +3.0c): NOT PASSED.** One day cannot satisfy a three-day gate, and the in-scope sample is 30 executions, not 250. The single-day analog is nevertheless the strongest combo evidence we have produced: under a fundamental fair the in-scope median gap moves from the old fair's −2.51c (kill screen) to **+10.33c** — note, *above* the gate's +1.5 to +3.0c band, not inside it. The band was written for a maker fair that should sit slightly above prints; a fundamental fair that disagrees with prints by 10c on 7 distinct positions is a different claim than the gate contemplated, and grading it requires the multi-day sample, not a band check. Win rate 90.9% clears its bar trivially and means little at this concentration.
- **Gate 3 — closing markout on won fills (mean net ≥ +1.0c, game-clustered 95% lower bound > 0): UNGRADEABLE, unchanged from the kill screen.** No timestamped closing leg panel is joined to these fires; the recorder's leg quotes are stamped at RFQ creation, not at the close. Settlement P&L is not a substitute — on this sample it is five games wearing 666 costumes. Missing: a closing leg-panel capture for RFQ legs (poll the leg markets into the close), which is a build, and until it exists Gate 3 cannot be evidenced by anyone.
- **Gate 4 — toxic-tail bounds and a live kill-switch: PARTIALLY INFORMED; the switch itself is still unbuilt code.** The study supports three specific bounds if a retest is ever authorized: (1) exclude 8+ leg prop SGPs on economics, not toxicity — the extractable edge at prints (≤0.5c) is inside model error, so quoting there earns nothing measurable while carrying the full joint-model tail; (2) cap exposure per leg set and per game, not per RFQ — the fired book in this grading was 9 leg sets and 5 games, and two of the three prop fires were the *same* combo under two RFQ ids, so leg-set dedupe is a correctness requirement, not a nicety; (3) same-player bundles (points+assists and kin, rho 0.14–0.24) are the one prop population with real positive correlation — they are where a YES-side price built on independence is most wrong, in the direction that hurts a NO seller least and a YES buyer most; the Tre Jones loss (−74c ×2) is the sample's illustration.

**What remains missing for the 48h retest, as a checklist:** (a) two more slates of tape graded this way — the repricer and settlement machinery now exist and rerun in minutes, but the days do not; whether recorder banking continued past Nov 29 is a factual prerequisite to confirm before Dec 3; (b) the Gate 1 closing-panel join, buildable from BestBook's banked leg prices for slates from Nov 30 onward; (c) a closing leg-panel capture for Gate 3; (d) quoter integration of the fundamental pricers — this study's code is offline research code, and wiring the bootstrap/copula pricers, leg-set dedupe and per-game caps into the quoter is real work that does not fit the ≤4h constraint as scoped; (e) an owner scope decision: the evidence supports the ruled 2–4 leg scope and contradicts the deep-SGP version of the thesis (the deep end's edge is real in probability and uncollectable in cents), so a retest aimed at deep SGPs would need the gate text itself amended, on economics this study measured, not on the original intuition.

## Limitations

One tape day (Nov 28 games, graded; Nov 29 NBA priced but unsettled for lack of banked finals). Executions are prints, not mids — every "market joint" inherits the print premium the diagnosis flagged. The prop copula transports median-split latent correlations to extreme marginals (the tape's legs are often 0.7–0.9 overs); that transport is the standard Gaussian assumption, labeled, and it is also why the deep-SGP fair (0.07%) should be read as "order 0.1%" rather than a point estimate — the conclusion (edge ≤0.5c) survives any plausible perturbation, since even the market's own 0.40% joint leaves only 0.4c. Assist attribution in the training events matches ~95% of credited assists to a rostered teammate (the rest are name collisions); minutes conditioning uses the possessions layer's resolved lineups, which cover roughly three quarters of team-games sanely. Steals legs (2 in the executed set) settle from PBP turnover credits and are the least certain settlements here. Fees use the standard Kalshi taker schedule 0.07·P·(1−P); at the deep-SGP price level the fee is ~0.03c and immaterial next to the +2c bar.
