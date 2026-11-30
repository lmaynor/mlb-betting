# NFL game-state measurements N3 / N4 / N5 — Argon measurement-only items

Run Nov 11, 2026. Read-only measurement: no repo code changed, no PRs. These are descriptive measurements deciding feature eligibility for the Nov 24 holdout. No odds were joined and no ROI or CLV is claimed.

**Verdicts, up top:**

- **N3 (blowout script, team PROE slopes): FAIL — AUTO-KILL.** Year-to-year team-slope correlation r = 0.05, below Argon's auto-kill line of r < 0.20 (proceed bar was r ≥ 0.25).
- **N4 (garbage-time yield vs prevent): SURVIVES Argon's auto-kill test, with the direction reversed.** Trailing-17+ YPA minus neutral YPA = −0.99 yards, outside the ±0.4-yard kill band, but the sign is negative: big-trailing passing is *less* efficient, not cheap prevent yield.
- **N5 (goal-line vulture): FAIL — AUTO-KILL.** Excluding Philadelphia (Hurts) and Buffalo (Allen), between-team variance in QB rush share at goal-to-go ≤ 2 yards fails Argon's p < 0.01 bar (chi-square p = 0.042, permutation p = 0.039), and the post-shrinkage team spread is 13.1 pp, below his ≥ 15 pp guide.

## Data and common definitions

- Source: nflverse play-by-play, `gs://concrete-crow-445205-m4-mlb-data/NFL/nflverse/pbp/pbp_2023.parquet` and `pbp_2024.parquet`, fetched with `gcloud storage cp`. Regular season only for every test: 94,673 plays, 544 games (272 in 2023, 272 in 2024). This matches the packet's stated sample exactly.
- N5 QB identification additionally uses nflverse season rosters in the same bucket (`NFL/nflverse/rosters/rosters_2023.parquet`, `rosters_2024.parquet`).
- Seven score buckets (packet definition, posteam score differential, pre-snap): down 17+, down 10–16, down 4–9, within 3, up 4–9, up 10–16, up 17+.
- Scripts and full result JSON: `~/workspace/argon-evidence/game-state-nfl/measure_n345.py`, `measure_n5_roster.py`, `results_n345.json`, `results_n5_roster.json`.

---

## N3 — Blowout script: team-specific Q4 PROE slopes in extreme states

### Computation

- Sample: Q4, called pass/run plays (`play_type` pass or run; called passes include sacks and scrambles), |score differential| ≥ 10. n = 8,641 plays (2023 + 2024). Per team-season n ranges 44 (KC 2024) to 214; every team-season clears 40 plays.
- PROE per play is nflverse's native `pass_oe` (actual pass indicator minus `xpass`, the model's expected pass probability given down, distance, and situation), in percentage points.
- Headline slope: per team-season OLS fit of `pass_oe` on score differential, extreme-state Q4 plays only. Decision statistic: Pearson correlation of the 32 team slopes, 2023 vs 2024.
- Two robustness slopes computed the same way: (a) raw pass-rate slope (pass indicator on score differential), (b) PROE level gap, mean PROE when down ≥ 10 minus mean PROE when up ≥ 10 (29 teams; CAR and WAS in 2023 and CLE in 2024 had no or one up-≥10 extreme plays, so no gap).

### Numbers

| Statistic | 2023 → 2024 correlation | n teams | p |
|---|---|---|---|
| PROE slope (headline) | **r = 0.046** | 32 | 0.80 |
| PROE slope, Spearman | rho = −0.057 | 32 | 0.76 |
| Raw pass-rate slope | r = 0.070 | 32 | 0.71 |
| PROE gap (down-extreme minus up-extreme) | r = 0.177 | 29 | 0.36 |

Slope values are noise-dominated: the 2023 PROE slopes run from −0.94 pp per point (CAR, n = 163) to +1.45 (WAS, n = 135; WAS had zero up-≥10 plays in 2023, so that slope is fit on trailing plays only), and the 2024 slopes from −0.61 (IND, n = 98) to +1.10 (LA, n = 78), with no persistence in which teams sit at either end.

Out-of-sample Brier check (Argon's build gate: ≥ 0.0020 improvement): rates fit on 2023 Q4, calibrated with a logistic layer on the rate's logit plus posteam spread favor (spread_line signed to the posteam), scored on 2024 Q4.

| Test set (2024) | League-pooled buckets + spread | Team-bucket rates (shrunk, prior 30 plays) + spread | Improvement |
|---|---|---|---|
| Extreme Q4, \|diff\| ≥ 10, n = 4,385 | 0.18794 | 0.18862 | **−0.00068** |
| All Q4, n = 9,160 | 0.21282 | 0.21485 | −0.00203 |

The team-specific model is worse out of sample on both sets, not merely short of the +0.0020 gate.

### Verdict

**FAIL — AUTO-KILL.** Headline r = 0.046 < 0.20, Argon's auto-kill line. Every robustness definition also lands below 0.20, and the Brier gate fails with the wrong sign. Team-specific extreme-state PROE does not persist year to year in 2023–2024 and earns no feature column in the Nov 24 holdout.

---

## N4 — Garbage-time passing yield vs prevent

### Computation

- Sample: pass attempts (`pass_attempt` = 1, sacks excluded), regular season 2023 + 2024, by the seven score buckets. Primary table is all quarters (n = 39,031 attempts); a Q4-only table (n = 10,935 attempts) is reported alongside, since the prevent mechanism is a late-game claim. Both key buckets are thick in Q4 alone (down 17+: 1,994 attempts; within 3: 2,361), so the Q4 cut is not a thin-sample fallback.
- YPA = sum of `passing_yards` (incompletions count 0) / attempts. Completion rate = `complete_pass` / attempts. CPOE = mean of nflverse's native `cpoe` field (percentage points), available on 88.4% of attempts; per-bucket CPOE n is in the tables. Air yards per attempt = mean `air_yards` over attempts where it is recorded. Air-yards share = total air yards / total passing yards on completed passes.

### Numbers — all quarters

| Bucket | n attempts | YPA | Comp % | CPOE (pp) | Air yds/att | Air share |
|---|---|---|---|---|---|---|
| Down 17+ | 3,593 | **5.68** | 57.1 | −1.46 (n = 3,132) | 7.80 | 0.563 |
| Down 10–16 | 5,265 | 6.37 | 58.6 | +0.59 (n = 4,578) | 8.01 | 0.538 |
| Down 4–9 | 7,509 | 6.37 | 58.7 | +0.32 (n = 6,580) | 8.22 | 0.547 |
| Within 3 (neutral) | 13,823 | **6.67** | 61.2 | +0.64 (n = 12,334) | 7.43 | 0.500 |
| Up 4–9 | 4,990 | 6.98 | 61.5 | +1.76 (n = 4,420) | 7.44 | 0.501 |
| Up 10–16 | 2,599 | 6.93 | 61.3 | +1.84 (n = 2,305) | 7.55 | 0.479 |
| Up 17+ | 1,252 | 6.92 | 61.7 | −0.10 (n = 1,147) | 7.32 | 0.481 |

**Delta, down 17+ minus within 3: −0.99 yards** (5.68 − 6.67).

### Numbers — Q4 only

| Bucket | n attempts | YPA | Comp % | CPOE (pp) | Air yds/att | Air share |
|---|---|---|---|---|---|---|
| Down 17+ | 1,994 | **5.36** | 57.6 | −1.24 (n = 1,746) | 7.67 | 0.569 |
| Down 10–16 | 2,284 | 6.06 | 56.4 | +0.33 (n = 1,965) | 8.39 | 0.581 |
| Down 4–9 | 2,282 | 6.40 | 54.7 | −0.10 (n = 1,972) | 9.94 | 0.628 |
| Within 3 (neutral) | 2,361 | **6.27** | 56.7 | −1.67 (n = 2,062) | 8.20 | 0.539 |
| Up 4–9 | 970 | 6.69 | 59.3 | +1.64 (n = 839) | 7.98 | 0.512 |
| Up 10–16 | 618 | 6.98 | 60.4 | +2.58 (n = 539) | 7.32 | 0.460 |
| Up 17+ | 426 | 6.68 | 61.0 | −0.83 (n = 391) | 7.05 | 0.482 |

**Delta, down 17+ minus within 3: −0.91 yards** (5.36 − 6.27). Sensitivity, net YPA including sack yardage and sack plays in the denominator: delta −1.18 yards (all quarters) and −1.03 yards (Q4). Same conclusion, larger magnitude.

The pattern behind the delta: trailing-17+ passers throw slightly deeper (air share 0.563 vs 0.500 neutral, all quarters) but complete less often (57.1% vs 61.2%) with negative CPOE (−1.46 pp vs +0.64 pp). The deep-ball mix does not pay; there is no cheap-completion prevent dividend in yield terms.

### Verdict

**SURVIVES the auto-kill test as Argon stated it, direction reversed.** Argon's rule kills N4 only if trailing-17+ YPA is within ±0.4 yards of neutral. It is not: −0.99 (all quarters) and −0.91 (Q4), both well outside the band, so N4 is not auto-killed. But the surviving effect is a yield *deficit* against prevent, the opposite of the garbage-time-inflation claim as framed. Any Nov 24 use would be a suppression term on big-trailing passing volume efficiency, not an inflation term, and per Argon's (e) demand N4 is presented jointly with N3, which is dead.

---

## N5 — Goal-line vulture: team QB rush share at goal-to-go ≤ 2 yards

### Computation

- Sample: rush attempts (`rush_attempt` = 1) with `goal_to_go` = 1 and `yardline_100` ≤ 2, regular season 2023 + 2024. n = 783 plays (380 in 2023, 403 in 2024), reproducing the packet's n exactly.
- QB identification (primary): the rusher's `rusher_player_id` (gsis id) is listed at position QB on that season's nflverse roster file (any week). Weaknesses: roster position is a listing, not a snap role, so a hybrid listed at another position is counted as a non-QB (the one material case is Taysom Hill, rostered at TE; he has exactly 1 such play, NO 2024), and a rostered QB used purely as a wildcat runner counts as a QB. A second clean method, rusher attempted ≥ 10 passes that season, gives identical classifications on all 783 plays (no player with ≥ 10 pass attempts is rostered at a non-QB position), so the two methods agree exactly and all numbers below are the same under either.
- Exclusion (Argon's nitpick): Philadelphia and Buffalo are removed from the signal test entirely, as teams, because their shares are Hurts and Allen. PHI raw share 82.5% (33 of 40), BUF 43.2% (16 of 37). Test sample: 30 teams, n = 706 plays.
- Shrinkage: empirical-Bayes beta-binomial, prior estimated by method of moments on the 30 test teams: prior mean 18.3%, prior strength kappa = 51.6 plays (alpha = 9.44, beta = 42.21).
- Homogeneity: chi-square test on the 30 × 2 (QB rush / non-QB rush) team table, plus a 20,000-draw permutation test because several team cells are small (smallest team n = 7, NYJ).

### Numbers

- League QB share, all 32 teams, roster identification: **22.7%** (178 of 783); 25.5% in 2023 (97 of 380), 20.1% in 2024 (81 of 403). QBs scored 26.0% of the 415 rushing TDs on these plays (108 of 415).
- Packet discrepancy, stated plainly: the packet's pooled 36.7% QB share (and 41.7% TD share) does not reproduce on its own n = 783 under any identification tried here: roster position 22.7%, ≥ 10 pass attempts 22.7%, ≥ 1 pass attempt (the packet's stated proxy) 28.5%. The ≥ 1-attempt proxy is contaminated exactly as Argon suspected: it counts goal-line rushes by backs who threw a trick pass that season as QB rushes, including Derrick Henry (9 of TEN's 14 plays), David Montgomery (9, DET 2024), Joe Mixon (6, HOU 2024), and Saquon Barkley (5, PHI 2024).
- Homogeneity, excluding PHI/BUF, pooled 2023 + 2024: **chi-square = 43.41, df = 29, p = 0.042**; permutation p = 0.039. By season: 2023 p = 0.175 (n = 346), 2024 p = 0.0048 (n = 360). The pooled result is the test Argon specified.
- Under the packet's contaminated ≥ 1-attempt proxy the same pooled test gives p = 1.2 × 10⁻⁵, which passes. That pass is an artifact of the contamination above and is not used.
- With all 32 teams included, the test is p = 5.9 × 10⁻¹⁵ (chi-square = 135.11, df = 31), driven by PHI and BUF, the two teams Argon ordered stripped.
- Shrunk team QB shares, excluding PHI/BUF: prior mean 18.3%; shrunk range 13.4% (DET) to 26.5% (PIT), a **max-minus-min spread of 13.1 pp**; interquartile range only 3.7 pp; standard deviation 3.0 pp. Raw (unshrunk) shares for the same teams run 0.0% (NYJ, n = 7) to 50.0% (PIT, n = 18). For reference, the excluded teams shrink to PHI 46.3% and BUF 28.7% under the same prior.

### Verdict

**FAIL — AUTO-KILL.** Argon's bar has two parts and the non-Hurts/Allen signal fails both: between-team variance is not significant at p < 0.01 (p = 0.042, permutation-confirmed), and the effective post-shrinkage team spread is 13.1 pp against his ≥ 15 pp guide, with an interquartile spread of only 3.7 pp. The heterogeneity that exists in this market is concentrated in the two already-priced teams. N5 earns no feature column in the Nov 24 TD prop rebuild and no SGP L3 archetype term.

---

## Summary table for the Nov 24 gate review (Argon's (e) evidence format)

| Item | Deciding statistic | Argon's bar | Measured | Verdict |
|---|---|---|---|---|
| N3 | 2023→2024 correlation of team Q4 extreme-state PROE slopes | Proceed ≥ 0.25; auto-kill < 0.20 | r = 0.046 (n = 32 teams; OOS Brier improvement −0.00068 vs +0.0020 gate) | AUTO-KILL |
| N4 | Trailing-17+ YPA minus within-3 YPA | Dies if within ±0.4 yds | −0.99 yds all quarters (n = 3,593 vs 13,823 att); −0.91 yds Q4 | Survives kill band; direction is a deficit, not prevent inflation |
| N5 | Homogeneity of team QB rush share, goal-to-go ≤ 2, excl. PHI/BUF | Auto-kill if p ≥ 0.01; guide: shrunk spread ≥ 15 pp | p = 0.042 (chi-square, n = 706, 30 teams); shrunk spread 13.1 pp | AUTO-KILL |

Scratch and scripts: `~/workspace/argon-evidence/game-state-nfl/` (`measure_n345.py`, `measure_n5_roster.py`, `results_n345.json`, `results_n5_roster.json`, downloaded parquets).
