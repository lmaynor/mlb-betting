# Comb report: MOD-52 (nba-assists-thick), public NBA assists and player-prop models graded as borrow candidates

Combed 2026-12-27 by a wave-2 comb worker (Sonnet 5.5) under the standing github-model-comb method. Read-only public inspection through the shared throttled helper; no clone, nothing run, no repo owner contacted in any way. The full query record and every repo seen are in `INVENTORY.md` next to this report.

Registry note: the MOD-52 row in `beezy-docs/WORKSTREAMS.md` is owed a one-line comb entry pointing here. This worker did not edit WORKSTREAMS.md (50 workers; edits would conflict). The parent should add it.

Contradictions with the row text: none found. Nothing read here conflicts with the row's BELOW BAR verdict. If anything the public field points the same way (see section 2).

## Plain language

MOD-52 is our dedicated NBA player assists model: a negative-binomial count distribution with a minutes mixture, graded against the de-vigged market under the standing protocol. On the frozen Feb-Apr 2026 holdout (n = 4,480) it lost to the market standalone (paired log-loss gain -0.00436, interval entirely below zero) and its dev-fit blend with the market tied rather than won. It is BELOW BAR, refinement R1 has been rebuilt and queued, and R2 to R4 are planned.

I combed GitHub for public NBA assists models that report their own strength. I ran 13 repo searches and 4 code searches, inspected 10 repos in depth and pulled metadata for 6 more leads. The field is large and thin. Almost every hit is a points/rebounds/assists hobby predictor that reports MAE against the player's own season average, or a hit rate at a confidence threshold. None of those is a comparison against a de-vigged market, and none reports assists on its own.

## Headline verdict

**Pass. Nothing public beats what we run, and nothing public reports an assists model that beats a de-vigged market.** Four process or data borrows are worth banking, all reimplementations (no usable license anywhere in the useful cluster, and none is needed). The most valuable find is not a model but a published, pre-registered null from an independent author whose findings line up with ours: a market-free model loses to the books, and only market-anchored pricing gets near them.

The one repo that matters is `seantanger/nba-props-research` (grade in section 1.1). It covers assists, uses player-tracking features for the assists model, reports log loss against book-implied probabilities, and publishes its own null. The rest are passes.

## 1. Repos inspected in depth (10)

Grades are on: walk-forward vs in-sample, baselines and the de-vigged market, honest vs flattering metrics, doctrine flags, contamination visible from README and tree, activity, license. Everything below is what the repo's own text claims unless I say otherwise; I read no code and ran nothing.

### 1.1 seantanger/nba-props-research: best find, a pass as a model, four borrows as process and data

- **What it is.** Self-described "honest backtest and forward paper-trading ledger" for NBA props (points, rebounds, assists, threes, PRA and others). LightGBM mean plus dispersion models (a negative-binomial style count model) from box-score history, with an injury-aware variant built on the NBA's official injury reports, and an assists model that since 2026-10-29 also uses stats.nba.com player tracking. Repo created 2026-10-26, last push 2026-11-05, 0 stars, no license (default copyright; ideas only).
- **Evaluation discipline (claims, but unusually well specified).** Walk-forward retrain at bi-monthly cutoffs on logs strictly before each cutoff, `shift(1)` features, a holdout defined in the journal before any result was seen (2025-26 and early 2026-27 primary; a Mar-Jun 2023 Kambi window secondary), a rule frozen at a stated time and run once on each holdout, cluster bootstrap by date, and a stated count of variants examined (about 150 on dev, one post-hoc variant on the holdout, labelled post-hoc). This is closer to our standard than anything else in the field.
- **Strength metrics reported.** Log loss against book-implied probability (claim): the standalone LightGBM negative-binomial model scored 0.6988 against a book-implied 0.6854 on dev, pooled across markets and not assists-only, so the model alone loses to the books. Consensus-anchored pricing scored 0.6847, better than any single book, but that is a market-as-input construction. A TabPFN replacement scored 0.7076 against market 0.6891 and LightGBM 0.6998 on a Kambi slice (claim). ROI and CLV proxies are also reported, and the repo itself discounts them.
- **Headline, as the repo states it.** "No proven edge." The one frozen rule (FanDuel-anchored pricing with the model supplying dispersion, bet other books at 3 points or more of edge) made +6.10% on 6,424 dev bets and -1.78% on 35 holdout bets (interval [-33.1%, +28.0%]); the holdout was nearly uninformative because the archive changed how it timestamps lines in 2025-26. A post-hoc availability tier showed +4.51% on 19,491 bets and is explicitly not the headline. The forward ledger at 2026-11-02 had 1,027 settled picks, +2.2% ROI with interval [-4.1%, +7.7%].
- **Assists-specific claim.** The tracking-feature assists model "looked better in backtests", but its unreviewed forward assists picks stood at -28.8% on 82 bets (old model -11.3% on 101), and on log loss it leads the old model by +29e-4 with a 95% interval of [-81, +117] (repo's units, claim). Unresolved by the author's own account, seven game dates.
- **Doctrine flags.** The betting rule anchors on FanDuel's final line and price, so as a pricing rule it is market-as-input and incompatible with our doctrine as a model. The projection model underneath (box scores, official injury reports, tracking counts) is market-free and is the part of interest. The repo is a process and data borrow, not a model borrow.
- **Contamination, visible from README.** It names a "leaky, ceiling only" box-score-absence injury feature set beside the "honest" report-based one (README file list), and rejects the model-free line-gap rule as "mostly phantom" because the gap sits where the other book's line is hours stale. Both are good hygiene signs. I could not read REPORT.md past its first 12,000 characters (helper print limit), so section 7 onward (timestamp regime, phase-2 injury workflow) is unread.
- **Activity and license.** Active in a short burst (created 2026-10-26, pushed 2026-11-05). No license: ideas only, no code.

### 1.2 franciscomrato/NBA_Prediction_Model: pass

Points, rebounds and assists quantile-ensemble pipeline, MIT, created 2026-05-03, pushed 2026-08-02, 0 stars. Forward-chronological split (newest 10% as test), `shift(1)` rolling features, isotonic calibration fitted on a validation split. Assists MAE 1.489 against 1.564 for the season-average baseline (claim; a 4.8% reduction the author calls moderate). Calibration is reported as ECE and Brier "over threshold-outcome pairs swept around each player's median", which is a self-referential yardstick (no market, thresholds chosen by the model's own median), so its assists Brier of 0.0554 and ECE of 0.0050 cannot be compared with our line-based ECE of 0.0206 and must not be imported. The only market test is a points-only P&L on 6,176 matched 2021-22 BettingPros bets (deployed ensemble +1.44% all bets, edge bands up to +14.74% at edge above 3); edge thresholds are read off the same holdout (a multiple-looks pattern), and no assists P&L or market log loss is reported. Honest in tone (the README volunteers that all predictors under-predict stars by 6 to 8 points) but flattering in metric choice. Pass; nothing to borrow.

### 1.3 omedakbari/nba-edge-model: pass

Per-stat HistGradientBoosting models, 129,534 player-game rows, trained on 2019-2024, validated 2024-25, tested 2025-26 (chronological, claim). Probability comes from a Gaussian CDF around a 40/60 L10-baseline and model blend; the 40% weight was grid-searched on pooled Brier over "112,422 picks" from a calibration audit (README claim), a selection step whose split is not stated. The headline backtest is hit rate by model-confidence threshold (assists 55.7% at P of 55% or more, 5,058 picks), with no price, no market baseline and no log loss. No license. Pass.

### 1.4 RonTonPeso/nba_alpha_prop: pass, with one process note

XGBoost and PyMC hierarchical models plus lineup shifts for points, rebounds and assists, compared with Kalshi mids; MIT; created 2026-05-15, pushed 2026-11-27. Candidly "no bets, no EV claims", with point-in-time feature clocks (`event_time < as_of`, `available_at <= as_of`) stated in the README and model card. The published M5 result uses a normal band rather than a count distribution, a 20% date-tail holdout, and a Brier of 0.159651 against 0.168920 for its own prior baseline on Kalshi contracts (claim); the market is the line source, not a Brier comparator. Pass as a model. The explicit `available_at` clock is the same discipline our causal priors already keep.

### 1.5 letonny/nba-player-prop-prediction: pass

CatBoost, XGBoostLSS and NGBoost over four seasons, MIT, pushed 2026-11-28. Reports an assists Brier of 0.0798 "on evaluated statistical thresholds, not arbitrary sportsbook lines" and an exploratory 85%-confidence selection policy hitting 93.22% on a season it states was previously inspected. A 93% hit rate from probability-selected thresholds on reused test data, with the author's own caveat, is a selection artifact of low or extreme thresholds, not a market result. No market comparison. Pass.

### 1.6 Soskid107/nba-prop-engine: pass

Daily workflow tool (BET/LEAN/WATCH tiers, audit, "Guardian" checks) with shipped model pickles; MIT; pushed 2026-03-20. The README reports no strength metrics. Pass.

### 1.7 praveenpuviindran/propedge: pass (stub)

The tree lists a Poisson model, calibration and backtest modules and unit tests, MIT, but the README is a 404, the reported repo size is about 3 KB and its whole history is one day (2026-03-16). Nothing evaluable.

### 1.8 anaborne/kalshi-prop-calibration: pass as a model, a process borrow

Pre-registered study of whether a free-public-data forecast beats the Kalshi mid-quote on NFL and NBA props (87,053 observations, 2025-26). MIT, created 2026-08-29, archived. Claims: the pre-registered Brier-skill gate passes in sample (+0.0114, game-clustered interval [+0.0027, +0.0205]) but the model loses (-0.0219) on the 82.7% of observations where the market is two-sided; the pass came from treating (bid + ask) / 2 as a probability when one side was absent (16.0% of scored observations). Errors and corrections are published beside the null. I do not know from what I read whether the NBA series include assists (KXNBAAST); that is unchecked. It is the cleanest published null in the field and the source of borrow 4.

### 1.9 merrittocratic/nba-props: pass (watch)

README is capture-only: daily raw snapshots of NBA prop lines (The Odds API, including `player_assists`) and Kalshi and Polymarket prices at open, morning and close, so "a model can be graded against them later". The repository description claims a simulation model benchmarked to de-vigged closes and exchange prices, but no results appear in what I read. No license, pushed 2026-12-27, the most active repo seen. Worth re-checking next sweep.

### 1.10 NickAltstein/Propstein: pass

Apache-2.0 pricing terminal, receiving props (NFL) oriented, with a hash-chained receipt ledger and fixed edge gates; surfaced in code search for NBA model docs (`src/nba_model/DECISIONS.md`), which I did not open. No assists model evidence read. Pass.

## 2. How the public field compares with MOD-52

- **Standalone model vs market.** Our frozen holdout: model 0.69067 against market 0.68631 (gap 0.00436). The only public number in the same spirit is seantanger's pooled-market dev result, 0.6988 against 0.6854 (gap 0.0134, claim, different panel, not assists-only). The direction agrees and no panel here is comparable, so I draw no magnitude conclusion.
- **Blending.** Our dev-fit blend tied the market (0.686309 against 0.686313). seantanger's consensus-anchored pricing also edged out any single book on log loss while failing as a bettor (claim). This agrees with the registry's reading that the market is the strongest single predictor here; it is the doctrine-incompatible way to use it.
- **Honest metrics.** Of the ten, only seantanger and anaborne grade against market prices at all, and only seantanger covers assists.

## 3. Borrow list

All items are reimplementations specified from our own banks. None of the useful repos carries a license that permits adaptation (seantanger and merrittocratic have none; anaborne is MIT but is a measurement idea, not code we would lift). Each states the row it serves and the settling test.

1. **Honest-vs-ceiling injury features, with the leaky set run as an upper bound (seantanger, injury_features).** Serves MOD-52 refinement R3 (teammate-out assist reallocation) and the same flag on MOD-49 and MOD-50. When the MIN-07/MIN-08 direct injury join exists, build the teammate-out feature only from the pre-tip report (what was knowable) and, separately, from box-score absence (leaky), and report the leaky version only as a ceiling that sizes the most R3 could ever be worth. *Settling test:* paired dev OOF log-loss delta against the R1 refit for the honest feature, with the ceiling beside it. If the honest gain is under about a quarter of the ceiling, R3 is not worth the data build.
2. **Player-tracking assist-creation features, rescaled by the league season-to-date rate (seantanger, tracking_live).** Serves MOD-52 as a candidate new fitted component on the NB rate (potential assists, passes, touches, time of possession, opponent potential assists allowed; each count divided by the league's season-to-date rate because stats.nba.com changed definitions in 2024-25 and 2025-26, per the repo). The repo's own evidence for it is unresolved (+29e-4, interval [-81, +117], forward picks negative), so this is a candidate, not a promise. Two gates before anything is built: our own tracking bank must exist or be sourceable (not checked), and a new scraped or pulled source needs a recorded ToS or permission check in CONTEXT.md first, per the shipping rules. *Settling test:* add as one fitted component on dev OOF folds under the R1 protocol; paired log-loss delta against R1 with a day-clustered interval; holdout untouched until frozen; the count of variants tried stated and penalised.
3. **Price-availability tiers on the benchmark (seantanger, clean120 and its siblings).** Serves R4 (forward BestBook tape grade) and an audit of the existing 58,788-row panel. The idea: count a market price as the benchmark only when its line was updated after the reference line and within a stated window of tip, and report the grade under each tier. The author's model-free line-gap rule showed +15.6% that was mostly phantom from stale lines. *Settling test:* grade the model-vs-market gap on the BestBook tape (752 segments plus live, per the row) under at least three staleness tiers; if the market's own log loss or our gap moves materially with tier, the benchmark has stale-line contamination and the dev-gate and holdout numbers need a staleness footnote.
4. **Two-sided quote gate before any exchange mid is a benchmark (anaborne).** Serves R4 wherever the BestBook tape carries exchange prices (Kalshi, Polymarket, Novig, ProphetX appear on that tape per the row). A one-sided (bid + ask) / 2 is not a probability and flipped the sign of the author's headline score. *Settling test:* count the one-sided share on the tape's `player_assists` rows, then recompute the market log loss on two-sided rows only; the gap should not change sign.

Not borrowed, with reasons: the quantile alpha shift, the L10 blend weight and star-bias fixes (franciscomrato, omedakbari) are point-estimate tools for a distribution we already model; the confidence-threshold hit-rate reporting (omedakbari, letonny) is the flattering-metric pattern the skill warns against; the point-in-time clock (RonTonPeso) we already keep; pre-registration with dated corrections (anaborne, seantanger) we already do via the frozen holdout and the one-shot grade. Their variant-count disclosure matches the standing rule, and our R1 to R4 reports should keep stating counts.

## 4. Verdict on the rest

Nothing found beats what we run, and no public repo reports an assists-only model graded on log loss against a de-vigged market with a walk-forward holdout. The remaining hits are hobby predictors, dashboards and capture scripts; they are rejected on their descriptions in `INVENTORY.md`. The field's best independent evidence (seantanger) is a null that agrees with ours. Five code-search leads were not inspected in depth because the 10-repo budget was spent: bgoldman22-code/RRMODEL (a phase-38 assists classifier script and NBA architecture docs), mopsha/betlab-portfolio (player_nba model, CLV grading), Skiru/bet (a dated NBA player-model evidence folder with a calibration script), devinhanif/basketball_predictions (a pre-registration doc) and rickeyalackey89-max/Atlas (a calibration trainer). They are the first look for the next sweep.

## 5. Briefs for owner contact

None. Every borrow is a reimplementation from our own banks and needs no permission. If Luc ever wants seantanger's tracking feature code or its ledger comparison file rather than a reimplementation, that repo has no license and the code could not be used without the owner's permission; a brief would then be written (repo, owner, the ask, the case). It is not needed now and I contacted no one.

## 6. What I did not check

- No code read anywhere; nothing run. Every strength number above is a README or report claim, not a verification.
- seantanger's `workspace/REPORT.md` was read only to the helper's 12,000-character print limit; `JOURNAL.md` (the full experiment record, including the assists tracking and injury results) and `ast_compare.csv` were not opened. The assists-tracking claim comes from the top-level README.
- franciscomrato's README was read to 12,000 characters (the P&L reading-honestly and limitations sections beyond that are unread); omedakbari's DECISIONS.md was read only in part; anaborne's RESULTS.md only in part, and whether its NBA series include assists is unknown.
- Whether our own banks hold player-tracking data, and the ToS position for pulling it, were not checked; borrow 2 is gated on both.
- Search depth: 13 repo searches and 4 code searches. GitHub repo search ANDs terms, so assists-plus-metric crosses returned nothing; code search returns 20 per query with no paging. Repos outside those queries, non-GitHub sources, papers, and private work are not covered. One extra code search was started by mistake and killed before returning; nothing from it was used.
- Star, license and push-date figures are the API values returned on 2026-12-27 and may differ from the live site.
