# Assists + threes probability feed for the tweet drafter

Built Dec 2, 2026, answering Luc's question of 12:14 CT: "Why are we
only looking at rebounds." Cause, verified in code: run_daily.py
thesis-evaluated only rebounds candidates because the rebounds desk
bridge was the only sanctioned-probability source wired in; assists
and threes got tape-only tallies. Their Dec 2 refits (MOD-AST-v2,
MOD-3PM-v2) earned blend eligibility but shipped as batch fit/grade
pipelines with no per-slate scorer. This lane built the scorer and
wired it in.

## What was built

**ast3pm_scorer.py** (new): a per-slate probability row-builder for
assists and threes. It is the refits' own machinery made forward:

- Stage-1 priors: the population priors, shrinkage constants, and
  minutes prior are recomputed from the DUCK-02 fit window
  (game_date < 2024-10-01) with stage 1's exact formulas (they are
  saved nowhere else), then each player's state is seeded from
  ENGINE-01's priors_v2_final (the engine state after the last
  2025-26 archive game) and rolled game by game over the player's
  2026-27 box-master games, with stage 1's gap process noise applied
  to the slate date. New players start from the population prior,
  which is stage 1's own cold-start behavior.
- Identity bridge: the box master keys players by UUID, DUCK-02 by
  NBA person_id, with zero overlap. The bridge matches a box player
  to a person_id by surname + 2025-26 team, disambiguating
  same-surname teammates by their 2025-26 stat profile (minutes,
  assist rate, three rate). On tonight's data: 526 matched, 4 by
  unique surname, 5 disambiguated, 25 ambiguous, 42 with no
  prior-season counterpart. Ambiguous and unmatched players are
  seeded from the population prior and counted in the metadata,
  never silently dropped.
- T1 (team totals): the walk-forward is reimplemented as a
  continuable state; its second-stage constants are refit on the
  fit window with stage 2's exact formulas (they are not saved
  anywhere), team states are rolled through 2026-27 team games
  derived from the box master, and tonight's home/away comes from
  the desk injury bank's matchup column. 2026-27 possessions use
  the box formula FGA + 0.44*FTA - OREB + TOV because the archive's
  stint-summed possessions end with the 2025-26 universe; the
  formula's error against the archive's stint possessions is 2.09%
  mean relative (validation check 5).
- T2 (minutes mixture): stage 3's prediction math and fitted
  constants from t2_metrics.json. Role comes from the pre-game
  started-share EWM seeded from DUCK-02 history and continued over
  box starter flags. The normalization core is the set of players
  who played in the team's most recent banked game: the archive
  roster for a game is exactly the players who played it (10.7 rows
  per team-game, priors minutes summing to about 240), and a
  season-union roster (22 for Denver tonight) crushes the rotation
  through the regime normalization (Jokic's expected minutes read
  23.1 under a union roster vs 33.6 under the last-game core). The
  last-game core was measured against wider unions on 2025-26
  archive games and is the most faithful (mean absolute
  mixture-minutes error 2.15 vs 3.54 for a last-three union;
  validation check 6). Fringe and returning players are scored with
  the core's scale factors but do not enter the sums.
- Probabilities: the refits' exact core math (copied from
  build_refits.py): per-player effective alpha, the NegBin survival
  over the minutes mixture by 9-point Gauss-Hermite, the hinge
  calibration, and the assists early-season anchor (k_a = 5, adopted
  by the refit's ablation; tonight is day 43 of the season, inside
  the 45-day window, so the anchor applies). The under is the
  complement of the calibrated over minus the raw push mass, the
  refits' own convention.
- Freshness honesty: the scorer raises SlateNotScorable when the
  slate is more than 5 days past the box master's last banked date,
  and the metadata states features_through and the gap on every run.
  Tonight: features through 2026-11-28, gap 4 days, inside
  tolerance, disclosed in the samples file and the run log.
- Injury exclusions: players the desk's newest banked official
  report lists Out for tonight are not scored (43 player-games
  tonight); Doubtful players are scored but dropped from the
  normalization core.

**validate_ast3pm_scorer.py** (new): 8/8 checks pass.

1. Core math reproduces the refits' holdout grades exactly (max
   difference 0 on raw probabilities, 1.7e-16 calibrated, n=59,966).
2. The priors update chain reproduces ENGINE-01's snapshot states
   (7,179 consecutive-game chains, max difference 2.8e-14).
3. T1 constants match t1_metrics.json exactly; the rebuilt T1 table
   matches t1_game_priors.parquet to 3.2e-14.
4. T2 reconstruction on 40 archive games matches
   t2_minutes_mixture.parquet to 1.4e-14.
5. Possession formula vs archive stint possessions: 2.09% mean
   relative error.
6. Roster-rule effect (above): 2.15 minutes mean absolute error.
7. (Checks 1-4 are the byte-for-byte proofs that the forward scorer
   is the graded machinery, not a re-implementation of its spirit.)

**Bank + wiring (run_daily.py)**: each run now scores the slate
first and banks the per-player count distributions to
distribution_bank/<slate>.json in rung_pricing's schema (NegBin
mixture nodes from the scorer's own expansion, the family's fitted
hinge calibration, complement-under per the refit convention). The
bank round-trip was verified against the scorer's direct
probabilities: max difference 8.3e-08 over 1,176 side probabilities
including integer lines. Assists and threes main lines then run the
same full pipeline as rebounds (thesis evaluation on banked
evidence, build_draft, self-check), priced by rung_pricing.price_rung
as the sanctioned blend; their alt-line rungs flow through the rung
pass that was already built. Points stays banned and tape-tallied
only. If the scorer fails or the slate is beyond its freshness
tolerance, it banks nothing and every assists/threes candidate stops
at no_sanctioned_probability, with the error recorded in the run log
and the samples file. No tape-derived or market-implied number is
ever substituted.

Two wiring details worth naming:

- Blend weight for threes. The refit's fitted optimum is c* = 0.26,
  and drafter.BLEND_EARNED records 0.26, but the sanctioned band in
  drafter.BLEND_BAND and in both Dec 2 build reports is [0.15,
  0.25], and check_eligibility kills any blend outside it. The feed
  consumes threes at the band edge, w = 0.25 (assists at its earned
  0.21). The eligibility gate was NOT widened: that is a gate
  decision above this lane, flagged here for Luc.
- Name resolution. The tape's name forms are diacritic-folded
  ("luka doncic") where the box master carries accented forms, so an
  exact lookup left stars unevaluable. The assists/threes loops now
  resolve through a fold-aware map that is used only when a folded
  key maps to exactly one box name. Rebounds resolution is
  untouched; it has the same miss (this morning's 31 unevaluable
  rebounds candidates) and fixing it is a separate call.

Runtime work the wiring required (all inside run_daily.py, all
restored after each run, all exact-key or proven-equivalent): the
unmodified runner could not finish a three-family slate (killed at
27 minutes). Profiling showed every game-log read streams the 70 MB
box master (3-5 s each, hundreds per run) and every injury_context
call re-reads about 150 banked report files. run() now memoizes
both log loaders and injury_context on exact keys, caches the
newest-report lookup per directory, and serves evidence._player_rows
from one in-memory read of the same columns (verified row-identical
to the streaming original on sampled players including accented
names and empty results). A full dry run now completes in about 33
minutes on this VM, most of it the pre-existing tape scan and the
rung passes. The daily cron's window absorbs this; a faster runner
would need the evidence layer itself reworked, which is above this
lane.

## Was a live scorer honestly possible from banked data?

Yes, with one disclosed limitation. Every fitted artifact the
refits produced is consumable forward, and every stage the refits
borrowed from ENGINE-01 reproduces exactly under the scorer's
continuation (validation checks 1-4). The limitation is freshness:
the current season exists only in the box master, banked through
2026-11-28, so tonight's probabilities rest on features 4 days old.
That is inside the stated 5-day tolerance and is disclosed in the
samples file, the run log, and this report; the first slate more
than 5 days past the banked coverage will evaluate both families to
no_sanctioned_probability until the box master is banked forward.
A second caveat from the data: the box master's dates run one day
behind the archive for about 76% of games (the standing DUCK-02
warning). The scorer never joins box rows to archive games by date;
it consumes each source in its own date convention, the same
convention the drafter's evidence path already uses.

## Dry run, 2026-12-02 slate (nothing posted)

Baseline from this morning's runs: 160-209 rebounds candidate sides
evaluated (tape batch dependent), assists and threes tallied only,
0 drafts.

This run (dry run, run_log entry 2026-12-02T20:26:26Z):

- Candidates thesis-evaluated: 597 total. Rebounds 206, assists
  202, threes 189.
- Assists gate outcomes (202): completed the pipeline 4,
  no_measured_thesis 101, selfcheck_failed 23, blend_gate 26,
  no_sanctioned_probability 44, no_live_price 4.
- Threes gate outcomes (189): completed 3, no_measured_thesis 86,
  selfcheck_failed 33, blend_gate 23, no_sanctioned_probability 40,
  no_live_price 4.
- Alt-line rungs evaluated: assists 993, threes 655 (rebounds 1,944,
  all stopping at no_sanctioned_probability; no rebounds
  distribution is banked). Rung drafts completed 3, kept 3 after the
  cap.
- Drafts that would post: 10 (7 main-line, 3 rung), all assists and
  threes, each stating its blend. Drafts posted: 0 (dry run).
- Feed metadata: 365 player-games scored after injury exclusions,
  282 players banked per family, features through 2026-11-28.

The selfcheck_failed counts deserve one sentence: every one is the
self-checker's unsourced-number rule firing on figures the
drafter's own anatomy renderer printed (season totals it cannot
trace back to the evidence record). The gate withheld those drafts,
which is its job; whether the anatomy or the checker should change
is a drafter-side question for the parent, not a feed defect. The
feed's numbers in completed drafts all trace: each completed draft's
blend arithmetic re-verifies in the self-check (its check 7).

Regression checks: test_post_queue.py 5/5 pass; run_samples.py
drafter self-check demos pass (Self-check: PASS on its drafts);
validate_ast3pm_scorer.py 8/8 pass.

## Files

- ast3pm_scorer.py (new): the per-slate scorer.
- validate_ast3pm_scorer.py (new): its validation suite.
- run_daily.py (modified): feed build + bank write, assists/threes
  main-line pipeline, fold-aware name resolution for the two
  families, per-family render sections and run-log fields, per-run
  memoization/materialization for runtime.
- distribution_bank/2026-12-02.json (runtime output, regenerated
  each run; not code).
