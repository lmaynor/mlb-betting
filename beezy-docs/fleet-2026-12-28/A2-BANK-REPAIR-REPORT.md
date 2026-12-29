# A2: Possessions-bank repair or pre-flight validation (Dec 28, 2026)

Branch: beezy-ops/sonnet-fleet-a2-bank-repair
Base: origin/beezy-ops/reference-docs-2026-12-27 at 30553be0 (git fetch origin succeeded)
Registry cross-reference: MOD-39 nba-game-lines-ot-mixture (Q2 ruling), MOD-68 nba-pace-efficiency-totals, MOD-65 (refit held in MOD-65).
Governing ruling: beezy-docs/argon-rulings/2026-12-28-mod39-nba-game-lines-ot-mixture-NEON-RULING.md, Question 2.

## Top of report: what is and is not established

1. The possessions bank itself was NOT found. Part 1 repair was NOT done. The validator was built and proven ONLY on
   synthetic fixtures. It has NOT been run on the real bank. Its false-positive rate on real data is UNPROVEN.
   The item's verification wording ("validator flagging exactly the known defects on the unrepaired bank") is therefore
   NOT met on the real bank. What is met: it flags exactly the four synthetic copies of the known defect shapes and
   passes the repaired synthetic sample.
2. Part 2 answer: the trunk-forward-extension line "rejects still exactly 4" does NOT refer to the same 4 games. It
   counts 4 ROWS (2 games, both teams), caused by a different thing. See Part 2. One narrow residual cannot be settled
   from git: whether those 2 opening-night games happen to be among the 4 OT games.
3. A byproduct finding that matters for the mandate: the frozen trunk validator (trunk_contract_check.py) contains no
   period check at all (0 occurrences of "period" in the file), so its "ALL PASS, 21 checks" says nothing about
   OT-boundary labeling. Only a new check like the one built here would catch these defects.

## Plain-language summary

The ruling says the possessions bank has four known labeling mistakes around overtime and that a repair or an
automatic check must exist before MOD-68 or a MOD-65 refit reads that bank. I could not reach the bank from this Mac,
so I could not repair it. I built the automatic check instead: a script that reads the possessions table and stops
loudly if the period boundaries do not add up. I tested it on made-up games built to look like the four known mistakes.
It flags exactly those and leaves the clean games alone. Nobody should read this as proof it works on the real bank.
The first thing to do on the desktop is run it on the real bank (command below) and see whether it flags the known
four and nothing unexpected.

## Where I looked for the bank (bounded search)

Not found anywhere reachable:
- Mac: no ~/workspace and no ~/workspace/beezy (confirmed with ls). Searched ~/Desktop, ~/Downloads, ~/Documents,
  /Users/lmaynor/mlb-betting (all worktrees under .claude/worktrees), /private/tmp for *.parquet and any path with
  "possession". Hits: only copies of validate_possessions.py (source code, no data), and unrelated parquet files
  (cbb-props-extension, mod-per-v2 outputs, ~/Downloads/full_dataset_clean.parquet). No possessions parquet.
- Git: the bank path is named in docs as live-sniper-signals/nba/data/possessions/ (hive: season=/season_type=/data.parquet,
  per DATA_DICTIONARY.md). That directory is not in the repo (only build scripts, dictionary, validate_possessions.py,
  holdout/, quarantine/ exist under beezy-ops/live-sniper-signals/nba/data/).
- GCS, read-only (gcloud storage ls): bucket gs://concrete-crow-445205-m4-mlb-data top level and NBA/ (games_master.csv,
  box score masters, pbp/espn, raw/, shots/, training/, etc.), desktop-mirror/, scratch/, Research/, OPS/;
  gs://beezy-cache/ (fundamental/, witness/). No possessions table. My recursive wildcard search for "*possession*"
  across all buckets did not complete (its process was ended by another worker's pkill, not by me), so GCS coverage is
  directory-level, not exhaustive. NBA/pbp/espn/2026-27/ is raw play-by-play, not the stitched possessions bank.
- Not searched: the VM and the desktop (not reachable from this Mac).

Conclusion: bank unreachable. Per the brief, built the pre-flight validator and did not attempt a repair. A safe
at-source repair also needs the real rows (which three OT-opening possessions, which FT); the game ids of the four
defects are not in git (the MOD-39 lane files hillclimb_step_manifest.json / vault_game_ids.json named in the brief are
not on the branch either), so even a spec-level "set start_period = 5 on game X seq Y" cannot be written honestly.

## Part 1 outcome: validator built (not a repair)

Files (all new, source only):
- beezy-ops/possessions-bank-preflight/validate_period_boundaries.py
- beezy-ops/possessions-bank-preflight/tests/synthetic.py
- beezy-ops/possessions-bank-preflight/tests/test_validate_period_boundaries.py

Schema used (column names quoted from beezy-ops/live-sniper-signals/nba/data/DATA_DICTIONARY.md and build_core.py,
not invented): game_id, poss_seq, start_period, start_clock_seconds, start_abs, score_home_start, score_away_start,
poss_points_exact; optional games frame with game_id, n_periods. The start_abs convention is taken from
build_core.abs_seconds (720 s regulation periods, 300 s overtimes, seconds from tip).

What it checks (each finding = game_id, poss_seq, check, detail; any finding means FAIL, exit code 1, or
PeriodBoundaryError from assert_clean):
- P3_ABS_MISMATCH: start_abs vs (start_period, clock) disagree by more than 1.0 s. Catches an OT-opening possession
  labeled start_period = 4 (its start_abs is 2880 but period 4 at clock 300 implies 2580).
- P5_BOUNDARY_SCORE: at a period change, new period's opening score total must equal the last old-period possession's
  start total plus its poss_points_exact. Catches a dead-ball OT-opening free throw folded into the first period-5
  start score.
- P6_REG_TIE: in any game with OT, the score at the first possession with start_period >= 5 (exactly how MOD-68
  reconstructs regulation per the ruling) must be tied. This is the same tie test that failed on the 4 games in MOD-39,
  so it is the direct guard on the downstream use.
- Also P0 (schema, duplicate keys), P1 (first period is 1, no regression, no gap), P2 (clock range), P4 (start_abs
  monotone), P7 (max start_period vs games.n_periods).
Thresholds chosen: ABS_TOL = 1.0 s, set by me without looking at real data. It is a tunable constant, not a validated one.

### Test evidence (synthetic fixtures)

Command (from beezy-ops/possessions-bank-preflight, venv at /Users/lmaynor/mlb-betting/.venv):
`/Users/lmaynor/mlb-betting/.venv/bin/python -m pytest -q .`
Result: 11 passed.

Fixture (tests/synthetic.py): 8 games. Games 101, 102, 103 each carry one OT-opening possession labeled start_period = 4
(3 mislabeled possessions in total, spread one per game; the real distribution across games is not known from git).
Game 104 carries a dead-ball OT-opening free throw (+1 home) inside the first period-5 start score. Games 201 to 204
are clean controls (no OT, 1 OT, 2 OT, no OT).

Output on the unrepaired synthetic bank (verbatim):

```
 game_id  poss_seq             check                                                             detail
     101        24   P3_ABS_MISMATCH    start_abs=2880.0 but start_period=4, clock=300.0 implies 2580.0
     101        25        P6_REG_TIE          first start_period>=5 possession opens at 26-24, not tied
     102        24   P3_ABS_MISMATCH    start_abs=2880.0 but start_period=4, clock=300.0 implies 2580.0
     102        25        P6_REG_TIE          first start_period>=5 possession opens at 26-24, not tied
     103        24   P3_ABS_MISMATCH    start_abs=2880.0 but start_period=4, clock=300.0 implies 2580.0
     103        25        P6_REG_TIE          first start_period>=5 possession opens at 26-24, not tied
     104        24 P5_BOUNDARY_SCORE    period 5 opens at score total 49 but prior possession ends at 48.0
     104        24        P6_REG_TIE          first start_period>=5 possession opens at 25-24, not tied
```
Flagged games: exactly 101, 102, 103, 104. Controls 201 to 204: zero findings. Repaired synthetic bank (same 8 games,
defects corrected): 0 findings. The tests also assert determinism (shuffled row order gives an identical findings
table), that assert_clean raises on the unrepaired bank, and one unit test per remaining check.

### What this does NOT prove

- It has not touched the real bank. The real bank has known feed corrections (score decreases), 0.46% IMPLICIT_CHANGE
  possessions, and 3-second-defensive and technical-FT quirks (DATA_DICTIONARY.md). P5 uses an exact equality on score
  totals at period boundaries; on real data that could raise extra flags. Whether it does is UNPROVEN. If it does, the
  desktop run will show how many, and the owner decides whether to relax P5, not this report.
- The "3 + 1 defects" shapes in the fixtures are my reading of the ruling text. The real defects may present
  differently (for example the mislabeled possessions might carry a regulation-style start_abs, in which case P3 would
  not fire and only P6 would). P6 is independent of the start_period label, so the real defects are still caught if
  they break the regulation tie, which is the stated failure ("failed its tie validation on exactly 4 of 269").

### Desktop run sheet (what to run, and what a pass means)

From the repo checkout that sits next to ~/workspace/beezy on the desktop:
`python beezy-ops/possessions-bank-preflight/validate_period_boundaries.py --possessions <data>/possessions --games <data>/games.parquet --out a2_findings.csv`
Expected if the bank is unrepaired: FAIL, and the findings should name exactly the 4 MOD-39 games (3 with P3/P6, 1 with
P5/P6) and nothing else. Anything extra is a new finding or a false positive and needs a human look before MOD-68 or
MOD-65. Expected after repair: PASS, 0 findings. MOD-68 and MOD-65 runners should call assert_clean(poss, games) first.
(Wiring it into those runners is NOT done here; no downstream lane was touched.)

## Part 2: does "rejects still exactly 4" refer to the same 4 games?

Answer: No, not the same 4 games. They are different counts of different units with different causes. One narrow
overlap question remains unsettled (below).

Text that the answer rests on, quoted:

1. The ruling (Q2, line 38 of the ruling file): "(Audit note: check whether the trunk-forward-extension report's
   "rejects still exactly 4" refers to the same 4 games; no link is asserted here.)"
2. The MOD-39 row in beezy-docs/WORKSTREAMS.md: "failed its tie validation on exactly 4 of 269 archive OT games, all in
   the fit window, traced to bank labeling bugs (three OT-opening possessions mislabeled start_period = 4; one dead-ball
   OT-opening free throw inside the first period-5 start score)", and the ruling: "2,622 of 2,626 fit games".
3. The trunk-forward-extension line, beezy-ops/trunk-forward-extension/BUILD-REPORT.md lines 95-99 (commit 6134ab00):
   "Frozen validator (trunk_contract_check.py, unmodified): VALIDATOR: ALL PASS, all 21 checks, including receipt
   hashes, minutes conservation, the priors harness join at 119,217 rows, T1 rejects still exactly 4, T2 rejects 0, and
   extension games carrying no quarantine flags and no rejects."
4. What the "4" is, from the check itself, beezy-ops/engine-build/code/trunk_contract_check.py lines 127-131:
   `n_rej_t1 = int(t1["reject_reason"].notna().sum())` ... `check("reject_reasons_typed", n_rej_t1 == 4 and n_rej_t2 == 0,
   f"t1 rejected rows {n_rej_t1} (2 no-history games x 2 teams); ...`
5. What sets reject_reason, beezy-ops/engine-build/code/stage2_t1.py lines 307-308: `d["reject_reason"] = np.where(P["no_history"],
   "NO_PRIOR_LEAGUE_HISTORY", None)`, and BUILD-REPORT.md (engine-build) lines 75-78: "typed rejections counted (T1: 4
   rows = the 2 opening-night games with no prior league history, both teams; they carry league base rates plus
   reject_reason NO_PRIOR_LEAGUE_HISTORY".

Reading: the trunk "4" is 4 rows of the T1 team-game table, which is 2 games counted once per team, rejected because the
team ratings had no prior league history on opening night. The MOD-39 "4" is 4 distinct archive OT games excluded from the
fit because bank labeling defects broke the regulation tie. 2 games cannot be the same set as 4 games, and the cause
(no history versus period-boundary mislabeling) differs. The trunk validator also has no period logic (0 occurrences of
"period" in trunk_contract_check.py), so it was never in a position to see the OT defects.

What cannot be settled from git: whether the 2 opening-night games are members of the 4 OT-defect games. That needs the
game ids of the 4 defect games (not in git; the MOD-39 lane files are off-git, see A1) and the 2 opening-night game ids
(not printed in either report). An opening-night game going to overtime with a labeling defect is not impossible, so
"disjoint" is not claimed, only "not the same 4". Settling needs one lookup on the desktop: list the 2 T1 rows with
reject_reason = NO_PRIOR_LEAGUE_HISTORY (t1_game_priors.parquet) and check them against the 4 excluded MOD-39 fit games.

## Verification status against the item's wording

- "Validator flagging exactly the known defects on the unrepaired bank and passing on a repaired sample": met on
  SYNTHETIC data only. Not met on the real bank (unreachable).
- "Part 2 quotes the trunk-forward-extension text": met, quoted above with file, lines, and commit.
- No downstream lane (MOD-68, MOD-65) was run. No bank file was read or written. No registry row edited.

## Owed to the owner or parent

1. Run the validator on the real possessions bank on the desktop (command above) and return the findings CSV. Until
   then the mandatory pre-flight is built but UNPROVEN.
2. Provide the four defect game ids (off-git MOD-39 lane files) so the real-bank run can be checked against exactly the
   known four and Part 2's residual overlap question can be closed.
3. Decision for Luc: whether MOD-68 and MOD-65 entry points should call assert_clean (wiring not done here).
