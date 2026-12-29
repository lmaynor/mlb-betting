# C1: MOD-35 Q5 consolidation package, report

Date: Dec 28, 2026. Worker: Claude fleet worker C1. Branch:
beezy-ops/sonnet-fleet-c1-mod35-consolidation, based on
origin/beezy-ops/reference-docs-2026-12-27 (sha 30553be0). Registry item: MOD-35
(mod-nhl-sog-v2-refinement-2) in beezy-docs/WORKSTREAMS.md. Nothing merged, nothing
deployed, no cron or scheduler touched, no secret seen.

## Read this first: what is blocked (premise contradictions)

1. The standalone scorer sog_refinement2_model.py is NOT reachable. It lives in
   nhl-sog-v2-refinement-2/code/ on the VM/desktop and is on no git branch. Searched:
   every git ref (git log --all by path, including *sog_refinement2*, *nhl-sog-v2-refinement-2*,
   *PEEK-LOG*), all of /Users/lmaynor (all worktrees, the git-shadow store), Desktop,
   Downloads, Documents and /private/tmp by name (sog_refinement2*, nhl-sog-v2-refinement*;
   completed, no hit). A whole-disk find from / for the same names was started and
   stopped unfinished, so the rest of the disk outside those paths is NOT searched.
   Also read-only gcloud ls of gs://concrete-crow-445205-m4-mlb-data
   (top level and NHL/), gs://beezy-cache. No hit. The registry row for MOD-35 and the
   ruling both say this file is off-git. Consequence: deliverable (1), the consolidated
   scorer, is NOT built. I did not guess its function names or the params-file schema.
2. No banked slate and no model_params.json are reachable (no ~/workspace on this Mac;
   the bank code hard-codes /home/hatch/workspace/beezy paths, VM only). Consequence:
   the real equivalence proof (consolidated p_ref vs standalone p_ref on one banked
   slate) was NOT run. What I shipped instead is the checker script plus a synthetic-
   slate test. The synthetic test is NOT the equivalence proof; it only shows the
   checker catches the defects it should.
3. RUL-20261207-live-models-consult.md is NOT reachable (searched the git refs by path
   and the same home-directory paths by name; the whole-disk search was not finished). Deliverable (4) is NOT done. Note that item A1 in
   the fleet list also names this file, so the two items overlap; whoever finds it first
   should commit it once.
4. Path note: the item says nhl-sog-prospective-bank/. In git the bank is at
   beezy-ops/nhl-sog-prospective-bank/ (code/ only: prospective_bank.py and its test, a
   Dec 20 snapshot, commits ce595929 and 1e77814f). The VM copy may be newer: UNPROVEN.
   The bank docstring cites ../SCHEMA.md, which is not in git either. Everything I added
   is under beezy-ops/nhl-sog-prospective-bank/.

## Plain-language result

Of the four deliverables, two are fully built and one is partly built:

- (2) Promotion bar and witness scorecard: written, as a PREREG addendum, and checked
  clause by clause against the ruling (table below). Built.
- (3) PEEK-LOG.md: created with the rules at the top. Built.
- (1) Consolidated scorer: NOT built (scorer unreachable). Built instead: the equivalence
  checker, 11 passing tests on synthetic data, and the run sheet below so the VM operator
  can finish and verify it.
- (4) RUL-20261207 committed: NOT done (file unreachable).

The decision needed: someone with VM access supplies the scorer, the params file, and
a banked slate (or runs the run sheet there). The addendum also carries four open
questions (Part B) that need a parent or Luc call before it is treated as locked.

## What was added to git

All under beezy-ops/nhl-sog-prospective-bank/:

- PREREG-ADDENDUM-MOD35-FEB28-2027.md (Part A: the ruling's bar; Part B: worker notes,
  not ruling text)
- PEEK-LOG.md
- code/check_p_ref_equivalence.py
- code/test_check_p_ref_equivalence.py

Plus this report. No existing file was modified.

## Verification actually run

- python -m pytest on code/test_check_p_ref_equivalence.py (repo .venv): 11 passed.
  Cases: identical columns pass; row order irrelevant; a 1e-9 difference fails at exact
  tolerance and passes at atol 1e-8; missing row fails; extra row fails; NaN on one
  side only fails; matching NaNs pass; all-NaN does not pass vacuously; duplicate keys
  and missing columns raise; CLI exit codes 0, 1, 2.
- Equivalence precision stated: the checker defaults to EXACT (atol 0.0). Basis: the
  registry row records the standalone scorer's reload-and-rescore as EXACT (max diff
  0.0 on 15,515 verification rows). If a looser precision is used on the real run, the
  run's report must quote it. No real p_ref was compared: UNPROVEN.
- I did not re-run test_prospective_bank.py (untouched; not needed for this change).

## Clause-by-clause check of the addendum against the ruling

Ruling = beezy-docs/argon-rulings/2026-12-28-mod35-nhl-sog-v2-refinement-2-NEON-RULING.md.
I re-read the ruling text against each addendum section.

| Ruling clause | Addendum | Matches? |
|---|---|---|
| Q1: role (ii)+(i), fixed w = 0.20, not a grid search (Role iii excluded) | A1 | Yes |
| Q1: floor >= 3,000 unique paired player-game rows AND >= 30 unique slate dates, strictly post-freeze (>= 2026-12-04) | A2, A3 | Yes |
| Q1: one pre-registered extension through Mar 31, 2027; unmet floor keeps v2 | A3 | Yes |
| Q1 guardrail a: pooled abs bias <= 1.25pp | A4a | Yes |
| Q1 guardrail b: line-1.5 abs bias <= 1.25pp | A4b | Yes |
| Q1 guardrail c: ECE < 0.030, locked Sec 6.4, plus relative non-regression (Q2) | A4c, A5 | Yes |
| Q1 guardrail d: slope in [0.85, 1.15] | A4d | Yes |
| Q1 superiority a: paired LL improvement of blend(p_ref, .20) over blend(p_v2, .20) >= 0.00010 nats; simultaneous one-sided 95% game-clustered bootstrap LB > 0, adjusted across the Feb 28 family | A6a | Yes (method of adjustment unspecified in ruling; flagged B5) |
| Q1 superiority b: standalone pooled LL point-better or strictly non-inferior; no major slice regression on lines 1.5, 2.5, 3.5+, home/away | A6b | Yes |
| Q1 three-way adjudication: one clears, promote; both clear, better paired blended LL on overlapping rows, tie to lower ECE and cleaner line-1.5 bias; no ad hoc v5+MOD-35 blend | A7 | Yes |
| Q1 / Q3 Borrow 1: every-priced-prop witness scorecard of p_v2, p_v5, p_ref, de-vigged consensus close on every row carrying all four | A10 | Yes, with a gap: bank has no close column (B3) |
| Q2: locked 10 equal-frequency bin count-weighted ECE; same function for all arms; audit vs mod48-ece-function-fix | A5 | Yes |
| Q2: fail if abs ECE >= 0.030, OR paired delta-ECE game-clustered 95% LB > 0, OR point delta-ECE > +0.003 at n >= 3,000 | A5 | Yes |
| Q2: persistent +0.0044 at n >= 3,000 blocks promotion | A5 | Yes |
| Q3: outside set n = 15,515 spent, zero promotion weight; M_prior = 12, M_total = 12 + k | A9 | Yes |
| Q3: Borrows 2/3/4 deferred or diagnostic-only | A9 | Yes |
| Q4: binding population >= 2026-12-04 to 2027-02-28; 1,732 appendix rows never pooled | A2 | Yes |
| Q4: holes 2026-11-18, 2026-11-19 excluded; Nov 27 to Dec 1 inadmissible | A2 | Yes |
| Q4: replay backfill only with frozen artifact, pre-game masters, leakage tripwire pass, replay_post_freeze vs live_prospective tags printed side by side | A2 | Yes |
| Q4: Jan 18 futility-only, no early promotion; early stop only if n >= 1,500 and 99% bound shows inferiority (blended LL worse at 99% LB, or ECE >= 0.035 / abs bias >= 2.5pp at 99% LB) | A11, PEEK-LOG rule 4 | Yes |
| Q4: append-only PEEK-LOG with date, row/slate count, purpose; one scheduled interim read (Jan 18) | A11, PEEK-LOG rules 1-3 | Yes |
| Q5: ban on paid dedicated compute; Cloud Run nhl-sog-pricing stays paused; consolidate in the bank; v5 forward grade reads the bank; cron disabled after consolidation; fallback sunset Mar 1 / Apr 1, 2027; drop condition | A12 | Yes (restated; executing it is not in this item) |
| Q6: frozen map evaluated as frozen; stratified ECE/slope/bias by line 1.5, 2.5, 3.5+; main-line slope check; Risk 2 monitor; Risk 3 successor rule | A8 | Yes |
| Non-authorization notice (no retune, no serving change, SOG board-only, hash d10e1e33...) | header | Yes |

Deviations: none from ruling text. Where the ruling is silent, the addendum says so in
Part B instead of choosing.

## Open questions the addendum raises (Part B), for the parent or Luc

- B1 unit of analysis: the bank puts the frozen v5 arms on main-line rows only, so
  "unique paired player-game rows" is read as main-line rows. Confirm.
- B2 which column is "p_v2": p_over_served or p_over_v2_frozen. This is the p_v2
  provenance question (n = 141,855 vs n = 141,963 fit) the ruling assigns to the
  separate audit; not decided here.
- B3 the witness scorecard asks for a de-vigged consensus CLOSE; schema v2 banks only
  prediction-time consensus_p (prices as of avail_prices_ts_utc). No close column in
  the git copy. A close capture is a design decision, not done here.
- B4 blend form: the v4 build (beezy-ops/nhl-sog-v4/sog_v4_build.py line 356) uses
  w * p_model + (1 - w) * cons_fair. Confirm that is the Feb 28 form.
- B5 the family-wise adjustment method and family size are not specified by the
  ruling; must be fixed before the read.

## Run sheet for the VM operator (real equivalence proof, unexecuted)

Preconditions: the VM copy of nhl-sog-v2-refinement-2/code/sog_refinement2_model.py,
its model_params.json (payload SHA-256 must equal
d10e1e33ea63c754e9449139c96336cb91f69be310a220b65f48020d494877be), and one banked slate
under nhl-sog-prospective-bank/slates/.

1. Run the standalone scorer on the chosen slate; save a table with the keys
   game_id, player_id, line and the p_ref column (name it p_ref).
2. Add the consolidation hook to code/prospective_bank.py: after the frozen-arm block in
   capture_slate, call the scorer read-only on the same rows and write p_over_ref beside
   p_over_v2_frozen and p_over_v5_frozen; record the params SHA and any note in the
   manifest "model" block (as v5_params_sha256 and frozen_arm_note are recorded).
   Design cautions: slates are append-only, so only new slates gain the column and the
   schema_version should be bumped (3); appending changes the bank-code hash and so
   model_config_hash for new slates; per CLAUDE.md, a schema or contract change should
   be reviewed alone. The scorer's input contract (which v2 fit and which features feed
   the isotonic map) is UNKNOWN to me: read it from the file, and see B2.
3. Score the same slate through the consolidated path; save its keys plus p_over_ref.
4. Run: python code/check_p_ref_equivalence.py --consolidated <consolidated> --standalone
   <standalone> (exit 0 required; state the atol used).
5. Paste the JSON output into the registry note or this report.

## Owed steps, not executed by this worker

| Step | Owner | State |
|---|---|---|
| Supply scorer, params file, banked slate; or run the run sheet on the VM | Luc / VM operator | Owed |
| Wire p_ref into prospective_bank.py capture and run the real equivalence check | Luc / parent (code on VM) | Owed |
| Disable cron nhl-sog-refinement-shadow-daily (ruling: MUST be disabled after consolidation) | Luc and parent | Owed, NOT executed; not to run before the equivalence check passes |
| Confirm nhl-sog-pricing (Cloud Run) scheduler state is paused; registry records it blank after Dec 3 | Luc / parent | Owed, not checked (no scheduler reads made) |
| Commit RUL-20261207-live-models-consult.md (Jan 18 four-part file) to verify no conflict with the futility-only rule | whoever holds the VM file; overlaps item A1 | Owed |
| Decide Part B questions B1 to B5, then lock the addendum | parent / Luc | Owed |
| Commit nhl-sog-v2-refinement-2 off-git artifacts (PREREG.md, model_params.json, code/) | A1 item / Luc | Owed |

## What I did not check

I did not verify any ruling number against its off-git source (PREREG.md, BUILD-REPORT.md,
OUTCOME-GRADE-2026-12-11.md); the PEEK-LOG's Dec 11 line is registry-attested only. I did
not verify the VM bank code matches git. I did not read scheduler or cron state.
