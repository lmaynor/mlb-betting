# OSS Review — crispy-couscous (EdebN/crispy-couscous)

Date: Nov 11, 2026. Read-only web review of the full repo: root listing, `MODEL_ROADMAP.md` (read in full), `index.html` (read in full), `historical-tester.js` (read in full, ~428 lines), and the commit list. No clone, no author contact.

## Verdict: SKIP

A genuinely working, honestly built browser toy: a single-file NFL winner-prediction backtest lab with unusually good evaluation hygiene for a hobby project, plus a long roadmap document describing models that do not exist yet. It makes no market claim at all — betting odds are excluded by design — so against beezy's bar there is nothing to grade, nothing to take, and no overlap with any live thread.

| Item | What it actually is | Verdict |
|---|---|---|
| EdebN/crispy-couscous | One-author static web page ("NFL Prediction Lab") + one JS backtest engine + one roadmap doc. 73 commits, created Oct 11, 2026, 0 stars / 0 forks / 0 watchers, head `fe8fedb`. Exactly **4 files** in the entire repo. No README, no LICENSE, no tests, no CI, no data files. | SKIP |
| `MODEL_ROADMAP.md` | A well-written evaluation doctrine and phased build spec (dynamic offence/defence state model, score-distribution model, ensemble, calibration) — **none of it implemented**. The shipped code is only the six baselines the roadmap calls the starting point. | READ as a curiosity only; a subset of discipline beezy already runs in stronger form |

## What the repo is (evidence)

- **The whole system is three working files.** `index.html` (87 lines) renders a static page; `historical-tester.js` (~428 lines) is the entire engine; `style.css` is presentation. At runtime the page fetches the public nflverse games CSV (`raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv`), filters to regular-season games from 1999 through the last complete season, and runs the backtest in the visitor's browser. There is no backend, no database, no API key, no odds feed, no persistence — results exist only in the page, and **no run output or metric number is committed anywhere in the repo**.
- **What the engine actually implements:** six textbook baselines — Glicko-2, Glicko-2 + recency-weighted recent form (last-12 margins, decay 0.78, capped adjustment), Elo (K=20, +55 home points), independent-Poisson scores on a 0–60 grid, points differential, and a home-rate baseline — plus a temperature-scaled variant of each, with the temperature (grid 0.5–3.0) fitted on validation predictions only. Hardcoded constants throughout (Glicko home bonus +35, draw-rate shrinkage, Poisson lambdas from shrinkage-weighted scoring averages clamped to 3–50).
- **The evaluation hygiene is real and in the code, not just claimed:** seasons are split chronologically 60% warm-up / 20% validation / 20% final test; all games in a week are forecast before any result from that week updates any model (`updateGlickoPeriod` and the Elo/stats updates run after the week's prediction loop); metrics are multiclass Brier, log loss, and accuracy, with a 5-bin calibration table. The page itself warns that accuracy "does not measure probability calibration" and that results are "not a guarantee about future games."
- **Commit history tells the project's arc honestly:** an earlier synthetic rating-parameter sweep and a "formula bake-off" (including a MOVDA-style Elo variant) were built, then deliberately deleted ("Remove legacy synthetic parameter sweep UI", "Delete retired synthetic rating sweep"), replaced by the chronological benchmark (`cf79d9d`), then recent-form and calibration experiments. The five most recent commits are roadmap documentation only. This is one person iterating in public for about a month, with an AI assistant's fingerprints on the prose discipline — the genre from tonight's other batches, at much smaller scale and with a working artifact at the center instead of a shell.

## The roadmap, judged on its own terms

`MODEL_ROADMAP.md` is the most impressive file and the least load-bearing. Its eight non-negotiable rules (no future information, week-level snapshots, chronological splits, no test-driven selection, same-games comparisons, run reproducibility, uncertainty on metric differences, no synthetic replacement data) are correct, well stated, and — as far as they go — actually enforced by the shipped baselines. The phased plan (fix venue/home-advantage semantics; build a latent offence/defence state model with shrinkage and offseason regression; model the score distribution including an empirical, key-number-aware candidate that preserves mass near margins of 3 and 7; ensemble only if useful; calibrate last) is a sensible research program for results-and-schedule-only forecasting.

Two gaps keep it in the "aspirational" column:

1. **None of Phases 1–6 exists in code.** No dynamic offence/defence model, no state-space/Kalman update, no overdispersed or NFL-aware score distribution, no ensemble, no run manifest, no integrity checks or fixtures. The roadmap even specifies its own acceptance criteria and promotion gates; nothing has been promoted under them.
2. **The shipped UI contradicts the roadmap's headline Phase 0 rule.** The roadmap requires removing final-test log loss from "best model" selection and messaging; `renderResults()` in the shipped code sorts the results table by **test** log loss, highlights that row as best, and prints a verdict beginning "Lowest final-test log loss in this run." With ~5 test seasons of games the ranking is not meaningless, but the one leakage-in-reporting flaw the author wrote a phase to eliminate is still live in the artifact. Doctrine in the doc, not yet in the code.

## Judged against beezy's bar

- **Market comparison: none, by explicit design.** The roadmap states the lab's scope "excludes sportsbook odds, so implied-probability conversion, vig removal, spread prices, and market line movement are contextual knowledge only, not model inputs or benchmark targets," and the page repeats "Betting lines and market odds are not used." There is no ROI, no CLV, no de-vigged benchmark, and no committed result of any kind. A model claim that never faces the market cannot clear, fail, or inform beezy's bar; it is a forecasting-methods exercise, graded only against its own baselines on Brier/log loss.
- **Sample and holdout:** the design is sound (27 seasons of real nflverse results, untouched final-test block of roughly five-plus seasons / ~1,300+ games), but because no output is committed, even the internal claim "baseline X beats baseline Y" is unverifiable from the repo. A reader has to run the page and trust the run.

## Relevance to beezy's live threads

- **NFL models / residual program:** the only topical overlap, and it is one-directional. The roadmap's Phase 2 candidate (latent offence/defence strengths, drift, partial pooling, offseason regression) is the same family as the offline 2D Kalman offence/defence split already specified in beezy's NFL directions and due for judgment Nov 17, 2026 on a held-out n=541 — specified there against the *market*, with totals bias measured at +2.4540 pooled. This repo's version is an unimplemented spec for a simpler online gradient update, deliberately odds-free, winner-probability only (no totals, no props, no play-by-play). It adds nothing to that work. Its Phase 3 key-number-aware empirical score distribution is a legitimate method *note* for score-grid modeling generally, but it is unbuilt here and beezy's game-line verticals are frozen or killed on measured evidence, so there is no live surface for it to land on.
- **Banking / schema design:** nothing. No data is banked; the dataset is re-downloaded from nflverse on every page load.
- **RFQ / Kalshi / exchange seats:** nothing. No exchange surface of any kind.
- **Sentinel:** nothing.
- **Launch / product:** nothing. A static GitHub-style page with no users, no gating, no pricing, no distribution.
- **Process:** the roadmap is a competent spec document, and worth one honest sentence in tonight's context: it is the kind of artifact a frontier model produces for a hobbyist in an afternoon, which is itself the data point — evaluation *doctrine* is now cheap and widely distributed; what this repo lacks, and what cannot be doc'd into existence, is a market benchmark, banked proprietary data, and a single committed result. It corroborates the standing conclusion rather than adding a technique.

## Maturity and license

- One author, 73 commits over ~1 month (Oct 11 – Nov 11, 2026), 0 stars, 0 forks, 0 releases, no issues/PRs surface, no tests, no CI.
- **No LICENSE file.** Code reuse is off the table regardless of merit; this review is idea-level only, and there are no ideas here beezy does not already hold in stronger form.

## Closing line

Nothing changes on beezy's roadmap: not the NFL rebuild (its market-anchored Kalman judgment on Nov 17 stands untouched by an odds-free, unimplemented spec), not the banking/schema program, not the RFQ seats, not the sentinel, not launch. File crispy-couscous as the sweep's smallest and most honest artifact — a working baselines lab whose author correctly identified that trustworthy evaluation is the hard part, wrote an excellent plan to go further, and has not yet built or measured any of it — which makes thirteen public repos reviewed with the same bottom line: the discipline is public, the data and the verdicts are not.
