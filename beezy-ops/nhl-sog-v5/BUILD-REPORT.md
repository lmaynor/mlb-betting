# MOD-NHL-SOG-v5 build report

Verdict up top: v5 is built and frozen, and it is unproven. It takes the model of record, SOG-v2, and adds exactly one thing: a pregame lineup-state layer that adjusts a player's expected ice time when his world changed before puck drop, specifically when a linemate or power-play partner is newly out, when his power-play unit assignment moved, or when he is returning to the lineup, each priced separately for forwards and defensemen. On the October to November 2026 window the features were fit on, the layer removes about half of the teammate-out bias that RES-39 isolated (broad slice -5.87pp to -3.07pp; strict slice -9.66pp to -4.02pp) and leaves every clean slice bit-for-bit identical to v2, which it must, because unchanged players get a multiplier of exactly one. That window is the fit window, so those numbers are an in-sample sanity pass, not a grade, and this report labels them that way everywhere. The real verdict is a forward grade over December 2026 to February 2027, pre-registered in section 6 with its own kill rule. Until that grade lands, SOG-v2 remains the model of record, unchanged, at its board weight of 0.20 to 0.25. Nothing is served from v5 and nothing trades on it; Kalshi lists no shots-on-goal series, so this family is board-only either way.

## 1. What was built

Base: v2's pipeline, verbatim. Stage 1 structural mean (expected TOI times shrunk trailing attempt rate per 60 times on-net share times opponent suppression), stage 2 Poisson ratio correction on eight features, NegBin probabilities, position priors and shrinkage constants fit on 2023-24 only. The code path is the one the RES-39 diagnostic rebuilt from nhl-wave3/sog_build.py, carried into sog_v5_model.py unchanged.

The one addition sits inside stage 1, where the mechanism lives. Expected TOI is multiplied by exp(X beta), where X is the lineup-state design and beta is frozen (section 3). The rescaled stage-1 mean, log-mean, and TOI then flow through v2's frozen stage-2 correction and level exactly as before. It is not a probability patch: a player whose power-play partner is out is projected for more minutes and more touches, and the count distribution follows from that, the same way every other v2 projection is built.

The design, eight coefficients, each term split by position:

- mate_out (broad): a player among the subject's previous-game linemates or power-play mates appears on the current final pregame injury list and was not on the previous game's list.
- mate_out_strict (increment, on top of broad): the newly out mate's status is OUT or IR and he is absent from the current lineup. This is the primary term, per the diagnostic.
- pp_move (signed): power-play unit score change, PP1 = 2, PP2 = 1, none = 0, current minus previous, in [-2, 2]. A promotion raises expected TOI, a demotion lowers it, one coefficient per unit step per position.
- returning: the player is in the current final pregame snapshot but was absent from his team's previous-game final pregame snapshot (the diagnostic's NEW_TO_LINEUP class). All other role terms are 0 for these rows.

Lineup state comes only from BNK-23 snapshots timestamped strictly before puck drop (final pregame snapshot per team-game, compared against the team's previous game), definitions identical to RES-39, so the slices below are the diagnostic's slices. Rows whose state cannot be determined (no snapshot, player not in snapshot, no prior game or prior snapshot; 304 of 6,310 rows on the fit window) get all role features 0 and are scored exactly as v2.

Out of scope, deliberately: the residual bias in no-change rows (about -1 to -1.5pp on the diagnostic window, roughly half the defect's mass). That is the separate level-effect candidate (candidate 3 from the v4 report). v5 does not touch it; control rows are numerically identical to v2 by construction, verified below.

## 2. Verification before any v5 number

Three checks ran before the role layer was fit, and all three are asserted in the build code:

- Control: the same code path with the base fit before October 1, 2025 reproduces v2's published 2025-26 outside grades to the printed digit (n = 15,515; pooled bias -1.78pp; line-1.5 bias -2.57pp). The scorer is the model whose defect is under study.
- Base fit: the served base fit (correction, level, alpha on all box history before September 30, 2026; 141,855 player-games) matches the diagnostic's recorded fit exactly (level 1.00000227, alpha 0.06183277).
- Population and slices: the 2026-27 priced population rebuilt from the BettingPros library (closing rows, main lines, skins collapsed, modal consensus line) is row-identical to RES-39's (6,310 scored rows, 5,882 with full lineup state, state counts matching category for category), and the v2 arm on it reproduces the diagnostic's published slice biases to the printed digit (pooled -1.71pp, control -0.95pp, mate-out broad -5.87pp, strict -9.66pp).

## 3. The fitted role layer

Fit: Poisson likelihood of realized shots on goal through the full frozen pipeline (role multiplier on expected TOI, then frozen correction and level), no intercept, L2 penalty lambda = 25 on the eight coefficients, fit rows = the 6,006 lineup-state-known rows of the October 1 to November 14, 2026 window. The penalty was fixed before fitting, not tuned to the slices. Approximate standard errors from the penalized Hessian.

| Term | Beta (SE) | Multiplier on expected TOI |
|---|---|---|
| mate_out, forwards | +0.010 (0.030) | 1.010 |
| mate_out, defensemen | +0.074 (0.062) | 1.077 |
| mate_out_strict increment, forwards | +0.065 (0.050) | 1.068 (strict total 1.078) |
| mate_out_strict increment, defensemen | -0.006 (0.091) | 0.994 (strict total 1.071) |
| pp_move per unit step, forwards | +0.019 (0.027) | 1.019 |
| pp_move per unit step, defensemen | +0.049 (0.049) | 1.050 |
| returning, forwards | +0.026 (0.049) | 1.027 |
| returning, defensemen | +0.219 (0.080) | 1.245 |

Read honestly: the fitted lifts are modest and several are within noise of zero. The broad forward term is nearly zero on its own; the forward effect loads onto the strict increment, which is the severity ordering the diagnostic predicted (certain absences move roles, day-to-day listings mostly do not). The largest single coefficient is returning defensemen at 1.245, also the thinnest cell behind it (36 rows), so treat that number as the least stable in the table. Penalty sensitivity, in-sample slice reads: at lambda 5 the mate-out slices read -2.92pp broad and -3.72pp strict; at the frozen lambda 25, -3.07pp and -4.02pp; at lambda 100, -3.43pp and -5.02pp. The penalty choice moves the strict in-sample read by about a point across that range. Lambda 25 stands as frozen; the forward grade, not the penalty, is the arbiter.

## 4. In-window sanity pass (IN-SAMPLE, not a grade)

Everything in this section is measured on the same October to November 2026 window the role layer was fit on. It can show that the mechanism moves the target slices in the right direction without disturbing clean slices. It cannot show the model generalizes, and it is not evidence toward the Tier-2 bars. Bias is mean model probability minus realized over rate, in percentage points, intervals from a game-clustered bootstrap (2,000 reps).

| Slice | Rows | v2 bias | v5 bias |
|---|---|---|---|
| All rows | 6,310 | -1.71 [-3.00, -0.49] | -1.41 [-2.63, -0.26] |
| Graded rows (state known) | 5,882 | -1.47 [-2.74, -0.18] | -1.26 [-2.50, +0.06] |
| Graded, line 1.5 | 3,946 | -1.41 [-2.88, +0.07] | -1.22 [-2.66, +0.30] |
| Control (no change) | 4,433 | -0.95 [-2.44, +0.55] | -0.95 (identical) |
| Control, line 1.5 | 2,866 | -1.17 [-2.95, +0.52] | -1.17 (identical) |
| Any change | 1,449 | -3.09 [-5.67, -0.60] | -2.22 [-4.72, +0.24] |
| Line change only | 658 | -0.74 [-4.70, +3.44] | -0.74 (identical) |
| PP unit changed | 408 | -3.98 [-8.01, +0.53] | -3.57 [-7.81, +0.64] |
| Mate out (broad) | 422 | -5.87 [-10.18, -1.50] | -3.07 [-7.50, +1.55] |
| Mate out, line 1.5 | 259 | -3.52 [-9.28, +2.42] | -0.82 [-6.28, +4.73] |
| Mate out, strict | 129 | -9.66 [-17.38, -2.04] | -4.02 [-11.67, +3.81] |
| Returning to lineup | 124 | -8.77 [-17.99, +0.67] | -3.68 [-12.59, +5.50] |
| Defensemen, any change | 266 | -6.32 [-12.35, -0.29] | -4.63 [-10.08, +1.12] |
| Defensemen, line 1.5, any change | 233 | -6.26 [-12.71, +0.43] | -4.84 [-11.47, +1.34] |
| Defensemen, control | 1,185 | +1.27 [-1.49, +3.73] | +1.27 (identical) |
| Forwards, mate out | 336 | -5.34 [-10.49, -0.31] | -3.00 [-8.23, +2.08] |
| Defensemen, mate out | 86 | -7.94 [-18.81, +3.22] | -3.35 [-14.21, +6.78] |

Identity checks, asserted in code: the maximum absolute probability difference between v5 and v2 is exactly 0.0 on control rows, on line-change-only rows, and on all rows without a determinable lineup state. The clean slices are untouched by construction, not approximately.

Window calibration, same in-sample caveat: Bernoulli log loss on all rows improves from 0.6794 (v2) to 0.6784 (v5); on graded rows 0.6789 to 0.6784. ECE on graded rows 0.0236 to 0.0223. Calibration slope on graded rows 0.791 (v2) to 0.796 (v5): both below the [0.85, 1.15] band on this early-season window. That is a property of the window for both arms equally (the 2025-26 outside set read v2 at 0.895), not something the layer introduced, and the forward grade re-reads it on the December to February population under the pre-registered bar.

Three honest readings:

1. The mechanism works in the direction and rough size the diagnostic implied, in-sample: about 48 percent of the broad mate-out bias and 58 percent of the strict bias removed at the frozen penalty, with the at-line-1.5 mate-out slice nearly closed (-3.52 to -0.82). In-sample removal is the ceiling of what the forward grade can show, not the expectation; shrinkage and window differences argue the forward number will be smaller. The kill rule in section 6 is set at exactly half, so the forward read is a real test, not a formality.
2. The PP term fitted small and the unsigned PP-change slice barely moves (-3.98 to -3.57). The signed form is doing different work in the two directions (promotions up, demotions down) and the unsigned slice averages them; the forward grade reads the same slice the same way, so the comparison stays honest.
3. Pooled improvement is small (-1.71 to -1.41) because the layer touches only the quarter of rows with a lineup event. Per RES-39's own estimate, even a perfect lineup fix lands pooled near -1pp on a window like this, because the no-change residual is untouched. The Tier-2 pooled bar of 1.25pp is therefore a genuinely open question for the forward grade, and the line-1.5 bar is the tighter fight.

## 5. Freeze record

Frozen Dec 2, 2026, in this folder:

- model_params.json: position priors, league SOG-against rate, shrinkage constants and halflives, the base fit (stage-2 correction coefficients with centering and scaling, level, NegBin alpha; fit on box history before September 30, 2026), and the role layer (feature definitions, the eight coefficients, penalty, fit window). SHA-256 of the parameter payload: eeb55e7364797cd06e994c674c527a7aceb40b160d6347fcda257bef5142f669.
- sog_v5_model.py: the frozen scoring code (feature frame, lineup state, role layer, scoring). sog_v5_build.py: the build that fit the layer and ran the sanity pass.
- outputs/sanity_graded_rows.parquet: the fit window's 6,310 scored rows with v2 and v5 probabilities side by side. outputs/sanity_results.json: control check, fit record, slices, sensitivity.
- Freeze verification: reloading model_params.json into sog_v5_model.py and re-scoring the sanity rows reproduces the frozen v5 probabilities and means with maximum difference exactly 0.0, and the zero-role arm reproduces v2 exactly. The artifact is self-contained.

Status: BUILT AND FROZEN, UNPROVEN. v2 remains the model of record. Any change to any fitted parameter after this freeze is a new version, not an edit to v5.

## 6. Forward-grading spec (pre-registered)

This section is the whole protocol. A later lane executes it without redesign; any deviation voids the grade and must be reported as a protocol change, not absorbed silently.

### 6.1 Data prerequisites

- Box master and PBP shots files extended through February 28, 2027 (skater_boxscores_master.csv, games_master.csv, players_master.csv, shots_2026.csv, which is the 2026-27 season file). sog_v5_model.build_box() reads season files 2023 to 2026 as frozen; no code change is needed or permitted.
- BettingPros library series nhl/props/shots banked through March 1, 2027.
- BNK-23 lineup bank (lineup_lines.csv, lineup_injuries.csv, goalie_board.csv) extended through February 28, 2027 by the forward confirmation logger, same schema. Puck-drop times come from goalie_board.csv start_utc, as in RES-39.
- Run the grade only after February 28, 2027 games are final in the box master.

### 6.2 Window and population

- Window: games dated December 1, 2026 through February 28, 2027. (November 15 to 30 games are in neither the fit window nor the grade window; they are a buffer, by design.)
- Population: sog_v5_model.build_population(box, name2id, start="2026-11-29", end="2027-03-01"), then keep rows with date in the window. That function is the RES-39 recipe verbatim: closing snapshot rows only, main lines only, books and exchanges with skins collapsed to parents (PartyCasino to BetMGM, SugarHouse to BetRivers), one row per player-game at the modal book line, POWER-devig consensus probability as the witness column, name join through players_master name_norm, unmapped names dropped and counted, box join on date and player, rows with fewer than 1 prior game dropped.
- Lineup state: sog_v5_model.build_lineup_state(box, g, name2id) on the population, definitions unchanged. Snapshots strictly before puck drop only.

### 6.3 Scoring

- Load model_params.json; verify its sha256 field equals eeb55e7364797cd06e994c674c527a7aceb40b160d6347fcda257bef5142f669. Any other hash means the frozen model was altered and the grade is invalid.
- v5 arm: sog_v5_model.score(g, params, beta_role from model_params.json). v2 arm: identical call with beta_role = 0. Same rows, same base parameters; the role layer is the only difference.
- No refitting of anything: priors, correction, level, alpha, and role coefficients are the frozen values. Trailing feature aggregates extend over new box games because they are data, not parameters; that is the model's standing construction, identical for both arms.

### 6.4 Slices and statistics

Report for both arms, on identical rows: pooled (all rows), graded rows, line-1.5 pooled, control, any change, line change only, PP change, mate-out broad, mate-out broad at line 1.5, mate-out strict, returning, defensemen any change pooled and at line 1.5, defensemen control, forwards mate-out, defensemen mate-out. For each: rows, games, bias (mean of p minus realized over rate, percentage points) with a game-clustered bootstrap 95 percent interval (frame.cluster_boot_mean, 2,000 reps). On the full forward population and on graded rows: Bernoulli log loss, ECE (10 equal-frequency bins on p, count-weighted mean absolute bin gap), calibration slope (logistic MLE of the outcome on logit(p)). Secondary, not a kill prong: blend uplift of each arm against the consensus witness at w in {0.15, 0.20, 0.25}, day-clustered bootstrap lower bound, as in v2's grading.

### 6.5 Bars (v5 arm, forward population)

- Pooled |bias| at most 1.25pp.
- Line-1.5 |bias| at most 1.25pp.
- ECE under 0.030.
- Calibration slope in [0.85, 1.15].

### 6.6 Kill rule (primary, mate-out slice)

Let B2 be the v2 arm's forward mate-out (broad) slice bias and B5 the v5 arm's, on identical rows. If B5 > B2 + 0.5 x |B2|, v5 has removed less than half of v2's slice bias and v5 is KILLED: record the kill-ledger row, v2 remains the model of record, and the role layer does not ship in any form. If B2 is -0.5pp or higher (the defect did not appear in the forward window), the kill rule is moot and the verdict rests on the section 6.5 bars alone; say so explicitly in the grade report. The strict mate-out slice is reported with the same half-improvement computed descriptively; it is not a second kill prong.

### 6.7 Minimum counts and the one extension

- Read the kill rule only if the forward mate-out broad slice has at least 150 rows and the strict slice at least 50. Read the section 6.5 bars only if the pooled forward population has at least 3,000 rows. (The fit window's rates project roughly 12,000 pooled rows and 800 mate-out rows for December to February; these floors are far below projection and exist only to stop a thin-window verdict.)
- If any floor is unmet on March 1, 2027, extend the window once, through March 31, 2027, and read everything then on the extended population. If a floor is still unmet, report the grade as underpowered with no verdict; v2 stands; do not kill or promote on thin counts.

### 6.8 Promotion rule and prohibitions

- v5 replaces v2 as the model of record only if all four hold: the kill rule is survived (or moot with the bars carrying the verdict), pooled bias bar passes, line-1.5 bias bar passes, ECE and slope pass. The promotion changes the board weight basis only; the family stays board-only.
- If the bars fail but the kill rule is survived, v5 stays frozen and unproven, the grade report names the failed prongs, and v2 remains the model of record. If the kill rule fires, v5 is dead.
- No retuning under any outcome: no penalty change, no coefficient edit, no feature addition against the forward data. A successor is a new version with its own freeze and its own forward window.
- The no-change residual is not v5's to fix under this protocol; a level-effect test on control rows is a separate work item, as RES-39 stated.

## Files

- nhl-sog-v5/sog_v5_model.py: frozen model code (v2 pipeline plus the role layer).
- nhl-sog-v5/sog_v5_build.py: the build (control, base fit, population, role fit, sanity pass, freeze).
- nhl-sog-v5/model_params.json: the frozen parameters (SHA-256 in section 5).
- nhl-sog-v5/outputs/sanity_results.json: control check, fit record, sensitivity, all sanity slices and calibration reads.
- nhl-sog-v5/outputs/sanity_graded_rows.parquet: the fit window's scored rows, v2 and v5 side by side.
