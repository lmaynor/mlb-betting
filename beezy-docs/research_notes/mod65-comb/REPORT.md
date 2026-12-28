# Comb report - MOD-65 (NBA game maker-fair refinement), graded for borrows

Combed 2026-12-27 by a Sonnet 5.5 worker under the github-model-comb skill. Read-only public inspection through a shared throttled helper; no clone, nothing run, no repo owner contacted. Query record and every repo seen are in `INVENTORY.md` beside this report.

Contradictions with the row or cited reports: none found. One reading note for the next reader: the row text still carries the Dec 17 wording "(a) shrink the OT increment variance, kappa in {0..1}" and "(b) regulation core only", and then states its own Dec 19 correction (kappa motivation withdrawn; (b) becomes a joint mixture MLE for sigma_mix and kappa). This comb is graded against the corrected design.

## Headline verdict

**Pass. Nothing found beats or informs the named refinement.** The refinement is a narrow, NBA-specific construction: how much of the overtime increment's variance belongs in a game-margin and game-total distribution, and how to estimate the regulation sigma against OT-inclusive finals. Across 13 repo searches and 2 code searches (one of which returned only noise), no public repo models overtime variance in a margin or total distribution at all. The field's NBA spread and total repos are point forecasters (a margin number, an over/under flag) that either anchor on the market line or never report a probability scoring rule against a de-vigged close. The few that report honestly (log loss against the close, paired intervals, null results kept) are moneyline or process exemplars, and they confirm what we already do rather than add to it. Two small process notes are banked below. No brief for Luc is needed.

The comb is the "comb half" owed to the registry for MOD-65 under FRAMEWORK-BACKFILL-2026-12-18.md. **The row's registry note is owed and is not written here** (WORKSTREAMS.md untouched by design); suggested one-line text: "COMB Dec 27, 2026: pass, 8 repos inspected, no OT-variance precedent in the public field; artifacts research_notes/mod65-comb/."

## What the row is

MOD-65 is the maker-fair refinement for NBA game spread and total fair values (taking stays closed). It follows MOD-39's REVERT_TO_REFINEMENT (totals paired log-loss gain -0.00203, bias-gap cut 2.2% vs a 40% bar). The heavy phase is held (memory gate, Neon and Astra reviews, a P0 grading-harness audit). What a public comb could inform: (1) how outside NBA margin and total models turn a point forecast into a probability (width, tail shape, overtime), (2) how outsiders grade spread and total probabilities, (3) process discipline for a one-variant-at-a-time refinement under a sealed holdout.

## What was combed

Cross of NBA vocabulary (spread, totals, over/under, margin, overtime, game simulator, win probability) with metric terms (brier, log loss, calibration, walk-forward). Brier and log loss crossed with spread or totals returned zero repos; the honest evaluators only surfaced through "win probability calibration" and the "spread prediction" and "over under model" sweeps. Code search returned vocabulary-file noise. Of roughly 98 distinct repos seen, 8 were read in depth (READMEs, plus a tree and one overview doc for the best candidate). The rest are student or app projects, player-prop models, live win-probability models, or toy simulators, listed with reasons in INVENTORY.md.

## Per-repo grades (inspected in depth; all metric figures are README claims unless noted)

**sean-qin-usa/nba-prediction-model** - 1 star, no license field (default copyright: ideas only), pushed 2026-12-28 per the API, active. The most relevant find. Builds a market-blind margin forecast (four-factor ridge ratings, DARKO player ratings times minutes, schedule, absences) and a second "corrected line" that moves the opening spread a third of the way toward it. 8,237 games, regular season, 2019-20 to 2025-26; margins converted to win probability "using a scale estimated on prior seasons" (a single scale, no overtime mixture mentioned in what I read). Claims: log loss open 0.6073, close 0.5980, corrected 0.6047, market-blind 0.6111, so the market-blind model trails the open and the close is the best forecast, stated plainly. Walk-forward (weights fitted on earlier seasons) with a preregistration trail (prereg.md files with sha256 checksums in the tree) and a decision log with rejected ideas. Self-disclosed weaknesses: features chosen after seeing recent seasons, historical player ratings may include later revisions, opening-line archive breaks in 2023, ROI figures at best-of-nine-books are modelled. Doctrine: the corrected line takes the market as input (incompatible as a model); the market-blind model is doctrine-clean and loses to the open. Grade: honest and unusually self-critical; **process borrow only**, no construction borrow for OT.

**heredia-stack/alttez-predictive** - 0 stars, MIT, created 2026-12-14, pushed 2026-12-15. Moneyline (and soccer) harness. Claims: walk-forward, baselines on identical games including the closing line, paired bootstrap resampling blocks of game dates, 95% intervals, ECE and Brier alongside log loss, negative results kept. Its NBA table (7,764 games, 2020-21 to 2025-26): MOV Elo log loss 0.6240 vs market close 0.5995, pooled gap +0.0245 [+0.0202, +0.0288], Elo does not beat the close in any season. Serves a market blend when a line exists (incompatible as a model). Grade: best harness hygiene in the field, thin on anything about margins or totals; a convergent independent of our own game-date-clustered intervals. A one-day-old repo, so history is short.

**karllennon/NBA-Outcome-Predictor** - 0 stars, no license, pushed 2026-10-25. Claims walk-forward in four blocks on 1,762 held-out games, Elo settings tuned inside training blocks, win-probability log loss 0.580 (Elo only 0.595), ridge point-spread MAE 10.95 vs Elo-only 11.28. States that the Kalshi market was more accurate than the model and a 50/50 blend did not beat the market. Margin is a point forecast with MAE; no width calibration, no OT. Grade: honest baseline; nothing new for a distributional refinement.

**aarushkandukoori/nba-referee-market-edge** - 0 stars, no license, pushed 2026-11-13. Leakage-safe walk-forward test of referee features on totals: treatment worse by +0.00038 log loss, permutation p 0.57, a clean null. The baseline includes the market line as a feature (incompatible as a model). Totals-direction question, not a fair-value construction. Grade: process-grade null reporting only.

**harrisonju123/nbamodels** - 0 stars, no license, pushed 2026-01-10. Reject. Headline is 6.91% ROI, 56% win rate and Sharpe on 150 bets with a "production ready" framing; the README reports no probability scoring against a de-vigged close. (Its description mentions Bayesian uncertainty and conformal prediction; I did not open the code, so I cannot say whether the interval work is real.)

**zuyio/nba-model** - 1 star, no license, pushed 2026-03-01. Reject as a model: the market line is an input (XGBoost on the residual to the line), headline is accuracy by edge tier.

**xpoes123/nba-modeling** - 2 stars, no license, pushed 2026-12-08. Player RAPM and Elo ratings engine; spreads are a planned downstream consumer; no evaluation reported. Nothing to grade.

**jdcarbon/nba-game-simulator** - 0 stars, GPL-3.0, pushed 2022-01-12. WIP Monte Carlo simulator, no evaluation. Reject; GPL also rules out adaptation.

## Borrow list

Both items are process, mapped to MOD-65, specified as reimplementations from our own banks (no license permits code adaptation anyway, and several repos have none).

1. **Grade the market-blind fair against the opening line as well as the close.** From the sean-qin repo, which reports its market-blind model against both the open and the close and shows the gap closing as the line moves. Serves: MOD-65's dev gate and keep bar, which compare against the close (MAE vs close both markets). Reimplement: add the earliest line we hold as a second reference column in the dev scorecard, informational only, no new threshold. Settling test: if our bank carries an opening line for the dev slice (n=1,315), report paired log loss and MAE against open and close in the same table; if the open is not banked, record that as the finding. This adds no gate and no variant, so it carries no multiple-testing cost.
2. **Report a rejected-variants log next to the scorecard.** From the sean-qin decision log (rejected ideas recorded beside the kept ones) and alttez (negative results kept in the open). We already preregister and vendor the protocol with a sha256; the only addition is a short table of every kappa value tried and its dev-fit outcome, including the ones discarded, committed with the scorecard. Settling test: process; the heavy phase's report either carries the table or it is incomplete.

Noted but not borrowed: paired bootstrap by game date (we have it; alttez and the bayesratings comb independently confirm the choice), walk-forward weights fitted on earlier seasons (we have it), keeping a null result (we have it).

## Verdict on the rest

Nothing beats what we run. No public repo treats overtime as a mixture component of the margin or total distribution, estimates a regulation sigma against OT-inclusive finals, or reports tie-mass or OT-rate calibration. The one repo that states how it maps margin to probability uses a single scale estimated on prior seasons, which is the parent MOD-39 construction we are refining, so the public field offers no counterexample and no precedent to settle the Astra versus Neon disagreement on the width estimator (joint MLE vs mixture-aware moment matching). That question stays settled by the row's own dev-gate decomposition, not by anything found here. Honest implication: the construction is bespoke, and the evidence for it will have to come from our banks only.

## Briefs for owner contact

None. Nothing here requires a repo owner's permission; nothing will be copied.

## What I did not check

- No code read beyond one overview document; no tests, evals or data files opened. All metric figures above are README claims, not verified.
- Licenses are the search-API field only; the LICENSE files were not read. "No license" means the API returned none.
- Search depth: 13 repo searches and 1 completed code search (a second was abandoned in the shared queue). Result lists were truncated at 20, so long tails ("nba spread prediction", "nba over under model") are partly unseen. A zero-result on "brier" and "log loss" crossed with spread or totals could also reflect GitHub's AND semantics on short descriptions rather than true absence; the "nba total residual sigma" code query was never run, and nothing was searched for the conformal and Bayesian-uncertainty claims in harrisonju123/nbamodels.
- Not searched: non-NBA basketball (WNBA, college, EuroLeague), hockey or football OT-mixture analogues, academic code outside GitHub, and the paper literature on basketball score distributions and OT.
- I did not read the row's linked packets (MOD-65-FULL-SPEC, the Neon and Astra rulings, the exposure audit) beyond the row text; the borrow items are therefore framed against the row alone and should be checked against those documents before use.
