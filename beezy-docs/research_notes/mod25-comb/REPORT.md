# Comb report - MOD-25 (mod-cbb-props-v2), public college-basketball player-prop models

Combed 2026-12-27 by a Sonnet worker (wave 2, item 7), read-only, through the shared throttled GitHub helper. No clone, nothing run, no owner contacted. Every query and every repo seen is in `INVENTORY.md` beside this file.

The registry note for this comb is owed: this worker did not edit `beezy-docs/WORKSTREAMS.md`. Suggested note for MOD-25: "GitHub comb 2026-12-27: no public CBB props model beats ours; borrow ideas B1-B5 (see mod25-comb/REPORT.md)".

## Top-of-report check against the row

Nothing found contradicts the MOD-25 row text. Two things are worth the owner's eye:

1. The one public lab that builds the same architecture as ours (a minutes lattice with zero DNP mass, times role-shrunk per-minute rates, a count distribution per rung) reports, in its own words, that its model LOSES to the de-vigged price on log loss in all three conference tiers (README-level claim, season 2024 only). Our row's standalone points result is also "not supported" and only the blend-only Tier-2 pass stands, so the two are consistent. The benchmarks differ (theirs is per-book de-vig, ours is the POWER-devig consensus close), so the numbers do not transfer either way.
2. The row says assists and threes are "absent from the historical library entirely". That lab's data-source notes claim a vendor historical archive does retain CBB `player_assists` (58.8% of probed events) and `player_threes` (54.9%). That is a claim about their account and a 2024-era probe; it is a data lead, not a contradiction of our library.

## Headline verdict

**Pass on adoption; borrow five ideas, all reimplementations; nothing found beats what we run.** The public field for college-basketball player props is thin. Repo search on the market's own vocabulary crossed with strength-metric terms (brier, log loss, calibration, walk-forward) returned zero repos for 7 of the 13 repo searches; the whole field that reports anything is two repos, both unlicensed, both from late 2026. Neither compares to the market in a way that would show an edge. The value is process discipline (cbb-betting-lab) and two measurable construction leads (ethanlee1276/App's CBB lab), mapped below onto the two failures MOD-25 recorded: the rebounds level bias that rises with line height, and the points main-line slope defect.

## What the row is

MOD-25 is `mod-cbb-props-v2`, built Dec 2, 2026 on the BNK-24 frames: the two repairs the MOD-23 report named, for NCAA men's basketball player props. Points stays a Tier-2 blend-only shadow source (unchanged from v1; main-line slope 0.797 declared structural). Rebounds is KILL again on the bias prong, much closer (R3 pooled bias +1.51pp against a 1.25pp bar, the 2025-26 fold carrying it at +2.96pp; main lines above 6.5 still +3.19 to +3.30pp). Strength bars are the Tier-2 bars: ECE, calibration slope, paired log-loss gain against the POWER-devig consensus close with a lower bound, level bias at 1.25pp, a blend uplift check, and an executable grade against open. Nothing is wired live.

## What was combed

Thirteen repo searches (market vocabulary in long and short forms, league qualifier, metric terms, plus a projection, a model and a lab sweep) and three code searches (limits 14 and 4). Ten repos were opened (metadata plus README or a named decisive file); only two warranted reading named evaluation files. Code search returned file hits for the metric-term queries and none for the third.

## Per-repo grades (inspected in depth)

### 1. cooperross399/cbb-betting-lab (best match; no README, evidence read from CLAUDE.md, a docs listing, `project_status.md`, `what_we_can_and_cannot_claim.md`, and two source docstrings)

- **What it is.** NCAA D-I men's basketball lab, created 2026-09-01, pushed through 2026-12-28 (dates as the API returned them), owner cooperross399. No license (default copyright). 0 stars, about 227 MB. One of four sibling labs (NHL, EPL, football) whose operating file says two finished siblings measured no edge. Built and operated by an AI assistant under a long CLAUDE.md.
- **Model.** `player_rates.py` docstring: minutes as an exponentially tilted empirical pmf with exactly zero mass at zero (a DNP is a void, so the priced quantity is conditional on appearing; the DNP rate is stored but never multiplied in, pinned by a test); per-minute rates minutes-weighted and shrunk to a role prior indexed by projected-minutes bucket (nine buckets, one table per stat); the role prior is allowed to run downward (claimed rebounds rate 0.168 per minute in the 8-12 bucket falling to 0.130 at 36+, "because big men foul out"). Points threes are derived from the scoring mix. Frozen constants fitted on 2019-2022, validated on 2023, refused for any season their window touches. The estimator opens no file and takes the cutoff day as an argument (a walk-forward guard by construction).
- **Evaluation discipline (claims, README-level and docstring-level).** `prop_grading.py` and `cbb_prop_grading.md`: benchmark is the de-vigged two-sided price joined on the same event, market, athlete, line AND book; two de-vigs reported (proportional and power) and the least favourable to the model is the headline; two push conventions; an identity-blind role-prior control printed before the model; per-tier only, a pooled headline is banned; intervals clustered three ways (game, day, athlete), widest wins; 200-wager and 30-cluster floors; 251 cumulative hypotheses with a family correction of x1.898 re-derived at render time, "a wider correction can only ever retract a claim". The run reconciles every row (residual exactly 0).
- **Result, as claimed.** Season 2024 only (the store holds one season of prop quotes); 339,660 rows over 171,339 two-sided pairs. Model mean log loss is above the de-vigged price's in all three tiers (high-major 0.68839 vs 0.68265, mid-major 0.68793 vs 0.68339, low-major 0.67955 vs 0.67379). Of 30 registered market-and-tier cells: 20 no demonstrated edge, 1 demonstrated deficit (`player_pra` high-major, 4,308 wagers), 9 below the floor. Headline of the lab: "no market has a demonstrated edge", nothing is bet, 35 markets allowlisted to run forward only.
- **Doctrine flags.** The model is built from box scores and priors, not from market prices; prices are the benchmark and the control is price-free. Compatible with our doctrine as far as read. Its operations use a vendor odds archive for the benchmark only.
- **Contamination.** The design is unusually leak-aware (a separate documented "outcome leak" and "shape leak", ported-defects file). I read two docstrings only, not the code, so none of this is verified; the repo's own operating file warns that its own prose has been wrong before and was corrected.
- **Grade: process and harness borrow, A. Model borrow: none (it loses to the market by its own report).** Reimplement only; no license.

### 2. ethanlee1276/App (college basketball inside a multi-sport app; evidence from `docs/CBB_LAB.md`, `docs/CBB_PARITY.md`, `docs/METHODS_2026-12.md`, `docs/AUDIT_2026-12_REPORT.md`)

- **What it is.** "Qellys Book", a consumer multi-sport props app (NFL, CFB, MLB, NBA, WNBA, UFC, college basketball), 1 star, no license, created 2026-07-22, pushed 2026-12-28 as returned. The CBB lab doc is dated 2026-11-13 and uses five seasons of hoopR box scores (284,087 player-games; 2021-22 to 2025-26).
- **Model.** The NBA code run on college: minutes first, then rate; recency weights 0.60/0.25/0.15; a starting-five-news minutes piece and a first-game-back minutes cut; a "shooting, luck taken out" read for points and threes (volume at percentages shrunk to the league's over the last 60 games); a rates read for rebounds and assists past the last twenty games; and a variance power law, sd = a x projection^c per stat (claimed fits: points a 6.021 c 0.738, rebounds 1.543 / 0.949, assists 1.393 / 0.900), with threes keeping a flat CV.
- **Evaluation (claims).** Strengths: each piece is judged season by season, five seasons out of sample for the NBA-fitted values, with the next season judging the prior season's fit for the spread curve; every variant including the rejected ones is printed (role-jump, second game back, a regular's return: "measured, and left off"). Claimed effects: minutes RMSE and points RMSE per season; Brier change for the spread curve between -0.24% and -0.44% on rebounds and -1.0 to -1.1% on points, every judged season; shooting read -0.42 to -0.53% RMSE on points; rates read -0.56 to -0.83% RMSE on rebounds. The final spread values are fitted on all five seasons (the shipped curve is in-sample).
- **Weaknesses that matter to us.** (a) The Brier is scored at synthetic lines from half to one and a half times the projection, not at real posted lines, and never against a de-vigged market, so none of it speaks to an edge. (b) By its own text each variant is scored "on its own season-wide level, because the calibration downstream owns the board's overall level", so level bias, our rebounds killer, is explicitly outside what it measures. (c) It blends the market in downstream: its method register lists stacked ensembles of the projection with the de-vigged sharp price (H14) and the board is a "scan+model" board. Incompatible as a model under our doctrine; the projection-side pieces measured on box scores alone are separable. (d) The app's wider record shows several products below their price. (e) No license.
- **Grade: construction-ideas borrow, B-.** Not a model we lack.

### 3. cmohalloran11-cell/juicedlines (WNBA and Summer League basketball core; one README file read)
Per-possession rates times minutes times pace, NegBin simulation, combos summed inside a sim; claims a WNBA walk-forward on 518 held-out games with bias and ECE tables, no market comparison. College is not covered. No license. Pass; the correlated-combo-within-sim idea is already in our stack's territory (SGP work), not a MOD-25 borrow.

### 4. jaack4/evbet (MIT; README only)
Backend for a DFS +EV site; devigs sharp books and "models true hit probabilities using historical player variance" for NCAAB among others. The probability is built from the market, which is the opposite of our doctrine, and no evaluation is shown. Pass as a model; MIT would permit reading, but there is nothing to read for this row.

### 5. big-main/chalkpicks-pro (MIT; one plan doc read)
The plan itself says the shipped prop parser returns generated "realistic" props rather than parsing the provider response. Fabricated inputs. Reject; also no college basketball in the prop builder.

### 6-10. Rejected at README or metadata level
Risky-Scout/NCAAB-Pricing-Model (size 0, no README, a title only); jayyjayyyy/Props-ai and Christbey/picksports (general apps, no college props evaluation seen); nbetts2020/UCSD-MBB-PROJECTIONS (year-to-year season stat lines with neural nets, no game props, no market); steele-bo/ncaa-basketball-rankings (team ratings and a tracked pick record, no props). Detail in `INVENTORY.md`.

## Borrow list

All are reimplementations from our own bank; neither source repo is licensed. Each is a variant to be counted in MOD-25's hypothesis family before it is scored (v2 already tried R0-R3 plus the low-line slice; every added variant widens the correction, so settle these as ONE pre-registered batch, not one at a time).

**B1. Minutes-bucketed role prior that is allowed to run downward (source: cbb-betting-lab; maps to MOD-25 rebounds).** Target: the level bias that rises with line height (v1: +4.25pp above 8.5; v2 R3: +3.19 to +3.30pp above 6.5, and the 2025-26 fold at +2.96pp). Idea: shrink each player's per-minute rebound rate toward a prior indexed by projected-minutes bucket (nine buckets), with the prior free to fall at high minutes, instead of toward a flat or monotone prior. First check the model code: the row text does not say what the rebounds rate prior is, and this borrow is moot if v2 already buckets by projected minutes. Settling test: build the bucketed prior on training seasons only, refit R3 with it, and score on the three BNK-24 folds. Pass: pooled bias at or under the 1.25pp bar, per-fold bias under the bar in 2025-26, and bias above 6.5 cut by at least half, with the all-rungs paired gain unchanged or better (LB > 0). Kill: bias above 6.5 still over +2pp. Prior: moderate that it moves high-line bias; low that it fixes the 2025-26 November dilution, which R3's diagnosis put on the recalibration pool.

**B2. Identity-blind role-prior control arm (source: cbb-betting-lab; maps to points and rebounds).** Same engine, same minutes lattice, same lines, every per-minute rate replaced by the role prior at the projected-minutes bucket (credibility weight zero). Settling test: score it as one more arm on the existing frames; paired log-loss of model minus control, with lower bound. It tells us whether the +0.0051 rebounds all-rungs gain over consensus comes from player identity or from minutes times a role prior, which decides where repair effort should go. Cheap: no new data.

**B3. Both de-vigs, least favourable headline (source: cbb-betting-lab; maps to both).** MOD-25 grades against POWER-devig consensus only. Re-score the saved predictions against proportional de-vig as a sensitivity and report the less favourable. Settling test: recompute gain and lower bound, blend uplift at w in [0.15, 0.40], and bias, from the saved prediction files, no refit. If the points Tier-2 pass or the rebounds gain lower bound drops to zero under proportional, say so in the registry.

**B4. Three-way cluster intervals, widest wins (source: cbb-betting-lab; maps to both).** The row's lower bounds (+0.0024, +0.0034, +0.0037) do not state what they cluster on. One athlete supplies a ladder of rungs and many games; if the intervals cluster by game only, they are too narrow. Settling test: re-derive the lower bounds clustered by game, day and athlete from the saved predictions; keep the widest. If any lower bound crosses zero, the gains are reclassified.

**B5. Cumulative hypothesis ledger with a family correction at render time (source: cbb-betting-lab; process).** MOD-23 and MOD-25 both carry a kill ledger; add a running count of variants tried across v1 and v2 (R0-R3, the low-line slice, the separate-Platt-layers candidate, plus whatever B1-B3 add) and state the correction beside every lower bound. Matches the CLAUDE.md multiple-testing rule; no experiment needed.

**B6 (lower priority). Shooting-luck-removed points read (source: ethanlee1276/App; maps to points).** Claim: points rebuilt from shot volume at shrunk 2P/3P/FT percentages over the last 60 games improve points RMSE 0.42-0.53% in every judged season on college data. Only relevant if points is to move from shadow blend source toward standalone, which v1 and v2 both say it did not earn (standalone paired gain -0.0006). Settling test: add as a feature on BNK-24 if the bank carries FGA, 3PA and FTA, paired log-loss against v1 per fold with a lower bound; one variant in the batch.

**B7 (lower priority). Variance power law, sd = a x projection^c (source: ethanlee1276/App; maps to the dispersion layer).** The claimed Brier gains are against synthetic lines, so they are not evidence of an edge. Our R2 (minutes-band NegBin size) was a null for the level, and the points main-line slope defect was declared structural with calibrated main-line probabilities packed inside [0.46, 0.51], where a spread change has little room. Expect no repair; run only as a cheap challenger if B1-B4 settle.

**B8 (parked). First-game-back and starting-five-news minutes pieces (source: ethanlee1276/App; maps to the minutes model).** Claimed: a first-game-back cut takes 15-17% off the minutes error in the games it touches. Test would be minutes RMSE in affected games on BNK-24, needs an injury or return flag we may not hold for college. Not pursued unless the minutes model is reopened.

## Data lead (not a borrow)

cbb-betting-lab's retention probe (claim, README-level) reports a vendor historical archive retaining CBB `player_points` 59.8%, `player_assists` and `player_rebounds` 58.8%, `player_threes` 54.9%, and `player_points_rebounds` 51.0% of 102 probed events, at a probe cost of 77,160 credits on a shared plan. If true on our provider, it bears on the row's note that assists and threes have no historical library. Verifying this means a small, owner-approved probe on our own provider account, which this comb did not do.

## Verdict on the rest

Nothing found beats what we run. No public repo reports a college-basketball props model that beats a de-vigged market on held-out data: the closest (cbb-betting-lab) reports the reverse and says so, and the other (ethanlee1276/App) never grades against the market. The remaining repos are team-rating sites, DFS +EV scanners built on the market, empty or fabricated-input repos. The honest finding is that MOD-25's two open defects are ours to solve, with B1 the one lead that targets the rebounds bias directly.

## Briefs for owner contact

None. No borrow needs the owner's permission: every item is a reimplementation of an idea from our own data, with the source credited here. Both source repos are unlicensed, so no code is copied. (If the owner ever wants code rather than ideas from cbb-betting-lab, owner cooperross399 would have to be asked for a license; this comb does not recommend it, since the model loses to the market by its own report.)

## What I did not check

- No code read beyond two short module docstrings (`prop_grading.py`, `player_rates.py`) and docs; every metric above is the repo's own claim, not verified. No run, no reproduction, no clone.
- Not read: cbb-betting-lab's `decision_log.md` (170 KB), its per-market results for rebounds and points specifically, its `docs/ported_defects.md`; ethanlee1276/App's code (`playerfit.py`, `backtest_lab.py`, `calibrate.py`) and whether its calibration layer trains on market prices.
- Search depth: 13 of 14 repo searches and 3 of 4 code searches used; GitHub repo search ANDs terms, so a repo that never uses the queried words is invisible. 7 of 13 repo searches returned zero repos. Repos whose evaluation lives in a notebook or a PDF would be missed.
- Pushed dates ("2026-12-28") are as returned by the API at comb time and were not reconciled with the calendar.
- Whether MOD-25's rebounds rate prior is already minutes-bucketed (which would void B1), what MOD-25's intervals cluster on (B4), and whether BNK-24 carries shot attempt columns (B6) were not checked: the code and bank were not read for this comb.
