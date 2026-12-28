# Comb report - MOD-24 (mod-nhl-sog-v5), public NHL SOG field

Combed 2026-12-27 by a Sonnet worker through the shared throttled read-only GitHub helper (repo search, code search, README and named-file reads). No clone, nothing run, no code read beyond one short module header, and no repo owner was contacted. The query record and every repo seen are in `INVENTORY.md` next to this report. The registry note for this comb is owed (the worker does not edit beezy-docs/WORKSTREAMS.md); FRAMEWORK-BACKFILL-2026-12-18.md lists MOD-24 as OWED-COMB, and this report discharges that, pending Luc's review.

Contradictions with the row or cited reports: none found. One framing point worth stating at the top: this is the second SOG comb (the Dec 3, 2026 comb found nhl-sog-predictor, whose borrow list RES-41 already ran against SOG-v2). Everything graded here is either that same repo re-seen or newer repos created in Nov-Dec 2026. The Dec 3 comb itself is not on this branch, so its repo list was not diffed in detail.

## Plain language: what the row is and what was combed

MOD-24 is SOG-v5: SOG-v2's pipeline unchanged plus one feature family, a pregame lineup-state role layer (teammate out, power-play unit move, returning player; each split forward/defense) that multiplies expected time on ice. It is frozen (params hash eeb55e73...), unserved, and graded forward against v2 under the pre-registered protocol and the adjudicated absolute kill rule (|B5| <= 0.5 x |B2|). Its strength metrics are the Tier-2 bars (pooled and line-1.5 |bias| at most 1.25pp, ECE under 0.030, calibration slope [0.85, 1.15]) plus the kill rule and the slice-count floors. So the question for the public field is narrow: does anyone publish a skater SOG model that (a) beats the market on honest metrics, or (b) models pregame lineup-state or role changes, which is the thing v5 adds?

I ran 14 repo searches and 3 code searches (the cap was 14 and 4), then inspected 10 repos in depth plus one more lightly (Rink-Lab-2027, below).

## Headline verdict

**PASS. Nothing found beats or displaces what we run, and no public repo found models the lineup-state role layer as a TOI multiplier.** There are three small, honest takeaways, none requiring owner permission:

1. One independent repo (nicrocc6/NHL-SOG-Model, no license) reports, in its own live paper-trade, exactly the failure v5 is built to address, and says so in its limitations. That is outside corroboration of the premise, as a README claim only; it is not evidence about v5.
2. That same repo is a close structural cousin of SOG-v2 (TOI x shot-rate x matchup, Poisson-loss boosted mean, negative binomial with alpha about 0.06, season-level scale correction, per-line log loss) and publishes a market-vs-model log-loss table on 1,235 graded props showing the model only ties the book. This is consistent with our own measured v2 position (board-only 0.20 to 0.25, partial pass), not a challenge to it.
3. It also reports that a trailing power-play-time feature moved backtest log loss by only 0.0003 (claim). That is a mild prior that the signed pp_move term in v5 may be small. It is not the same test (a trailing-average PP feature, not a pregame PP1/PP2 role-change state), and our own in-window sanity pass already shows the PP-change slice barely moving, so this changes nothing about the frozen v5 or its grade.

## Per-repo grades (in depth)

Grades use the SKILL rubric: evaluation discipline, doctrine flags, contamination visible from README/tree, activity, license. Every number below is the repo's own README or generated-summary claim, not verified by me.

### 1. nicrocc6/NHL-SOG-Model (0 stars, no license, created 2026-11-11, pushed 2026-12-27)
- What it is: daily skater SOG over/under pricing, 0.5 to 4.5, auto-run on GitHub Actions with FanDuel opening and closing line capture and CLV tracking.
- Model (claim): shots = ice time x shot rate x matchup; TOI from 5/15/40-game exponential averages plus last game; SOG/60 and attempts/60 shrunk toward position mean; opponent shots allowed, team volume, home/away, back-to-backs; gradient boosting with Poisson loss; negative binomial, alpha about 0.06; season-scale drift correction. Data is the official NHL API (it dropped MoneyPuck over MoneyPuck's licensing ask).
- Evaluation discipline: good for a hobby repo. One frozen split (train 2022-23 and 2023-24, scale and dispersion on 2024-25, tested on 2025-26 and 2026-27 to Nov 19), not a rolling walk-forward. Baselines are a naive last-15 average and a structural model; on 2025-26 (46,061 player-games) the boosted model's log loss is 0.6072 / 0.4553 / 0.2793 at over 1.5 / 2.5 / 3.5 vs 0.6224 / 0.4692 / 0.2885 naive (claim). Live honesty is the strong part: a generated scorecard compares model log loss to FanDuel no-vig on every graded prop (1,235 props: model 0.6831, book morning 0.6826, book closing 0.6835, 50/50 blend 0.6820, as of 2026-12-27), and a pre-written keep-or-kill rule (400 graded props since 2026-12-22; keep only if log loss beats the closing line and blend CLV is positive), currently failing both at 148 of 400.
- Own diagnostics: the first 161 raw-model paper picks showed +6.3% ROI with about -2.8% CLV and the line moving the bettor's way 35% of the time, which the author reads as the market catching news the model lacks. Over 184 raw-model bets the all-time ROI is +4.6% with -2.9% CLV (claim). Flattering ROI is reported next to the unflattering CLV; the author draws the right conclusion.
- Doctrine flags: the model itself reads no market price (as described), but the "blend pick" rule is 50/50 model and no-vig FanDuel, which is a market blend and incompatible as a model under our doctrine. It is a process borrow at most.
- Contamination: the README states every feature uses only prior games; not checked in code. Mild selection risk on the pick-rule switch (rules changed on 2026-12-22 after seeing 161 picks), which the repo discloses.
- Activity: very active (commits through the day of this comb). License: none, so default copyright; ideas only.
- Relevance to MOD-24: it states the gap v5 targets ("Lineups aren't confirmed... Linemate and deployment changes (like a new top-line or PP1 role) only show up after a few games") and has no lineup-state layer. A "check_news" flag fires when raw EV exceeds 15% as a crude stale-line catch. v5 supplies that information structurally from pregame snapshots; this repo does not.

### 2. drburke-droid/nhl-sog-predictor (0 stars, no license, created 2026-03-13, pushed 2026-12-23)
- The Dec 3 comb repo (its own published diagnostics included a permutation test with p = 0.834 against its strategy; RES-41 already reimplemented its borrow list). Re-seen: its documentation still carries the same classification and includes market inputs as features (a game total, a SOG prop line, a sharp-book consensus probability), K-means archetypes, and "blend 50/50 with sharp consensus" strategies selected on the evaluation walk-forward.
- Doctrine: incompatible as a model (trains on market prices). Evaluation: strategy selection on the graded data, headline yields (e.g. +22.1% on 85 bets) discounted per the SKILL's standing cautions. It lists a linemate-quality feature and a PP-goal-rate proxy for PP deployment, both trailing, neither a pregame role-state. Verdict: reject; nothing new beyond what RES-41 already ran.

### 3. chrisShort32/nhl-sog-prediction (1 star, no license, created 2026-02-05, pushed 2026-12-17)
- A well-documented daily SOG pipeline with a separate private-looking training repo and an audit file (not in the public tree). Notable: it ingests the official NHL shift chart and derives strength-split TOI (even-strength, power-play, penalty-kill, empty-net) in `shift_toi.py`. It then suggests only under bets after a Dec 2026 audit found no reliable over edge at a single book; its README says the under edge is unconfirmed until its own bet log settles.
- Evaluation discipline: the public repo contains no walk-forward results (the training repo that holds them is not published); strength is unverifiable from here. Market lines enter a betting layer with a model/market blend (EV layer), so the betting layer is doctrine-incompatible; the feature pipeline's market-independence is unknown.
- Borrow value: the shift-chart strength-split TOI construction is the one transferable data idea for checking v5's mechanism (borrow 1 below). Verdict: reject as a model, idea only.

### 4. eryn74/nhl-v1-forecasts (0 stars, no license, created 2026-11-11, pushed 2026-12-27)
- Forecast-publishing repo: daily commits of probabilities for over 0.5 to 4.5, selected highlights by a rule fixed in advance, each day's JSON hashed into a private hash chain before publication, no odds and no staking. It is a provenance pattern, not a model description; no model, features or grades are in the repo.
- Value: a public, timestamped, append-only forecast record is the same posture as our prospective bank, and could in principle be used as a free external forecaster to benchmark against, but its model is undocumented and nobody has graded it. Verdict: watch, no borrow. (Reading its forecasts as a comparator would need a grading pass that is out of scope here, and its license is none.)

### 5. xline8/nhlprediction (0 stars, MIT, created and pushed 2026-12-19)
- NHL game pricing (Poisson ratings, Elo blend, rolling calibration, a trailing shots-on-goal layer for team shot markets), walk-forward with sealed seasons, moneyline log loss 0.6784 v4 vs 0.6821 v3.1 on its combined test (claim); admits live team-total picks run about 1.6 points overconfident. Game-level and team-shot level, not a skater SOG model; nothing to inform a role layer. MIT would permit adaptation, but there is nothing to adapt. Verdict: not applicable to this row (relevant to NHL game-line lanes, not MOD-24).

### 6. rysohn/nhl-sog-model (0 stars, no license, pushed 2026-11-10)
- Team-shot (not player) model with edges vs official lines; README is a stub; no evaluation. Reject.

### 7. bchowdar00/NHL-Goalie-Saves-Model (0 stars, MIT, pushed 2026-10-16)
- Goalie saves (shot volume x save rate), chronological ~85/15 holdout, MoneyPuck data (commercial-use terms; ruled out for us), beats a train-mean baseline by about 0.21 saves MAE (claim), honest about it. Goalie prop, not skater SOG. Not applicable; its README discipline (date-ordered splits because game ids are not monotonic) is the only note. Reject.

### 8. LeSingh1/edge-nhl (0 stars, MIT, created and pushed 2026-06-07)
- Headline 92.3% accuracy, Brier 0.060, log loss 0.217 "on 15.2M synthesized lines": the lines are synthesized from game logs, so the metrics measure how well the model separates trivially-far lines, not real market prices. The scraping pipeline and training rows are private. A textbook flattering-metric repo. Reject.

### 9. mgiancola9/nhl-props (1 star, no license, pushed 2026-09-11)
- A data-ingestion scaffold (DuckDB, NHL API, MoneyPuck season-level analytics, Kalshi placeholder); the README describes ingestion only and no models or results despite the repo description. MoneyPuck is ruled out for us. Reject.

### 10. bgoldman22-code/RRMODEL (1 star, no license, pushed 2026-12-28)
- A Netlify web app whose NHL SOG component (zero-inflated negative binomial, isotonic calibration, Kelly) is described by its own audit file (dated Nov 12, 2025) as partially broken, with 35 players loaded of 400-plus expected and 0 teams. No evaluation. Reject.

Lighter-touch read (metadata plus README and NEXT_STEPS only, beyond the 10-repo in-depth cap): **erinyep/Rink-Lab-2027** ("PuckSignal", 0 stars, no license, created 2026-08-15, pushed 2026-12-27). The most process-disciplined repo seen: frozen timestamped pregame bundles with hashes, "no historical forecasts reconstructed" stated as a rule, official-boxscore scoring, and a direct Brier comparison of its team-winner model against a de-vigged market (claim: 97 games, 39/60 on a later cohort, Brier .23742 vs market .25137, "No promotion"). It is the only repo seen that applies projected lineups (complete matched lineups for 16 teams on one slate; others use "provisional scenarios") and scores skater appearances and selected nonparticipants. But its published strength numbers are for team winners, its history uses MoneyPuck data (ruled out for us), it carries no license, and I found no skater-SOG grade in what I read. It does not model a lineup-state role effect on TOI as v5 does. Verdict: watch for a published skater-prop grade; no borrow now.

Also seen, glanced at but not graded in depth: sportsdataverse/sportsdataverse-py (MIT, 141 stars): a library whose `nhl_player_props.py` makes market-free empirical-Bayes usage x matchup x game-script SOG projections and documents its own look-ahead (a single team-ratings snapshot rather than per-game as-of ratings in backtest mode). No lineup-state layer; no published grades seen. Nothing to borrow beyond the habit of stating leakage scope in the module header, which our frozen build and bank already exceed.

## Borrow list

None of these changes the frozen v5. v5 is frozen with no retuning under any outcome, so any borrow is either a diagnostic read beside the grade or a different row's work.

1. **Realized strength-split TOI as a mechanism check on the role layer** (idea from chrisShort32's use of the shift chart; unlicensed, so reimplement from the official NHL shift data on our banks, no code copied). Maps to MOD-24 as a read-only diagnostic, not a change. Settling test: on the state-known rows, regress realized total TOI and realized PP TOI on the frozen role states (mate_out, strict increment, signed pp_move, returning, F/D split) and compare the realized multipliers to the frozen ones (F 1.010 / D 1.077 for mate_out broad, etc.). If the realized TOI response disagrees in sign or is null where SOG slice gains were claimed, the slice improvement is coming from something other than TOI, which is worth knowing before the forward read. Whether our banks already hold PP TOI per player-game is not something I checked.
2. **A stale-line or "news" tripwire as the market-side cross-check of the state features** (idea from nicrocc6's `check_news`; unlicensed, idea only). Maps to the NHL-09 card layer, not MOD-24 (the card layer is where selections happen; v5 is a probability model). Settling test: on the prospective bank, among rows where the card fires a large raw-model edge, compare the share that carry a banked role-state against the share that do not; if big edges concentrate in state-known rows under v2 and shrink under v5, that is a v5 point for the forward grade; if they do not, the tripwire adds nothing. This only works if the bank records the card edge, which the row says it does for card selections; I did not check.
3. **Pre-written keep-or-kill with market log loss as one criterion** (nicrocc6's scorecard design). We already pre-register more strictly than this repo (Tier-2 bars, absolute kill rule, count floors), so this is a confirmation of the pattern, not an addition. No test needed.

## Verdict on the rest

Nothing found beats SOG-v2, and nothing found models a pregame lineup-state role layer as a TOI multiplier (the nearest, PuckSignal, applies projected lineups but publishes only team-winner grades). The closest live model (nicrocc6) ties the book on log loss on its own 1,235-prop table and fails its own CLV check; the rest are market-input models, synthetic-line metrics, stubs, scaffolds, or non-skater markets. As in the two earlier proven combs, the honest finding is that no public model beats what we run. The one useful external signal is the corroboration in item 1 of the headline: a different builder watched the market move against a model that lacks lineup news. That is consistent with RES-39's premise, but it is a README claim about a different model, not a test of v5; the forward grade stays the only evidence for v5.

## Briefs for owner contact

None. Nothing here needs a repo owner's permission; every borrow is an idea reimplemented from our own banks, and no code from an unlicensed repo is taken. I never contact anyone.

## What I did not check

- No code was read except the header of one library module; no repo was cloned or run. Every strength number above is a README or generated-summary claim.
- Walk-forward cleanliness (feature construction, scalers, fit windows) was not read in any repo; nicrocc6's "no lookahead" is its own statement.
- nicrocc6's results CSVs and train/predict source were not opened; the chrisShort32 training repo (where its evaluation lives) is not public in what I could see.
- eryn74's forecasts were not graded against outcomes, and no forecast file was opened.
- Search depth: 14 repo searches and 3 code searches (one code-search slot unused; the code-search results were mostly noise, e.g. vocabulary files, so repo search carried the comb). Short ANDed queries return few results, and several metric-term queries (brier, log loss, calibration, walk-forward) returned zero repos, which means this niche is thin on public repos that publish strength metrics in their descriptions, but also that repo-description search can miss repos that report strength only inside files. The Dec 3 comb's repo list was not on this branch, so I did not diff against it.
- I did not check how the registry's NHL-09 prospective bank is laid out beyond what the MOD-24 row text says; the borrow tests above assume what the row describes.
- The registry note for this comb is owed; I did not edit WORKSTREAMS.md.
