# GitHub Metric Sweep — 2026-11-11

Luc's direction (Nov 11, 2026, widened ~01:18 CT): search GitHub PRs, issues, and code for sports-betting model analyses whose reported scores beat the market benchmark they report against. Any league, any market. A genuine candidate must state (a) a model score, (b) a market/closing benchmark or CLV/ROI at stated odds, and (c) a sample size, with a positive margin over the benchmark. Bare scores with no benchmark and no n are noise.

## Yield table

| Surface | Query families run | Raw hits (sum of reported totals) | Notes |
|---|---|---|---|
| Code search | 24 (12 narrow-scope + 12 widened: WNBA, tennis, MLB props, team totals, first halves, alt lines, SGP copula, goalie saves, CLV/ROI props) | ~17,600 | One query (copula SGP) hit the search rate limit and returned no count. Totals are loose: GitHub code search matches terms across a file, so most hits are de-vig utility code, coursework, or plans with no results table. |
| PR search (via issue index, `is:pr`) | 9 | ~13,200 | Totals are inflated by loose matching (e.g. "model vs market" + "log loss" returned 7,402). Top results were dominated by AI-scaffolded project PRs; the honest ones self-report negatives. |
| Issue search (`is:issue`) | 5 (narrow pass) | 0 | Phrase queries returned zero on every family while the same phrases returned hundreds as PRs. Issue text is not where results live. |
| Commit search | 0 completed | n/a | `search_commits` is not in the GitHub connector's reviewed read-only set; the commit surface could not be run in this pass. |
| Artifacts dug one level (results files, reports, PR bodies read in full) | 22 | n/a | 6 with any positive margin claim, 16 classified does-not-beat, unverifiable, or plan-only. |

Noise count: effectively the entire raw yield minus the 22 dug artifacts. Of the dug set, most of the remainder was plans, specs, and "expected outcomes" documents with no measured result.

Method note: the richest vein was committed results artifacts in repos (backtest reports, status docs, changelogs), exactly as suspected. PR and issue text almost never contains a complete (score, benchmark, n) triple; when a PR did contain one, it was a negative result the author was documenting.

## Genuine candidates (positive margin over a stated benchmark, with n)

### 1. NHL shots-on-goal props — qtc8m722n9-dot/nhl-bettings-pipeline — BEATS BENCHMARK AS STATED (forecast score), bet-level economics unproven

- Artifact: `data/shots2/report.md` (also `docs/STATUS.md`, `data/backtest/report.md`).
- Market/stat: NHL skater shots-on-goal over/under lines, Pinnacle-priced.
- Model log loss **0.6806** vs Pinnacle at pick time (1:50 PM snapshot) **0.6820** vs Pinnacle close **0.6823**; Brier 0.2438 vs 0.2445/0.2446.
- n: **16,267** matched lines (15,786 with a close).
- Holdout discipline: strong. Model fit on 2023-24/2024-25 only, scored on the full 2025-26 season; features built from earlier dates only (leak checks documented); blend weights fit Oct-Dec 2025 and frozen before the Jan-Apr 2026 bet test.
- Encompassing test: outcome ~ a·logit(Pinnacle) + b·logit(model) gives b = **0.651, 95% CI [0.500, 0.803]** — the model carries information the pick-time Pinnacle price does not, by the same opinion-pool test our soccer work uses.
- The caveat, in the author's own numbers: the bet test is not profitable evidence. Blended bets Jan-Apr (n=495): ROI +3.0% with CI [-6.3%, +11.4%], and CLV vs the Pinnacle close is **negative** (-1.39pp, beat close 21%). Pure-model bets (n=2,493 full season): ROI +3.1% CI [-0.7%, +7.0%], CLV -2.01pp. So the forecast beats Pinnacle's price on log loss while the bets taken at soft-book prices did not beat the close. Both halves are the author's own reporting.
- Adaptability: consumes skater TOI splits (EV/PP/SH ice time), role/usage, opponent shot rates, schedule/rest, and Pinnacle SOG lines at a fixed pre-game snapshot plus closes. This is the same data family as beezy's NHL skater work: the D1 program already banks shift/TOI data (~9,400 shift-chart requests) and skater prop lines. Pinnacle-specific line coverage through ParlayAPI is **unconfirmed**; the method needs one sharp book's SOG lines at a consistent snapshot time, which any sharp-book feed would satisfy in principle.

### 2. WNBA in-play moneyline — Xilithh/wnba-inplay-model — BEATS AS STATED, tiny n

- Artifact: `docs/RESULTS.md`.
- Market/stat: WNBA in-play win probability at quarter checkpoints, vs the live market midpoint (normalized two-token quote).
- Prospective frozen sample: model log loss **0.333** vs market **0.350**; matched subset n=82: **0.338 vs 0.350**. Brier 0.103 vs 0.110.
- n: **83** checkpoints across 10 slates. The author labels this a descriptive comparison with no statistical test claimed, correctly.
- Holdout discipline: good process (locked holdout evaluated once for the pregame prior, preregistered forward sample) but the market comparison itself is the small live sample.
- Adaptability: consumes live order-book WebSocket events (20.7M archived), play-by-play checkpoints, and a pregame sportsbook consensus prior. beezy does not currently bank in-play WNBA order-book data; ParlayAPI in-play WNBA coverage is **unconfirmed**.

### 3. NHL game model blend — same repo (qtc8m722n9-dot/nhl-bettings-pipeline) — POSITIVE BUT IN-SAMPLE, flagged

- Artifact: `data/backtest/m3eng/report.md`.
- Market/stat: NHL moneyline, puck line, totals vs Pinnacle (1:50 PM snapshot), 2025-26.
- Blend log loss beats Pinnacle on all three: ML **0.6810 vs 0.6834** (n=1,208), spread **0.6181 vs 0.6212** (n=1,205), total **0.6831 vs 0.6881** (n=608). The standalone model does NOT beat Pinnacle (ML 0.6830 vs 0.6834 is a tie; spread and totals worse).
- What's missing: a clean holdout. The blend weights were fit on the same 2025-26 season being scored, and the author says so ("this season was already looked at, so treat as a check, not proof"). The opinion-pool weights on the model (0.37-0.46 on ML/spread) are the interesting signal; the blend's headline numbers cannot be taken at face value.
- Adaptability: consumes xG-based game simulation plus a goalie-pull/empty-net phase model and Pinnacle snapshots. xG and goalie data are within beezy's NHL stack (MoneyPuck-class free data is on the ingestion ban list per Argon's data directions, so the xG source specifically would need a ruling; NHL game lines as a betting vertical are killed, so this is a method reference, not a build candidate).

### 4. Soccer 1X2 — Ninety / 90Machine (web adjunct, not a GitHub artifact) — SINGLE-SEASON BEAT, MULTI-SEASON DOES NOT BEAT

- Source: the90fc.com/accuracy, surfaced by the web dig after the kmwenda1 query.
- 2025/26: model log loss **0.9618 vs Pinnacle closing 0.9641**, n=898. Their market-blended "best estimate": **0.9605 vs 0.9636**, n=619.
- Six seasons: n=10,707, model is 0.004-0.005 log loss **worse** than the close, by their own statement. One good season is not proof, and they say that too.
- Holdout discipline: forecasts from models trained only on earlier seasons; the current season has since been used for ship decisions, so it is no longer untouched (disclosed).
- Calibration vs our bar: our pooled soccer model loses to the Pinnacle close by 0.0245 (0.9915 vs 0.9670, n=1,269). Their standalone model over six seasons is roughly 0.005 behind the close — closer to the market than ours, but still behind it. The only soccer "beats" anywhere in this sweep are one-season and blend variants.
- Adaptability: consumes football-data.co.uk results/odds and Polymarket prices — the same free stack beezy's soccer vertical already runs on. Nothing new to bank.

### 5. NHL moneyline — AZMango (web adjunct) — TIE, reported as a tie by the author

- Source: azmango.com/nhl/record.
- Backtest 2020-21 onward, walk-forward by game day: model log loss **0.6572** vs closing line **0.6574**, n=**8,224**. The author's summary: "we match the closing betting line; we do not beat it." A 0.0002 gap at n=8,224 is a tie.
- Adaptability: power ratings plus goalie/rest adjustments on closing moneylines; nothing beezy lacks.

### 6. NBA PRA props — SilverCrocus/NBA-props-Model — STRONG CLAIM, MISSING THE BENCHMARK SCORE

- Artifact: `docs/validation/CORRECTED_BACKTEST_SUMMARY.md`.
- Claim: 2023-24 NBA points+rebounds+assists props, 2,060 bets at a 3+ point edge threshold, 79.66% win rate, **ROI +61.98%**, CLV rate 50.6%, profit $127,685 on $206,000 wagered (flat $100).
- What's missing: any model-vs-market probability score. No log loss or Brier against the de-vigged market is reported anywhere in the artifact, so the claim cannot be checked the way every other candidate here was. The ROI is roughly 5x the "best in world" band in the author's own comparison table, the backtest line-shops the best price across 10 books after the fact, match rate is 19.8% of predictions, and the document itself flags possible remaining bias (an earlier version of this same backtest was inflated by an 8x duplication bug the authors caught). Single season, no 2024-25 validation yet (listed as their own next step).
- Verdict: UNVERIFIABLE AS STATED. If a market-relative score or a second-season replication appears in that repo, it becomes the most interesting NBA lead in the sweep. As written, it does not clear the candidate rule.
- Adaptability (if it ever verifies): consumes player game logs, rolling lag features, and multi-book prop lines — all within beezy's existing NBA data family plus ParlayAPI prop lines.

## Dug and classified DOES NOT BEAT (the honest bulk of the yield)

| Repo / artifact | Market | Model | Benchmark | n | Discipline |
|---|---|---|---|---|---|
| haohaohao-cell/pythia-pl, `reports/results_block.md` | EPL 1X2 | blend LL 0.9775 | de-vigged close 0.9565 | 3,074 OOS | Walk-forward, 9 seasons. Gap +0.0210, nearly identical to our soccer gap (+0.0245). |
| kmwenda1/football-predictor, README | EPL 1X2 | 0.9870 | bookmaker 0.9646 | 2,280 | Walk-forward, 6 seasons. |
| Vasilispapg/AI-powered-Football-Match-Predictor, README | Soccer 1X2 | opening+features 1.0037 | close 0.9973 | 29,971 OOS | Large-n, honest negative. |
| Ax-47/money-printer-research, PR #34 | Soccer | 0.985 | closing 0.966 | not stated in PR | Draft PR adding the split itself. |
| Michdriod/football-data-predict, MODEL_AUDIT | Soccer H/A win, O2.5 | 0.628 / 0.583 / 0.690 | close 0.615 / 0.570 / 0.683 | 460 holdout | Untouched holdout; loses on every market. |
| yangitangi/nfl-model, PR #4 | NFL moneyline/spread (MAE/Brier) | Brier equal to market; MAE -0.003 (SE 0.007) | market | 544 | Exemplary: frozen params, pre-registered, holdout scored once. Verdict in PR: "no evidence of a real edge." A tie, not a beat. |
| ejuntan/nhl-predictor, MODEL.md | NHL moneyline | LL ~0.68 | published closing figure ~0.66 | large | Author's own conclusion: market is sharper; comparison is to a published figure, not head-to-head closes. |
| mopsha/betlab-portfolio, MODEL_CHANGELOG | NFL anytime-TD reads | read LL 0.5540, model 0.5616 | Pinnacle 0.5534 | 581 reads | Pre-registered kill rule executed: weight set to 0 when the read failed to beat Pinnacle. |
| qtc pipeline, `data/backtest/report.md` (M3/M4 methods) | NHL game lines + SOG (old model) | ROI +2.5% / -4.9% | CLV vs Pinnacle close -1.61pp / -2.17pp | 993 / 1,176 bets | Same repo as candidate 1; its older methods lose on CLV even where ROI is positive. |
| sellwock/Conquer, PR #29 | NBA props (pick fit) | n/a | n/a | 66 + 98 games | Signal "looked strong on the first 66 logged games and vanished on the next 98." No scores published. |
| micahp/legendarypicks, tennis backtest | Tennis match winner | simulator LL 0.6628 (ATP) / 0.6486 (WTA) | Elo 0.6490 / 0.6210 | not stated | Loses to its own Elo baseline; no market benchmark at all. |
| phat-d0/Tennis_Model, PR #103 | Tennis Elo variants | n/a | Pinnacle | n/a | Title is the result: "no variant beats the market." |

Plan-only artifacts (no measured result, excluded): Risky-Scout/nflprops PHASE_10 (a backtest spec with acceptance tests, no numbers), bgoldman22-code/RRMODEL NFL receiving props summary (an "expected outcomes" document; its market probabilities are simulated with a flat 5% vig, and the file's own next step is "replace simulated market odds with actual books").

## Adjunct web corroboration (outside GitHub, found during the dig)

Three independent public track records report the same shape as our audits: TipsAudit's best soccer ensemble trails the Pinnacle close by ~0.022 log loss (n=5,960, vs our 0.0245); BetSetGo's football walk-forward shows the closing line at LL 0.9670 — the identical figure to our Pinnacle close benchmark (0.9670) — with its Elo model at 1.0085; Sooth's NFL Elo records Brier 0.22151 vs the de-vigged close's 0.21038 on 2,671 out-of-sample games (vs Haber's 0.222 vs 0.209 from the earlier repo review). Four separate pipelines, ours included, land within a few thousandths of each other on both the benchmark and the size of the model's deficit.

## Yield verdict

Plainly: **no GitHub artifact in this sweep reports a clean, replicated, out-of-sample beat of a sharp closing benchmark in any market beezy trades, at a sample size that would survive our own gates.** The sweep ran ~30,000 raw hits across code and PRs; 22 artifacts were dug; 16 were honest negatives, ties, plans, or unverifiable claims.

What did surface, in order of value:

1. **One real forecast-quality beat in a prop market**: the NHL shots-on-goal model (candidate 1) beats Pinnacle's own price on log loss over 16,267 lines with clean temporal discipline and an encompassing weight of 0.65 [0.50, 0.80]. That is a stronger public prop result than anything else found, in a stat class adjacent to our proven saves edge, on data we largely already bank. Its bet-level CLV is negative, so it is a modeling lead (residual information in TOI/role features against a sharp price), not a proven betting edge.
2. **Two small or conditional beats**: WNBA in-play at n=83 (candidate 2) and one-season/blend soccer results that reverse on the full sample (candidate 4).
3. **Convergence evidence**: every disciplined public pipeline we found loses to the close by roughly the same margin we do, and the closing benchmarks themselves agree across projects to three decimal places. Our models are not unusually bad; the public record says the deficit is the normal condition.

What this does not prove: absence in public artifacts is not absence in private. Anyone holding a real, replicated edge has no reason to commit the results file to a public repo, and the one population that would (researchers publishing negatives, hobbyists documenting honestly) is exactly the population this sweep sampled. The sweep can rule out an *openly published* shortcut. It was never going to find a syndicate's edge, and it didn't.

