# NHL SOG lineup-change diagnostic: does the v2 bias live in lineup-change games?

Verdict up top: partly yes, and the part matters. The shots-on-goal model's under-prediction does not live in lineup changes generally. Plain forward-line and defense-pair changes carry no bias at all. The bias concentrates in one specific pregame event: a player's linemate or power-play teammate being newly out. In those games the model under-predicts by 5.9 points pooled, and by 9.7 points in the strict form where the missing teammate is listed out or on injured reserve and is actually absent from the lineup. Defensemen in any-change games show the same pattern (minus 6.3 points against plus 1.3 for unchanged defensemen). Power-play unit changes point the same way at minus 4.0 points without interval support. But changed games are only a quarter of the rows and carry about half the total bias mass on this window. The other half sits in games where nothing changed, at roughly minus 1 to minus 1.5 points. So hypothesis (2) from the v4 report is confirmed for the teammate-out mechanism, refuted for line changes as such, and it cannot be the whole story. The low-mean level effect (candidate 3) remains live for the residual. Nothing ships from this lane; SOG-v2 stays the model of record.

## What was tested

The v4 build report named three remaining explanations for the v2 bias (pooled minus 1.78 points, line-1.5 bucket minus 2.57 points on the 2025-26 outside set): selection in the lined population, role changes driven by pregame information outside the box-score trail, and a low-mean level effect in the correction step. This lane tests the second one, using the BNK-23 archive of timestamped Daily Faceoff lineup snapshots (forward lines, defense pairs, power-play and penalty-kill units, injury lists, all captured before puck drop) joined to the 2026-27 shots-on-goal priced population.

Method, in brief:

- The v2 model was rebuilt from its own build code and scored exactly as served: position priors and shrinkage from 2023-24, stage-2 correction, level, and NegBin dispersion fit on all box history before September 30, 2026 (141,855 player-games). Every feature is a strictly-prior-game trailing aggregate, as in v2.
- Control first: the same code path, fit before October 1, 2025, reproduces v2's published 2025-26 outside grades to the printed digit (n = 15,515; pooled bias minus 1.78 points; line-1.5 bias minus 2.57 points on 8,311 rows). The scorer being used on the new window is the model whose defect is under study.
- Priced population: the BettingPros library series nhl/props/shots, closing snapshot rows only, main lines only, books and exchanges with skins collapsed to parents, one row per player-game at the consensus line (modal book line, POWER-devigged consensus probability as a witness column). October 1 to November 14, 2026: 6,709 priced player-games before the name join, 195 dropped on unmapped names (2.9 percent), 6,310 scored with at least one prior game, across 317 games. Median panel is 7 books; 84 percent of rows have at least 3 books.
- Lineup state per player-game, from snapshots timestamped strictly before puck drop only: the final pregame snapshot for the player's team and game, compared against the final pregame snapshot of the team's previous game. Flags: forward line or defense pair changed; power-play unit changed (promotion, demotion, or newly on or off a unit); a linemate or power-play teammate from the previous game newly appearing on the injury list; and a strict form of the last one (teammate listed out or on injured reserve and absent from the current lineup). Players absent from the previous game's snapshot are classed as new to the lineup and reported separately, not folded into the change slices. 5,882 of 6,310 rows (93 percent) carry a full lineup state; the rest are first games of the window (134), previous-game snapshot gaps (98), players not in the projected lineup who played anyway (53), and games with no pregame snapshot (19).
- Bias is mean model probability minus realized over rate, in percentage points, with 95 percent intervals from a game-clustered bootstrap (2,000 reps). The headline contrast resamples games jointly so the change and control slices share each resample.

## Headline result

| Slice | Rows | Games | Model bias | Consensus bias on same rows |
|---|---|---|---|---|
| All scored rows | 6,310 | 317 | -1.71 [-3.00, -0.49] | +1.74 |
| Rows with lineup state | 5,882 | 305 | -1.47 [-2.74, -0.18] | +1.90 |
| No change (control) | 4,433 | 305 | -0.95 [-2.44, +0.55] | +2.33 |
| Any change | 1,449 | 264 | -3.09 [-5.67, -0.60] | +0.61 |
| Control, line 1.5 only | 2,866 | 305 | -1.17 [-2.95, +0.52] | +2.92 |
| Any change, line 1.5 only | 1,080 | 249 | -2.03 [-4.97, +0.96] | +2.26 |

The pooled contrast, any change minus control, is minus 2.14 points with an interval of [-4.98, +0.60]: the direction the hypothesis predicts, short of decisive at the pooled level. In the line-1.5 bucket the contrast is weaker, minus 0.86 points [-4.18, +2.44]. The pooled split hides more than it shows, because the three change types behave completely differently.

## Decomposition by change type

| Change type | Rows | Pooled bias | Line-1.5 bias |
|---|---|---|---|
| Line or pair changed | 832 | -0.50 [-4.10, +3.03] | -0.03 [-3.77, +3.87] (654 rows) |
| Power-play unit changed | 408 | -3.98 [-8.01, +0.53] | -4.32 [-8.93, +0.92] (342 rows) |
| Linemate or PP teammate newly out | 422 | -5.87 [-10.18, -1.50] | -3.52 [-9.28, +2.42] (259 rows) |
| Same, strict (out/IR and absent) | 129 | -9.66 [-17.38, -2.04] | n/a (thin) |
| New to the lineup (separate class) | 124 | -8.77 [-17.99, +0.67] | n/a (thin) |

Flags overlap (a player can change lines because a teammate is out); 832 rows carry a line change, and only 194 of them also carry a teammate-out flag, so the clean line-change read is not an artifact of overlap.

Three readings:

1. Line changes are innocent. A player moved from the second line to the first, or a defenseman re-paired, is priced by the trailing model about as well as an unchanged player. Whatever information a line change carries is apparently already in the player's trailing minutes and rates, or it cuts both ways.
2. The teammate-out event is the real carrier. When a player's linemate or power-play partner is newly missing, his own shot volume runs well ahead of what his trailing rates predict, which is exactly the mechanism hypothesis (2) describes: his role expands because of someone else's absence, and no trailing aggregate of his own games can see it before the game. The strict form, where the absence is certain, shows the largest effect. The market misses it too: the consensus under-predicts the same rows by 2.6 points in the broad form and 7.2 points in the strict form. This is not a case of the books pricing information we lack; nobody is pricing it in full.
3. Returning players look the same. Players new to the lineup after an absence under-predict by 8.8 points, with the market at minus 4.2 on the same rows. Small counts, interval crosses zero, but the sign and size match the same story: pregame availability information that trailing rates cannot carry.

## Position split

The v3 diagnosis named defensemen at line 1.5 as a defect cell. On this window that cell splits cleanly by change state:

| Slice | Rows | Bias |
|---|---|---|
| Defensemen, no change, pooled | 1,185 | +1.27 [-1.49, +3.73] |
| Defensemen, any change, pooled | 266 | -6.32 [-12.35, -0.29] |
| Defensemen, no change, line 1.5 | 947 | +0.03 [-3.00, +2.87] |
| Defensemen, any change, line 1.5 | 233 | -6.26 [-12.71, +0.43] |
| Forwards, no change, line 1.5 | 1,919 | -1.76 [-3.86, +0.22] |
| Forwards, any change, line 1.5 | 847 | -0.86 [-4.20, +2.58] |

Unchanged defensemen are unbiased on this window. The defensemen problem is a change-game problem. Forwards show no such split at line 1.5; their bias sits in the no-change rows instead, which is one more sign that two different defects are stacked in the pooled number. Within the teammate-out slice, forwards alone read minus 5.34 points [-10.28, -0.05] on 336 rows; defensemen read minus 7.94 on 86 rows with a wide interval.

## Change age and days since the change

Slicing by how many games ago the player's current line and power-play assignment took effect: age 0 (changed for this game) minus 2.01 points on 1,141 rows, age 1 minus 0.74 on 1,044 rows, age 2 or more minus 1.52 on 3,697 rows. At line 1.5: minus 1.86, minus 1.64, minus 1.15. There is no decay pattern. The bias does not fade as an assignment ages, which fits the decomposition: the age slices mix innocent line changes with teammate-out games, and the residual level bias is present at every age. Calendar days since the change are mostly zero (most changes in this window take effect the game they are first seen, median 0 days), and the one mid-range days bucket with a large reading has 48 rows and is not stable enough to report as a finding. The data do not support a days-since gradient either way.

## Honest limits

- This is a partial-season, early-season window: October 1 to November 14, 2026, bounded on one side by the BNK-23 archive opening September 30, 2026 and on the other by our box master ending November 14. In 2025-26 the defect grew within the season (October minus 0.5 points to February minus 3.1 in the v4 slices). This window cannot test the late-season form of the defect, and on this window the monthly split shows no growth (October minus 1.63, November minus 1.15, intervals overlapping widely). A February re-run of this same test, on snapshots the forward logger is banking now, is the version that speaks to the defect at full strength.
- Power is borderline, and the report says which way. The pooled contrast has a standard error of about 1.4 points, so the design resolves a concentration of roughly plus or minus 2.8 points; the observed minus 2.14 sits just inside that. The pooled result is therefore neither a clean null nor a confirmation. The type-level slices have intervals of plus or minus 4 to 8 points; only three exclude zero (teammate-out pooled, strict teammate-out, defensemen any-change pooled). Treat the power-play and returning-player reads as directional, not established.
- The consensus column is a witness, not a second grading. It is rebuilt from the same library closings (POWER devig, thin panels included and flagged, 84 percent at 3 or more books), and it reads plus 1.9 points pooled on this window where the 2025-26 consensus read plus 0.14. Window and construction differences are both in play; the witness is used only for sign comparisons inside slices.
- Lineup snapshots are Daily Faceoff projections. The final pregame snapshot is the best public statement of the intended lineup, not the lineup that took the ice; late scratches and coach changes after the last capture are measured with error, which biases the change slices toward zero, not away from it. 53 priced rows were players who played without appearing in the final pregame projection.
- The population is the priced population, as the question requires: players books chose to line, at main lines, in a six-week window. Candidate (1), selection into that population, is not separated from candidate (3) by anything here; both remain candidates for the residual bias in no-change rows.

## What a v5 would need, and what remains if it is not built

If the program acts on the confirmed part, a v5 needs a pregame lineup-state feature layer, not another trailing window:

1. Features from the final pregame snapshot, timestamped before puck drop by construction: teammate newly out (strict form as the primary), power-play unit change, player returning to the lineup, each interacted with position. The defensemen split says the position interaction is not optional.
2. The adjustment belongs in expected ice time and unit role, where the mechanism lives, not as a post-hoc probability patch: a player whose power-play partner is out inherits minutes and touches the trailing model cannot know about.
3. Grading must be forward. The historical window for this data class is six weeks and early-season; the archive and the live confirmation logger keep banking snapshots, so the honest v5 grade is a pre-registered read on the December to February window, where the defect is largest, against the same Tier-2 bars v2 faced.
4. The residual is a separate work item. Roughly half the bias mass on this window sits in no-change rows at minus 1 to minus 1.5 points. That is the population on which candidate (3), a low-mean level effect in the correction step, should be tested directly, and it is also where candidate (1) selection would show up. This diagnostic does not separate those two, and a v5 that fixes only the lineup mechanism should be expected to land near minus 1 point of pooled bias, still short of the 1.25 point bar's comfort zone, not at zero.

## Files

- nhl-sog-lineup-diagnostic/diagnostic.py: the full pipeline (v2 rebuild, control reproduction, library population, lineup state, slices, bootstraps).
- nhl-sog-lineup-diagnostic/outputs/diagnostic_results.json: control check, fit record, coverage counts, and every slice with intervals.
- nhl-sog-lineup-diagnostic/outputs/graded_rows.parquet: the 6,310 scored rows with lineup flags, change age, and days since change.
