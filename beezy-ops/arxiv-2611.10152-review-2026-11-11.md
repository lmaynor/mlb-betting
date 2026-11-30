# arXiv 2611.10152 review — "Modeling the Joint Distribution of Box Score Statistics: A Gaussian Copula Approach"

Reviewed Nov 11, 2026 (Luc shared the link with no comment). Full text read (arXiv HTML v1, all sections, tables, appendix), plus the linked code repository inspected.

## Verdict: READ ONLY

An honest, well-run methods paper that independently validates the exact copula machinery beezy's fair book already runs, and quantifies how badly the independence fallback misprices same-player joints. It contains **no market benchmark of any kind** (the author says so himself), so it cannot be evidence of an edge, and it teaches no technique beezy does not already use. Its value is corroboration plus one filed estimator for workstream G. Details and the filing destination are at the end.

## 1. What it is

- **Title:** Modeling the Joint Distribution of Box Score Statistics: A Gaussian Copula Approach
- **Author:** Kenny Watts (University of Virginia), sole author
- **Venue/date:** arXiv:2611.10152 [stat.AP], submitted 6 Nov 2026, v1. Paper itself CC BY 4.0.
- **Field:** Sports statistics / dependence modeling for NBA player props and same-game parlays.

**Claim and method, in one paragraph.** The probability that a player clears a combination of points, rebounds, and assists thresholds cannot be computed by multiplying marginal probabilities, because the three statistics are positively dependent (minutes drive all three). Watts fits a **Gaussian copula separately for each player**, with empirical marginals from that player's own game history and the correlation matrix estimated from rank-based normal scores (with a nearest-positive-definite correction), then Monte-Carlo-simulates 5,000 games per forecast to get joint exceedance probabilities. The model is **re-estimated before every game using only past games** (expanding window, first forecast at game 21), and scored by log loss on 27 player-relative threshold combinations (each stat at its Q25/Q50/Q75 from the player's own training history), against two benchmarks: the independence product of empirical marginals, and the raw empirical joint frequency. Headline result: the copula is on par or better than both benchmarks at low thresholds and clearly better at high joint thresholds, and because it is generative it can price threshold combinations the player has rarely or never produced.

## 2. The evidence, graded by beezy's bar

### Design and sample

- **n:** 207 players, approximately **22,000 player-games**, each scored on 27 threshold combinations. (The paper's §4.4 phrases this as "approximately 22,000 player-game binary outcomes"; §4.1 makes clear each player-game yields 27 binary outcomes, so the scored forecast count is ~22,000 player-games × 27 events.)
- **Windows:** seven two-season windows (2010–11, 2012–13, 2014–15, 2016–17, 2018–19, 2023–24, 2025–26), deliberately avoiding the 2020 COVID season. Sample: one starter per team taken from the first game of each window, players with at least 20 games in the window, games with non-zero minutes only; traded and injured players stay in once eligible.
- **Holdout discipline: genuinely strong for this class of paper.** Strictly out-of-sample walk-forward by construction: for game *t* ≥ 21 the training set is games 1…*t*−1 only, thresholds are computed from the same pre-game training window, and the model is refit before every game. No random split, no future information in any input. Inference is a **cluster bootstrap resampling player-runs**, so confidence intervals respect within-player dependence, and all comparisons are paired on the same player-games.
- **Leakage risks: low, and the residual ones are mostly self-flagged.** (a) Discrete marginals with ties make the copula non-unique (flagged in §2/§4.1). (b) Thresholds are interpolated quantiles, so realized exceedance rates differ from the nominal 1−α (flagged; applied identically to all three models, so the comparison is like-for-like). (c) Mild selection tilt: sampling starters from each window's first game plus a 20-game eligibility floor biases toward durable starters. (d) Probabilities clipped to [1e−6, 1−1e−6] for log loss, standard. None of these threatens the internal comparison.

### The numbers (log loss, lower is better)

Table 1 (average log loss at selected combinations):

| Thresholds | Gaussian copula | Empirical frequency | Independence |
|---|---|---|---|
| Q25, Q25, Q25 | 0.658 | 0.659 | 0.660 |
| Q50, Q50, Q50 | 0.571 | 0.573 | 0.585 |
| Q75, Q75, Q75 | 0.245 | 0.266 | 0.264 |

Against **independence** (Appendix Table 2, mean paired log-loss differences, positive favors the copula):

- Largest gain at the top corner: **PTS Q75 / REB Q75 / AST Q75: +0.0186, bootstrap p = 0.0001**. The top of the table is all multi-Q75 or Q50-heavy combos (next: +0.0167, +0.0166, +0.0165, +0.0158, all p = 0.0001).
- Text summary: improvements are statistically significant at **all but two of the 27 combinations**, with **2%–8% relative log-loss decreases at combinations with multiple Q75s**.
- Smallest gains at the bottom corner (Q25/Q25/Q25: +0.0022, p = 0.0734, not significant; Q75/Q25/Q25: +0.0020, p = 0.0480).

Against the **empirical joint frequency** (Appendix Table 3) the picture is much thinner:

- Largest gain again at the top corner: **Q75/Q75/Q75: +0.0210, p = 0.0001**, with a few multi-Q75 combos also significant (Q75/Q75/Q50 +0.0099; Q75/Q50/Q75 +0.0087; Q50/Q75/Q75 +0.0084).
- Most low and mid combinations are **statistically indistinguishable** (p-values up to 0.98), and two are trivially negative (Q75/Q50/Q25: −0.000079, p = 0.914; Q75/Q25/Q25: −0.000705, p = 0.209). In other words: where history is dense enough to count, counting ties the model; the copula earns its keep only where joint events are rare and the empirical frequency is noisy or zero.

**Calibration (§5.1):** the copula and empirical models are well calibrated against outcomes; the independence model **systematically under-predicts joint exceedance probabilities**. §5.2's relative-density plots show the copula-to-independence probability ratio rising as quartile levels rise (qualitative in the text; no exact ratios printed).

### The market-relative result: there is none, by the author's own statement

No odds data appears anywhere in the paper. No closing or soft benchmark, no CLV, no ROI, no AUC, no accuracy-versus-market figure. The two benchmarks are statistical straw baselines (independence, raw frequency), not prices. The author states the gap himself in §7:

> "Finally, we evaluate player-relative quartile thresholds rather than the absolute lines offered by sports books, so we have not tested out performance against market implied odds."

Under beezy's bar this caps the paper at methods evidence. The wave-3 AUC concerns do not even arise: there is no discrimination metric to discount, only honest log-loss comparisons against non-market baselines. The thresholds are also **player-relative quartiles, not book strikes**, and the marginals are **the player's own history, not market-implied probabilities**. Beezy's fair book inverts both choices (market marginals in, measured dependence on top), so even the copula's absolute log-loss levels (e.g. 0.245 at Q75³) are not comparable to any beezy number.

### Stated limitations (§7)

- Model uses only the player's own history: **no opponent, minutes, or pace conditioning**. The author suspects conditioning on predicted possessions would improve the joint estimates, since playing time is the main driver of the dependence.
- Gaussian copula imposes symmetric dependence and zero asymptotic tail dependence; Gumbel copulas and player-varying dependence structures were tried and gave **no clear improvement**, so Gaussian was retained.

## 3. Mapping to beezy's live threads

- **SGP and correlation / workstream G (per-book SGP fingerprints): DIRECT TOUCH, adopt as corroboration and one filed estimator.** The estimator is the same family beezy already runs: Gaussian copula over rank-based normal scores with a nearest-PD fix (the `Matrix::nearPD` step here is the same correction in beezy's Oct 19 DK reverse-engineering handoff). Three usable outputs:
  1. **Quantified independence bias.** A large-n, strictly out-of-sample demonstration that pricing positively dependent same-player joints at independence **understates** the joint probability, with the understatement growing toward the tail (paired log-loss gains up to +0.0186 vs independence at the Q75 corner; independence visibly miscalibrated downward in §5.1). This is independent academic backing for the rule already shaping G's proxy hierarchy (and the prpr writeup's expensive lesson): raw independence is never an acceptable terminal proxy for same-player positive pairs. It is a biased price, not a neutral default. (Cross-game pairs are a different population; beezy's measured cross-game lift of 1.016× stands untouched.)
  2. **A class-1 realized-rho estimator at per-player resolution.** The paper estimates the within-player correlation structure for **points × rebounds, points × assists, rebounds × assists** from public box scores alone. Beezy's measured same-player table comes from settled Kalshi combo flow and covers other pairs (headline: NBA pts × threes rho 0.70). This estimator is an independent cross-check and a coverage backfill for NBA same-player PRA-family cells if G's source triage finds those cells thin in settled flow. It also produces per-player matrices where beezy's table is pooled, which is the resolution a fingerprint comparison eventually wants.
  3. **The empirical-frequency caution, in the other direction.** Against raw joint counts the copula only wins at high thresholds and ties elsewhere. Translated to G's hierarchy: where settled flow gives a cell dense counts, counts govern; the copula layer should price only where counts are thin or the combination is unobserved. The paper is evidence for that ordering, not for modeling everything.
  - **Reject:** any use of this paper as evidence about book SGP pricing. It never observes a price, its strikes are quartiles rather than lines, and its marginals are player history rather than the market's. It validates the dependence layer of a fair book, not the fair book.
- **Residual modeling / calibration: minor corroboration, no change.** The calibration result (dependence modeling removes a systematic under-prediction; independence is the miscalibrated model) is consistent with beezy's doctrine that the copula is a calibration component of the fair book. The paper is deliberately market-free, so it says nothing about market-anchored residual modeling (Argon's Pack 4 direction). No build changes.
- **Alt ladders (workstream F): indirect filing only.** The generative property the paper leans on (a fitted joint prices any threshold combination, including never-observed ones) is the same property a ladder fit needs to price off-main rungs and the `no_rung` gap. But the paper prices quartile tails of a player's own distribution, not book rungs, and reports no tail results beyond Q75 in numbers (appendix figures only). Nothing here measures rung mispricing or staleness. File the reference; the audit's verdict still has to come from ladder data.
- **Soft-book screening: no touch.** No prices, no books, no screen.
- **CLV banking: no touch.** No odds are recorded at any timestamp.
- **Saves / SOG workload family: no direct touch.** NBA box scores only, and minutes are explicitly excluded as an input. If anything the paper marks beezy's advantage: the author's own named first improvement is conditioning on playing time / possessions, which is the workload variable the saves and SOG models already carry. No action.
- **NFL derivatives: no touch.** Single-sport (NBA), no period or team-total markets.
- **Kalshi surfaces (RFQ / resting): indirect only.** The combo pricer's joint math is this paper's math, and the independence-bias magnitudes are a reminder that any same-player combo cell priced at independence is priced low. Argon's Candidate 2 already grades same-player pairs on measured rhos rather than independence, so no gate changes. The paper has no fills, no queue mechanics, and no bearing on the −40.6c would-fill (crossing-print) result or the resting-seat question.

## 4. Verdict and filing

**READ ONLY.** Not STEAL: the technique (Gaussian copula, rank normal scores, nearest-PD, Monte Carlo joints) is already beezy's production technique, and the paper contains no market-relative number that could change a build, a gate, or a price. Not SKIP: it is the rare public artifact with strict walk-forward discipline and paired, cluster-bootstrapped inference on exactly beezy's dependence question, and its two directional results (independence understates same-player joints, worst in the tail; raw counts tie the model wherever counts are dense) both bear on a live design.

**Filing destination:** workstream G's deliverable (~/workspace/beezy/sgp-proxy-sweep-2026-11-11.md) and the measurement backlog, as:

1. Methods corroboration for the copula layer of the fair book, with the independence-bias magnitudes (+0.0186 paired log loss at the Q75 corner; 2%–8% relative gains at multi-Q75 combos; n ≈ 22,000 player-games) cited as the external justification for the hierarchy's no-raw-independence rule on same-player pairs.
2. The counts-vs-model ordering: copula prices only where settled-flow counts are thin; counts govern where dense.
3. **Conditional measurement step (the one concrete action, deliberately gated):** if G's source triage finds NBA same-player pts/reb/ast cells thin in settled combo flow, estimate per-player realized correlation matrices for those three pairs from hoopR box scores using this paper's exact estimator (expanding window, rank normal scores, nearPD), and compare against the flow-measured table before any cell is priced off them. Cheap, free-data, and pre-specified; run only on that trigger.

## 5. Reproducibility

- **Data:** NBA player box scores via the R package **hoopR** (`load_nba_player_box`, ESPN-derived), regular season, the seven windows above. Free and fully backfillable: **class 1**. No odds data of any kind, so nothing forward-only is required to reproduce it.
- **Code:** public at **github.com/kennyws/NBA_Copula_Project** (linked from the paper's appendix). Real wiring, not a shell: `scripts/Main_script.R` (~27 KB) implements the paper's design verbatim (same seven run periods, 2020–21 excluded, non-zero-minutes filter, the three forecasters), plus a plotting script and a `plots/` directory. 9 commits, created Sep 9, 2026, head `8e1348e`, 0 stars / 0 forks. **No LICENSE file** (GitHub license API returns 404): the paper is CC BY 4.0, but the code carries no license, so read-and-reimplement is the route, not reuse. Minor hygiene notes: `.DS_Store` and `.Rhistory` committed.
- **Compute:** trivial. Per-player fits over at most a few hundred games each, Monte Carlo B = 5,000 per forecast, R with `copula` and `Matrix`. Laptop-scale; nothing like the Mac-heavy quant jobs.
