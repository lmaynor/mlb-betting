# A2: Possessions-bank repair or pre-flight validation (Dec 28, 2026)

Branch: beezy-ops/sonnet-fleet-a2-bank-repair
Base: origin/beezy-ops/reference-docs-2026-12-27 at 30553be0 (git fetch origin succeeded)
Registry cross-reference: MOD-39 nba-game-lines-ot-mixture (Q2 ruling), MOD-68 nba-pace-efficiency-totals, MOD-65 (refit held in MOD-65).
Governing ruling: beezy-docs/argon-rulings/2026-12-28-mod39-nba-game-lines-ot-mixture-NEON-RULING.md, Question 2.

## CORRECTION NOTE (read first)

The first commit of this branch (b63edf41) said the possessions bank was unreachable. That was WRONG. A read-only GCS
search that finished after I reported found a staged copy of the possessions bank at
gs://concrete-crow-445205-m4-mlb-data/desktop-runner/inputs/mod-68/possessions/ (4 parquet files, Dec 24, 2026
upload). This revision runs the validator against it. Everything below supersedes the first commit's report.

## Top of report: what is and is not established

1. NO repair was done. The staged copy is not the desktop bank itself and I did not write anywhere. A safe at-source
   repair needs the true clock for the mislabeled possessions, which the data does not give (the mislabeled rows carry
   wrong clocks too, see below). The item's allowed alternative (pre-flight validator) is what was built.
2. The validator, run on the real staged bank (4,920 games, 981,387 possessions), fails on exactly 3 games: 22200356,
   22200749, 22300752. These match the ruling's described defects (details below). The ruling says 4 games. The 4th is
   NOT in this copy: the copy has regular-season possessions only (no playoffs), while the fit window contains 7 playoff
   OT games. That the 4th is a playoff game is an INFERENCE, not a finding.
3. Part 2 is settled with evidence: "rejects still exactly 4" is NOT the same 4 games. The two no-history games are, by
   inference, the 2022-10-18 opening games 22200001 and 22200002, both 4-period games (no overtime), so they cannot be
   OT-labeling defect games.
4. Circularity warning: the validator was first written from the ruling text, run on the bank, found too noisy, and then
   retuned after I looked at the real defect rows. The gating check P6 (regulation tie) was in the first version and
   was not retuned; it is the label-independent check and it alone gates on real data. The WARN checks were tuned
   after looking. So "flags the known defects" for P5 and P8 is not out-of-sample. P6's hit is closer to out-of-sample but
   I read the ruling before writing it.
5. Byproduct: the frozen trunk validator (trunk_contract_check.py) contains no period check (0 occurrences of
   "period"), so its "ALL PASS, 21 checks" says nothing about OT-boundary labeling.
6. Vault note: the staged copy includes 2025-26 possessions, which are vault-season games (MOD-39 vault, 1,314 games
   2025-10-21 to 2026-06-13, UNGRADED / PARTIALLY EXPOSED per the Dec 28 ruling wording). The validator reads only
   period labels, clocks, and running scores in them; nothing was graded or fit. It found zero ERROR findings in 2025-26.

## Plain-language summary

The ruling said the possessions bank has four known labeling mistakes at the start of overtime and that an automatic
check must exist before MOD-68 or a MOD-65 refit reads that bank. I built that check and ran it on the real bank copy.
It stops (fails) on three games, 22200356, 22200749 and 22300752, and passes the other 4,917. In 22300752 and 22200356 an
overtime-opening possession is labeled as period 4, so a regulation score taken "up to the first period 5 possession"
comes out untied (103-101, 110-108). In 22200749 a one-point free throw is already inside the first overtime
possession's start score (106-105 after a tied 105-105 regulation). I could not find the fourth game in this copy
because it has no playoffs. Treat the validator as built and run, but not yet proven to have a low false-alarm rate
beyond this one bank: its two softer checks raise 30 warnings that nobody has triaged.

## Where I looked for the bank

- Mac: no ~/workspace and no ~/workspace/beezy (ls confirmed). No possessions parquet on the Mac. Git has only the
  build scripts, DATA_DICTIONARY.md and validate_possessions.py under beezy-ops/live-sniper-signals/nba/data/.
- GCS read-only: gs://concrete-crow-445205-m4-mlb-data/desktop-runner/inputs/mod-68/ holds possessions/season=2022-23,
  2023-24, 2024-25, 2025-26 (each season_type=regular_season/data.parquet; sizes 5,869,574 / 5,533,126 / 5,596,131 /
  5,699,168 bytes), plus grading_frame.parquet (3,937 rows), team_game.parquet (11,130 rows) and vault_game_ids.json.
  Read with gcloud storage cat into the session scratch directory (not committed). Not searched: the VM and desktop.
- Limits of this copy: regular season only, though DATA_DICTIONARY.md says the full bank also has 335 playoff games.
  The regular-season game count, 4,920, equals DATA_DICTIONARY.md's regular-season total (4 x 1,230). I cannot show the
  copy is byte-identical to the desktop bank.

## Part 1 outcome: validator built and run on the real staged bank (not a repair)

Files (source only): beezy-ops/possessions-bank-preflight/validate_period_boundaries.py, tests/synthetic.py,
tests/test_validate_period_boundaries.py. Column names come from DATA_DICTIONARY.md and build_core.py.

Checks. ERROR findings gate (exit 1, or PeriodBoundaryError from assert_clean). WARN findings are reported, never gate.
- ERROR P0_DUP_SEQ, P1_FIRST_PERIOD, P1_PERIOD_SET (periods in a game are 1..max), P3_ABS_MISMATCH (start_abs vs
  start_period and clock, tolerance 1.0 s), P7_N_PERIODS (with a games frame).
- ERROR P6_REG_TIE: in any game with OT, the score at the first possession with start_period >= 5 must be tied. This is
  the same reconstruction the ruling says MOD-68 performs ("first period >= 5 possession") and the same tie test the
  ruling says failed on 4 games. It does not depend on the period label being right.
- WARN P2_CLOCK_RANGE, P5_OT_OPEN_SCORE (score total at the first OT possession vs end of the last regulation-labeled
  possession), P8_REG_TO_OT_CROSS (start_period 4 possession ending in period >= 5).
Removed after the first real-bank run: period-regress, period-gap, start_abs-monotone, and per-boundary score checks.
On the real bank they fired 887, 101, 5,811 and 179 times, because poss_seq is the stitcher's feed order, not clock
order (example: game 22200002 seq 58 starts at 717.8 s, seq 59 at 673.0 s). Those were false alarms from my wrong
assumption, not bank defects.

### Real-bank run (command and output)

Command: `python -I validate_period_boundaries.py --possessions <dir of the 4 season parquet files> --games grading_frame.parquet`
Output (first lines):
```
4920 games, 981387 possessions; ERROR 3 in 3 games; WARN 30
severity  check
ERROR     P6_REG_TIE            3
WARN      P5_OT_OPEN_SCORE     23
          P8_REG_TO_OT_CROSS    7
 game_id  poss_seq      check severity                                                      detail
22200356       185 P6_REG_TIE    ERROR first start_period>=5 possession opens at 110-108, not tied
22200749       192 P6_REG_TIE    ERROR first start_period>=5 possession opens at 106-105, not tied
22300752       174 P6_REG_TIE    ERROR first start_period>=5 possession opens at 103-101, not tied
FAIL   (exit 1)
```
P3 raised 0 on the real bank: the real mislabeled rows carry a start_abs consistent with their wrong label, so the
label-vs-clock check cannot see them. P6 and P8 can.

What the 3 flagged games look like (rows read from the staged bank, game_date from team_game.parquet):
- 22200356 (2022-12-05, n_periods 6): seq 183 (PERIOD_START, start_period 4, clock 142) and seq 184 (start_period 4,
  clock 142, end_period 5, end clock 270) sit after regulation ended 108-108; seq 184 scores 2, so the first
  start_period 5 possession (seq 185) opens 110-108. Two possessions labeled 4 here.
- 22300752 (2024-02-10, n_periods 5): seq 173 (PERIOD_START, start_period 4, clock 234, end_period 5) after 101-101;
  seq 174, the first start_period 5, opens 103-101. One possession labeled 4.
  Together that is 3 possessions labeled start_period = 4, matching the ruling's count of 3 (the split across games is
  my reading of rows, consistent with, not proof of, the ruling's wording).
- 22200749 (2023-01-28, n_periods 5): regulation ends 105-105; seq 192 (DEAD_BALL, start_period 5, clock 292, 1 point
  FT_MAKE) already opens at 106-105, i.e. the free throw is inside the first period-5 start score. This matches the
  ruling's dead-ball OT-opening free throw. P5 also flags it.
All three are in the fit window (before 2024-10-01). Fit-window game count in team_game.parquet is 2,626, equal to the
ruling's 2,626 fit games, and it includes playoffs.

Control run: bank minus those 3 games (4,917 games) gives ERROR 0, WARN 26, and assert_clean passes. This is NOT a
repair, only evidence that the 3 games are the only P6 failures.

WARN triage status: 23 P5_OT_OPEN_SCORE and 7 P8_REG_TO_OT_CROSS rows were not triaged. Some P8 rows are plainly benign
(possession starting with 0.1 to 0.9 s left and ending in OT: games 22200993, 22300154, 22400223). Not triaged, so I
make no claim about whether any is a further defect. Raw findings: scratch only
(/private/tmp/claude-501/s/863724688725/scratchpad/a2_bank/findings_v2.csv), not committed.

### Unit-test evidence (synthetic fixtures)

`/Users/lmaynor/mlb-betting/.venv/bin/python -m pytest -q .` from beezy-ops/possessions-bank-preflight: 11 passed.
Fixtures: 9 games, 3 with an OT-opening possession labeled period 4 (clock left as OT clock), 1 with a dead-ball FT in the
period-5 start score, 1 with the real-bank shape (label 4, regulation-style clock, start_abs consistent with the wrong
label, end_period 5), 4 clean controls. Tests assert: exactly the 5 defect games gate and controls are silent; P3 is
blind to the real-bank shape while P6 and P8 fire; repaired sample passes; assert_clean raises; shuffled input gives an
identical findings table; out-of-order feed sequence is NOT flagged; WARN rows do not gate; one test per other check.

### What this still does NOT prove

- Only one bank copy has been run. Only 3 of the 4 known defect games are present in it.
- ABS_TOL = 1.0 s was chosen without validation. WARN checks were tuned after looking at the data.
- Playoff rows and the 2026-27 season were not in the copy. Whether playoff rows add false positives is unknown.
- Wiring into MOD-68 / MOD-65 runners is not done (no downstream lane touched).

### Desktop run sheet

`python beezy-ops/possessions-bank-preflight/validate_period_boundaries.py --possessions <full bank dir incl. playoffs> --games <games.parquet with n_periods> --out a2_findings.csv`
Expect FAIL with the 3 games above plus the 4th (playoff, unknown id) and nothing else at ERROR severity. Anything else
at ERROR is new and needs a human look before MOD-68 or MOD-65.

## Part 2: does "rejects still exactly 4" refer to the same 4 games?

Answer: NO. It counts a different unit (rows, 2 games), for a different cause, and by inference different games.

Quoted text:
1. Ruling Q2 (line 38 of the ruling file): "(Audit note: check whether the trunk-forward-extension report's "rejects still
   exactly 4" refers to the same 4 games; no link is asserted here.)"
2. MOD-39 row, beezy-docs/WORKSTREAMS.md: "failed its tie validation on exactly 4 of 269 archive OT games, all in the fit
   window, traced to bank labeling bugs (three OT-opening possessions mislabeled start_period = 4; one dead-ball
   OT-opening free throw inside the first period-5 start score)".
3. beezy-ops/trunk-forward-extension/BUILD-REPORT.md lines 95-99 (last touched in commit 6134ab00): "Frozen validator
   (trunk_contract_check.py, unmodified): VALIDATOR: ALL PASS, all 21 checks, including receipt hashes, minutes
   conservation, the priors harness join at 119,217 rows, T1 rejects still exactly 4, T2 rejects 0, and extension games
   carrying no quarantine flags and no rejects."
4. beezy-ops/engine-build/code/trunk_contract_check.py lines 127-131: `n_rej_t1 = int(t1["reject_reason"].notna().sum())` and
   `check("reject_reasons_typed", n_rej_t1 == 4 and n_rej_t2 == 0, f"t1 rejected rows {n_rej_t1} (2 no-history games x 2 teams); ...`
5. beezy-ops/engine-build/code/stage2_t1.py lines 307-308: `d["reject_reason"] = np.where(P["no_history"], "NO_PRIOR_LEAGUE_HISTORY", None)`;
   beezy-ops/engine-build/BUILD-REPORT.md lines 75-78: "T1: 4 rows = the 2 opening-night games with no prior league
   history, both teams".

Reasoning. The trunk "4" is 4 rows = 2 games x 2 teams, rejected for having no prior league history. The MOD-39 "4" is 4
distinct OT games excluded for labeling defects. 2 games cannot equal 4 games. Closing the overlap question with the
bank data: team_game.parquet shows the first game date in the bank is 2022-10-18 with exactly two games, 22200001 and
22200002, both n_periods = 4 (no overtime). Those are, by inference, the two opening-night no-history games (the
engine-build report does not print their ids, so identification rests on "opening night" plus the bank's first date). Games
with n_periods = 4 cannot be OT-opening mislabeling games. The three defect games found here (22200356, 22200749,
22300752) are on 2022-12-05, 2023-01-28 and 2024-02-10. So the two sets are disjoint on the evidence, with the inference
about which games the T1 rejects are. The trunk validator also has no period logic, so it was never in a position to see
the OT defects. Also noted: the fit-window OT games in team_game.parquet number 145 (138 regular season, 7 playoffs),
total OT games 283; the ruling's 269 is not reproduced by that count (different frame or season span, not investigated).

## Verification status against the item's wording

- Validator flagging the known defects on the unrepaired bank: run on the real staged bank, flags 3 of the ruling's 4
  defect games at ERROR, 0 others; 4th game not available in the copy. Passes the bank without those 3 games.
- Part 2 answered with quoted text and the bank check. Not met: "repair with before and after records" (not attempted).
- No downstream lane run. No bank file written (GCS read-only). No registry row edited.

## Owed to the owner or parent

1. Run the validator on the full desktop bank including playoffs and return the findings CSV; confirm the 4th game.
2. Triage the 30 WARN rows (23 P5, 7 P8) before anyone decides to promote them to ERROR.
3. Decision for Luc: whether MOD-68 and MOD-65 entry points call assert_clean (wiring not done here).
4. Decision for Luc: whether a true at-source repair is wanted; it needs the real OT clock for the mislabeled rows,
   which the bank does not hold.
