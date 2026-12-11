# NHL / NFL Daily Play allowlist measurement — 2026-11-09

## Question

Luc (2026-11-09): "we should be doing NHL and NFL." Since PR #166, Daily Play
("official" tier) eligibility is restricted by `PROPS_SIGNAL_ALLOWLIST` /
`NFL_HIER_SIGNAL` / `NHL_TRAINED_SIGNAL` in `ev/model_picks.py`, and every
post-stack qualifier in the Nov 4–9 calibration window was NBA. Which NHL and
NFL prop stats actually earn eligibility, per stat, per engine?

## Method

- Window: archived boards Oct 27 – Nov 9, 2026 (NHL: 14 board days, NFL: 6
  board days — NFL boards exist only around game days), fetched in full
  (`/api/projections?sport=&date=&limit=2000`).
- Funnel: the exact `ev.model_picks.qualifies()` official path **minus**
  `has_measured_signal`, with the Tier-1 score cut at **40** (the PR #209
  basis, so the measurement matches the funnel as it will exist; PR #209 is
  open, not merged). All other gates live: has_line, side, confluence, not
  edge-capped, best book not offshore/DFS, n_books >= 4,
  0.030 <= market_ev <= 0.100, model_edge >= 0.015, sharp_agrees is not False,
  blend_ev >= 0.025.
- Verified against the repo code itself: replaying Nov 7 NHL through
  `qualifies()` (allowlist neutralised, cut 40) reproduces this funnel's
  survivors exactly (13 rows, same stat split).
- Settled record: candidates joined to the public ledger (`/api/picks`,
  system PROPS) by `row_key`; flat 1u ROI at logged odds, pushes/voids
  excluded. The public API exposes only `kelly_triggered` ledger rows, so
  settled samples are the joinable subset — the same limit the Nov 9
  calibration documented. Candidates with no ledger row have no public
  result; the data cannot grade them either way.
- Caveat (same as the calibration): archived boards are each day's last
  pre-game state, so the live `mins_to_start >= 30` gate cannot be replayed
  and is excluded.
- Repo study evidence is cited alongside the forward record: blend c from
  `docs/analysis/props_signal_gating_and_blend_refit_2026-11-02.md` and the
  Nov 1 engine-vs-market studies; hierarchical-engine evidence from
  `nfl/props/hierarchical_allowlist.json`.

## Results — NHL, board engine (`empirical_ewm_v2`)

| stat | n candidates | n settled | W–L | win rate | flat-1u ROI | avg CLV | study blend c | verdict |
|---|---|---|---|---|---|---|---|---|
| points | 11 | 5 | 4–1 | 80.0% | +22.4% | −0.87% | +0.03 | **exclude** |
| sog | 15 | 11 | 1–10 | 9.1% | −77.4% | +0.51% | not measured on real lines | **exclude** |
| assists | 4 | 2 | 0–2 | 0.0% | −100.0% | −4.73% | +0.06 | **exclude** |
| goals | 0 | 0 | — | — | — | — | +0.03 | **exclude** |
| saves | 1 | 0 | — | — | — | — | +0.48 pooled (regime-dependent) | already eligible; no new evidence |
| blocked_shots | 0 | 0 | — | — | — | — | not measured | exclude |
| pp_points | 0 | 0 | — | — | — | — | not gated-study measured | exclude |

Reading:

- **No board-engine NHL stat earns eligibility.** Points is the only positive
  forward record, and it is five settled bets with negative average CLV
  against a large-sample study c of +0.03 — under the allowlist's own
  c >= 0.08 standard. Five bets cannot overturn the study; the data cannot
  support including it.
- SOG is the decisive exclusion: the largest forward sample here, 1–10 for
  −77.4%. Assists is 0–2 with −4.73% average CLV and a sub-bar study c.
  Goals produced zero funnel candidates in 14 board days.
- NHL skater coverage therefore does not come from loosening the board
  engine. It comes from the trained models (below), whose eligibility is
  already encoded.

## Results — NHL, trained models (`nhl_model == "trained_v1"`)

Zero trained rows appear on any board in the window: `NHL_TRAINED_PROPS` is
off, so there is **no forward record to measure — the data cannot support a
verdict either way from live play**. The eligibility case rests on the Nov 1
walk-forward study (BettingPros 2022-10 → 2026-10, quarterly refits), which
is already encoded in `NHL_TRAINED_SIGNAL` and `BLEND_C_TRAINED`:

| stat | study n | blend c (t) | ROI5 at best price | note |
|---|---|---|---|---|
| saves | 7,350 | +0.75 (7.3) | +7.2% | regime-dependent (+12.2% / −1.5% by season); UNDETERMINED |
| goals | 52,783 | +0.37 (5.8) | −0.2% | information, not money |
| assists | 68,898 | +0.34 (6.9) | −0.3% | information, not money |
| points | 66,054 | +0.175 (3.5) | −1.5% | information, not money |

"Information, not money" is the study's own framing: the blend carries real
signal past the c >= 0.08 bar, and the `blend_ev >= 0.025` gate still has to
clear before any of these can post. That is the same standard NBA's admitted
stats meet (assists c +0.09 is thinner than trained points' +0.175).

## NHL_TRAINED_PROPS assessment

Why it is off (all from `docs/analysis/nhl_trained_serving_2026-11-01.md` and
`deploy/setup_daily_projections_job.sh`): the flag was deliberately left
unset at deploy time because four preconditions were written down and none
could be confirmed on 2026-11-02:

1. >= 6 consecutive scheduled `nhl-trained-score` runs over >= 2 Central
   days, every one exit 0 with count > 0 and the served file < 36 h old at
   each board compute.
2. The first scheduled weekly retrain succeeded and a later score run
   loaded its bundle (canary passed in production).
3. The trained-serving code is in the image the `daily-projections` job
   runs (`mlb-betting-feeds`, built from clean origin/main).
4. A first read of the paper-tracking report shows nothing broken.

Status on 2026-11-09, from what is verifiable outside GCP (the jobs'
run history, the retrain, and the paper report cannot be read from this
environment — they are operator checks in Cloud Console / GCS):

- The jobs were deployed 2026-11-02 and score runs are scheduled 3x daily,
  so condition 1's *schedule* has had ~7 days / ~21 runs to satisfy itself;
  whether every run was clean is unverified.
- The first scheduled Sunday retrain fell on 2026-11-08; its success is
  unverified (condition 2).
- Condition 3 was designed around PR #156, which merged 2026-11-02; it
  holds whenever the feeds image was next built from clean main —
  unverified here.
- The paper tracker has been snapshotting since 2026-11-02 (263 priced
  props on day one); the report has not been read (condition 4).

What flipping it changes: board rows with a trained prediction are priced
from the trained model (stamped `nhl_model = "trained_v1"`), and those rows
immediately use `NHL_TRAINED_SIGNAL` + `BLEND_C_TRAINED` — no code change is
needed or made for this. On the 2026-11-01 live test run, 176 of 454 board
rows (39%) were served from the trained models.

**This is a deploy-flag change, not a code change, and it is NOT flipped
here.** Recommendation: verify conditions 1, 2 and 4 in the console and the
paper report, then
`gcloud run jobs update daily-projections --region=us-central1 --update-env-vars NHL_TRAINED_PROPS=1`,
and pass `NHL_TRAINED_PROPS=1` on every future `setup_daily_projections_job.sh`
run (the script's `--set-env-vars` full replace silently drops a flag set
only via `--update-env-vars`). Revert = remove the variable; no redeploy.

## Results — NFL

| stat | source | n candidates | n settled | record | evidence | verdict |
|---|---|---|---|---|---|---|
| rec_yds | hierarchical | 2 | 0 | no public record | d_logscore +0.1766 (se 0.0129), Brier z 2.31 at real lines, n=3,329; holdout confirm +0.1709 (n=658) | **include (provisional)** |
| pass_tds | hierarchical | 1 | 0 | no public record | d_logscore +0.0237 (se 0.0067, z ≈ 3.5), Brier z 2.73 at real lines, n=1,075; confirm +0.026 (n=208) | **include (provisional)** |
| rush_yds | hierarchical | 0 | 0 | — | blend c +0.25 (t 2.9) | already eligible; zero funnel candidates in window |
| interceptions | legacy `empirical_ewm_v2` | 2 | 0 | no public record | unmeasured | **exclude** |
| receptions | legacy `empirical_ewm_v2` | 1 | 0 | no public record | unmeasured | **exclude** |
| all other stats | either | 0 | 0 | — | — | the data cannot support a verdict either way; remain excluded |

Reading:

- The forward window cannot grade the hierarchical stats (3 candidates, 0
  publicly settled). Their inclusion rests on the repo's own
  hierarchical-engine evidence gate — the same gate that decides which
  stats the engine is allowed to price at all
  (`nfl/props/hierarchical_allowlist.json`: log-score z >= 2.81 and Brier
  z >= 1.65 at real book lines, better in the required seasons,
  holdout-confirmed). rec_yds and pass_tds clear it on thousands of
  real-line rows; rush_yds was admitted to the signal allowlist on exactly
  this engine's evidence. Admitting the other two stats **of the same
  engine, under the same evidence rule** is consistent; admitting
  legacy-engine rows would not be.
- Both inclusions are labelled **provisional**: if the forward record turns
  against them, they come back out. The heartbeat makes that visible
  (below).
- Volume is thin regardless: 3 eligible-stat candidates across 6 NFL board
  days.

## Estimated officials/day once PR #209 + this PR both land

| sport | estimate | basis |
|---|---|---|
| NBA | ~2.0/day | Nov 9 calibration, unchanged |
| NHL | ~0.07/day from the board (saves only); trained volume **cannot be measured** until the flag flips | saves produced 1 funnel candidate in 14 board days; no trained rows exist to replay |
| NFL | ~0.5 per NFL board day (~0.2/calendar day) | 3 eligible candidates / 6 NFL board days |

## What the build changes

`NFL_HIER_SIGNAL`: {rush_yds} → {rush_yds, rec_yds, pass_tds} — hierarchical
engine only (the `"hierarchical" in engine` check is unchanged). NBA
unchanged. NHL code unchanged: board stats stay excluded on the evidence
above, and trained eligibility already exists behind the deploy flag.
