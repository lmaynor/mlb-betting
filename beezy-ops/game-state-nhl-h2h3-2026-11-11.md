# NHL H2/H3 — PBP state-duration join, true 5v5 SOG/60 by score state, PP matchup test

Lane 6 of the game-state build-out. Spec: Argon consult, Nov 11, 2026 (verbatim: `~/workspace/beezy/profitability/argon-game-state-consult-VERBATIM-2026-11-11.md`, H2/H3 verdicts, the H1&H2 exposure nitpick, and section (e)).

**Bottom line**

- H2 join is built, tested, and run. True 5v5 SOG/60 by score state now exists for 2024-25: the score effect is real and monotone at league level (tied 28.03 → up 1: 26.25 → up 3+: 24.70; down 1: 28.82), league Poisson slope −0.0327 per goal (SE 0.0028). The state terms are packaged for the Nov 24 SOG discovery screen; H2's promotion bar (≥ 0.0010 out-of-sample log-loss gain over consensus) is the screen's to judge, not this lane's.
- H3 DIED. Interaction F-test p = 0.843, R² lift 0.000014 absolute against bars of p < 0.01 AND lift ≥ 0.015. It fails both bars by orders of magnitude; no standalone spend follows.
- No offline log-loss comparison is claimed. The only banked SOG model/consensus pairing cannot honestly grade team state terms (reasons below); inventing one would be exactly the exposure-conflation class of error Argon flagged.

## Deliverables

- PR (open, unmerged): https://github.com/lmaynor/mlb-betting/pull/233 — branch `feat/nhl-score-state-h2h3`, base `main` at 2c20d87fa61b0e0ee9ad16d9c599174f09a4f24f (re-read at start of run; matches the dispatch SHA), head commit 352b11a278f3d232448f04b82e42ce31028e4af9. Files: `nhl/data/score_state.py` (module + CLI), `tests/test_nhl_score_state.py` (10 fixture tests). No merging, no deploying.
- Evidence tables (derived, scratch only, not production prefixes): local `~/workspace/beezy/game-state-h2h3-evidence/` and GCS `gs://concrete-crow-445205-m4-mlb-data/scratch/h2h3-2026-11-11/game-state-h2h3-evidence/` — durations.csv, shots_state.csv, joined.csv, league.csv, team_table.csv, slopes.csv, slopes_by_half.csv, features.csv (the screen input), penalties.csv, matchup.csv, summary.json, team_abbrev.json.
- Tests: new module 10/10 pass; existing NHL flatten/ingest tests in the touched area pass (41 total run). Repo baseline elsewhere is 6 failed / 3 errors pre-existing on main (per dispatch); this PR adds no failures in the area it touches. Full-suite run was not attempted in this lane's environment (conftest requires sklearn/xgboost, installed locally to run the NHL subset).

## Coverage found (verified at start, not assumed)

- `NHL/raw/pbp/{game_id}.json.gz` exists and is broad: file counts by season-start prefix — 2019: 1,330; 2020: 952; 2021: 1,504; 2022: 1,507; 2023: 1,511; 2024: 1,503 (1,312 regular-season type-02 + 105 preseason type-01 + 86 playoff type-03); 2025: 1,498; 2026: 357 (current season to date). Each file carries plays with `periodDescriptor`, `timeInPeriod`, `situationCode`, goal `awayScore`/`homeScore`, and penalty details (`committedByPlayerId`, `drawnByPlayerId`, `duration`, `typeCode`) plus `rosterSpots` for player→team mapping. Everything H2 and H3 need is in this prefix; no new ingest was required.
- `NHL/shots/`: shots_2019.csv through shots_2026.csv all present. shots_2024.csv = 177,961 events, 1,503 games (2024-25, all game types), with period/time_sec, situation_code, skaters_for/against, empty_net — the same PBP flattened by `nhl.data.flatten`, which is what makes the join a join of two views of one source, cross-checkable exactly (below).
- `NHL/sog_backfill/{2023-24,2024-25,2025-26}/` holds per-date skater-game JSONL (SOG outcome + EV/PP/SH TOI splits). Useful as an outcome cross-check; it carries no odds or consensus lines and was not needed for the join.
- This run used the 2024-25 regular season only (gameType 2, n = 1,312 games) for every headline number, so no number mixes preseason or playoff hockey into a regular-season rate. The module takes `--game-types`, so the screen can rerun other slices without code changes.

## Method (the join, in one paragraph)

Per game, plays are walked in sortOrder on the absolute game clock (REG periods 1,200 s; regular-season OT 300 s; shootout excluded). The interval after a play inherits that play's `situationCode`; the score state in force is the score after that play is processed, so the seconds after a goal belong to the new state. Intervals are clipped at period ends. On the shots side, each event's score state is the score BEFORE the event, reconstructed from the shots file's own GOAL events in (period, time_sec, event_id) order — a goal is counted in the state it was scored from. Strict 5v5 on both sides: skaters 5-against-5 AND both `situationCode` goalie digits = 1 (a 5-skater extra-attacker segment is not 5v5). SOG = `sog` + `goal` events. Slopes are Poisson GLMs (IRLS, log-exposure offset) of 5v5 SOG on capped goal differential (−3..+3) over team-game-state cells; team slopes are empirical-Bayes shrunk toward the league slope.

Validation of the run itself:

- Total duration per game: median exactly 3,600 s; all 1,312 games land in [3,590, 3,905] s (regulation + OT allowance).
- Median strict-5v5 time: 2,923 s per game (81.2% of regulation).
- Cross-check against the shots file: total SOG attributed by state = 74,216, raw file count for the same games = 74,216 (diff 0); attempts 156,114 vs 156,114 (diff 0). The state reconstruction loses and invents nothing.

## H2 results

### League 5v5 SOG/60 by score state

Source: NHL/raw/pbp durations × NHL/shots/shots_2024.csv counts, 2024-25 regular season, n = 1,312 games (team-games per state as shown). This replaces the packet's unusable accumulations (tied 21.0 per team-game etc.) with rates.

| State (own) | 5v5 minutes (team-min) | 5v5 SOG | SOG/60 | Attempts/60 | Team-games with time in state |
|---|---|---|---|---|---|
| down 3+ | 7,751 | 3,751 | 29.04 | 64.40 | 629 |
| down 2 | 10,713 | 5,120 | 28.68 | 64.54 | 1,060 |
| down 1 | 22,906 | 11,002 | 28.82 | 63.52 | 1,301 |
| tied | 44,763 | 20,910 | 28.03 | 59.73 | 1,312 |
| up 1 | 22,906 | 10,020 | 26.25 | 55.17 | 1,301 |
| up 2 | 10,713 | 4,421 | 24.76 | 51.87 | 1,060 |
| up 3+ | 7,751 | 3,191 | 24.70 | 50.45 | 629 |

Read: trailing by 1 shoots +2.57 SOG/60 more than leading by 1 at 5v5 (28.82 vs 26.25, a 9.8% swing), and the gradient is monotone except a flat down-2/down-3+ step. Attempts show the same shape with a wider spread (64.5 down 2 vs 51.9 up 2), so the effect is volume, not shot selection alone. League Poisson slope: −0.0327 log-rate per +1 goal of differential (SE 0.0028), i.e. each goal of lead costs a team about 3.2% of its 5v5 SOG rate.

### Team score-effect slopes

Source: same join; per-team Poisson slope on capped differential, shrunk toward the league slope. All 32 teams, 82 games each. Full table (with tied/down1/up1 SOG/60 per team) is `features.csv` in the evidence; the extremes and the shape:

- Steepest (shoot much less when leading): NYI −0.0537, MTL −0.0472, NSH −0.0467, CHI −0.0467, VAN −0.0464 (shrunk slopes, log-rate per goal).
- Flattest: NYR −0.0125, PHI −0.0175, MIN −0.0181, CBJ −0.0191, BOS −0.0239.
- Every team's shrunk slope is negative; raw slopes range −0.0807 (NYI) to +0.0095 (NYR) with per-team SEs ≈ 0.015–0.018, so individual team separation beyond the extremes is not strong in one season.

Stability across season halves (split at Jan 9, 2025; first half Oct 4–Jan 9, second half Jan 9–Apr 17): league slope is stable (−0.0309 first half, −0.0344 second half), but team-level shrunk slopes correlate only r = 0.245 across halves (n = 32 teams). That is weak-to-modest stability: the league curve is a solid screen input, team-specific slopes should enter the screen shrunk (as packaged) and with the expectation that one season separates only the tails of the distribution. This is reported as measured; Argon's (e) demand for H2 lists "team score-effect slope stability" without a numeric bar, and r = 0.245 does not support treating raw team slopes as established team traits.

### Screen input form

`features.csv`: one row per team — `sog60_tied_5v5`, `sog60_down1_5v5`, `sog60_up1_5v5`, `sog60_down2_5v5`, `sog60_up2_5v5`, `slope_raw`, `slope_shrunk`, `slope_se`, `seconds_5v5`, plus the full league curve as reference columns. Per Argon's NHL architecture ruling, pregame use is explicit state terms inside the SOG workload regression (e.g. slope × win_prob), not a script-mixture layer; the table is the measured input to that regression, not a prediction.

### Offline log-loss comparison: not formed, by design

The task allowed this only if a suitable SOG model/consensus pairing exists in the banked data. It does not, for grading state terms:

- The one banked pairing is the SOG replication first pass (`~/workspace/beezy/sog-work/firstpass_matched.csv`, BettingPros multi-book consensus, 2025-26 window, n = 16,010 matched props — the packet's "2024-25" phrasing aside, the matched file is 2025-26). Its model probabilities are frozen outputs of an external pipeline (`p_v2` from committed lines.csv); no banked model consumes team state terms or can be re-run with and without them.
- State terms here are team-level game-state rates. Mapping them onto player-prop probabilities requires the workload regression the Nov 24 screen exists to build (per Argon: slope terms inside the SOG/saves workload regressions, post-measurement). Building that regression inside this lane to manufacture a log-loss delta would be building the screen, not measuring for it.
- A realized-state log-loss on team-game SOG counts was considered and rejected: grading a pregame feature on realized score states would repeat the realized-vs-ex-ante error Argon flagged in B1/N3.

So: H2's promotion stays exactly where Argon put it — the Nov 24 discovery screen, bar ≥ 0.0010 out-of-sample log-loss gain over consensus — and this lane delivers the join, the terms, and their stability evidence as screen inputs.

## H3 verdict: DIED

Test as specified: per directed team-game (n = 2,624; 2024-25 regular season, same PBP job), response = power-play opportunities (penalties committed by the opponent and drawn by this team, from PBP penalty events with roster-mapped committed/drawn teams; all penalty types counted, coincidentals not separately identifiable in this pass — noted as a limitation, immaterial given the margin). Predictors are leave-one-game-out season rates per game, so no game's own penalties leak into its rates. OLS, additive (drawn rate + opponent taken rate) vs full (+ product):

| Quantity | Value | Bar |
|---|---|---|
| R² additive | 0.04538 | — |
| R² full | 0.04539 | — |
| R² lift, absolute | 0.000014 | ≥ 0.015 |
| R² lift, relative | 0.03% | (bar read as absolute; fails either way) |
| Interaction coefficient | −0.0498 | — |
| Nested F-test | F = 0.039, p = 0.843 | p < 0.01 |

Both bars fail by orders of magnitude, and the interaction's sign is negative. Additive team rates explain what little is explainable (R² ≈ 4.5%); the discipline-matchup product explains nothing beyond them. Per Argon's auto-kill, H3 dies with zero standalone engineering spend, and no PP-matchup term should be carried into the Nov 24 screen.

## Caveats that bound these numbers

- One season (2024-25 regular season). The PBP prefix supports 2019-2025 reruns with no code change; slope stability across seasons was not run in this lane and is the natural next measurement if the screen wants team slopes weighted harder.
- Durations inherit PBP clock granularity (whole seconds, play timestamps); segment attribution uses the segment-opening play's situationCode, the standard convention, and the exact SOG/attempt cross-check bounds any reconstruction error on the shots side to zero lost events (durations cannot be cross-checked the same way, but the 3,600 s median and the tight per-game range bound clock error).
- H3 counts every PBP penalty event as an opportunity for the drawn team, including any offsetting minors the feed does not flag as such; if anything that inflates the interaction's chance, which makes the null stronger, not weaker.
