# Comb report: MOD-01 (phase 1, serve the real models), SKIP NOTE with light NHL props sweep

Combed 2026-12-27 by a Sonnet 5.5 comb worker (wave 2, item 7). Read-only public inspection through the shared throttled GitHub helper; nothing cloned, nothing run, no repo owner contacted. The full query record and every repo seen are in `INVENTORY.md` next to this report.

No contradiction with the row text or the reports it cites was found. One observation is flagged in section 4.

## Headline verdict

**SKIP NOTE. No public model family can inform this row; pass on everything seen.** MOD-01 is an operationalization row: get trained artifacts loadable in production, prove NHL trained serving on the live board (including saves parity with the paper track), and demote the EWM engine to an explicitly labeled per-row fallback. Its deliverable is serving plumbing and truthful engine labeling (PR #369, deployed Nov 24, 2026, per the registry row), not a probability model with a Brier or log-loss bar a public repo could be graded against. The model families it serves (NHL trained saves/goals/assists/points bundles, hierarchical engines for NHL and NFL, NBA hier_v1) are separate registry rows with their own combs and bars; this note does not replace those.

Because the row names NHL trained props, I still ran a short sweep to check whether anything public would change how we serve or verify those models. It did not.

## 1. What the row is (registry, as read)

- Phase 1 of the model-operationalization program: serve the real models, demote EWM to a labeled fallback.
- Status per the registry: PR #369 merged (ee51f49b); per-row engine labels (nhl_trained_v1, hierarchical_v1, hier_v1; empirical_ewm_v2 fallback only); trained saves parity fix (the board had been overwriting the trained saves probability with the D1 hardening transform; the hardened price is now stamped saves_p_hardened as a record only); deployed Nov 24, 2026 on the daily-projections job. One verification was open at the time of writing: a lined-saves live parity re-sample on the Nov 25 morning slate.
- Scoping calls: NBA and NFL XGBoost have no banked record, so no serving swap.
- The strength evidence belongs to the served models' own rows. Phase 1's own "bar" is parity and labeling correctness, which are engineering assertions (regression test, live-board row counts), not a forecasting metric.

## 2. What was combed and why that is the right shape

Eight repo searches and one code search (budget 14 and 4), crossing NHL player-prop vocabulary (saves, goalie saves, anytime goal, player props) with strength terms (brier, calibration), plus two process searches on the serving half of the row (training/serving skew, model serving parity). Five repos inspected in depth, two more by metadata only. Full record in INVENTORY.md.

The searches were stopped early on purpose. The NHL field is thin and shallow (zero or one star everywhere, created in 2026, mostly under three months old), and the process field returned demos and tutorials. Spending the rest of the budget would not change the verdict, because the row's open questions (does the live saves price equal the paper-track price; are any rows mislabeled) are answered by our own regression tests and live-board counts, not by anything a public repo can supply.

## 3. Per-repo grades (inspected in depth)

All README-level statements below are claims, not verified; no code was read.

| Repo | What it claims | Grade | Why |
|---|---|---|---|
| bchowdar00/NHL-Goalie-Saves-Model (MIT, pushed 2026-10-16, 0 stars) | Saves = shot-volume model x save-percentage model, gradient boosting, rolling-10 features with shift(1), chronological date-split holdout (744 test goalie-games), 2024-25 and 2025-26 | Honest but weak; pass | The README states plainly the gain is thin: MAE 5.108 vs 5.320 train-mean and 5.381 own rolling-10. It reports MAE only, no probability metric, no calibration, no market comparison, so it cannot speak to over/under pricing. Positives: split placed on a date boundary, game dates fetched from the NHL schedule API because game_id is not date-monotonic, regular season only. Data is MoneyPuck shot files, which our standing rules rule out for commercial-use terms. One chronological split, one season of test. |
| mgiancola9/nhl-props (no license, pushed 2026-09-11, 1 star) | DuckDB feature warehouse, calibrated XGBoost has_goal / has_assist / has_point plus an SOG regressor, EV detection against live pricing, grading and backfill scripts | Pass (no evidence readable); idea-level overlap only | README covers ingestion only. Tree shows committed model bundles with calibrators and a grade_model_plays.py, which is the right shape, but there are no published metrics to grade. Ingests MoneyPuck. Its EV step prices against live market lines, which is fine as a witness but the README does not say whether market prices ever feed features; unresolved. No license, so ideas only. |
| LeSingh1/edge-nhl (MIT, pushed 2026-06-07, 0 stars) | Calibrated over probability from recent-game normal model plus isotonic correction; held-out brier 0.060, log loss 0.217, "92.3% accuracy" | Reject as evidence | The training lines are "15.2M synthesized lines" generated from game logs, so the held-out score measures the synthetic line generator, not a market. The headline accuracy and lift are against a no-skill baseline, not a de-vigged price. Training rows and scraper are private, so nothing is reproducible. The author also notes goalie saves props are noisier. Flattering-metric pattern. |
| serving-skew-sentinel (sivananda1995, MIT, pushed 2026-08-19, 1 star) | Arbitrates training/serving skew by implementing declared feature semantics a third time, and measures severity in changed decisions rather than mismatch counts | Process idea only; not a model | Generic tabular demo with a synthetic scikit-learn model. Its framing is useful to name (parity is symmetric; severity is measured in decisions changed; skew is not drift), but our own regression test and paper-track comparison already do the decisive version of this for saves. |
| jaredkimble-coder/nhl-atg-lamp-lab (no license, pushed 2026-12-28) | Anytime goal scorer with live odds via GitHub Actions | Reject | README is two sentences; no metrics, no method. |

By metadata and listing only: ejuntan/nhl-predictor (no license, pushed 2026-12-26; its README describes a game-outcome model with a "honest scorecard" in MODEL.md and a saves_v2.py surfaced by code search; not opened further, game-level, out of this row's scope); jmattingly30/betdesk (no license, 5.5 GB repo, props backtest files surfaced by code search; not opened).

## 4. Borrow list

**No model borrow. No code borrow.** Two process-level ideas, each a reimplementation from our own banks and neither needing any outside license:

1. **Decision-level skew severity for the saves parity check.** Source of the idea: the serving-skew-sentinel framing (measure skew in decisions changed at a declared threshold, not in mismatch counts). Maps to MOD-01's open item (lined-saves live parity re-sample). Settling test on our banks: on the Nov 25-onward lined saves rows, join live-board saves probability to the paper-track probability by player-game, report the share of rows whose over/under side or Official tier would flip at the serving threshold. The earlier +0.06 to +0.07 gap was a mean shift; a decision-count figure would say how many picks it actually touched. Kill condition: if the flip share is zero on the sample, the idea adds nothing and closes.
2. **Date-keyed ordering when building any saves/props test frame.** Source: bchowdar00's note that NHL game_id is not monotonic with date (rescheduled games keep their original id). Maps to the saves/goals trained bundles' walk-forward frames, not to MOD-01 itself. Settling test: confirm our NHL frame builders order by game date, not game_id, on banked NHL data; a one-query check, then close.

Neither is a reason to reopen the row.

**Observation, not a contradiction:** the one code search (query "nhl saves brier") returned two paths in lmaynor/mlb-betting itself (docs/analysis/nhl_xg_saves_goals_validation_2026-10-16.md and nhl/props/saves_sota.py), meaning the repo's contents are indexed by public GitHub code search. If that repository is meant to be private, this is worth a look by Luc; I did not open or test it, and I am only reporting what the search listing showed.

## 5. Verdict on the rest

Nothing found beats or informs what we serve. The public NHL props field is a few weeks-old, unstarred repos; the only one that publishes a metric (edge-nhl) scores itself on synthesized lines, and the only saves model (bchowdar00) reports MAE against naive baselines and describes its own gain as thin. The process field (skew detectors, parity demos) is tutorials and demos built on toy data. Our own serving checks (regression test for trained saves, live-board row-count audit by engine label) are already stronger on the specific question MOD-01 asked.

## 6. Briefs for owner contact

None. No borrow needs a license exception or permission.

## 7. What I did not check

- No code read, nothing run. All repo statements are README or listing-level claims.
- Search depth was capped by the shared rate limiter and by choice: 8 of 14 repo searches and 1 of 4 code searches used; 7 repos seen in depth or by metadata (cap 10). Row vocabulary for hierarchical (NFL/NBA) engines was not searched because those families have their own rows.
- Code-search coverage is shallow (one query, first page only).
- Whether the Nov 25 lined-saves parity re-sample was ever completed is not in the row text I read and I did not look for it.
- The registry note for MOD-01 recording this comb is owed: WORKSTREAMS.md was not edited by this worker (50 workers share the file). Suggested note: "MOD-01 comb Dec 27, 2026: SKIP NOTE, serving/process row; 8 repo + 1 code searches; no borrow; research_notes/mod01-comb/".
