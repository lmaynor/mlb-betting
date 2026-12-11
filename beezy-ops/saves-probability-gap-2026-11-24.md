# NHL saves probability gap — closed (2026-11-24)

Read-only analysis. No orders, no serving-path changes. Companion to the probability quality audit (`probability-quality-audit-2026-11-24.md`), which left NHL saves UNMEASURED.

## Verdict

**The trained saves probability can be graded on all rows — the store existed all along and the audit missed it.** Since Nov 2, 2026 the shadow serving system has banked the trained model's probability next to the market's probability for every priced saves row it predicted, pre-game, in the NHL paper track (`NHL/paper_track/snapshots/` + `settled/` in the data bucket). No backfill had to be reconstructed: these are genuine forward records, timestamped before puck drop and settled by the running settle job.

**Graded on that store (305 rows, Nov 2–23 game days, last pre-game sighting, the audit's exact metrics): the trained saves probability is AS GOOD as the market — not better, not worse.** No significant paired difference on either score. Its calibration *shape* is the healthiest in the NHL book (slope +0.90, where the served EWM engine's saves slope is +0.06), but a real level defect eats the advantage: the model priced overs at 44.7% on average in a window where overs actually hit 51.8% (bias −7.1pp). It leaned under, hard, into a window that leaned over — the exact regime failure the Nov 1 study flagged in advance (89% of this forward sample's disagreement bets are also unders).

| Trained saves, forward rows | Model | Market (same rows) | Paired Δ (z) |
|---|---:|---:|---:|
| n graded | 305 | 305 | — |
| Calibration slope | **+0.90 ± 0.43** | +1.35 ± 1.44 | — |
| Intercept | +0.27 | +0.10 | — |
| Log-loss | 0.6955 | 0.6922 | +0.0033 (z +0.37, n.s.) |
| Brier | 0.2511 | 0.2495 | +0.0016 (z +0.36, n.s.) |
| ECE | 0.071 | 0.023 | market better |
| Bias | **−7.1pp** | −2.3pp | — |
| Blend c (model info beyond market) | **+0.91 ± 0.59 (t 1.55)** | — | — |

**Dec 21 implication, stated plainly:** the promotion bar (NHL-02) is log-loss gain ≥ +0.0020 and ROI > 0 at n=400. This forward sample stands at n=305 with an LL *gain* of −0.0033 — the LL prong would fail as it stands today. The disagreement-bet ROI prong is nominally +2.5% (n=173 bets at the 5pp gap, first sighting) but its game-clustered standard error is 0.88, so it carries no information either way; its CLV is mildly encouraging (+1.02pp mean, 62.4% positive). At ~14 graded saves rows per game day the store crosses n=400 in roughly seven more game days, well before Dec 21 — but unless the level bias corrects, the read is at risk on the LL prong. That is a fact for the Dec 21 judgment, not a pre-judgment of it: the bar's own read runs on this same paper track.

## Which model produced the Kalshi probe's fair prices — pinned down

**The trained model.** The depth memo (`kalshi-saves-depth-2026-11-24.md`) says the comparison used "the SavesMixture projections banked in the NHL paper track." That label is wrong, and the numbers prove what was actually used:

- The paper track banks `p_model = NegBinDist(mu, alpha).p_over(line)` computed from the **trained XGBoost bundle's** served predictions (`nhl/props/paper_track.py`, snapshot join on `EVSweep/nhl_props/trained_latest.json`). SavesMixture appears nowhere in that path — it is the distribution class of the separate hierarchical/empirical engine (`nhl/props/hierarchical.py`).
- Cossa, Nov 23: the memo quotes a model price of **0.54**. The paper track's trained p_model for Cossa is **0.53707**. The EWM board engine's price for the same row is 0.5878.
- The memo says Gustavsson and Kuemper "had no snapshot row." Both are absent from the paper track's Nov 23 snapshots and **present** in the EWM board archive — the absence pattern matches the paper track, not the board.
- The memo says Skinner's Kalshi strike sat one save below the snapshot line; the paper-track Skinner line is 24.5 (Kalshi 23.5). All 11 matched goalies appear in the paper track at the memo's lines.

So the headline of that probe stands, with the model named correctly: **Kalshi's closing mids sat a median ~11pp from the TRAINED saves model's fair price**, in both directions. Anywhere the "SavesMixture" wording is cited, it should read "the trained saves model (NHL paper track)."

## The trained saves model — identity, features, lookahead

**What it is.** An XGBoost count model (Poisson objective for the mean, plus a fitted Negative-Binomial dispersion) per stat, from PR #70's research fits, productionized Nov 1–2, 2026. Saves is served from the no-xG feature set. Code: `nhl/props/trained.py` (train/load/predict, canary-guarded bundles), `nhl/props/xgfeat.py` (features), `nhl/props/live_features.py` (pre-game feature construction), `nhl/props/serve_trained.py` (train + score jobs), study: `docs/analysis/nhl_trained_serving_2026-11-01.md` in the repo. Bundles live in the dedicated `mlb-betting-nhl-trained` image under `Models/nhl_props/{version}/`; the window's settled rows carry four weekly-retrain versions (20261102T053829Z, 20261108T140430Z, 20261115T140436Z, 20261122T140537Z). Jobs: `nhl-trained-train` (Sun 08:00 CT), `nhl-trained-score` (09:30 / 13:30 / 17:00 CT), `nhl-paper-snapshot` (:10/:40, 10:00–20:40 CT), `nhl-paper-settle` (07:30 CT) — all shadow; the board still ignores the trained file (`NHL_TRAINED_PROPS` unset), which is why the board served EWM saves probabilities all window.

**The proven record.** Walk-forward quarterly refits on the BettingPros archive, Oct 2022 – Oct 2026: n=7,350 saves rows, log-loss 0.6879 vs market 0.6920, blend c **+0.75 (t 7.3)**, ROI5 +7.2%. Regime-dependent by season (c +0.37 / +1.02 / +0.35 for 2023 / 24 / 25), which is why the serving table carries the weakest-season weight 0.35 (`daily_projections.py` BLEND_C_TRAINED) and why the Dec 21 promotion read exists.

**Features (26, the NOXG set).** Goalie trailing shots against (L5/L10/L30), saves L10, empirical-Bayes save% over L60, TOI L10, short-game rate L20, rest days, starts in prior 7 days, prior appearances; own team's shots-against L10/L30/EWM and rest; opponent's shots-for L10/L30/EWM and rest; league shots-for L30, league save% L30, home flag, and an analytic expected-shots-against composite.

**Lookahead analysis — clean, with the one trap checked by name.**
- Every rolling feature is built with shift-first prior-window functions (`prior_roll` / `prior_ratio`) over games strictly before the row's game; rest and starts-in-7d are computed on strictly earlier dates.
- The frame builder also computes `*_post` variants (`sv_l60_post`, `gsax100_l60_post`, `xga_shot_l30_post`) that *do* include the current game. **They are not in the model's feature list** — verified by reading `SAVES_FEATURES` / `SAVES_FEATURES_NOXG` (`xgfeat.py`) against the spec in `trained.py`. This was the one place a leak could have hidden; it does not reach the model.
- At serve time, `live_features.build_live` appends one outcome-less placeholder row per player per upcoming game and runs the *unchanged* training feature code. The parity harness (`scripts/nhl_serving_parity.py`) verified exact train/serve feature equality on six sampled dates (0 mismatched columns), and synthetic tests pin that nothing on or after the game date can reach a placeholder.
- Starter handling: historical frames are actual starters (that is the market population — saves lines exist for starters); served predictions are issued pre-game for expected starters. A predicted goalie who does not start settles VOID in the paper track (4 of 309 rows) instead of being graded — a small coverage cost, not leakage.
- One documented approximation: when a team has two upcoming games, the second placeholder's rolling windows include the first (outcome-less) placeholder, so its windows hold one fewer real game. Dilution, not leakage.
- The graded rows themselves are forward records: each bundle version was trained before the games it scored (weekly retrain cadence), snapshots are logged only while the game has not started, and settlement keeps only pre-game sightings. No reconstruction was needed or performed.

## The grading — method and full results

Population: every settled saves record in `NHL/paper_track/settled/` for snapshot days Nov 2–23, 2026 (309 records, 4 void, **305 graded**, 140 games). A record exists for a saves row when the trained scorer predicted the goalie, the board carried the line with ≥3 books, and the game had not started — i.e., every priced saves row the trained model served on. Grade uses the **last** pre-game sighting (the closing proxy, the paper track report's own convention, matching the audit's final-pre-game-state convention); first-sighting grading is identical for the model (its price does not move intraday) and near-identical for the market (ΔLL +0.0041, z +0.43). Metrics are the audit's own functions, copied verbatim (logistic recalibration slope/intercept, 10-bin ECE, paired z on per-row score differences). Cross-check: the repo's own `paper_track report` machinery reproduces the headline numbers exactly (LL 0.69551 / 0.69219, blend c 0.909, t 1.55).

Verdict in the audit's terms: **AS GOOD** — BETTER requires a significant paired win on a score with no significant loss on the other; the point estimates here favor the market slightly on both scores, neither significantly. The slope says the trained probability carries real, well-spread information (0.90, vs 0.30 for SOG and 0.06 for the EWM saves rows); the intercept and bias say its level is currently shifted ~7pp toward the under. A level shift is the cheapest defect a probability can have — but on this evidence the family has **not** earned probability-only gating at full weight: the forward blend weight measures +0.91 but with t 1.55, short of the gate's t ≥ 2.5 standard, and the historical +0.75 was measured on a different (archive, best-price) population.

**Coverage notes.** The trained and EWM graded populations overlap on 225 (day, player, line) rows; 80 trained rows have no board-archive twin (line moved between sightings, archive timing) and 64 EWM rows have no paper-track twin (goalies the trained scorer did not predict — it scores the two most-used goalies per team — or rows failing the ≥3-books / pre-game conditions at snapshot times). Nov 20: the snapshot file that CT day contains no saves rows (books post saves lines late; that file's games are Nov 21's, whose saves rows were captured in the Nov 21 file) — zero saves rows lost. Nov 24: snapshots are banked; the settled file lands with the Nov 25 07:30 CT settle run, and the goalie box-score master still ends Nov 23, so Nov 24 grading waits on the master refresh. Timing, not instrumentation.

## The served EWM saves rows, graded identically (step 5)

Recomputed from the board archives with the audit's own grading path — it reproduces the audit's published row to rounding (slope +0.06 ± 0.45; LL 0.701 / 0.692; ECE .067 / .036), which validates the recompute:

| EWM saves (board), n=289 | Model | Market | Paired Δ (z) |
|---|---:|---:|---:|
| Slope | +0.06 ± 0.45 | +0.94 ± 1.51 | — |
| Log-loss | 0.7006 | 0.6923 | +0.0083 (z +1.08) |
| Brier | 0.2536 | 0.2496 | +0.0041 (z +1.08) |
| ECE | 0.067 | 0.036 | — |
| Bias | −0.3pp | +0.3pp | — |

The contrast, on the record: the two engines fail in opposite ways. The EWM probability has **no level bias and no signal** (slope statistically zero — its variation across goalies is noise). The trained probability has **real signal and a level bias** (slope 0.90, level −7.1pp in this window). On the 225 rows both populations share, their scores are a dead tie this window (paired ΔLL +0.0003, z +0.03; slopes 0.63 vs 0.33 on that subset) — at n≈300, in a regime-shift window, the trained model's shape advantage does not yet cash out as a score advantage. The historical archive says the shape is real (c +0.75, t 7.3, n=7,350); the forward window says the level needs watching. Both statements are now measured on all rows, which is what the audit asked for.

## Forward banking — already running; one fragility on spec

No new instrumentation is needed: the paper-track snapshot/settle jobs are the forward banking, and they have run since Nov 2. The audit's "missing piece" was discoverability, not collection. One fragility worth a future one-line fix (**specified here, not built** — it touches a scheduled job's module): `paper_track.cmd_settle` only revisits snapshot files from yesterday and today (CT), while snapshot files are keyed by snapshot day and can hold next-day games (the Nov 20 file held Nov 21 games). Those rows were settled only because the same games were re-snapshotted the next day; a game snapshotted *only* in such a file would strand unsettled. Integration point: `nhl/props/paper_track.py`, `cmd_settle`'s `days` tuple `(1, 0)` — widen to `(3, 2, 1, 0)`, or select snapshot files by the game day inside `game_key`. Measured cost in this window: zero rows.

## Paths

- This memo: `~/workspace/beezy/saves-probability-gap-2026-11-24.md`
- Audit: `~/workspace/beezy/probability-quality-audit-2026-11-24.md`; audit code/results: `~/workspace/beezy/probability-audit-work/{audit.py, audit_results.json}`
- Probe memo: `~/workspace/beezy/kalshi-saves-depth-2026-11-24.md`
- Trained model: repo `nhl/props/{trained.py, xgfeat.py, live_features.py, serve_trained.py, paper_track.py}`; study `docs/analysis/nhl_trained_serving_2026-11-01.md` (all in `~/workspace/mlb-betting-main/`)
- Graded store: `gs://concrete-crow-445205-m4-mlb-data/NHL/paper_track/{snapshots,settled}/2026-11-*.jsonl`
- Grading script + results for this memo: `/tmp/savesgap/grade.py`, `/tmp/savesgap/grade_results.json` (ephemeral; all inputs are the banked stores above)
