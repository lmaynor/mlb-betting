# Bayesratings method transfer: ideas, Neon ruling, arbitration

Nov 27, 2026. Luc's ask: apply bayesratings' methods elsewhere, integrate where
it helps, bring ideas and ask Neon. Candidates A-F are Iggy's, drafted from the
executed evaluation (bayesratings-eval-2026-11-27.md). Neon ruling verbatim:
argon-rulings/RUL-20261127c-neon-bayesratings-transfer-verbatim.md. Registered
as OPS-20 in WORKSTREAMS.md, proposed, awaiting Luc's go.

## The ranking (Neon, arbitrated)

1. **D, per-row audit decomposition: build first. Iggy concurs, strongest item
   in the package.** Every served prediction row banks its own components,
   emitted inside the serving function after the final transform, extended
   with code SHA, feature-schema hash, and post-processing version. This is
   the direct fix for the class of failure that cost us in November: the NHL
   saves post-processing transform silently broke parity with the graded track
   record (+0.06-0.07) and was caught late. With decomposition rows, that
   break is a query, not an investigation. Neon's one warning is the design:
   logging intended weights from config recreates the bug; the row must be
   written by the code path that produced the number.
2. **B, banked walk-forward tables: build second. Iggy concurs, with all four
   of Neon's guards treated as part of the item, not options.** Content-
   addressed immutable partitions keyed by family, code SHA, and schema hash;
   a hard point-in-time assertion (feature cutoff before event start) at write
   time; a nightly 50-row canary that pushes historical inputs through the
   live serving path and fails the pipeline on any drift beyond 1e-6; lean
   parquet storage with audit payloads in a sidecar. This converts every
   future gate read in the MOD program from a re-derivation into a lookup,
   which is Luc's precompute-at-ingestion principle applied to evidence.
3. **C, structural odds-quarantine: build third. Iggy concurs.** A small CI
   check (import/AST lint plus table-name rules) so any module designated
   market-free fails the build if it touches odds data. Neon is right that it
   is necessary, not sufficient: it cannot catch indirect leakage, like a
   lineup feed that infers starters from line movement. We adopt it as a floor,
   not a guarantee.
4. **A, bayesratings itself as the witness feed: run passively, low priority.
   Iggy concurs with the demotion in urgency, and with every term.** Neon
   reframes the testbed: NFL needs a full season (200+ games) to prove
   incremental value, but NBA and NHL reach 350-400 games in six to eight
   weeks, so the promotion decision can land mid-January instead of next
   autumn. Grading must be timestamp-matched (witness and consensus snapshotted
   at the same moment before lock), the promotion test is whether blending a
   small witness weight into consensus significantly reduces out-of-sample log
   loss, plus accuracy on the subset where they disagree by 5 points or more,
   plus a feed-error catch rate. If it ever passes: flag-only or a small shrink
   capped at 5-10 percent weight, or use large disagreements to widen/size-cap
   rather than move fair value. Never a veto. One arbitration note: Neon's
   aside that sharp closing lines grade 0.58-0.60 log loss is optimistic
   against published figures (roughly 0.61-0.63 for NFL moneylines); the
   witness being below market grade was already priced into the proposal and
   does not change any verdict.
5. **F, half-life weighting: targeted only. Iggy concurs.** Slow team-level
   features (pace, defensive efficiency) yes; volatile player-role features
   no; never tune the half-life on the window being graded.
6. **E, frozen base plus additive ridge context layer: KILLED for props. Iggy
   accepts the kill; this was the weakest candidate.** It works for game lines
   because team strength plus a QB delta is near-additive in log-odds. Player
   props are multiplicative (minutes times usage), context changes move the
   shape and tails of the distribution rather than just the mean, and role
   discontinuities are exactly what heavy shrinkage lags on. The pattern stays
   available only if we ever build game-line models in-house.

## Four bonus steals from the consult

- Blend structurally different model families for fringe props (a hierarchical
  empirical-Bayes model that shrinks small samples toward positional priors,
  plus a GBDT for interactions), instead of ensembling two similar trees.
- Aggregate source tags as feed telemetry: accuracy and latency by input
  source tells us which cheap feeds systematically lag the books on scratches
  and lineups, which is maker-relevant information we currently throw away.
- A compute budget as a design constraint on backtests: if a full
  re-evaluation takes seconds, nobody is tempted to re-derive grading per
  study. This is B's cultural half.
- Per-slice stability bands in gate reads: an aggregate edge that comes from
  one lucky three-week stretch should fail the gate. Cheap to add wherever
  gates already read.

## Recommended sequence (Iggy)

D and C are small and ride along with normal repo work. B is the one medium
build; it pays for itself at the December gate reads. A costs a daily
two-minute run and a snapshot join; start it passively now so the NBA/NHL
window is banked by mid-January, with no gate weight and no operational
dependence until the promotion test says otherwise. F opportunistically, per
family, inside existing model work. None of this displaces the live lanes:
the fill test's acceptance measurement, the Nov 29 ladder start, or the
Dec 1 AUT-01 scoring.

## Lane 3 (A) witness feed — LANDED Nov 27, 2026 (passive mode)

**Per-league pipelines (all three live in the clone).**
- NBA: backfill 74 dates, 281 games, 270 summaries, 0 errors; extract 540
  team boxes ok. Injury layer obtained from the free official source: the
  nbainj prelog pass pulled the NBA injury-report PDF (117 rows, 84 matched)
  plus probable lineups (110 matched, 22 teams). Daily fit: 30 teams, 270
  games, ridge B n=270 / C n=254, Elo weight 0.5, 11 forecasts on the first
  fit. Two ESPN pseudo-teams (ids 95, 96, exhibition squads) carry no ratings;
  four Dec 3-4 NBA Cup rows bank as TBD@TBD placeholders from ESPN's feed.
- NHL: backfill 74 dates, 414 games, 399 summaries, 0 errors; extract 798
  team boxes ok. Goalie/line layer obtained free from Daily Faceoff: the
  nhl-slate pass banked 30 goalie states (14 confirmed starters) and 1,321
  line rows across 32 teams. Daily fit: 32 teams, 399 games, ridge B n=399 /
  C n=378, starters applied 30/30, players 128/128 sides, 15 forecasts on the
  first fit.
- NFL: already live from the evaluation; included in the same runner.

**Runner.** `~/workspace/beezy/witness-feed/run_witness.py` (with
`grade_smoke.py` beside it; banked table `witness.db`, tables `witness_runs`
and `witness_rows`). Each run executes `bayesratings daily --leagues
nfl,nba,nhl` in the clone as a separate process, reads the freshest
`upcoming_forecasts` per league (supplemented from `forecast_snapshots` for
same-day games the fit prunes from upcoming_forecasts — caught live when
today's NFL game vanished from the upcoming table while its frozen pre-game
forecast survived in snapshots), snapshots Kalshi mids for
KXNFLGAME/KXNBAGAME/KXNHLGAME at the same run through the combined repo's
production READ-ONLY client (key id from Secret Manager, never printed; pem
from the fill-test secrets dir), and appends one row per game carrying run
timestamp, league, game date, start time, teams, witness home win
probability, margin (home spread), total, model_version, per-league model
path (team / ridge_b / ridge_c), the Kalshi event/market tickers, yes
bid/ask, the mid, and a match status. Unmatched games bank with a null mid
and a reason (`no_kalshi_market`, `matched_no_two_sided_book`,
`ambiguous_match`). Abbreviation aliases are explicit (ESPN WSH -> Kalshi
WAS; ESPN stores Utah as UTAH -> Kalshi UTA — the first run missed every Utah
game until this was added; GS -> GSW, NO -> NOP, NY -> NYK, SA -> SAS,
NJ -> NJD, SJ -> SJS, TB -> TBL, and friends).

**Verified end-to-end cycle (Nov 27, 2026, run 20261127T180619Z, ~6.4 min
wall).** 150 rows banked in the final run (273 across the two runs today):
NFL 27 forecasts, 26 with Kalshi mids; NBA 59, 36 matched (the unmatched are
Dec 1-4 games Kalshi has not listed yet); NHL 64, 60 matched. Spot rows:
today's NFL game banked pre-game at witness 0.3805 vs Kalshi mid 0.315;
tonight's NBA slate banked with mids (e.g. MIL@DET witness 0.7578 vs 0.785).
Grading smoke check (`grade_smoke.py`): the live join from witness rows to
the package's games table on espn_event_id executes for all 273 rows; zero
are final yet (earliest slate is tonight), stated plainly. The identical
grading math was proven on finished games from data the package already
holds (walk-forward artifact joined to nflverse finals): KC@PHI 2025-02-09
chance 0.604, log loss 0.5036; WAS@PHI 2025-01-26 chance 0.684, log loss
0.3796; BUF@KC 2025-01-26 chance 0.509, log loss 0.6757. The first live
witness rows become gradeable after tonight's games and the next refresh.

**Cron spec for Iggy (not created by this lane).**
- Command: `/home/hatch/workspace/mod04d-fix/ci-venv/bin/python /home/hatch/workspace/beezy/witness-feed/run_witness.py`
- Working directory: `/home/hatch/workspace/beezy/witness-feed`
- Schedule: daily at 9:00 AM America/Chicago (pre-slate; the package's own
  04:30 Chicago fit also works, but 9:00 AM catches the morning injury/goalie
  state while staying hours ahead of first tip).
- Expected duration: ~5-7 minutes (three Stan/Elo fits plus market snapshot).
- Failure signature to alert on: nonzero exit, or the string
  `WITNESS_RUN_FAILED` in stderr, or a run whose summary shows 0 forecasts
  for any league. A single league's `no_kalshi_market` rows are normal, not
  a failure.
- Optional but recommended companion passes before the run, from the clone's
  own wrappers (they refresh the player-layer inputs the daily fit reads):
  `FORCE=1 scripts/run_prelog.sh nbainj -` and `FORCE=1 scripts/run_prelog.sh
  nhl-slate -` in `/home/hatch/workspace/bayesratings-models`. Without them
  the feed still runs on the team path plus whatever state is already banked.

**AGPL hygiene.** The runner imports no bayesratings code and copies none.
It invokes the package's CLI as a separate process and reads its output
SQLite database read-only; the only beezy code it imports is our own Kalshi
client from the combined worktree. The witness numbers are consumed as an
external data feed, exactly the standalone pattern the evaluation cleared.
Zero gate weight: the banked table is forward-window evidence only, per
RUL-20261127c Q2 (NBA/NHL testbed 350-400 graded games before any promotion
test; timestamp-matched mids are banked in the same rows).

**Blockers / notes.** None blocking. Known quirks: the clone's shell
wrappers print a harmless `.env: line 3: Beezy: command not found` when
sourcing the .env (the user-agent value contains spaces); the Python passes
read .env themselves and fetched with 0 errors throughout. NBA Cup TBD
placeholder rows will resolve to real teams in ESPN's feed as the knockout
round is set; they bank with null Kalshi matches until then.

---

## Lane 1 (D+C) build — Nov 27, 2026

Branch `feat/ops20-audit-quarantine` off ce51c7d, worktree
~/workspace/mlb-betting-ops20. Local only, no push, no PR.
Commits: b7d818b (D), db8ecdb (C). Full repo suite in the CI venv:
**5,701 passed, 2 skipped, 0 failed** (ce51c7d baseline 5,691 + exactly the
10 new tests; the run took 25 min under CPU contention with a sibling lane).

### (D) Per-row audit decomposition — BUILT

New sidecar module `ev/serve_audit.py`; the predictions files and board rows
are untouched, and emission is fail-soft (never raises; failures counted).

- Emission point: `ev.daily_projections.make_row`, the one shared serving
  function for NBA/NHL/NFL prop rows, builds the record from its own locals
  after the final transform and after `pick_tier`. The blend decomposition is
  filled inside `blend_p_over` itself via an opt-in `audit` dict, after the
  pre-blend isotonic calibration and after the BLEND_MAX_SHIFT clamp, so the
  record carries the numbers that produced the return value, not config
  intentions. Callers that do not pass the dict get byte-identical behavior.
- Each record (keyed by `prediction_id`, a hash of sport/stat/player/game/
  line/commence date) carries: final served probability (full precision plus
  the stamped rounding and which row field it is), the base model probability
  before blending, the full blend decomposition (raw model input, calibrated
  model probability + was_calibrated flag, market probability, resolved
  a/b/c weights actually applied, pre-clamp value, clamp state and bounds),
  an adjustments list (env multiplier on mu; pre-blend calibration delta;
  blend clamp delta; saves hardening recorded as a NON-served post stamp
  with its delta; concave shrink on blend EV), mu_raw / calib_mult / mu,
  engine id, trained version, event/player/market identifiers, serve
  timestamp, code_git_sha, feature_schema_hash (fingerprint of sport, stat,
  family, engine, trained version, stat params), and postproc_version
  (`daily-projections-postproc-v1`, bumped when post-processing changes).
- Sink: in-process deque (drain/write_records helpers) plus JSONL append when
  EV_SERVE_AUDIT_PATH is set. No production job sets that variable yet, so
  records currently accumulate in the serving process's memory only; wiring a
  persistent path into the board job is a follow-up call, not part of this
  lane.
- Coverage: complete for every row that flows through make_row, which
  includes the NHL trained-models path (trained_v1 rows via project_nhl) and
  the shared blend path it uses, plus NBA hierarchical and NFL rows for free.
  NOT covered: nhl.props.serve_trained's own payload file (mu/alpha means,
  not probabilities; the board-side probability is what make_row audits),
  MLB runners under mlb/runners (separate serving paths, untouched), and any
  consumer that calls blend_p_over without make_row (the audit kwarg is
  opt-in; nfl/mod04e/shadow.py does not pass it and stays unaudited).
- Tests (tests/test_serve_audit.py, 5 passed): parity (audit final equals
  the served row's stamped blend exactly; model probability equals the raw
  trained NegBin price at full precision; trained saves weight recorded as
  c = 0.35); post-transform (a registered pre-blend calibrator shifting the
  model prob +0.05 changes the served blend, and the record shows the
  calibrated input, the delta, and the moved final); decomposition
  (reconstruct_blend from the recorded components reproduces the final to
  1e-12; mu == mu_raw x mult); hierarchical-path emission (c = 0.15 board
  weight); opt-in kwarg behavior unchanged for existing callers.
- Negative demonstration: a scratch mutation that filled the audit's
  calibrated field with the pre-transform raw input made exactly the
  post-transform test fail (1 failed, 4 passed); the shipped tree was then
  restored and re-verified (the mutation exercise also wiped the uncommitted
  edits once via git checkout; all edits were re-applied and committed
  before the (C) work began).

### (C) Odds-quarantine — BUILT

tests/test_odds_quarantine.py, 5 passed, CI-runnable with the repo suite.
AST import scan (segments + compound-name substrings, ImportFrom aliases and
relative imports resolved) plus a non-docstring string scan for market
table/file/book references. Docstrings are excluded deliberately: designated
modules declare their market-freedom in prose, and prose about the contract
is not a data reference. The module docstring records the known limit
(indirect leakage is out of reach) per the ruling.

Designated (14, each with its contract stated in the test): nhl.xg.aggregate,
nhl.xg.features, nhl.xg.model, nhl.xg.data, nhl.xg.build,
nhl.props.countmodel, nhl.props.hierarchical, nhl.props.xgfeat,
nhl.props.trained, nhl.props.live_features, nba.props.dist,
nba.props.features, nba.props.team_context, nba.props.hierarchical.

Considered and rejected (also documented in the test module):
ev.daily_projections (market blending is its job); nhl.props.negbin
(re-exports its p_over scalar from mlb.analysis.gen_preds, a general
prediction runner outside the pure-stats contract); mlb.analysis.gen_preds
(caller-supplied storage inputs); nhl.props.saves_hardening (imports
nhl.props.market.blend_regression by design); nhl.props.bp_eval,
nhl.props.eval_serving, nhl.props.study, nhl.props.paper_track (market-joining
evaluation harnesses); nhl.xg.evaluate (imports nhl.props.market);
nfl.props.kneel and nfl.props.residual (import mlb_core.odds);
mlb_core.risk.calibration (calibrators fit against market probabilities).

Mutation evidence (scratch copies in /tmp, shipped tree untouched): adding
`from mlb_core.odds import props_residual` to a copy of nhl/props/xgfeat.py
produced two flagged violations; adding a `game_odds` string to a copy of
nhl/xg/features.py was flagged. The shipped tests also prove the scanner
against synthetic sources, including relative imports and the
contract-docstring allowance.

---

## Lane 2 (B) build — banked walk-forward table, NHL saves pattern-setter (Nov 27, 2026)

**Status: BUILT AND VERIFIED.** Branch `feat/ops20-walkforward-bank` in
worktree ~/workspace/mlb-betting-ops20wf (off ce51c7d, local only, no push).
Commits: 8ecfb22 (module, builder, canary, gate-read, tests) and c17984a
(gate-read expectations corrected to the verified banked population; see the
source-drift finding below). New code: `ev/walkforward_bank.py`,
`scripts/bank_walkforward.py`, `scripts/ops20_canary_parity.py`,
`scripts/ops20_gate_read.py`, `tests/test_walkforward_bank.py` (9 tests).
Serving code untouched (read-only; the canary calls it).

**The bank.** ~/workspace/ops20-wf-bank, one immutable partition
`family=nhl_saves/code=8ecfb2284179d69775887f7b4215664f38d03551/schema=02c961306061330a`
(data.parquet + sidecar.parquet + manifest.json), **410 rows**. Format follows
the repo's established banked format (partitioned parquet, as in the MOD-03
all-rows store), with the partition key extended to Neon's
(family, code_git_sha, feature_schema_hash) form.

**Coverage by era, with provenance (honesty over coverage):**

| Era | Series | Rows in | Banked | Graded | Notes |
| --- | --- | --- | --- | --- | --- |
| Nov 2–25, 2026 (23 settled days) | trained, `paper_track_as_served` | 353 | 353 | 349 (+4 void) | The genuine forward record: last pre-game sighting per settled prop, bundle versions 20261102 (90), 20261108 (113), 20261115 (98), 20261122 (52). Zero converter exclusions, zero PIT exclusions. |
| Nov 2–24, 2026 | board, `all_rows_board_as_served` (MOD-03 backfill, engine empirical_ewm_v2) | 298 | 57 | 46 | 241 rows excluded by the PIT screen (below). 11 banked rows have no paper-track outcome twin and sit ungraded. |
| Oct 2022–Oct 2026 (quarterly-refit study, n=7,350) | — | — | 0 | 0 | **Left out, plainly:** the study's per-row predictions and its quarterly-refit bundles were never banked (Models/nhl_props/ holds only the four Nov 2026 production bundles). Regenerating them would be a new study, not a banked artifact, so the era is absent rather than reconstructed. |
| Nov 26–27, 2026 | trained | — | 0 | 0 | Snapshots exist; settled files do not yet (settle lag). These days enter on the next build. |

The Dec 21 saves promotion read (gate clock from Nov 24: ≥28 days AND n≥400
settled) consumes the trained series: the bank holds 349 graded trained rows
as of Nov 25 and grows with each settle cycle.

**The guards, as implemented:**

- *Immutable content-addressed partitions.* The writer refuses to overwrite
  an existing partition (FileExistsError; unit-tested). A new code or schema
  version banks into a new partition key.
- *PIT assertion at write time.* Every row stores feature_cutoff_ts and
  event_start_ts; `assert_pit` runs on the full record set inside
  `write_partition` and raises on any missing stamp or any
  cutoff >= start (equality rejected; unit-tested). The builder screens
  candidates through the same predicate and counts exclusions in the manifest
  coverage record.
- *The board series is where the assertion earned its keep.* The MOD-03
  backfill's only production-time evidence is the source archive's
  `updated_at`, and the daily archive is written ~01:57–02:57Z, after the
  first puck drops (00:00Z). 241 of 298 board rows fail the screen and were
  excluded rather than backdated; the 57 that pass do so on their own day's
  stamp versus their own commence. Board rows become fully bankable once
  serving stamps per-row production times (lane 1's audit emission, item D).
- *Sidecar audits.* mu/alpha at the last sighting, first-sighting prices and
  odds, snapshot counts, archive stamps, and source references live in
  sidecar.parquet joined by prediction_id; the main table stays lean.
- *Per-row provenance.* series + provenance + source_ref + model_version on
  every row. Nothing was re-priced: every probability is copied from a banked
  as-served record.

**Canary (deliverable 3): PASS, run live Nov 27.** The fixed slice (50
trained rows, deterministic by prediction_id stride) was re-priced through
the serving path's own transform, `round(NegBinDist(mu, alpha).p_over(line),
5)` imported from nhl.props.hierarchical, exactly as
paper_track.snapshot_records applies it: **max abs diff 0.0** at the 1e-6
tolerance. Limitation, stated precisely: the canary covers the
(mu, alpha) → probability transform seam, the seam class that broke silently
in November. It does not re-derive features or re-run the XGBoost bundle,
because historical feature state is not banked; train/serve feature equality
is covered by the repo's existing parity harness
(scripts/nhl_serving_parity.py). Board-series rows are not canaried (their
producer is the daily_projections engine; lane 1's audit emission is the
path to covering them). Runnable nightly as
`scripts/ops20_canary_parity.py --bank <root>` (exit 1 on drift; a tampered
banked probability fails it in the unit tests).

**Gate-read demonstration (deliverable 4): two reproductions from the bank
alone, no source files read.**

1. *The Nov 25 parity set (frozen target):* all **14/14** matched pairs from
   mod01-lined-saves-parity-2026-11-25.json are present in the bank with
   p_model equal to the JSON's raw values exactly and to its paper values
   within the board's rounding; disagreements 0, matching the JSON's
   agreeing count of 14.
2. *The saves calibration read (Nov 2–23 window, last-sighting
   convention):* the bank lookup returns n=317, model log-loss
   0.6942134896225863, market log-loss 0.6918756129499037, blend c
   0.8770846633162442 (t 1.5190224138431987), bias −6.41pp. These match, to
   full float precision on every figure, the repo's own
   paper_track.report_from run on the source files the same day, which
   proves the bank is a faithful copy of the current source population.
   **Source-drift finding:** they do NOT match the Nov 24 memo's figures
   (n=305, LL 0.69551/0.69219, c 0.909, t 1.55, bias −7.1pp), because the
   settled ledger is append-mutable: 12 graded records (7 games) were
   appended to the same settled files after the memo's read, so the memo's
   exact population no longer exists in the source. This is the precise
   failure mode the bank exists to freeze: from today, the read is
   reproducible from the immutable bank forever. The gate-read script's
   expectations were set to the verified banked figures in c17984a with the
   explanation in its header.

**Tests.** Targeted: 9 passed. Full repo suite in the CI venv: **5,700
passed, 2 skipped, 0 failed** (ce51c7d baseline 5,691 + exactly the 9 new
tests; wall time ~24 min under cross-lane CPU contention).

**Generalization recipe (any other family):**

1. Identify the family's as-served record source with per-row production
   stamps (a paper-track-style settled ledger is ideal). If the only stamp
   is a coarse file time, expect the PIT screen to exclude most rows, and
   treat that as information about the source, not a problem with the bank.
2. Write a converter to the shared row schema (copy probabilities, never
   re-price), recovering distribution inputs (mu/alpha or equivalent) into
   the sidecar from the finest-grained banked record available.
3. Bank with `write_partition` under (family, builder code SHA, schema
   hash); record source inventory and coverage (in / banked / excluded by
   reason) in the manifest.
4. Point the canary at the family's serving transform (the exact function
   the serving path prices with) and the gate read at the family's scoring
   function; freeze one known figure (a parity set or a grading memo) as
   the lookup-reproduction target, and re-verify it the day the bank is
   built, because append-mutable sources drift.
5. For recurring nightly banking, add a build/era component to the
   partition key (or a fresh dated bank root per build): the current key
   deliberately makes a same-code rebuild an explicit --force act.
