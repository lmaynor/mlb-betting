# PROT P(C) estimation: measured starter and bench rates (shopping list item 4)

Dec 27, 2026. Measurement report. Not a pricing build, not a ruling. The data was reachable (the item expected it to live only on the VM), so
this report contains real measurements, with their limits stated. Analysis script: `beezy-docs/prot-pc-measurement/measure_pc.py`. No data
files are in git.

## 1. Plain language first

**What was asked.** The Dec 27 Neon ruling (Question 5) prices a PROT prop at `F x (1 + P(C))`, where C means: the player enters in the first half,
never plays after halftime (overtime included), and has not reached the strike. Nobody had measured P(C). The ruling asks for a starter/bench split,
estimated from historical box scores and play-by-play, stratified by threshold region or replaced by a conservative upper bound, with a hard ceiling:
leave the leg unpriced if P(C) is above 0.08.

**What I did.** I rebuilt who was on the court in each half for 5,290 regular-season, playoff and play-in games (2022-23 through 2025-26) from
substitution events, then measured how often a player who played the first half never played the second, and how often that happened with his final
stat still short of a strike.

**What I found.**

| Group (regular season, players who entered in the first half) | n | P(plays 1H, never plays 2H) | 95% interval |
|---|---:|---:|---|
| Starters | 47,181 | **1.60%** | 1.49% to 1.72% |
| Bench, all | 41,752 | **7.15%** | 6.91% to 7.40% |
| Bench, trailing minutes 20 or more | 17,027 | **2.88%** | 2.64% to 3.15% |
| Bench, trailing minutes 12 to 20 | 17,805 | **8.01%** | 7.62% to 8.42% |
| Bench, trailing minutes under 12 | 6,920 | **15.43%** | 14.60% to 16.30% |

**What it means.**
- Starters are far below the 0.08 ceiling. Pricing them with `F x (1 + 0.016)` to `F x (1 + 0.017)` is safe on this evidence.
- The single "bench" number hides a problem. The pooled 7.15% sits just under the ceiling, but it averages three very different groups: deep-rotation
  bench players (2.9%), mid-rotation (8.0%, on the ceiling) and fringe players (15.4%, nearly double the ceiling). Pricing every bench leg at 7.15%
  would underprice fringe players by about 8 points of F and overprice the 20-minute-plus bench. **The ceiling is a per-player test, so a pooled bench
  rate cannot be the number the ceiling is applied to.** I recommend the ruling's bench stratum be split by expected minutes (section 6, ask to Neon).
- The threshold region matters little for starters and 20-minute bench players, and matters moderately for mid and fringe bench players, because
  players who leave early mostly leave with low stats.

**Decision needed.** Whether to send Neon the three-way split (starter, bench 20 or more minutes, other bench with the ceiling applied per group)
as an amendment to the Question 5 parameterization. I wrote it as a request, not a ruling.

## 2. What was measured and how

**Event.** C for strike K on stat S: in the game, the player (a) was on the court during the first half, (b) was never on the court in the second
half or overtime, and (c) finished with S below K. Pre-tip fair `F_pretip` is not measured here; the ruling treats it as about equal to F.

**Population.** Regular-season games (`season_type = 2`), players on the box score who did not "did not play" and who were on the court in the first
half, which is the conditioning the ruling asks for (the never-plays branch is handled separately by the plain twin's rules and is not measured).
Requires at least 10 prior games in the data for the trailing averages below, so a player's first games and rookies' early games are excluded.
Seasons are hoopR seasons by ending year: 2023 is 2022-23, 2024 is 2023-24, 2025 is 2024-25, 2026 is 2025-26. 4,788 games qualify. The
partial 2026-27 season is excluded.

**Lineup reconstruction.** For each game, start from the box score's five starters per team and apply every Substitution event in play order
(entering athlete is `athlete_id_1`, leaving is `athlete_id_2`). A player is "present" in a period if he is on the court at the first live-action
event of that period (after any zero-clock substitutions) or enters later in the period. First half is periods 1 and 2; second half is period 3
onward including overtime. This rule treats a player who is on the court at the end of the second quarter but subbed out before the first live play of
the third quarter as not playing the second half.

**Starter and role.** Starter is the box score's starter flag for that game. Role uses a trailing average of box minutes over the player's previous
15 games (at least 10): starter, bench with trailing minutes 20 or more, 12 to 20, under 12. The three bench cuts were fixed before I looked at the
results; I did not try alternative cut points.

**Threshold regions.** The venue's actual strikes are not in the box-score data, so a strike is represented as a multiple of the player's trailing
15-game average of the stat, half-rounded: 0.6, 0.8, 1.0, 1.2 and 1.5 times the average (for example, a player averaging 20 points gets strikes
12.5, 16.5, 20.5, 24.5 and 30.5). P(C) at each is the share of the population with the exit event and a final stat below the strike. This is an
approximation of "threshold region", not the venue's ladder.

## 3. Data provenance and quality checks

Sources (read-only copies from `gs://concrete-crow-445205-m4-mlb-data/NBA/hoopr/`, held in a scratch directory, not committed):
`pbp/play_by_play_{2023..2026}.parquet` and `player_boxscores/player_box_{2023..2026}.parquet`.

Checks I ran, each with its result:

| Check | Result |
|---|---|
| Games with starters not equal to five per team | 0 of 5,290 |
| Games where lineup tracking drifted (a leaving player not on the tracked court, or a side not at five at a period start) | 48 of 5,290 (0.9%). Results are unchanged without them: starters 1.61%, bench 7.15% |
| Players with box minutes above zero and no presence detected in either half | 2 of 105,053 (0.002%) |
| Players flagged as exiting but with box minutes above 24 (impossible if the first half is the only half played) | 0 of 3,742 exits |
| Players flagged as playing the second half but with 2 box minutes or fewer | 57 of 85,191 (0.07%) |
| Exit players' box minutes (10th, 50th, 90th, 99th percentile) | 3, 6, 12, 18 |
| Starter exits' box minutes (25th, 50th, 75th percentile) | 7, 11, 14 |

The `ejected` flag is False for every row in this data (113,326 of 113,326), so the field is not populated; I cannot separate ejections from
injuries or coaching decisions. The 0.07% second-half false-presence rate would bias exits slightly low, not high, by an amount too small to change
any conclusion.

## 4. Results

### 4.1 Unconditional exit rate (the conservative upper bound the ruling allows)

Section 1's table. Stability by season (share of players who entered in the first half and never played the second, with 95% interval):

| Season | Starters | Bench 20+ | Bench 12-20 | Bench under 12 |
|---|---|---|---|---|
| 2022-23 | 1.49% (1.28-1.74) | 3.12% (2.60-3.75) | 8.55% (7.74-9.45) | 16.59% (14.69-18.68) |
| 2023-24 | 1.44% (1.24-1.67) | 2.39% (1.96-2.90) | 7.72% (6.99-8.52) | 15.26% (13.70-16.96) |
| 2024-25 | 1.75% (1.53-2.00) | 2.86% (2.41-3.38) | 8.14% (7.36-8.99) | 16.23% (14.63-17.97) |
| 2025-26 | 1.71% (1.50-1.96) | 3.16% (2.70-3.69) | 7.72% (6.98-8.52) | 13.96% (12.45-15.62) |

Starter and bench-20-plus rates move within sampling noise across seasons (the starter rate drifts up slightly in the last two seasons, with
overlapping intervals). The bench 12-20 group straddles the ceiling in every season, and the under-12 group is well above it in every season.

Sensitivity: playoffs and play-in (reported only, not part of the estimate): starters 0.92% (n = 3,590), bench 10.35% (n = 2,937). Bench players
leave early more often in playoff games, and the playoff PROT population may differ. PROT is priced on regular-season markets here.

### 4.2 Threshold regions: P(exit and stat below strike)

Points, by role and strike (strike as a multiple of the trailing average). Each cell is P(C) with the 95% upper bound in brackets.

| Strike | Starter | Bench 20+ | Bench 12-20 | Bench under 12 |
|---|---|---|---|---|
| 0.6x | 1.32% (1.43) | 2.59% (2.84) | 6.93% (7.31) | 11.48% (12.26) |
| 0.8x | 1.45% (1.56) | 2.74% (3.00) | 7.36% (7.76) | 12.68% (13.49) |
| 1.0x | 1.52% (1.64) | 2.82% (3.08) | 7.67% (8.07) | 13.65% (14.48) |
| 1.2x | 1.56% (1.68) | 2.86% (3.12) | 7.82% (8.22) | 14.16% (15.00) |
| 1.5x | 1.58% (1.70) | 2.88% (3.14) | 7.94% (8.35) | 14.58% (15.43) |

Other families, same method (P(C) at 0.6x / 1.0x / 1.5x, with the 1.5x upper bound; the 1.5x value is close to the unconditional exit rate):

| Family | Starter | Bench 20+ | Bench 12-20 | Bench under 12 |
|---|---|---|---|---|
| Rebounds | 1.21 / 1.48 / 1.58 (1.69) | 2.48 / 2.76 / 2.86 (3.12) | 6.12 / 7.32 / 7.82 (8.22) | 10.07 / 12.46 / 14.15 (15.01) |
| Assists | 1.18 / 1.42 / 1.55 (1.66) | 2.45 / 2.75 / 2.82 (3.08) | 5.96 / 6.88 / 7.55 (7.96) | 11.11 / 12.50 / 13.84 (14.84) |
| Threes made | 1.17 / 1.40 / 1.49 (1.62) | 2.31 / 2.57 / 2.68 (2.94) | 6.48 / 7.03 / 7.40 (7.87) | 12.69 / 13.09 / 14.02 (15.44) |
| Points + rebounds + assists | 1.34 / 1.56 / 1.60 (1.71) | 2.70 / 2.87 / 2.88 (3.14) | 7.04 / 7.82 / 7.99 (8.39) | 11.49 / 14.03 / 14.84 (15.70) |

(Per-cell sample sizes are 47,000 for starters, 15,000 to 17,000 for bench 20+, 12,500 to 17,800 for bench 12-20, and 2,500 to 6,900 for bench under 12;
the smaller counts are the threes and assists families, where fewer players have a trailing average above 0.4.)

### 4.3 The ruling's ceiling applied to these cells

Across the 100 cells (5 families by 5 strikes by 4 roles), the 95% upper bound is above 0.08 in 32. All 32 are bench players with trailing minutes under
12 (25 cells, every cell) or 12 to 20 (7 cells, the high-strike cells). No starter cell (maximum upper bound 1.71%) and no bench-20-plus cell (maximum
3.14%) is near it.

| Group | P(C) range across strikes and families | Priced under the 0.08 ceiling? |
|---|---|---|
| Starter | 1.2% to 1.6% (upper bound at most 1.71%) | Yes, every cell |
| Bench, trailing minutes 20 or more | 2.3% to 2.9% (upper bound at most 3.14%) | Yes, every cell |
| Bench, trailing minutes 12 to 20 | 6.0% to 8.0% (upper bound 6.3% to 8.4%) | Only low and mid strikes; points and PRA from 1.0x upward, and rebounds at 1.5x, cross 0.08 |
| Bench, trailing minutes under 12 | 10.1% to 14.8% (upper bound up to 15.7%) | No, every cell's upper bound is above the ceiling |

## 5. Recommended parameters (for the pricing build, subject to the ruling)

These are measurements with margins, not pricing code.

- **Starters:** use P(C_starter) = **0.018** for every family and strike (above the pooled interval's top, 0.0172, and above the highest
  single-season estimate, 0.0175). Impact on F: a 1.8% relative uplift at most.
- **Bench, trailing minutes 20 or more:** P(C) = **0.032** (upper bound of the pooled 2.88%, 3.15%; highest threshold cell 3.14%).
- **Bench 12 to 20 and under 12:** do not use a pooled bench rate. Apply the ceiling per group: the 12 to 20 group is on the ceiling and is best treated as
  unpriced (or priced only at low strikes, 0.6x to 0.8x of the player's average, where the measured value is 5.96% to 7.36%); the under-12 group is
  unpriced.
- **Where the ruling's two-way split would go wrong:** the pooled bench value is 7.15% (upper bound 7.40%). Applied to the fringe players (true 15.4%) it
  understates `F x (1 + P(C))` by about 8.3% of F; applied to the 20-minute-plus bench (true 2.9%) it overstates by about 4.3% of F.
- **Pricing formula as ruled** is `F_PROT,Yes = F + P(C) x F_pretip`. The numbers above are P(C) as that formula needs it: the probability of the
  event itself, including the "stat below strike" condition, taken from the table in 4.2 (not conditional on missing the strike).

## 6. Ask for Neon (a pack request, not a ruling)

Question 5 of the Dec 27 ruling allows "a starter/bench split" with a 0.08 ceiling. The measured data says the bench group straddles the ceiling.
Request: (1) amend the bench stratum to a split by expected minutes (cuts at 20 and 12 minutes, or Neon's own cuts, fixed before the pricing build
reads them); (2) confirm the ceiling is tested per group, not on the pooled bench rate; (3) say whether the 12 to 20 group may be priced at low
strikes only; (4) say how expected minutes are supplied at pricing time (see section 7).

## 7. What this does not measure, and why it matters

1. **The injury, questionable and minutes-restriction tag stratum.** The ruling leaves tagged players unpriced because their second-half exit risk
   is higher. I did not measure how much higher. The official NBA injury report is in GCS as hourly PDFs
   (`NBA/injuries/official/<date>/raw_report_<hhmm>.pdf`, 1,131 dated folders) with no parsed table I could find, and a minutes-restriction index
   exists under `NBA/minutes_restriction/arm_s_index/`. **Data needed:** the parsed report per player and date (the repo has a parser under the PRs
   noted in the registry; I did not run it) joined to this table at the last report before tip. Until then the tagged-exclusion rule rests on the
   ruling's reasoning, not on evidence.
2. **Starter status is known late.** The box score's starter flag is set at tip. PROT RFQs arrive from hours before tip. In earlier windows the build
   must use a projected starter or an expected-minutes cut. Misclassification (a projected starter who does not start) is not measured.
3. **Trailing average, not a minutes projection.** Roles use the player's own previous 15-game average of box minutes. A pricing build would use the
   minutes model's projection. The two differ for returning players, players on a changed role, and the first games of a season.
4. **Ejections cannot be separated** (the field is empty), nor injury exits from coach's decisions. Both are inside the rates.
5. **Independence guard.** The ruling excludes PROT legs inside same-game baskets with a teammate's usage or minutes prop or a team total, because a
   key player leaving at halftime moves teammates. I did not measure that correlation.
6. **Never-plays branch and the venue's exact semantics.** I measured "on the court in the first half but never in the second". A player who is on the
   court at the end of the second quarter and stays in is counted as playing the second half. If the venue reads "enters the game after the
   conclusion of the first half" more strictly (a continuing player has not newly entered), the event would be much more common. The text in the
   venue's rules (Fact 5 of the fallback analysis) is "enters the game during the first half ... but does not enter the game after the conclusion
   of the first half, including any overtime period". My reading follows the ruling's gloss ("does not return after halftime"). **Luc or Neon should
   confirm the reading, because it changes the answer by an order of magnitude.**
7. **Sample sizes by cell.** The fringe-bench cells have 2,483 to 6,919 players; every upper bound is a 95% interval for a proportion treating player-games
   as independent. Players in the same game share a game state (blowouts), so the true intervals are somewhat wider than shown; the starter and
   bench-20-plus conclusions have margin to spare, the 12 to 20 group's position relative to 0.08 does not.
8. **Playoffs and play-in** are excluded from the estimate and reported only as sensitivity.
9. **Not run against the venue.** No PROT contract price or settlement was checked; this is a base-rate measurement only.

## 8. Reproduce

```bash
export B=gs://concrete-crow-445205-m4-mlb-data/NBA/hoopr
for y in 2023 2024 2025 2026; do
  gcloud storage cp $B/pbp/play_by_play_$y.parquet $B/player_boxscores/player_box_$y.parquet <scratch-dir>/
done
python beezy-docs/prot-pc-measurement/measure_pc.py <scratch-dir>   # about 15 seconds; writes player_game.parquet and results.json there
```

Environment: pandas 2.3, numpy, pyarrow (the venv from `docs/solutions/conventions/local-modeling-runs-python314-gcs.md` works). Output tables above
are copied from `results.json`; the data and results files are not in git.

## 9. Disagreements and flags

- **With the ruling's two-way split** (section 5): pooled bench conceals a group over the ceiling. Flagged with the evidence, not overridden.
- **With the item's expectation** that the data lives only on the Beezy VM: the hoopR play-by-play and box scores are in GCS, so I measured instead of
  specifying. What remains VM-only or unparsed is the injury tag stratum (section 7, item 1).
- **Taken as reported, not verified:** the PROT contract definition (rules text quoted in the fallback analysis) and the ruling's algebra.
