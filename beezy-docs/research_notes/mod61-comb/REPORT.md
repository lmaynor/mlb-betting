# Comb report, MOD-61 (nfl-carries-receptions): public NFL carries and receptions prop models

Combed 2026-12-27 by a Sonnet worker (wave 2, item 7), read-only, through the shared throttled GitHub helper. No clone, nothing run, no code read, no repo owner contacted in any way. The full query record and every repo seen are in `INVENTORY.md` next to this report. The registry note for this comb is owed (this worker does not edit `beezy-docs/WORKSTREAMS.md`).

## Contradictions with the row text

None found. One comparison to avoid: the best public repo reports calibration error of about 1.0% (receptions) and 1.2% (rush attempts), which looks better than our dev numbers (carries ECE 0.1011, receptions 0.0673 at the G0 gate). These are not the same measurement. That repo pools every threshold of the ladder across all players (including thresholds with hit rates near 0 or 1), while our G0 gate grades the main-line band against the de-vigged market. Pooled-ladder ECE is a much easier number. Nothing in this comb says our G0 failure is wrong.

## Plain-language summary

MOD-61 is one usage build serving two NFL markets, Carries (rushing attempts) and Receptions, each with its own fitted distribution. Status per the row: both markets are Tier 3 at c = 0.00, both fail the dev gate, both 2025 holdouts stay sealed, and the lane is closed unless reopened. The comb asked whether any public repo reports honest strength (Brier, log loss, calibration, walk-forward, CLV) for NFL carries or receptions props in a form that could inform that closed lane or a reopening.

Headline: **pass on adoption; three small diagnostic borrows; nothing public beats what we run.** The field for these two markets is thin. Of 14 repo searches, most returned zero or one repo; the productive surface was the broader "nfl player props prediction" phrase plus code search. The closest architecture to ours is `Mustafa-ibrar-prog/model-room`, which independently arrived at the same design family (team volume x recency-weighted shares x availability redistribution x efficiency, simulated, then per-market calibrated), has a real walk-forward protocol with a frozen test window, and published its own failed follow-up experiment. But every repo that reports metrics grades against the player's own recent hit rate or recent average, never against a de-vigged sportsbook prop price, so none of them speaks to the only comparison our B1 bar uses. No repo reports CLV for these markets.

## Per-repo grades (inspected in depth)

### 1. Mustafa-ibrar-prog/model-room (best find; grade B as a process and construction reference, no edge evidence)

- Metadata: 1 star, no license (default copyright, ideas only), created 2026-11-02, API-reported last push 2026-12-28, large (about 1.5 GB), TypeScript site plus Python engines.
- What it claims (README and `docs/models/nfl-props.md`, all claims): NFL props v0.1.0 provisional, own simulation per player, 13 markets including **rush attempts and receptions**, "independent of the market" with no sportsbook or exchange price as an input, prices compared afterwards.
- Construction: team pass attempts and carries from recent team rates, opponent tendencies and the game engine's projected margin and total (linear, fit 2019-22); per-player target and carry share recency-weighted (half-life about 12 games, earlier seasons at half weight), shrunk to position share, nudged by recent snap share vs long-run snap share and by the defense's funnel to the position; Out/Doubtful and non-active players removed with shares spread over the rest of the team (reallocation); catch rate and yards-per-carry shrunk to position priors; Monte Carlo with beta-distributed shares and a shared day multiplier; per-market calibration map sigma(a + b logit p). Nearly the same skeleton as our frozen design.
- Evaluation discipline (claims): tuning and calibration on 2021-22 only, the team-volume model fit on 2019-22, 2023-25 scored once with everything frozen; every week projected from games before that week's first game; grading only players who played; coverage splits for the current season withheld. Honest about its limits: it states there is no historical prop price data, so no ROI and no CLV.
- Reported results (claims): all markets 502,813 thresholds, log loss 0.418 vs 0.446 for the player's smoothed 16-game hit rate. Receptions 83,140 thresholds, log loss 0.376 vs 0.403, ECE 1.0%, mean error 1.57 vs 1.64 recent average. Rush attempts 17,947 thresholds, log loss 0.332 vs 0.363, ECE 1.2%, mean error 3.31 vs 3.49.
- Flattering vs honest: the baseline is a recent-average hit rate, a weak opponent. Pooled-ladder log loss and ECE are dominated by easy thresholds. The mean-error gains over the recent average are small (about 4% receptions, about 5% rush attempts). It reports the matchup inputs it added (opponent rates, man/zone split, blitz split) as nearly no help, and says the calibrated probabilities are about probability accuracy only.
- Strongest feature: a published failed experiment. `docs/models/results/nfl-props-candidate-0.3.0.json` is marked "failed acceptance; not active" and `nfl-props-opportunity-phase.json` is marked "no candidate activated; NFL 0.1.0 stays active". The candidate reworked opportunity redistribution and play modeling by depth chart and was selected on 2021-22 opportunity MSE under a constraint that backup-slot biases stay within 5 points of the baseline. That parallels our own Dec 15 decomposition test, which also failed on dev.
- Doctrine: compatible on its face (market is not a prop input, per its own statement). Unverified: whether its game engine, whose projected score feeds team volume, uses a market line anywhere; the README says NFL market lines are nflverse's published line for display. Flagged for a future code read, not resolved.
- Contamination: nothing visible from the README; no code read.
- Verdict: borrow ideas B1, B2, B3 below; no adoption (no license, no market evidence, a weak baseline).

### 2. MirageGiri/SportsProps (grade C+, partly relevant)

- Metadata: 2 stars, no license, last push 2026-08-26. Possession-level Monte Carlo with usage to stat distributions; receiving, rushing, passing, TDs, receptions among five prop types.
- Claims: walk-forward by season 2018-2025 with probability integral transform (PIT) near 0.50 and 78% interval coverage held at 0.77-0.78 (receiving) and 0.77 (rushing) every year; PIT 0.52 receiving and 0.49 rushing. A tidy stability check.
- Honest negative result: backtesting simulated win probabilities against closing moneylines gave -6% to -9.5% ROI and worse at higher claimed edge, and it says the game side is efficient and its own model does not beat it. Its own limitation list says CLV is not measured and that calibrated is not the same as profitable.
- Doctrine flags: the file tree has `blend_market.py` and the progress notes say its game model "mostly just reads the spread", so its game model uses market prices as an input and is incompatible as a model. The prop engine itself is driven by ratings and usage, but the repo does not report prop metrics against any market price.
- Verdict: one small borrow (per-season PIT and coverage stability table, B3); pass otherwise.

### 3. AdityaPGuru/nfl-projections (grade C+; one methodological gem, otherwise off-row)

- Metadata: 0 stars, no license, last push 2026-11-13. QB YPA, fantasy points, props, defensive YPA and YPC allowed. TE receptions are the only receptions target (correlation 0.57, RMSE 1.79); no carries model, no rush attempts.
- Strengths: every feature built only from prior games with a perturbation test for leakage claimed; out-of-fold with 5 folds grouped by game plus a strict forward test; tuning values learned from training data, not hand-picked; its README says plainly "Nothing here shows a betting edge" and that the betting probabilities are only tested against a stand-in line (the player's recent average), not real sportsbook lines.
- Doctrine flags: its README lists the Vegas spread and total as the inputs that "turned out to matter", so these models use market prices as inputs and are incompatible as models.
- Gem: a `player_state/ceiling.py` noise-ceiling analysis (README claim): splitting each game's plays into two random halves and measuring split-half correlation to estimate the maximum correlation any pregame forecast could reach, then using it to show that a competitor's claimed 0.51 correlation was impossible against a ceiling of about 0.31-0.32 (95% interval 0.197 to 0.388). This is a reusable honesty check (B2 below).
- Verdict: borrow the ceiling method as a reimplementation; pass on the models.

### 4. rahulrajadm/nfl-bet (grade D+)

- Metadata: 0 stars, MIT, last push 2026-09-10. XGBoost game models plus per-player stat models for props: season average plus recent form, opponent adjustment, a hybrid of normal (yardage) and **Poisson** (TDs, INTs, receptions) distributions, then edge vs PrizePicks, Underdog and de-vigged book lines with fractional Kelly.
- Evaluation: the README reports no walk-forward metrics (no Brier, log loss, calibration table seen), and edge is computed against live lines. Poisson receptions is the under-dispersion mistake our Negative Binomial avoids. Grading harness absent in what was read. Pass. (MIT permits adaptation, but there is nothing worth adapting.)

### 5. thizzmasta510/nfl-prop-app (grade D, not fully read)

- Metadata: 0 stars, license field NOASSERTION (treat as no license), last push 2026-12-28. A Cloudflare Workers app porting a spreadsheet scoring engine, with a CLV tracker of the user's own logged picks. Code search surfaced `backtest/nfl_opportunity_backtest.mjs`, `market_vs_model.mjs` and `kalshi_vs_books.mjs`, which suggest market comparison, but none was read (they are long and the README did not name results). Not graded beyond README level. No evidence of walk-forward evaluation for carries or receptions was seen.

### 6. hudsondavis13/hjd-predictor (grade B for honesty, off-row)

- Metadata: 0 stars, no license, last push 2026-12-03. NFL game-level Elo with a bet tracker and CLV analytics. Walk-forward over 5,459 games: Elo log loss 0.6292, closing line de-vigged 0.6095, and it states it does not beat the closing line and its demo bettor loses money (about -7% ROI). Candid and well framed, but game-level only; it says "player-prop projections" in its description, none graded in the README. Nothing for MOD-61.

### 7. bernpb/Fantasy_Football_Prediction (grade D)

- MIT, 1 star, last push 2021-12-14. A bootcamp project predicting PPR fantasy points with an SVR and a Streamlit app. No market comparison, no calibration, not walk-forward as far as the README shows. Pass.

### 8. kingyoyo/nfl-prop (grade F, empty)

- 0 stars, no license, one-line README, size 0 KB. Nothing to grade.

### 9. zkaner/nfl-intel (not gradable)

- MIT, last push 2025-10-07. Tree has LICENSE and README only; the README is one line. Nothing to grade.

### 10. vemana05/sports-prop-prediction-engine (grade not determined)

- 1 star, no license, last push 2026-11-13, description claims calibrated NBA and NFL prop engine with walk-forward validation. The README read returned 404; only the tree was readable. It carries `nfl_market_model.py`, `nfl_model_vs_lines.py` and `nfl_weekly_eval.py` and ODDS ingestion modules, which look market-comparative, but nothing was read. Not graded; flagged as a candidate for a future code read if the lane reopens.

## Borrow list (all reimplementations from our own banks; none of these repos is licensed for adaptation)

All three borrows are diagnostics for the closed MOD-61 lane or a reopening. None is a new model; the Dec 18 and Dec 15 rulings stand.

- **B1. Recent-hit-rate floor on the same ladder rows (from model-room).** Score our dev predictions against a smoothed last-16-game player hit rate on identical threshold rows, in log loss and Brier, alongside the de-vigged market. Settling test: on our 2023-24 dev ladder rows, does each market's model beat that floor by a paired, game-date-clustered margin? If our fits cannot beat a recent-average baseline, the G0 failure has a simple cause that the market comparison hides; if they do but still miss the market, the gap is the market's information, which matches the Tier 3 finding. Cost: one extra column in the dev grade; no refit.
- **B2. Split-half noise ceiling for per-game attempts (from AdityaPGuru, method only).** Estimate the maximum achievable per-game correlation for carries and for targets/receptions by randomly splitting each team-game's plays in half and scaling the half-split correlation, with a bootstrap interval over games. Settling test: compute the ceiling on our nflverse bank for carries and receptions and compare it to our dev r_rel and correlations. If our dev numbers already sit near the ceiling, no usage refinement can help, which would close the reopening question with evidence; if far below, it argues for a different design. Docs-level diagnostic; no code is copied.
- **B3. Per-season PIT and coverage stability plus backup-slot bias table (from SportsProps and model-room).** Two tables on dev: PIT near 0.50 and 80% coverage per season (2023, 2024 separately), and projected vs actual opportunity by depth slot (RB1-RB4, WR1-WR4, TE1-TE4) with bias in percent. Settling test: does the slot-bias table show the failure of our decomposition came from the reallocation term? model-room's candidate failed acceptance with a selection rule that capped backup bias; our decomposition test may fail for the same structural reason, which this table would show. No refit.

## Verdict on the rest

Nothing found beats what we run, and nothing contradicts our Tier 3 finding. The other repos seen by search only (for example `gtpash/mix-data-nfl-rush`, `brianwright2/NFL_score_prediction`, `nikhilchandrashaker/NFL_CPR`; the full list is in INVENTORY.md) are class projects, game-level, or passing-only, judged from their descriptions alone and add nothing for carries or receptions. The public field for NFL carries and receptions props is small, mostly unlicensed, mostly graded against weak baselines, and silent on closing prices. The most useful thing it offers is confirmation that an independent build with the same architecture also failed to promote its opportunity redesign.

## Briefs for owner contact

None. No borrow here needs a license exception or permission. If the lane ever reopened and Luc wanted model-room's code rather than its ideas, that repo has no license, so the four-part brief would be: repo Mustafa-ibrar-prog/model-room, owner Mustafa Ibrar (username Mustafa-ibrar-prog), the ask (permission to adapt the nfl props pipeline and the opportunity-phase evaluation files, or a license), the case (closest public architecture to MOD-61 with a published failed-acceptance protocol). Not needed now, and this worker contacts no one.

## What I did not check

No code was read from any repo, nothing was run, and no README figure was reproduced; every metric above is a repo claim. Search depth: 14 repo searches and 3 code searches that returned (a fourth never returned; the helper was heavily queued behind other workers). Code-search hits (for example seidcubro/priorline eval.py, austi20/nfl-prop-predictor) were not opened. The model-room tree listing was truncated at 150 paths, so its research folders were not inspected; thizzmasta510's backtest files and vemana05's code were not read; model-room's game engine inputs were not checked for market contamination; the closed Dec 15 to Dec 18 reports cited in the row were not re-read beyond the registry row. GitHub star and push values are the API's at read time.
