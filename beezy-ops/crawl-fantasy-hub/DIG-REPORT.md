# RES-35: The fantasy-hub college basketball model, found and read

The model behind the output the owner pasted on Dec 2, 2026 lives in one folder of the repo: `src/lib/models/cbb/`. The pasted output is not a screenshot of a run somebody did elsewhere; it is a file the repo itself writes, `research/fit-cbb.txt`, produced by `scripts/fit-cbb.mts` on 2026-11-02 (that date is stamped in `backtest.json`). Every number in the paste, down to the parameter sets and the trailing sigma line, traces to code read below. Nothing from the clone was executed; this dig is text only.

The repo as a whole is a Next.js fantasy sports hub (package name `fantasy-hub`, marked private) with sibling model folders for the NFL, NBA and CFB, player prop models, a tournament bracket model, and bet tracking. Only the CBB game model is covered here.

## File map

| File | Role |
|---|---|
| `src/lib/models/cbb/model.ts` (223 lines) | The model itself. `CbbRatings`, an online offense/defense points rating; `trankProject`, the Torvik projection; `blend`; win and cover chances from a normal CDF. |
| `src/lib/models/cbb/torvik.ts` (130 lines) | Readers for Bart Torvik's free files, plus the name matcher that joins Torvik team names to ESPN team ids. |
| `scripts/cbb-history.mts` | Builds the dataset: ESPN finals, DraftKings open and close per game, Torvik's stored per-game projections. Writes `.cache/cbb/games.json` (a local cache, not committed). |
| `scripts/fit-cbb.mts` (334 lines) | The fit and backtest harness. Fits rating constants, fits blend weights, grades everything, and writes `params.json`, `backtest.json`, `seed.json` and `research/fit-cbb.txt`. |
| `src/lib/models/cbb/params.json` | The fitted constants the live model runs on. Matches the paste exactly (see below). |
| `src/lib/models/cbb/learn.ts` (259 lines) | The slice definitions (`CBB_SLICES`), the read/bet/settle logic, and the candidate builder for the shared learning engine. |
| `src/lib/learning/engine.ts` | The shared slice-promotion engine; `CBB_MODEL_GATE` at line 638 sets this model's promotion bars. |
| `src/lib/models/cbb/store.ts` (645 lines), `track.ts` (229), `lines.ts` (158) | The live forward test: a runner that folds in new finals, saves its number against the current DraftKings line, and grades finished games. |
| `src/lib/models/cbb/backtest.json`, `seed.json` | The graded results the site's Research tab reads, and the ratings after 2025-26 that seed the live 2026-27 season. |
| `src/app/picks/cbb/` | The pages (`CbbView.tsx`, `CbbGame.tsx`). Display only. |

## How the model works

### Our side: an online points rating

Each team carries two numbers in raw points per game: an offense (points scored above the league average) and a defense (points allowed below it). The league average starts at `avg0` = 72 and drifts toward observed scoring with a small per-game update (weight 0.002).

Expected score for a team is `avg + own offense - opponent defense`, plus or minus the home terms: half of `hfa` and half of `hfaTotal` are added to the home team's expectation and the `hfa` half is subtracted from the visitor's. At a neutral site both home terms are zero. Margin is the difference of the two expectations; total is their sum.

After each game, the two score errors (actual minus expected, per side) are clipped to plus or minus `cap`, and the four affected ratings move by the clipped error times a learning rate. The rate is per team and decays with games played: `k(n) = kMin + (k0 - kMin) * 0.5^(n / halfGames)`. With the fitted values (`k0` 0.7, `kMin` 0.06, `halfGames` 6), a team in its first games moves fast and settles to a slow drift by midseason. The rate is halved in the update (`k/2`), and each rating moves at the rate belonging to the team that owns it.

Seasons roll over by multiplying every rating by `carry` and resetting game counts. The fit chose `carry` = 1, meaning ratings carry into the next season at full strength with no regression toward zero.

Leak control is real: the walk-forward in `fit-cbb.mts` projects every game on a date before adding any of that date's results, so a projection uses only finals from earlier dates.

### The parameters, in plain terms

- `hfa` 4: home court edge in margin points.
- `hfaTotal` 2: home edge in total points (home games score slightly higher overall).
- `k0` 0.7 / `kMin` 0.06 / `halfGames` 6: the learning-rate schedule above.
- `cap` 80: the per-side error clip. The search grid ran 25 to 80 and the fit picked the loosest value, so in practice almost no real game is clipped (a side's miss rarely reaches 80).
- `carry` 1: full carryover between seasons.
- `avg0` 72: starting league average points per team.

The constants were fit by coordinate descent, three passes over a grid, minimizing `margin RMSE^2 + 0.5 * total RMSE^2` on walk-forward 2024-25 projections (2023-24 is warmup only). The three passes in the paste are those passes converging (loss 328.304, then 326.504 twice). Note the objective weights totals at half weight, which matters below.

### The Torvik side

Two different Torvik inputs are used in two different places, and the distinction matters:

- Live, the model reads Torvik's team file (`{year}_team_results.json` from barttorvik.com) and projects a game from adjusted efficiencies the standard way: possessions = tempo A times tempo B divided by league tempo; points = adjusted offense times opponent adjusted defense divided by league efficiency, times possessions over 100. League efficiency and tempo are plain averages across the team file. The fitted `hfa` is added as a flat home edge.
- In the backtest, the Torvik number is not computed at all. It is Torvik's own stored pregame projected score for each game, read from his schedule file (`{year}_super_sked.json`, the projection stored at column 54 of each row), matched to ESPN games by date (with one day of tolerance either way for late tips) and by team names run through a squeeze function (case, punctuation, "St." and "State" normalization) plus a 27-entry alias table. Where home and away come out flipped, which happens at neutral sites, the harness accepts the reversed match and flips the projection. Match rates: 6,139 of 6,293 Torvik games for the 2025 file and 6,142 of 6,300 for 2026; the unmatched names are mostly non-Division I schools, exactly as the paste says.

### The blend

Blend weights were fit by grid search (w from 0 to 1 in steps of 0.05, minimizing RMSE) on 2025-26 games before 2026-01-15 that have a Torvik line (3,279 games): margin takes 0.25 ours and 0.75 Torvik; totals take 0.55 ours and 0.45 Torvik, plus an additive bias `b` = +1.03, which is the fit half's mean total residual (the blend under-predicted totals, so a point is added). The two sigmas are the standard deviations of the blend's residuals on that same fit half: 12.85 for margin, 17.91 for totals. Win chance is the normal CDF of margin over sigma; cover and over chances work the same way against the line. The judged set is 2025-26 games on or after Jan 15 with a Torvik line: 2,863 games, 2,858 of them with a closing spread. The "strong lean" thresholds (2.94 spread, 5.08 total) are the 70th percentile of the absolute blend-minus-close gap on the fit half's priced games, i.e. the top 30 percent of disagreements count as strong.

### Grading

Accuracy is RMSE for ours, Torvik, the blend and the closing line, plus straight-up winners with favorite-bucket calibration and a Brier score. Betting records are computed at the open and at the close, in edge buckets (0-1, 1-2, 2-3, 3-5, 5-up, all), always taking the blend's side, always priced at a flat -110 (units are wins times 100/110 minus losses). The t-stat printed is a coin-flip t, (win rate minus 0.5) over sqrt(0.25/n); it does not test against the 52.4 percent break-even that -110 pricing implies. "Line moved our way" is the mean open-to-close move in the bet's direction, with its own t.

The lines themselves come from ESPN's core odds API, one call per game, read by `readOpenClose` in `src/lib/models/nba/game-lines.ts`: the preferred provider order is DraftKings, then ESPN BET, then FanDuel, skipping live items, with a moneyline-based check that flips a spread whose sign disagrees with the favorite. So every open and close in the grading is one book's line as ESPN republishes it, not a multi-book consensus. The per-game odds JSON and the joined `games.json` live in `.cache/cbb/` on the author's machine and are not in the repo, so the exact graded line set cannot be re-derived from the clone alone; the code path that produced it is fully visible.

### The learner

The learner does not learn the model. `params.json` changes only when a person re-runs `fit-cbb.mts`. What learns is a set of named slices in `learn.ts`, each a paper bettor that stakes 1 unit at the first saved price on games tipping after the slice registered. Slices form narrowing trees off two roots: the spread tree (`cbb:lean` for any edge, then `edge3`, then `edge5`, plus `agree` and `split` on whether Torvik's number is on the same side, `home`, `away`, `neutral`, `fav`, `dog`, `conf`, `nonconf`, `early`, `with-move`, `vs-move`, and `fade8`, which bets against the model when it is 8 or more points off the market) and the total tree (`total`, `total5`, `under`, `over`, `total-agree`). Parallel trees grade three outside pickers' published numbers (Harris, David, Sam) the same way.

A weekly review in the shared engine (`src/lib/learning/engine.ts`) can promote a slice from paper to live tracking only past `CBB_MODEL_GATE`: at least 150 games over at least 3 weeks and 150 bets, t of at least 1.96, a refinement must also beat the slice it narrows at a paired t of 1.645, at most one activation per review, with drawdown and weekly loss caps; a live slice that then loses over its next 60 games at t 1.645 is rolled back. Every step is written to a journal. The live runner (`store.ts`) works on a 15-minute pulse, folds new ESPN finals into the seeded ratings, fetches current Torvik ratings (cached six hours), reads DraftKings lines via ESPN for games tipping within 36 hours, and judges each game at the first price it saved a number at. Nothing is staked; it is a forward test with pre-registered gates, and its own header in `track.ts` summarizes the backtest honestly, including that the leans of 5 or more at the opener are a hint rather than a proof.

## What the code says about the output's notable features

**Totals grade worse than margins, and the code stacks the deck that way.** Four reasons, all visible in the source. First, the rating constants were chosen under an objective that counts total error at half weight, so the fit traded total accuracy for margin accuracy. Second, the total is a sum of two team expectations built from the same ratings, so a pace or tempo miss adds into the total, while the margin is a difference where shared error cancels. Third, the blend leans hardest on the weakest component for totals: our own total RMSE is the worst of the three sources on the judged set (17.27), yet totals take 0.55 weight on ours, while margins take only 0.25 on ours and 0.75 on Torvik, the strongest margin source. Fourth, totals needed the +1.03 bias patch to be centered at all, and with `sigmaTotal` at 17.91 a 5-point total edge is a far smaller share of the noise than a 5-point spread edge, which is why the strong threshold for totals (5.08) sits so much higher than for spreads (2.94).

**The 5-plus slice is an opener effect, and it is thinner than it looks.** In the judged post-Jan-15 table the 5-up bucket at the open is 61 bets (37-24). The bigger 151-102 line comes from the slice grading, which covers the whole 2025-26 season, including the pre-Jan-15 games the blend weights were fit on. What the slice does show in both cuts is the close moving toward the bet (2.61 points on the slice cut, 1.23 on the judged cut): where the blend and the DraftKings opener disagree by a lot, the market's own closing line tends to move toward the blend, which is consistent with stale openers being corrected rather than with a durable ratings edge, and at the close the same bucket is ordinary (65-54, t 1.01). The harness's own comments concede the retrospective problem directly: a walk-forward projection can use results from after a game's line opened, since ratings update nightly while an opener may be posted days ahead. The `fade8` slice is the standing warning in the same table: betting against the model at 8-plus points of disagreement went 11-37, and the close moved 11.31 points against those fades, meaning at extreme gaps the model's side was usually the right side of the move even when it did not cover.

**The neutral-site slice (391-308, +47.45u, close moving 1.07 toward the bets) has plausible code-level drivers, none proven by the code itself.** At neutral sites both components zero the home edge, while the raw home margin across the dataset is 9.03 points against a fitted `hfa` of 4, so any opener shading toward the nominal home team gets systematically faded by this model. Neutral games also cluster in early-season tournaments and the postseason, where openers are softest and where Torvik's stored at-the-time projection is at its strongest relative to a book. And the matching code itself treats neutral-site home/away as arbitrary (it accepts either orientation), a reminder that the "home" label in these games is bookkeeping, not a crowd. These are hypotheses consistent with the code; the repo contains no test that separates them.

**Grading caveats worth carrying forward.** The judged set requires a Torvik line, which drops roughly 160 games a season, mostly non-Division I opponents. The slice backtest reuses the blend-fit window, so slice records are background evidence by the author's own label, and the `with-move` and `vs-move` slices are structurally empty in the backtest because the harness calls the read builder with no open spread. All betting math is at a flat -110 with pushes counted apart; there is no price shopping and no consensus line anywhere in the grading. Win-probability calibration (the favorite buckets, Brier 0.199) is computed from the blend margin and the fit-half sigma, and it is genuinely decent; it is also the part of the output with no money attached to it.

## License and dependencies

The repo contains no LICENSE file anywhere in the tree, `package.json` carries no license field, and the package is marked `"private": true`. As cloned, no license is granted in the repo. The model's data dependencies are entirely free: ESPN's public site and core APIs (no key anywhere in the code) for finals and lines, and Bart Torvik's free JSON files at barttorvik.com for ratings and stored projections. The live app stores state in the author's own Redis; the model itself needs nothing paid.

## Against our own CBB builds

Both of our graded builds (MOD-CBB-GL-v1 and the v2 built as MOD-19) lost to the closing price, and so does this one (blend margin RMSE 11.31 against the close's 11.04; spreads at the close 50.8 percent for minus 86 units; totals worse). Two independent stacks have now hit the same wall. The differences are in construction and in evidence machinery:

- **Estimator.** Theirs is an online rating updated game by game with a decaying per-team learning rate and a clipped error. Ours was a batch ratings solve (v1: Torvik-prior ratings core; v2: a per-date weighted ridge over team efficiencies with exponential recency decay), plus a separately fitted home-court layer. Their home edge is two scalars inside the same grid search; v2's HCA repair was its own stage and landed near 3.2 points per fold on residuals, against their single 4.0, and v1's constant had been 6.09.
- **What Torvik contributes.** Theirs blends Torvik's at-the-time per-game projected scores at 0.75 weight on margin, a stored pregame line. Ours used Torvik only as a prior: prior-season final ratings blended into our own solve, never a per-game Torvik line. Their design imports more of Torvik's in-season information; it also means their ceiling is close to Torvik's own accuracy, which the judged table shows (Torvik alone 11.32, blend 11.31).
- **The price graded against.** Theirs is one book, DraftKings as republished by ESPN, at open and close, graded at flat -110. Ours was a devigged multi-book closing consensus from our own BettingPros library bank, graded by paired log loss with blend-uplift tests and Tier-2 calibration bars (ECE, slope, bias) and a shard diagnosis. Their grading has two things ours lacked: an open-line grade and a line-move (closing value in points) column. Ours had the stricter probability grading and the shard machinery theirs lacks; they have no calibration slope, no paired test against the close, and their t-stats test against a coin flip rather than the -110 break-even.
- **Features.** Neither model uses the advanced layer: no four factors, no shot profile, no availability input on their side (ours tried an availability delta in v1; it graded as a third-strike null and v2 dropped it, and the Dec 2 banking lane for the CBB advanced layer exists precisely because neither build had it). Their ratings are final scores only, plus Torvik efficiencies.
- **What happens after the grade.** Theirs keeps going: a live forward test with pre-registered slice gates, promotion and rollback journaling, and outside pickers graded as extra slice trees. Our family was closed for Month 1-2 on the v2 kill read and reopened by owner order on Dec 2; we have no equivalent live slice-promotion layer for CBB.

## Bottom line

The model is real, small, and readable: one 223-line model file, one fit script, one slice file. It is an honestly built ratings-plus-Torvik blend with clean day-level leak control and a candid harness, and its own numbers say what our numbers said: it ties Torvik, trails the closing line, and finds its only interesting shape at big disagreements with the opener, on evidence its own comments label retrospective. The parts most worth borrowing are procedural, not mathematical: grading at the open as well as the close, reporting line movement toward the bet, and the gated slice-promotion journal as a forward-test discipline.
