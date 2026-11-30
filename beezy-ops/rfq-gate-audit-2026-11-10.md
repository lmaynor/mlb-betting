# Kalshi RFQ gate-by-gate audit — 2026-11-10

Question (Luc, Nov 10, 2026): the gates are very strict and are choking the whole operation. Tested gate by gate against the demo tape, the Nov 3 production leg-coverage replay, and the Nov 2 calibration study. Read-only: no code changed.

Companion docs: `~/workspace/beezy/rfq-status-audit-2026-11-10.md`, `~/workspace/beezy/rfq-demo-tape-economics-2026-11-10.md`; repo docs `docs/analysis/kalshi_rfq_combo_lay_2026-10-25.md`, `docs/analysis/kalshi_rfq_leg_coverage_2026-11-03.md`, `docs/analysis/market_making_2026-10-12.md`. Code: `ev/kalshi_rfq_pricer.py` (`PricerConfig`), `ev/kalshi_rfq_replay.py` (`MEASURE_CFG` / `QUOTE_CFG`), `scripts/kalshi_rfq_daemon.py`, `deploy/setup_kalshi_rfq_recorder.sh`.

## Verdict on the hypothesis

**Mostly wrong as stated, right about two specific gates, and right about a third thing Luc did not name: the pricer defaults.**

* Of the demo funnel's 99.41% rejection, ~97 points are `REJ_COMBO_LEG_UNVALIDATED`, and inside that bucket the per-leg diagnostics split roughly **92% coverage failures** (unknown series, sport not covered, no rung, unparseable ticker: no price exists at any gate setting) to **~8% gate failures** (stale 399 legs, low books 101 legs, dispersion ~0). Loosening every leg gate to zero would move the demo quote rate from 0.59% to at most ~1–2%. The choke there is missing price sources, not policy.
* On the production replay, 41.3% of all combos contain a leg from a sport with no source at all and only 4.0% are fully priced. Same conclusion at the leg level: coverage first.
* **But** in the production quote-pass pool (76,246 combos with at least one banked leg), two pure-policy gates reject more combos than the pricer quotes: the longshot cap kills 19.6% and the same-player rejection kills 7.4%, against a 17.7% quote rate. Those two are real policy chokes with measurable tradeoffs (below).
* And the shipped **pricer defaults** (`allow_same_game_combos=False`, `max_unpriced_legs=0`) are far stricter than the configs that produced every measurement in the repo (replay `QUOTE_CFG` and the recorder both run SGP on, `max_unpriced_legs=16`). Run at defaults, the pricer would refuse the same-game segment, which is the only segment with a positive lay point estimate (+12.5c), and the bounded quotes, which are the majority of what prices. The defaults were never the tested configuration.

**Decomposition of the rejection (the headline table)**

Demo tape, 2,730 RFQs (23.8 h, Oct 26–27, 2026; recorder config: SGP on, max_unpriced 16):

| Bucket | Share of all RFQs | Type |
|---|---:|---|
| QUOTE | 0.59% | — |
| Leg unvalidated, of which coverage-type leg failures | ~89% of RFQs (2,636 rejects; ~92% of diagnosed leg failures) | **Coverage** |
| Leg unvalidated, gate-type leg failures (stale / low books / dispersion) | ~7–8% of the leg failures | Policy |
| Not longshot (p_cons > 0.35) | 2.12% | Policy |
| Single-leg off | 0.37% | Policy (measured −EV, §11) |
| SGP disabled | 0.37% | Config artifact (one execution ran without the flag) |

Production replay, 169,186 settled combos / 1,248,194 legs (Oct 16 – Nov 1, 2026):

| Bucket | Share | Type |
|---|---:|---|
| Contains ≥1 uncovered-sport leg (NCAAF 19.4% of legs, soccer 14.7%, MLB/specials) | 41.3% of combos | **Coverage** |
| No snapshot within window (replay archive artifact; live analogue is banking cadence + staleness) | 17.7% of combos | Data / cadence |
| Fully priced | 4.0% of combos | — |
| Quote-pass pool (76,246 combos with ≥1 banked leg), `QUOTE_CFG` outcome: LEG_UNVALIDATED 55.0% | mostly unpriced legs (coverage), gate split not recoverable from replay aggregates | Mixed |
| Same pool: NOT_LONGSHOT 19.6% | | **Policy** |
| Same pool: SGP_SAME_PLAYER 7.4% | | **Policy** |
| Same pool: QUOTE 17.7% (majority bounded) | | — |
| Same pool: LOW_ROI + NO_EDGE + residual | ~0.3% | Policy, negligible |

## Method and limits (read before trusting any counterfactual)

* The replay harness grades two ways: lay at the traded price (market benchmark) and would-fill at our bid (a fill is assumed when our `no_bid` ≥ the traded NO price; no queue or competition modeled). Would-fill is the adverse-selection-inclusive number and it is **−21.5c/contract (n=450, day-cluster 95% CI [−31.4c, +4.5c])**; excluding the two heaviest fill days it is −4.5c (n=119, CI [−35.6c, +15.4c]). 74% of fills fall on two days. Every counterfactual below inherits this fragility.
* Exact per-gate counterfactual reruns (same corpus, one config knob changed) were **not** executed: the corpus (`combos_full.jsonl`) and the point-in-time snapshot cache live in GCS / the earlier session, not in this workspace (reproduce commands in the coverage doc §10; needs GCS read access). Where a gate's counterfactual cannot be priced from the published segment grades, this audit says so and names the missing data instead of inventing a number.
* The replay's `QUOTE_CFG` already differs from pricer defaults: SGP on, `max_unpriced_legs=16`, staleness replaced by the 2400 s snapshot-age cap. Comparisons against "the gates" below state which config each number comes from.
* Replay grading uses the taker fee at `fee_mult=1.0`; production config now reserves at the maker-based 0.5. Grading is therefore conservative on fees.
* Marginal calibration fact that cuts across several gates (Nov 2 study, 8,881 settled legs): realized outcomes ran **above** our fair p in the mid bins (NFL +2 to +5 pts, NBA +9 to +13 pts for p in 0.35–0.80). Our leg fairs err low, not high. That makes several "conservative" gates less protective than they look, and it is the backdrop for the would-fill result: fills traded at mean yes price 0.535 against our p_true 0.197 and hit 46.9%.

## Per-gate findings

### 1. Leg validation / coverage (`REJ_COMBO_LEG_UNVALIDATED`, `max_unpriced_legs`)

* **Parameter:** any leg unmapped, thin, dispersed, stale, hot, or of unknown side rejects the whole combo, unless the leg is dropped under `max_unpriced_legs` (dropped leg = sound upper bound on P(YES)). Pricer default 0 (strict); daemon env default 0; recorder script 16; replay `QUOTE_CFG` 16; demo recorder ran 16.
* **Protecting against:** pricing a joint probability off a leg we cannot value. No incident; it is the fail-closed design axiom of the whole pricer.
* **Flow killed:** this is the funnel. Demo: 96.56% of RFQs. Replay quote-pass pool: 55.0%. But the leg-level split (demo `legs_status`, top failures: unknown_series 2,866; unmapped/no-reason 1,557; sport_not_covered 545; no_rung 531; not_a_prop_ticker 319) shows ~92% of the failures are **no source exists** (see §2–§4 for the three gates that make up the other ~8%).
* **Counterfactual (strictness):** bounded combos (some legs dropped) are the majority of the replay's 17.7% quote rate; fully priced combos are 4.0% of the corpus and 2,822 graded in the quote config. Tightening 16 → 0 therefore destroys roughly three quarters of quotable volume. What it buys: the bounded population grades **+0.6c/contract at market (n=27,688, CI [−5.1c, +6.6c])**, i.e. flat, not negative; by leg count +7.4c (2–3 legs), +3.9c (4–7), +1.7c (8–15), **−1.0c (16+)**. The risk in bounded pricing is not the dropped legs (upper bound is sound); it is that the bound gets loose as the priced share shrinks.
* **Verdict:** the strict default is the miscalibration, not the recorder's 16. Keep bounded pricing, but condition it on priced share rather than a flat count (e.g. priced legs ≥ half the combo, or ≤4 unpriced when k > 8) to cut the 16+ tail that grades negative. This is a config-shape change, not new risk appetite.

### 2. Minimum books (`min_books = 2`)

* **Parameter:** a leg needs ≥2 books in its de-vigged consensus. Single-book exact rungs exist in the prop index and surface with `n_books=1` precisely so this gate can name them.
* **Protecting against:** a one-book "consensus" (that book's opinion, no cross-check, no meaningful dispersion). No measurement or incident; scaffolding default, self-labeled UNVALIDATED. Was 3 until Oct 26, 2026, widened to 2 with no outcome data, only funnel reasoning.
* **Flow killed:** demo leg failures: low books 101 of ~6,318 diagnosed failures (~1.6%). Replay: not separately recoverable (collapses into LEG_UNVALIDATED).
* **Counterfactual (→1 where a sharp book exists):** buys ~1–2% more legs on demo mix; combo-level effect small because a combo needs every leg. Economics unpriced: a single sharp book's two-sided de-vig is a defensible fair, but there is no measurement of its error versus the 2+ book median, and dispersion becomes vacuous (0 or undefined) so gate §3 silently stops applying to those legs. **Data needed:** leg-level calibration of 1-book fairs vs settled outcomes on the 8,881-leg corpus, split by book.
* **Verdict:** minor lever, small buy, unmeasured cost. Not in the top three.

### 3. Dispersion (`max_disp = 0.08`)

* **Parameter:** leg rejected if the MAD (or max−min) of per-book fair probabilities exceeds 0.08. Interpolated rungs carry synthetic dispersion: anchor MAD + 0.02 per SD of distance from the nearest quoted line (game legs and ladder fits), so distant rungs can trip this gate by construction.
* **Protecting against:** pricing off a book set that disagrees with itself, the classic stale/erroneous-line signature. No measurement; scaffolding. Widened 0.06 → 0.08 on Oct 26, 2026 for funnel reasons only.
* **Flow killed:** effectively zero on the demo tape: dispersion does not appear in the leg-failure histogram at all (below the 101-count low-books line). Replay: not separately recoverable.
* **Counterfactual (→0.12):** buys ~nothing measurable on observed flow. The legs it would admit are disproportionately interpolated rungs whose dispersion is a modeling artifact (distance padding), plus genuinely split books. **Cannot be priced from the corpus aggregates; data needed:** a replay variant recording per-leg disp for rejected combos, or production shadow tape with per-leg status (the tape format already stores it).
* **Verdict:** not a choke. Leave it; revisit only if shadow tape shows it binding.

### 4. Staleness (`max_staleness_sec = 1500`)

* **Parameter:** leg rejected if its consensus is older than 1,500 s. Replay substitutes a 2,400 s snapshot-age cap by design.
* **Protecting against:** quoting off a moved line, the primary adverse-selection channel for a consensus pricer. Motivated by feed cadence, not by an outcome measurement: widened 600 → 1,500 s on Oct 26, 2026 because feeds refresh every 10–15 min and 600 s "rejected live legs part of every cycle." UNVALIDATED.
* **Flow killed:** this is the one leg gate with a real live cost, and it is structural: BestBook game rows refresh hourly, so banked game legs pass only ~25 of every 60 minutes (coverage doc §7, confirmed in code review); the live ParlayAPI pull under the 120-credit/day budget stretches to ~1.8 h, stale on arrival most of the time. Prop banks run ~10–14x/day for NBA/NHL since Oct 29 (2x/day before), the NFL sweep ~30 min on game days. Demo leg failures: stale 399 (~6.3% of diagnosed failures), and because a combo needs **every** leg fresh, the combo-level kill is larger than the leg share; the demo tape does not decompose it exactly.
* **Counterfactual (→3600 s):** for game legs it roughly doubles-to-triples the usable window (up to the full hour between BestBook refreshes). For props it buys little (bank cadence, not the gate, binds). Economics: **cannot be priced from this corpus.** The replay deliberately neutralized staleness (2,400 s cap; the coverage doc notes results at a 40 min age cap are the same sign), and there is no production tape with markouts (the follow-up trade matcher is broken for combos, audit gap 12). The cost mechanism is real, though: the would-fill population (−21.5c) is precisely "the market disagreed with our consensus," and a staler consensus manufactures that disagreement. **Data needed:** production shadow tape with per-leg age at decision plus fixed follow-up matching, graded by age bucket.
* **Verdict:** the highest-value *live* loosening candidate on volume, and the one with the least measured cost. Loosen for game lines only (3600 s), keep props at 1500 s, and grade it on the shadow tape before it ever quotes. Do not loosen blind.

### 5. Blend sanity / winner's-curse guard (`model_guard = 0.15`)

* **Parameter:** if |p_model − p_cons| > 0.15, the model is ignored and the leg prices off pure consensus. It never rejects a leg.
* **Protecting against:** the winner's curse (a model far from 4+ books is usually wrong, not brilliant). The blend underneath it **is** measured: walk-forward blend weights from the Oct 15, 2026 BettingPros study (NBA rebounds c=0.19, threes 0.28, assists 0.18, points 0.07, pra 0.05; NHL sog 0.30; every NFL stat c=0, i.e. pure market), and `market_blend_prob` additionally clamps any blend shift to ±0.08, so the guard at 0.15 binds only after the clamp has already limited the damage.
* **Flow killed:** ~zero, by construction of the current flow: NFL/NBA prop legs resolved from tickers carry `p_model_yes = None` (pure consensus), NHL game rows are the main model carriers, and every leg in both graded demo quotes had `p_leg == p_true_yes` (no model input at all).
* **Counterfactual:** loosening or removing it changes nothing measurable today; it only matters if model-carrying legs become common. Note the Nov 2 calibration (fairs err low) cuts against the guard's premise for the *blend*, but with the ±0.08 clamp the exposure is bounded either way.
* **Verdict:** not a choke, costs nothing, keep as free insurance.

### 6. Longshot cap (`longshot_max_p = 0.35`, on padded p_cons)

* **Parameter:** combos with padded joint P(YES) > 0.35 are rejected (`REJ_COMBO_NOT_LONGSHOT`). The pad stack matters: per-leg safety pad 0.008, copula with correlations floored at 0, plus the same-game pair buffer (0.025/pair, capped 0.075), so p_cons is a deliberate overestimate of the joint.
* **Protecting against:** nothing measured. It is a design decision from Oct 25, 2026: v1 is lay-only and the pasted spec did not say what to do above the threshold, so the region was excluded. Scaffolding.
* **Flow killed:** the largest pure-policy kill in the production pool: **19.6% of the quote-pass pool (~14,944 of 76,246 combos)**, more than the entire quote rate. Demo: 2.12% (58 RFQs; demo flow skews to longshots already).
* **Counterfactual (→0.45):** volume buy is the full 19.6 pp band between 0.35 and the next constraint, minus whatever then fails ROI (§8). Economics: **not priced in any published grade.** The fully-priced lay-at-market grade (+9.5c, CI [−3.2c, +17.0c]) is a ≤0.35 population. Three honest cautions about the band above: (a) at higher joint p, the same absolute calibration error costs more per contract and the Nov 2 finding (fairs err low, realized above p by up to +13 pts in the mid bins) applies with full force to legs in exactly that range; (b) the fee at no_bid ≈ 0.6 is ~0.8c at the current reserve, not itself disqualifying; (c) higher-p combos skew cross-game and moneyline-heavy, and the cross-game fully priced segment grades **−5.4c (n=466, CI [−24.6c, +7.7c])**. **Data needed:** a replay regrade of the measure pass split by p_cons band (the measure config already prices up to p=1.0, so this is a regrade of existing machinery, not new data collection).
* **Verdict:** biggest volume lever, unpriced cost, prior evidence (cross-game segment) mildly negative. Regrade by band first; if the 0.35–0.45 band grades flat-to-positive at market, loosen to 0.45. Do not loosen on funnel pressure alone.

### 7. Edge ladder (`per_leg_edge = 0.015`, `min_combo_edge = 0.035`, `max_combo_edge = 0.06`)

* **Parameter:** demanded edge = min(6c, max(3.5c, k × 1.5c)); `no_bid = floor_to_tick((1 − p_cons) − edge)`. The fee reserve inside the ROI test (§8) uses `fee_mult = 0.5` × taker formula, from the Kalshi fee schedule PDF (KXMVE maker multiplier), i.e. the reserve itself is documented, not guessed.
* **Protecting against:** quoting inside the fee + adverse-selection noise floor. The floor (3.5c) is a spec/scaffolding value, UNVALIDATED. The cap (6c) has a real justification: the uncapped linear ladder demanded 21c on a 14-leg combo (NO bid ~0.78 against fair ~0.998), unfillable by construction.
* **Flow killed:** the ladder does not reject directly; it sets the bid that the ROI gate (§8) and the fill condition test. Its reject footprint is inside the ~0.3% residual.
* **Counterfactual (floor 3.5c → 2.5c):** every bid rises 1c. Volume of *quotes* barely changes (ROI was already passing, §8); volume of *fills* rises, because a fill happens when our bid reaches the traded price. That is exactly the wrong direction on current evidence: the would-fill set at the current ladder is −21.5c/contract, and fills concentrate where the market disagrees with us most (traded yes 0.535 vs our p_true 0.197). A cheaper ladder admits the marginal band of that same population (disagreement 2.5–3.5c instead of ≥3.5c), which is less adverse per fill but still drawn from a distribution whose measured mean is deeply negative. Expected sign of the marginal fills: negative until the fairs' low bias (Nov 2 calibration) is fixed. **Cannot be priced exactly without the per-combo replay records; direction is inferable, magnitude is not.**
* **Verdict:** do not loosen. If anything, the would-fill evidence argues the floor is too low for the combos where we disagree with the traded price, not too high.

### 8. Collateral ROI floor (`min_collateral_roi = 0.030`, net of fee reserve)

* **Parameter:** quote only if (EV − fee) / no_bid ≥ 3.0%, where EV uses the unbiased p_true and the price uses padded p_cons, so the demanded edge (§7) already exceeds EV by the pad; the binding term in practice is the fee reserve (per the Nov 4, 2026 code note: "REJ_LOW_ROI was almost entirely the fee reserve").
* **Protecting against:** quoting combos whose edge is eaten by fees, which at low no_bid (longshots) is a real arithmetic effect. The 3.0% level itself is scaffolding, UNVALIDATED.
* **Flow killed:** part of the ~0.3% residual in the replay pool. Negligible. (In the demo tape the 16 quotes carried estimated ROI 4–6%, comfortably over.)
* **Counterfactual (→2.0%):** buys ~0.3 pp of the pool at most, and what it buys is the thinnest-edge quotes, the population §7 warns about.
* **Verdict:** not a choke. Leave it.

### 9. Same-game combos disabled by default (`allow_same_game_combos = False`)

* **Parameter:** pricer default off; daemon flag `--allow-same-game` off by default ("off until shadow markouts"); recorder script sets it on; replay `QUOTE_CFG` on. The demo tape's 10 `REJ_SGP_DISABLED` records came from one execution that ran without the flag the job was supposed to set.
* **Protecting against:** correlation mispricing inside a game. This **was** a legitimate unmeasured risk in October; it is now the best-measured part of the system: realized Gaussian-copula rho on 8,881 settled legs (NBA different-player pairs 0.14–0.28, NFL receiving pairs ~0.0, table in `SGP_CORR_TABLE` with CIs), market-implied lifts for comparison, and the conservative pricing stack (floored correlations + capped pair buffer) still on top.
* **Flow killed (at pricer defaults):** 34% of production combos are same-game (all legs one game). Of the 2,822 fully priced graded combos, 2,356 are same-game. SGP-off removes ~83% of the fully priced quotable pool.
* **Counterfactual (enable):** this is the rare loosening whose economics are already graded, because the replay ran with it on: same-game fully priced lay-at-market **+12.5c/contract (CI [−2.4c, +17.7c])** vs cross-game **−5.4c (CI [−24.6c, +7.7c])**; Nov 2 pass: same-game +12.7c, cross-game −1.7c. The entire positive point estimate in the system lives in this segment. Caveats stay attached: CI includes zero, concentrated in a few game days (Oct 23/27 slates), and the would-fill overlay (−21.5c) is 61% same-game, so enabling SGP is also enabling most of the adverse-selection surface. Both numbers are true; the segment is simultaneously the only candidate edge and the main risk.
* **Verdict:** the single highest-value gate change available, and it is a **default-alignment fix**, not new risk: make the daemon/pricer default match the configuration that produced the measurements (SGP on, with the measured rho table), instead of shipping defaults stricter than anything ever tested.

### 10. Same-player rejection (`REJ_SGP_SAME_PLAYER`, hard reject, no config flag)

* **Parameter:** any same-game group containing two legs of one player rejects the combo outright, in code, at any setting.
* **Protecting against:** the strongest correlations in the system, and here the protection has real numbers behind the fear: realized rho 0.76 (NFL rec yds × receptions, CI [0.60, 0.85]) and 0.70 (NBA points × threes, CI [0.60, 0.80]). Pricing those pairs at the 0.15 default would badly understate the joint.
* **Flow killed:** **7.4% of the quote-pass pool (~5,642 combos)**; 5,640 rejections in the Nov 2 replay pass. Second-largest policy kill.
* **Counterfactual (price them at measured rho instead of rejecting):** volume buy ≈ +7.4 pp of the pool, roughly +40% relative to the 17.7% quote rate, before other gates. Economics: partially measured, pointing positive: the market charges a same-player lift of **1.53×** where the realized lift is **1.40×** (Nov 2 study), i.e. the platform prices more correlation than occurs, which is precisely a lay edge. But it has never been graded as a lay population ("one cell with a few dozen games; not modelled" per the study itself). **Data needed:** a replay pass that prices same-player pairs through the copula at the measured rho table and grades lay-at-market + would-fill for that population alone; the machinery and the rho estimates both exist.
* **Verdict:** second-best loosening candidate. Grade it in replay first (cheap, data in hand), then decide. Do not enable unmeasured.

### 11. Single-leg quoting off (`quote_single_leg = False`)

* **Parameter:** single-market RFQs are rejected (`REJ_SINGLE_LEG_OFF`) unless `--quote-single-leg` is passed.
* **Protecting against:** the one gate with a direct negative measurement behind it: the Oct 12, 2026 market-making study (78 games, 2.02M trades) found the passive side of Kalshi NFL props earns −1.64c/contract pre-kick (CI [−4.74c, +1.56c]) and −1.21c in-game (CI excludes zero), with ~0.5c of capturable spread against a 1c tick floor and queues thousands deep. RFQ single-leg making differs from public-book making (no FIFO queue), but the adverse-selection core of that measurement is about the flow, not the venue plumbing, and no RFQ-specific single-leg measurement exists.
* **Flow killed:** demo: 10 of 2,730 RFQs (0.37%), all single-market RFQs that arrived. Production combo replay says nothing (combos only by construction).
* **Counterfactual (enable):** buys ~0.4% more RFQs on demo mix and steps into the only activity in the repo with a significantly negative measured passive return.
* **Verdict:** keep off. This gate is not choking anything; it is the control group that proves the other gates were not all written from fear.

### Adjacent, not in the chain: hot-scratch gate and last-look shield

* `REJ_HOT_LINEUP_SCRATCH` (leg gate) and the maker's last-look abort (hot scratch, adverse move > 1.5c, exposure recheck, 2 s budget in the 3 s HVM window) protect against lineup/injury news landing between price and confirm. Zero recorded kills on the demo tape; no hot feed is wired automatically (manual `--hot-games-file`). Cost measured: ~zero flow. Keep; revisit only if a wired feed starts firing it at volume.

## The three loosenings that buy the most flow per unit of measured cost

1. **Align defaults with the tested config (SGP on; bounded pricing on).** Buys: the same-game segment (34% of combos, 83% of the fully priced pool) and the bounded majority of quotes. Measured cost: this *is* the measured configuration; its grades are +12.5c same-game / +9.5c fully priced at market, with the −21.5c would-fill warning attached to the whole enterprise, not incremental to this change. Risk added versus the evidence base: none. Risk added versus pricer defaults: all of it, which is the point of deciding consciously.
2. **Price same-player pairs at measured rho (0.70–0.76) instead of hard-rejecting, after a replay grade of that population.** Buys ~+7.4 pp of the quote-pass pool (~+40% relative quote volume). Indicative economics positive (market lift 1.53 vs realized 1.40), formally ungraded. Cost if the grade is skipped: unknown, concentrated correlation risk.
3. **Staleness 1500 s → 3600 s for game lines only.** Buys ~35 extra usable minutes per hour on every banked game leg (the binding live constraint on NFL/NBA/NHL game legs). Measured cost: none exists; the mechanism (stale consensus = manufactured disagreement = the would-fill population) says the cost is real but unquantified. Condition: grade by age bucket on the production shadow tape, which requires the recorder provisioned and the follow-up matcher fixed.

**Explicitly not recommended:** edge floor 3.5c → 2.5c and ROI floor 3% → 2% (together they buy ~0.3 pp of pool and manufacture fills in the −21.5c population); longshot cap → 0.45 before the by-band regrade exists (biggest raw volume, worst evidence); min_books → 1 and dispersion → 0.12 (buy ~nothing on observed flow).

## What would price the rest

* Per-gate counterfactual reruns: `combos_full.jsonl` + the point-in-time snapshot cache (GCS), one config knob at a time, graded lay-at-market and would-fill with day-cluster CIs. The harness (`scripts/kalshi_rfq_replay.py replay`) already supports the configs; this is compute and access, not new code.
* Longshot by-band regrade: the measure pass already prices to p=1.0; split its grades by p_cons band (≤0.35 / 0.35–0.45 / >0.45).
* Same-player grade: replay variant pricing those pairs at the measured rho table.
* Staleness and fill truth: the production shadow tape (recorder job + scheduler + read-only key, still unprovisioned) with the combo follow-up matcher fixed, graded by leg age and by disagreement band. Until that tape exists, every fill-side number in this audit is a replay assumption, and the −21.5c would-fill result is the standing warning against loosening price-side gates to chase volume.
