# Comb report, MOD-26 (mod-cbb-props-v3): public college-basketball player-prop models

Combed 2026-12-27 by a Sonnet comb worker. Read-only public inspection through the shared throttled GitHub helper (search, metadata, README, tree, three named files). No clone, no code read beyond README text and the first lines of two named files, nothing run, and no repo owner was contacted. The full query record and every repo seen are in `INVENTORY.md` beside this report.

No contradiction with the row text or any cited report was found. The registry row for MOD-26 is not edited here (50 workers share WORKSTREAMS.md); a registry note recording this comb is owed.

## Headline verdict

**Pass on adoption; borrow process and two construction checks; nothing found beats what we run.** MOD-26 is our rebounds-only college basketball prop model (v3: current-season-weighted recalibration on v2's R3, graded walk-forward against a POWER-devig consensus close, verdict PASS Tier-2 blend-only, shadow, forward confirmation on 2026-27 named as the next check). The public field for this exact market is almost empty. Of 12 distinct repo queries, only three returned anything about men's college basketball props, and one of those is a 4 KB single-file R app with no README content and no evaluation. The one serious find is `Risky-Scout/cbb-originator`, a full NCAA men's basketball player-prop system covering 12 markets including rebounds. It is serious in construction and in process, and its own published audit (as quoted in a source comment) reaches the same conclusion our v3 reached: no selection rule beat the de-vigged market. It carries no license, so it is ideas only.

## What was combed

12 distinct repo queries (14 invocations, two repeated and served from cache) and 2 code searches, crossing the market vocabulary (college basketball, cbb, ncaab, ncaa, rebounds, player props, over under) with the strength vocabulary (brier, log loss, calibration, walk-forward, clv). Because GitHub repo search ANDs its terms, most metric-term crosses returned zero hits; the productive queries were the plain domain ones ("college basketball rebounds", "ncaa player props", "cbb player props"). The first code search surfaced a handful of NCAAB game-level repos; the second returned only word-list noise. Six repos were inspected beyond a search line; see INVENTORY.md for all the rest.

## Per-repo grades (inspected beyond search metadata)

### 1. Risky-Scout/cbb-originator (the only real find)

Created 2026-10-20, pushed 2026-12-27 (today), about 24 MB, 0 stars, **no license (default copyright, ideas only)**. All statements below are README or named-file text, so they are claims, not verified.

- **What it is.** A production NCAA men's basketball player-prop forecaster: points, rebounds, assists, threes, steals, blocks, turnovers and the PRA-family combos, each as a full discrete PMF, not a point estimate. Count marginals (negative binomial or Poisson with fitted dispersion) driven by per-minute rates shrunk toward position priors, a participation model for P(play), a minutes model (ridge mean plus SD bands) with one minutes draw feeding all of a player's stats, a shared game-environment layer (pace, efficiency, shocks, overtime), and a 20,000-draw joint simulation per game with a latent Gaussian copula for residual dependence. Over/under prices at any line, including push on integer lines, are read from the PMF.
- **Evaluation discipline: strong on process.** Features are built at tip minus one hour from the state version that existed before then, with target-game outcomes stripped. A daily walk-forward refit uses a frozen architecture, two bit-identical repeat fits, and a promotion gate list. A one-time lockbox on 2025-26 was run once in a fresh process with fit entry points disabled; the result file (named file `docs/LOCKBOX_RESULT_2025_26.md`) reports a scorecard frozen before opening, gates G1 to G6 all PASS, FIT_CALLS = 0, 112,357 scored player-games, explicit exclusion counts (DNP and unresolved identity counted, never imputed), and a PIT audit with 0 violations. Calibration slope on the lockbox 1.04, CITL -0.023.
- **What those gates grade against is not the market.** The frozen gates compare to a naive baseline and a participation heuristic (for example REB log score 2.014 vs baseline 2.089; CRPS 1.157 vs 1.237). That shows the model beats a no-skill baseline, which is a far lower bar than ours and says nothing about beating a de-vigged price. We graded v3 against the POWER-devig consensus close.
- **The repo's own market finding supports ours.** The header of `cbb_platform/prod/market_eval.py` (read, first lines) says an internal audit dated 2026-11-22 found no selection rule, edge, EV or probability band, or stat x role x side cell whose out-of-sample proper scores beat the de-vigged market, with an information slope of 0.14 +- 0.13 and "Is Actionable" held at NO until a policy is validated out of sample. That is the repo author's claim (we did not read the audit), but it is a second independent builder reaching the same place as our MOD-26 verdict: calibrated is not the same as better than the market, and the right label is blend-only or shadow.
- **Doctrine flags.** The README and the named file describe the model projection as display only and the market as an output-side comparison (Boards carry the two-sided no-vig market probability and EV); we saw no sign that prices are a model input, but we did not read the feature code, so the status is "appears compatible, unverified". It reads Torvik, RotoWire availability and CBBD box scores as inputs. Wagering is stated disabled in configuration.
- **Contamination.** None visible from the README and tree; the point-in-time policy documents and the lockbox incident file named in the tree ("trusted window" incident, discovered before scoring, lockbox-scoped remediation) are a sign the author looks for it. Not verified by code.
- **Activity.** Very active (pushed today, season open).
- **Grade:** B+ as a process reference, not graded as an edge source, and no license, so reimplementation only.

### 2. notsolomonpark/CBB-Rebounds-Model-v1

Men's college basketball rebounds, double Poisson on offensive and defensive rebounds. MIT, pushed 2025-01-03, 4 KB, files LICENSE, README (one line), `app.R`. No evaluation, no results, no walk-forward, no market comparison. **Grade: reject as a model; only the idea (split rebounds into offensive and defensive components) is noted.** The MIT license would permit adaptation, but there is nothing in 4 KB worth adapting.

### 3. Risky-Scout/NCAAB-Pricing-Model

Same owner as cbb-originator, created 2026-07-31, no license; the repo is **empty** (HTTP 409 on README and tree). Nothing to grade. Possibly a predecessor of cbb-originator.

### 4. LeSingh1/edge-ncaaf (NCAAF, off-market, near-miss on terms)

College football player props, MIT. Claims accuracy 93.8%, Brier 0.053, log loss 0.203 against a "no-skill baseline" 0.262, trained on "4.6M synthesized lines" built from game logs. Grade: **reject**. The lines are synthesized from the same game logs, so the label is not a real market line, the accuracy figure is a flattering metric on a nearly separable task, and no real price or de-vigged comparison exists. Wrong sport as well.

### 5. jayyjayyyy/Props-ai

Multi-sport (including NHL/NBA) Streamlit prop app, created 2026-12-02, no license. Its design averages a "sharp-weighted, no-vig fair price across books" with a stats model and applies EV gates. **Doctrine flag: the market is a core model input.** Incompatible as a model; nothing to borrow for a market-free model. Not college basketball.

### 6. Vc9002/model-prediction

Multi-sport prediction and paper/real-money ledger engine with Polymarket US integration, no license, about 295 MB, pushed 2026-12-26. Its NCAAB models are game-level (moneyline, spread, total), not player props. README states a "direct wiring" principle that removes promotion gates. For our purposes: **wrong market, and the stated removal of promotion gates is the opposite of our evidence rules.** No borrow. Its code-search hits suggest NCAAB research with pre-registration and consensus phases; those were not opened, and could be a future game-line comb item if one exists in the registry.

## Borrow list (all reimplementations; cbb-originator is unlicensed)

1. **Pre-registered forward scorecard with sha-pinned frozen gates (process, MOD-26 forward check).** The 2026-27 confirmation our row names as the next check should be written down before it is opened: frozen scorecard, single scoring run, fits disabled, exclusion counts printed. Settling test: draft the scorecard file with the existing Tier-2 prongs and our v3 numbers as the control (v3 recomputed pooled bias +1.03pp vs the 1.25 bar) and check it can be run end to end on the 2025-26 fold with fits disabled before any 2026-27 row arrives. Cost: documentation plus a thin runner.
2. **Exact-line PMF pricing with push semantics (construction check).** Reading over/under, push and no-push model probability from one normalized discrete PMF (NB or Poisson with fitted dispersion), then comparing with a de-vigged same-book pair at the same line. Settling test on our banks: for integer main lines, compare the held-out log loss of PMF-derived no-push probabilities against v3's recalibrated probabilities on the same BNK-24 rows. Only matters if v3 does not already price pushes exactly; adopt only if the paired gain has a lower bound above zero.
3. **Offensive/defensive rebound split (idea only, from the MIT repo and the PMF structure).** Settling test: fit the two components separately and sum, compare held-out log loss against the single-count fit on the same folds. Expect nothing; cheap to rule out.
4. **Consensus hygiene rules (benchmark side, not the model).** Exact-line-only consensus pricing, a stale-move "superseded quote" rule, and median-cluster outlier handling when the median absolute deviation is zero. Settling test: rebuild the BNK-24 consensus close with and without the stale-move rule and report how many rows change and whether the benchmark log loss moves (a benchmark that moves changes every grade built on it).
5. **Repeat-fit determinism check and explicit exclusion accounting (process).** Fit twice from identical inputs and require identical artifacts; count excluded rows by reason and never impute. Settling test: run our v3 fit twice on one fold and diff the artifacts.

Not a borrow, but worth recording as convergence: cbb-originator also weights the current season most heavily in its marginal layer ("the current season gets the highest weight"), which matches our V3a change 1. This is two independent builders choosing the same fix, README-level only.

## Verdict on the rest

Nothing found is a model we lack, and nothing beats what we run. The public field offers no college-basketball rebounds model with a market-referenced walk-forward evaluation; the only one with serious evaluation grades itself against a naive baseline and then reports on the market what we reported. The honest summary is that the field has no edge evidence for this market, and that the one strong builder agrees our blend-only, shadow, forward-confirm stance is the right one.

## Briefs for owner contact

None. No borrow needs permission: every item is a reimplementation from our own banks and the specification is ours. (If Luc ever wants cbb-originator's unlicensed code adapted rather than reimplemented, that would need the owner's permission; the repo is `Risky-Scout/cbb-originator`, owner Risky-Scout, the ask would be a permissive license grant for the walk-forward gate and PMF pricing modules, and the case is thin because the reimplementation route costs little. We did not and will not contact anyone.)

## What I did not check

- No code was read. Only README text, one lockbox result document, and the first lines of two named files (`market_eval.py`, `consensus.py`) in one repo were read. The 2026-11-22 audit cited in the `market_eval.py` header was not opened (the tree listing was truncated at 150 paths, so its filename was not visible).
- Nothing was run; every number above is a repo claim, not reproduced.
- Search depth: 12 distinct repo queries and 2 code searches; the repo-search budget (14) was used up, and several metric-cross queries returned empty because of GitHub's AND semantics. Repos that describe themselves only by team or conference names, or that report college props under a general "sports betting" label, could have been missed. Repos that only list in code search under sport-agnostic paths were not chased.
- NBA player-prop repos (surfaced by the "player rebounds prediction" query) were not inspected; the row is college basketball and the NBA is another registry row's field.
- The Vc9002/model-prediction NCAAB research files, the franciscomrato NBA prop pipeline, and the NCAAB team-level repos (SCORE-PREDICTOR, march-madness-2026) were seen in results but not opened.
