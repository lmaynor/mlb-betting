# RES-38: rocketgt NHL totals opener hypothesis, replicated on our banks

Dec 2, 2026. Source hypothesis from the RES-34 dig of divinenoizellc-bit/rocketgt-evaluation (concepts only; no code or data from that repo was used, it carries no license and ships no raw data anyway). NHL game lines stay closed under RUL-20261202-G. This test is evidence-gathering of exactly the kind that ruling's Go Conditions contemplate (open-to-close CLV on totals), not a reopening and not trading.

## Verdict

The line movement is real on our data. The money result depends on which opening price you grade against, and on the price that actually exists in our bank, the source's own settings do not cover the cost.

- A causal EWMA team-scoring fair total, differenced against the opening total and run through a walk-forward movement model, picks games whose closing total then moves toward the pick by **+0.27 goals on average** (1,234 picks). The move is positive in all five graded seasons, the opposite-side placebo is the mirror image (−0.27 goals, CLV −8.7%), and the random-side placebo is flat in goals (−0.02). The mechanism the source describes exists in our prices too.
- Graded the way the source grades (against a de-vigged opening probability), the same picks are worth **+3.90% CLV [+3.29, +4.52]**, right at their published +2.96% and +3.87%. On that basis, the finding replicates.
- Graded against the opening price a bettor actually pays at the single book our bank records, the same picks are worth **−0.76% CLV [−1.32, −0.23]**, and betting them at the opener returns **−0.60% ROI**. The opening book already shades the side the signal likes (the average pick is priced −117, a 55.5% raw implied probability against a 53.0% de-vigged one), and the standard hold takes the rest. The drift to the close is real; at this opener, it is already paid for.
- A faster EWMA (carry 0.95 instead of their 0.995) clears even the executable basis: **+2.38% CLV [+1.88, +2.88]**, ROI at the opener +2.93%, positive CLV in five of five seasons, placebos clean. That constant was chosen after looking at both, so it is a hypothesis, not a result. It is the strongest reason to run the forward shadow specified at the end of this report, with both carries pre-registered.
- The goalie extension finds nothing: the effect is not a goalie-information artifact. Line-move CLV is flat (0.21 to 0.27 goals) whether both starters were their teams' primaries, one was a backup, or both were.

Bottom line: signal confirmed, executable edge not confirmed at the source's settings. The blocker is the price basis, not the idea. That is the same translation question the dig flagged in the source's own work (their history is a two-book consensus at both ends; the book they intend to bet is unverified), and it is exactly what a forward shadow on our multi-book tape can settle.

## Data inventory: what the test ran on

Historical open/close pairs for NHL totals **do exist in our banks**, in the BettingPros library. The test ran on them. Detail:

| Source | What it holds | Role in this test |
|---|---|---|
| BettingPros library, `nhl/games/total` (our GCS bucket) | 184,903 rows across 1,616 daily files, Jan 2021 to Nov 2026. Per event: one flagged opening row per side from a single book, a closing Consensus row, and a per-book closing panel (median 8 books) | Primary. 7,846 regular-season events with full open and close pairs |
| NHL games master (NHL API bank, modeling-build1-cache) | Official final scores, regular season | Outcomes and EWMA states. Joined 7,810 of 7,846 events (99.5%); 36 unmatched events dropped |
| HF closing-odds file (nhl-closing-odds/) | 1,394 games, 2025-26 only. Carries open_total and close_total lines but **no opening prices** (only a closing over probability) | Cross-check only. On 927 overlapping games our close matches theirs at MAE 0.13 goals (exact on 75.9%); our open differs at MAE 0.32 goals, expected, because their open is an 18-book median and ours is one book's first quote |
| Action Network backfill (an-backfill/) | The NHL manifest is a player-props harvest (saves, shots, points), not a game-lines panel | Not usable for totals open/close |
| BestBook forward tape (live-odds-measurement/) | Normalized multi-book tape, running since late Nov 2026; NHL is in the catalog | No historical openers. It is the forward shadow's source (spec below) |
| Goalie box bank (goalie_boxscores_master.csv) | Starter flag for every team-game, all seasons | The goalie extension. Primary defined causally: the goalie with the most starts for that team so far that season, entering the game |

Caveats that belong with the primary source:

1. **The opener is one book, and which book varies.** Of the 7,810 joined events the opening row came from DraftKings 3,423 times, FanDuel 2,754, BetMGM 490, Fanatics 446, Caesars 358, BetRivers 289, bet365 47, theScore Bet 3. Two event/side pairs in the whole history carried a second open row; the earliest was kept. The source's history is a BetOnline/Bovada consensus at both ends. A single book's first quote is a noisier and more shaded opener than a consensus, and that difference turns out to be the whole ballgame (see Verdict).
2. **The close is the BettingPros Consensus row**, with the per-book panel behind it. Closing-pair hold on the picks averaged 4.62%, opening-pair hold 4.70%: ordinary −110/−110 style pricing at both ends.
3. Coverage by season (joined games): 2020-21: 860, 2021-22: 1,312, 2022-23: 1,312, 2023-24: 1,311, 2024-25: 1,312, 2025-26: 1,312, 2026-27: 391 (partial, through Nov 26, 2026). The first two seasons are training-only, matching the source's design, leaving four full graded seasons plus a partial, against their seven.

## Method

Faithful to the dig's description of the source system, with each choice stated:

- **States.** Per-team goals-for and goals-against EWMA states, carry 0.995 (their published constant), initialized at 3.0 goals, updated only after every game of a day has settled (day-blocked, no look-ahead). Fair total for a game = (home GF state + away GA state + away GF state + home GA state) / 2. States run on official final scores, shootout-deciding goal included.
- **Gap.** gap = fair total − opening total.
- **Rule A (the source's rule).** Walk-forward OLS of (close − open) on standardized features: gap, open_line, rest days and back-to-back flags for both teams, month, and the closing panel's hold, dispersion, and book count (the source's feature list; in their fit and in ours everything except gap and the open line itself is within noise of zero). Fit on all prior seasons, expanding window. Bet the over at the opener if predicted move ≥ +0.25 goals, the under if ≤ −0.25.
- **Rule B (ours, labeled).** The bare mechanism: bet the side of the gap whenever |gap| ≥ 0.25 goals, no model layer.
- **Sensitivity (ours, labeled, post hoc).** Both rules rerun with EWMA carry 0.95 (half-life about 14 games instead of about 138).
- **CLV, two bases.** Fair probability of the taken bet at the close comes from the de-vigged closing consensus pair, shifted through a normal totals distribution with sigma 2.34 goals (their constant). *Executable basis:* that fair probability divided by the raw implied probability of the actual opening price, minus 1. This is the price that exists, per the executable-line standard. *De-vigged basis:* divided by the de-vigged opening probability instead, which is the construction under which the source's headline was produced, as far as the dig could establish. Line-move CLV (signed close minus open, in goals) is reported alongside.
- **Placebos.** Same pick sets with the side flipped (opposite) and with a coin-flip side (random, fixed seed).
- **Intervals.** Day-clustered bootstrap, 2,000 resamples of game days, percentile 95% intervals: the same clustering choice as the source.
- **ROI (secondary).** One-unit stakes at the taken price, settled on the official final total including the shootout-deciding goal (how the books in our panel settle NHL totals); pushes refunded. The source's audit stripped shootout goals for settlement; the difference is small and ROI is not the headline either way.

One structural note on our fit: because the carry-0.995 fair hugs the league mean, gap and open_line are strongly collinear in our data, and the OLS splits weight between them (standardized coefficients on the raw-goal target: gap 0.69 in the first graded season declining to about 0.37, open_line 0.61 declining to 0.21; every other feature within ±0.04). The source's published standardized gap coefficient is +0.127 with the rest at zero. The scales are not directly comparable, but the qualitative shape matches: one mechanism (the opener versus a scoring-rates fair), everything else noise.

## Results

### Headline, faithful settings (EWMA carry 0.995)

| Rule | Picks | CLV goals | CLV % executable [95% CI] | CLV % de-vigged [95% CI] | ROI at open | ROI at close |
|---|---|---|---|---|---|---|
| A: movement OLS | 1,234 (722 over, 512 under) | +0.265 | **−0.76 [−1.32, −0.23]** | **+3.90 [+3.29, +4.52]** | −0.60% | −0.33% |
| A placebo: opposite side | 1,234 | −0.265 | −8.66 [−9.33, −8.05] | −4.37 [−5.05, −3.69] | −8.80% | −8.61% |
| A placebo: random side | 1,234 | −0.018 | −5.12 [−5.66, −4.57] | −0.66 [−1.23, −0.09] | −3.94% | −3.02% |
| B: bare gap rule | 3,643 | +0.226 | −1.58 [−1.88, −1.28] | +3.07 [+2.75, +3.38] | −0.90% | −1.08% |

Pushes: Rule A, 30 at the open line and 59 at the close line; Rule B, 42 and 120.

Read the placebo rows carefully: on the executable basis even a random side loses about 5%, which is the hold showing up in the measuring instrument, and the model's picks lose far less than random and far less than opposite. The side selection is doing real work on every basis. What it does not do, at these settings, is overcome the opener's price.

### Per season, Rule A at faithful settings

| Season | Picks | CLV % executable | CLV goals | ROI at open |
|---|---|---|---|---|
| 2022-23 | 330 | −2.58 | +0.079 | +3.73% |
| 2023-24 | 135 | +4.63 | +0.430 | −1.91% |
| 2024-25 | 299 | −0.91 | +0.303 | −1.63% |
| 2025-26 | 351 | −0.78 | +0.340 | −3.04% |
| 2026-27 (partial) | 119 | −1.43 | +0.273 | −1.29% |

The line-move column is positive in five of five seasons. The executable CLV column is positive in one. That split is the whole finding in miniature: the close reliably walks toward the fair; the opener's price reliably charges for the walk.

### Sensitivity: EWMA carry 0.95 (ours, post hoc)

| Rule | Picks | CLV goals | CLV % executable [95% CI] | CLV % de-vigged [95% CI] | ROI at open |
|---|---|---|---|---|---|
| A: movement OLS | 1,320 | +0.406 | **+2.38 [+1.88, +2.88]** | +7.22 [+6.72, +7.78] | +2.93% |
| A placebo: opposite | 1,320 | −0.406 | −12.36 [−12.90, −11.79] | −8.21 | −12.88% |
| A placebo: random | 1,320 | −0.025 | −5.66 [−6.33, −5.00] | −1.19 | −7.67% |
| B: bare gap rule | 3,017 | +0.269 | −0.04 [−0.38, +0.29] | +4.68 [+4.34, +5.03] | +0.45% |

Per-season executable CLV for Rule A at carry 0.95: +4.20% (2022-23, 105 picks), +3.83% (2023-24, 210), +2.76% (2024-25, 374), +1.26% (2025-26, 502), +1.83% (2026-27 partial, 129). Five of five positive, with a declining trend worth watching. Two warnings ride with this table. First, the constant was selected after seeing both carries grade; treating +2.38% as a discovered edge would repeat the exact post-hoc error the dig flagged in the source's threshold choice. Second, the bare gap rule at the same carry still earns nothing on the executable basis (−0.04%), so whatever the faster EWMA adds only pays through the model's shrinkage layer. Both warnings point the same way: pre-register and test forward.

### Goalie extension (ours): is the effect a goalie-information artifact?

The source model is goalie-blind, and our shard diagnosis found goalie status decisive elsewhere in NHL game lines, so the picks were split by whether each team's actual starter was its causal primary (most starts for the team so far that season) or a backup. Goalie data covered every pick; there is no unknown cell.

Rule A picks (carry 0.995), by starter class:

| Class | Picks | CLV % executable | CLV goals |
|---|---|---|---|
| Both primaries | 422 | −1.06 | +0.261 |
| One backup | 605 | −0.71 | +0.270 |
| Both backups | 207 | −0.34 | +0.256 |

Rule B shows the same flatness in goals (+0.236 / +0.225 / +0.206 across the same classes) and no consistent ordering in probability CLV (both-backup is the least negative cell under Rule A and the most negative under Rule B, −2.02%). Conclusion: the open-to-close drift toward the scoring fair is not concentrated in backup-goalie games and is not explained by goalie news the opener had not yet priced. It is a plain opener-staleness effect, uniform across starter classes. Small-n caution applies to the both-backup cell under Rule A (207 picks), but the flat goals column does not need it to carry any weight.

## What this does and does not change

- NHL game lines stay closed. Nothing here is a trade, a model promotion, or a reopening.
- For RUL-20261202-G's Go Conditions, this is a real partial input: open-to-close CLV on totals is positive and season-consistent **on the de-vigged basis**, and negative **on the executable single-book basis**. The condition the ruling cares about is the executable one, so the honest status is: mechanism verified, executable form not yet demonstrated on historical data.
- The two open questions are now precise. (1) Does a shopped opener (best price across books at signal time) recover enough of the hold and shading to clear zero? Our historical bank cannot answer it, because it kept only one book's opener. (2) Does the faster EWMA carry hold up forward, pre-registered? Only new data answers that.

## Forward shadow spec (ready to switch on; not switched on)

Purpose: settle both open questions prospectively, on prices that exist, with no orders placed.

1. **Capture.** From the BestBook normalized tape plus closing snapshots: for every NHL game, record every book's totals quotes with timestamps from first posting to puck drop. Each book's first quote is its opener. The signal-time price set is frozen at 10:00 ET on game day (openers posted by then; games with no book posted by then are skipped and counted).
2. **Signal.** Causal EWMA fairs computed after each completed day from our scores bank, at two pre-registered carries: 0.995 (primary arm, the source's constant) and 0.95 (secondary arm). Movement OLS refit at each season start on all completed prior seasons only, per arm, features as in this replication. Picks: predicted move at least 0.25 goals, side logged with the fair, the gap, and the prediction, before any same-day results.
3. **Prices logged per pick.** Best available opener across books at signal time (the executable price), the first-posted book's price, and the de-vigged opener; at the close, the panel consensus line and pair.
4. **Grading, weekly.** Executable CLV at the best opener (primary measure), single-book CLV at the first-posted book, de-vigged CLV, line-move CLV in goals, ROI at the best opener; day-clustered bootstrap intervals; per-season and per-carry-arm splits; the goalie-class split repeated with starters as later confirmed.
5. **Decision bar, pre-registered.** The primary arm is read at 300 picks: promote to a Go-Condition evidence read under RUL-20261202-G only if the executable-CLV 95% interval's lower bound is above zero; retire the lane if the interval's upper bound is below zero at 300 picks; otherwise extend one season. The 0.95 arm is reported alongside and cannot promote on its own. Shadow only throughout; arming anything remains a separate owner decision.

## Files

- `build_dataset.py` — builds `games.parquet` (7,810 games with open/close pairs and scores) from the BettingPros library mirror in `bp_totals/full/` plus the games master; writes `build_summary.json` including the HF cross-check.
- `replicate.py` — EWMA fairs, walk-forward OLS, both rules, both carries, both CLV bases, placebos, day-clustered bootstrap, ROI, goalie extension. Writes `replication_results.json`, `games_with_fairs.parquet`, `picks_ruleA.parquet`, `picks_ruleB.parquet`.
- Registry: RES-38.
