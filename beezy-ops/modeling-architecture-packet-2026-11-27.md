# Consult: modeling architecture for the BettingPros historical odds library

You are the architecture reviewer for a sports betting engine whose mission is
to make its owner money (live Kalshi RFQ market-making plus model-gated taking
at recreational books). Decide the modeling architecture for a newly completed
historical odds library. Name what to build first, what to build never, and the
pre-registered bars the first build must clear. Judge the two candidate
architectures at the end against each other and pick, or specify a hybrid with
an exact first-build scope.

## The data (profiled Nov 27, 2026; all numbers verified against the files)

- 174,927 daily parquet files, 2.06 GB, 20,875,690 rows, 239 market folders,
  7 sports, in GCS prefixes Odds/bettingpros_*. Two stable schemas with zero
  drift across all eras: props (24 cols) and games (18 cols). 0.0% nulls on
  player_id, player, line, odds, book, event_id in every non-empty sample.
  Internal row dates match filenames; player_id is stable across eras.
  In-season series are current through 2026-11-26 and a daily banker still runs.
- Depth: NBA core props from 2021-10-01 (1,423 daily files), NHL core from
  2022-10-01 (1,150), NFL core ~993. NCAAB is the largest untouched pool:
  4.97M rows. The panels are ODDS ONLY: per book, per market, per day — line
  and price snapshots. They contain no outcomes; any label needs an outcome
  join from elsewhere (we hold settled ledgers and banked results in-repo).
- Hazards (already handled by an exclusion/repair manifest; do not re-litigate):
  four series are empty across their whole history (NFL first-team-penalty,
  shutout, special-teams TD; NCAAF longest field goal) plus coin-toss and 49
  draft-special placeholder folders: excluded. NHL puck line changes folders
  on 2026-11-19 (unified at read). The team column is the player's CURRENT
  team, not point-in-time: joins key on player_id only. 13 glitch rows carry
  odds below -100,000: filtered. NHL blocked shots files exist from 2022 but
  are mostly empty markers before 2026: pre-2026 is no-panel. NCAAF props are
  2026-season only. NFL leader props cover only 8-56% of game dates.
- Era depth varies hard: fall 2021 "consensus" rests on ~3 independent books
  (two apparent books are skins of BetMGM and BetRivers); NHL goals had 2 books
  in Nov 2022 vs 14 in 2026. Any consensus feature must count independent
  books, and any gate must be era-aware.

## Where the program stands (do not propose reviving the dead)

- Served today: trained NHL models via predictions files; blend weights live
  (NHL saves 0.35, SOG 0.29, goals 0.37, assists 0.34; steals 0.00, blocks
  0.03; NBA points 0.06, threes 0.07, PRA 0.06 provisional). XGBoost NBA/NFL
  models exist but were never served (no banked record).
- Killed by walk-forward backtests on this library's core (Nov 25, 2026):
  NBA assists, NBA combos, NBA threes, NHL goals (as a taker family), NHL
  alpha(x). NHL assist split was adopted. NHL saves has a walk-forward bank
  of 349 graded rows toward a promotion gate of n>=400, decision Dec 21, 2026.
  Turnovers are probed through Dec 3 and were posted nowhere on day 1.
- Standing doctrines: (1) probability-first — the take gate is our calibrated
  probability vs the best available price net of costs; market disagreement
  is a witness, never the trigger; no family has yet earned probability-only
  gating at full weight. (2) The one provisional +EV taker class is a
  conjunction: model EV >= ~4% AND price beats consensus >= 1pp AND a sharp
  witness not against AND main-line-or-easier AND the cell not historically
  cursed (test +8.80%, fit only +1.55%). (3) Novig x NHL shots-on-goal is
  refused outright as a taker lane; harder-than-main alternate rungs are junk.
- Validation discipline already in force: fit and grade windows are separated
  and pre-registered (most recent program: fit Nov 2-15, grade Nov 16-25
  untouched, calibration slope must land in [0.75, 1.33]); coder-reported eval
  numbers are never trusted without an independent re-run.
- Binding business hurdle: combined net profit >= $500/month sustained two
  consecutive months by Feb 14, 2027. Modeling work must trace to money:
  better fair values for the RFQ pricer, better take gates, or a new priced
  family. Research that cannot name its money path is out of scope.

## Candidate architectures to judge

A. Market-relative value models. Learn, per family, how individual books'
lines/prices deviate from the independent-book consensus and which deviations
predict closing position and outcomes. Output is a calibrated adjustment to
consensus probability, consumed by the existing conjunction gate and by the
per-book price-basis shopping we already know matters (a prior study showed a
bettor's edge was his price basis, not his projections: at his prices assists
+7.29%, regraded at closing consensus -1.88%).

B. Outcome models with market features. Predict prop/game outcomes directly
(player stat distributions, game margins/totals) using the panel as features
(consensus line, dispersion across independent books, book-specific offsets,
era depth) joined to outcomes, augmenting or replacing the current prop
models whose features are box-score based.

## Decisions needed back

1. A, B, or a hybrid — with the exact first build: family/families, target
   variable, label construction including the outcome join, feature list
   (respecting that panels are daily per-book snapshots), and model class.
2. The walk-forward design for this library specifically: split scheme,
   era handling, independent-book depth floor, and the pre-registered
   pass/kill bars (calibration, edge vs closing consensus, minimum n) the
   first build is judged on before anything is served or staked.
3. Sequencing after the first build, and what evidence would change the order.
4. Anything in the hazard list or the killed list you would treat differently,
   with reasons.
