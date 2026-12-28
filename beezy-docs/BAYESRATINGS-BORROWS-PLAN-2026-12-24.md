# BayesRatings borrows — committed plan (Dec 24, 2026)

Luc's direction, Dec 24, 2026: "Let's commit the borrow changes."

Source of truth: the comb report at `~/workspace/research_notes/bayesratings-comb/REPORT.md`
(INVENTORY.md beside it). Five graded borrows, priority order 1 to 5, Borrow 5
folded into Borrow 1's test as a variant row. Every borrow is a reimplementation
from the design only. The source repo is AGPL-3.0: no code is copied, adapted,
or cloned into our tree, and the repo owner is not contacted.

Registry rows assigned Dec 24, 2026 (verified free against WORKSTREAMS.md at
the moment of writing):

| Borrow | Registry ID | Kind | Neon pass owed |
|---|---|---|---|
| 1 (+5) | NHL-16 goalie-quality-covariate | model change, settling test queued | YES (model change) |
| 2 | RES-55 change-grading-discipline | process standard, briefed | no (process; its pilot grades carry their own rows) |
| 3 | MOD-68 nba-pace-efficiency-totals | model change, settling test queued | YES (model change; MOD row, framework checker applies) |
| 4 | OPS-224 forecast-lock-provenance | integrity pattern, briefed | no (integrity pattern, not a model change) |

Framework gate for these lanes as they complete: comb (this source report,
done), Neon ruling where the lane is a model change (NHL-16 and MOD-68 owe
one before any kept change ships; the settling tests below may run first,
the ruling is owed before adoption), build/grade report, registry row (done
at registration). Nothing in this plan touches a live lane, places money, or
changes OPS-223.

Compute route for both settling tests: the GCS desktop runner queue
(`gs://concrete-crow-445205-m4-mlb-data/desktop-runner/`), resume-safe
packages with manifests, per Luc's Dec 18 rule (all compute on desktop; the
VM orchestrates and verifies only). The desktop is unattended until Dec 29,
so both packages checkpoint per refit week and are verifiable on landing
without anyone at the machine.

---

## Borrow 1 (+5) — NHL-16: starter quality inside the rating fit

### Design as we reimplement it

Their construction (comb REPORT §4 item 1, INVENTORY step-2 doc): a
goalie-quality covariate inside a time-decayed Bradley-Terry team fit.

- Quality per goalie, from earlier games only: decayed save percentage with a
  365-day half-life, shrunk toward the league rate with a 1,500-shot prior
  weight.
- Team-relative: subtract the team's own decayed average starter quality
  (60-day half-life), so the covariate prices the starter against his own
  team's usual starter, not against the league.
- The game covariate is (home starter quality − away starter quality) after
  the team-relative adjustment, entering the fit as ONE covariate with ONE
  estimated coefficient. No post-hoc shift.
- Fit: penalized Bradley-Terry logit (win/loss), time-decay weights with a
  180-day half-life, home-advantage coefficient, ridge penalty set to the
  equivalent of their tightened NHL rating prior (σ = 0.5). Weekly refit on a
  Tuesday anchor; training strictly before the forecast day; regular season
  only.

### Completions I added where the comb's spec was incomplete (marked)

- [ADDED] No estate NHL team rating fit exists to add the covariate to (our
  NHL stack is prop models; the only Bradley-Terry code on disk is in an
  unrelated cloned repo). The package therefore builds the reference fit
  itself, in the two arms the test needs (with / without the covariate). The
  paired comparison is internal to the one fit, so the test's logic is
  unchanged; the added scope is the baseline fit's construction.
- [ADDED] Fit engine: penalized maximum likelihood (Newton) with a Laplace
  posterior approximation, not Stan/HMC. This is what makes Borrow 5's
  variant (below) well-defined without a sampler.
- [ADDED] Starter identity: the recorded starter in
  `goalie_boxscores_master.csv` (verified: exactly 2 starters per game, no
  missing shots_against). This is the as-played starter; pregame confirmation
  timing is NHL-14/NHL-15's problem, and the same as-known-starter caveat the
  comb flagged in the source repo's own ridge numbers applies here. Stated in
  the package prereg so the grade carries the caveat.
- [ADDED] Evaluation window: season_year 2023, 2024, 2025 plus the banked
  part of 2026 (masters end Dec 22, 2026), training on all earlier banked
  games under the decay weights. Expected n ≈ 5,177 games (their NHL table
  graded 4,550). Shootout games score by final result; OT/SO handling is
  identical in both arms.

### Settling test (comb-specified bar)

Walk-forward, paired Δ log loss (with covariate − without) on identical
games, 95% interval from a day-clustered bootstrap (2,000 resamples, fixed
seed). **Bar: the interval must exclude zero (entirely below zero) for the
covariate to be kept** — the same bar the author used (his NHL goalie
covariate: Δ −0.0010 [−0.0018, −0.0002]). Calibration slope reported per arm
per season. A null result is published in the same table (Borrow 2 discipline,
applied to this lane's own grade).

### Borrow 5, folded in as a variant row

Same fit with the covariate, probability computed as the posterior mean of
inv_logit over draws from the Laplace posterior approximation (400 draws,
fixed seed) instead of the plug-in at the MAP. Its own paired Δ log loss row
in the same table, same bar. Not a standalone lane.

### Data

Banked, verified Dec 24, 2026: `res07-work/data/nhlroot/NHL/games_master.csv`
(10,470 games, 2019-09-15 to 2026-12-22, game_type 2 regular season 9,110),
`goalie_boxscores_master.csv` (41,872 goalie-games; starter flag, shots
against, saves, ES/PP/SH splits), `team_boxscores_master.csv`. ~8 MB total.
No new capture needed.

### Package

`~/workspace/beezy/nhl-16-goalie-quality-covariate/` (PREREG.md, code/,
manifest.json). Desktop job id `nhl16-goalie-covariate-test`. Inputs staged
at `gs://concrete-crow-445205-m4-mlb-data/desktop-runner/inputs/nhl-16/`.
Results land at `desktop-runner/results/nhl16-goalie-covariate-test.json`,
artifacts at `desktop-runner/outputs/nhl16-goalie-covariate-test/`
(per-game paired log-loss rows + the grade table). Checkpoints per refit
week under the outputs prefix; a rerun skips completed weeks.

---

## Borrow 2 — RES-55: the change-grading discipline as our standard

### Design

Adopt their decisions-log pattern as the required shape for a kept model
change in any MOD family and in the hillclimb program:

1. One variant at a time against the current shipped settings.
2. Paired Δ log loss (or the family's primary proper score) on identical
   games, with a day-clustered bootstrap 95% interval, fixed seed, resample
   count stated.
3. Null results published in the same table as kept changes. A change whose
   interval includes zero is not kept, and the table says so.
4. Kept settings locked by a test: a settings-lock test in the family's code
   that fails if the shipped configuration drifts from the graded one.
5. The grade artifact is named and cited in the registry row before the
   change is reported as kept.

### Settling test (comb-specified)

Process, not statistical: the next three kept model changes in any family
each ship with the paired-interval table and the settings lock, or they do
not ship.

### First concrete application

Pilot application: the NHL-16 and MOD-68 grades in this very plan are
specified in the template's shape (paired Δ, day-clustered intervals, nulls
published, bars stated in advance in their PREREGs). The standing rule then
binds the next kept MOD change after those two grades land. The brief for
the template artifact (a one-page standard + a settings-lock test pattern)
lives in this plan; the build is under an hour of writing and is dispatched
as a small lane when the first pilot grade lands, so the standard is written
against a real grade, not in the abstract.

### Data / compute

None. No desktop package.

---

## Borrow 3 — MOD-68: regulation/OT pace-efficiency NBA totals

### Design as we reimplement it

Their NBA totals construction (comb REPORT §4 item 3): the total is built
from possessions and efficiency, not from a points regression.

- Regulation only: each team's expected regulation points = expected game
  possessions × expected points per possession, where pace state and
  offensive/defensive efficiency state are decayed team states built from
  earlier games only, combined as (own off-eff + opp def-eff − league eff)
  in the usual way; possession and efficiency terms fit as ridges on
  regulation scores (their shape).
- Overtime lift from the predicted margin distribution: the tie mass at the
  end of regulation under the game's margin mean/sigma gives P(OT), and the
  lift is P(OT) × the fit-window mean OT total increment — a function of the
  margin distribution, not a flat bump.

### Completions I added where the comb's spec was incomplete (marked)

- [ADDED] Comparator pinned: "our current totals path" = ENGINE-01 T1's
  total mean, the single-Normal OT-inclusive construction. MOD-39's
  regulation-core + OT-mixture candidate was graded REVERT_TO_REFINEMENT
  (Dec 4, 2026, its decision.tsv row 1), so the T1 construction is still
  the path of record and its per-game prediction is banked in MOD-39's
  grading frame (total_mean) — no comparator refit. Only the totals
  construction differs between arms.
- [ADDED] Refit cadence: weekly (Tuesday anchor), matching their shipped
  evaluator's weekly mode and Borrow 1's harness. Their evaluator allows
  daily; weekly is the conservative choice and is stated in the prereg.
- [ADDED] Vault fence: MOD-39's sealed vault games
  (`nba-game-lines-ot-mixture/outputs/vault_game_ids.json`, 25% lock) are
  excluded from this test's evaluation set. Re-grading on the vault would
  break MOD-39's seal; the test runs on the non-vault archive only.
- [ADDED] Evaluation window: the MOD-39 archive seasons 2022-23..2025-26
  (possessions bank coverage), non-vault games, expected n ≈ 3,700.

### Settling test (comb-specified bar)

Walk-forward on our NBA bank, paired MAE and RMSE (variant − current path)
on identical games with day-clustered bootstrap 95% intervals, reported by
season and pooled — exactly their eval shape (their result: pooled MAE
Δ −0.070 [−0.132, −0.007], RMSE better in all four seasons). **Bar: pooled
paired ΔMAE interval entirely below zero AND ΔRMSE not worse (interval not
entirely above zero) in any single season** for the variant to earn a
hillclimb step proposal against MOD-39. Otherwise the null is published in
the same table. Adoption, if the bar is met, is a separate step under
Borrow 2's discipline and MOD-68's owed Neon pass.

### Data

Banked, verified Dec 24, 2026: ENGINE-01 trunk tables
(`engine-build/tables/team_game.parquet` — per-team-game pts, poss, opp_pts;
`t1_game_priors.parquet` — pace_g, pts_pred, margin_mean, p_ot), the
possessions bank (`live-sniper-signals/nba/data/possessions/`, seasons
2022-23..2025-26, regulation scores reconstructed from first period-≥5
possession), and MOD-39's grading frame + vault lock. ~26 MB total. No new
capture needed.

### Package

`~/workspace/beezy/mod-68-nba-pace-efficiency-totals/` (PREREG.md, code/,
manifest.json). Desktop job id `mod68-pace-totals-test`. Inputs staged at
`gs://concrete-crow-445205-m4-mlb-data/desktop-runner/inputs/mod-68/`.
Results at `desktop-runner/results/mod68-pace-totals-test.json`, artifacts
at `desktop-runner/outputs/mod68-pace-totals-test/` (per-game paired
absolute/squared error rows + the grade table). Checkpoints per refit week.

---

## Borrow 4 — OPS-224: forecast-lock provenance

### Design

Their `forecast_locks` + `backfilled` pattern, reimplemented for our card
and snapshot surfaces:

- When a forecast is issued (card printed, snapshot served), a lock row is
  written at issue time to an append-only locks store: keyed by (surface,
  forecast identity, game, issued-at), insert-or-ignore, never updated or
  rewritten.
- Any forecast row created after the event it forecasts (rebuilt history,
  backfilled banks, reprinted cards) carries `backfilled = 1` and its true
  creation time. Live rows carry `backfilled = 0`. No third state.

### Settling test (comb-specified)

An audit query on any lane's bank returns zero unflagged rows whose creation
time postdates the event they forecast. The audit is a standing query, run
against the first surface below before the lane is called done.

### First concrete application

First surface: the NHL SOG book channel card (`sog-book-channel/code/
run_card.py`), the surface where rebuilt state has bitten us most recently
(the Dec 22–24 card failures and reprints). The card job writes a lock row
per printed card row at print time; the Dec 23/24 backfilled cards are
recorded as backfilled. Second surface, named now, built later: the OPS-29
NBA pregrade bank. The implementation brief is this section; the build is a
small lane (card-job hook + locks store + audit query), dispatched
separately so it does not ride on the modeling packages.

### Data / compute

None new. No desktop package.

---

## Sequence

1. Dec 24, 2026: this plan, the four registry rows, and the two desktop
   packages (NHL-16, MOD-68) built, smoke-tested on small slices on the VM
   (verification only), and submitted to the desktop queue.
2. When the desktop claims and lands them (desktop unattended until Dec 29;
   packages are resume-safe and self-checkpointing): verify results on
   landing against each package's manifest (inputs vintage, n, the grade
   table), then write the grade reports and update the registry rows.
3. NHL-16 and MOD-68 each owe a Neon ruling before any kept change ships;
   the rulings are requested against the landed grades, not manufactured in
   this lane.
4. RES-55's template artifact and OPS-224's card-surface build dispatch as
   small lanes against the first landed pilot grade (RES-55) and
   independently (OPS-224), each with its own report and registry update.
