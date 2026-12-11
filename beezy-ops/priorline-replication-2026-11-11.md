# Workstream E — PriorLine NFL prop unders: method extraction and replication feasibility

Date: Nov 11, 2026. Source project: `seidcubro/player-prop-machine-learning-analysis-platform`
("PriorLine", priorline.io), primarily `docs/MODEL.md` (checked against code references
Nov 9, 2026) and the repo README. Our-side sources: Nov 10, 2026 NFL hierarchical
vs-market audit (`~/workspace/beezy/profitability/nfl-hier-vsmarket-audit.md`), the
BettingPros loader/props modules in `mlb-betting-fix`, GCS partition listing and
spot-checks run Nov 11, 2026, and Argon's Nov 10, 2026 props / model-improvement
directions. Read-only throughout; the author was not contacted.

## Verdict: REPLICABLE NOW — for the ROI and asymmetry claims, on banked data

The structural claim (retail-book NFL prop unders harvest a real over-shading bias)
can be tested on data beezy already banks, at a sample size comparable to the
original, with **more** usable odds-season coverage than the original had. The
per-book prices PriorLine used (DraftKings, FanDuel, BetMGM) are present as
individual rows in our BettingPros NFL partitions; they were only ever collapsed
to a consensus by our audit, never absent. Settled outcomes join from the nflverse
mirror the Nov 10 audit already verified.

Two sub-claims are **forward-only (class 3)**: CLV against each soft book's own
close (our history is one snapshot per book-day, so decision price and close are
the same number historically — CLV is identically zero, the same defect PriorLine
itself hit), and any 2025-season test at full strictness (the 2025 partitions are
postgame-flagged; the loader's documented 10-minute grace recovers nearly all of
them, but that variant has to be run and sensitivity-checked, not assumed).

It is **not** "not credible as stated." The repo is unusually honest: it publishes
its negative controls, its live record is worse than its backtest and it says so,
and its strongest numbers are the ones it did not select for. But its headline tier
ROIs (+13.3% elite, +3.6% EV elite+strong unders) are 2.0–2.4σ results whose cut
points were read off the tables they are judged on, after dozens of documented
filter searches. Individually they are consistent with selection noise. The parts
of the claim that survive a multiple-comparisons audit are the un-selected ones:
the over side losing as a whole population, blind star unders beating break-even,
and a monotone dose-response in line size. A replication with frozen thresholds
is exactly the instrument that separates those two layers, and we can run it.
That is why this is worth doing rather than either believing or dismissing.

---

## 1. The method, extracted precisely

### 1.1 Pipeline and model

- **Features (nflverse):** one row per player × market × game; previous **five
  games of the current season only** (the window stops at the season boundary —
  a hard-won fix in the repo); 60–80 features per market: recent production
  (mean / weighted mean / median / trimmed mean / min / max / SD / trend),
  role (snap share, depth-chart rank and change, carry/target share, injured
  teammates), play context (red-zone usage, air yards, YAC, EPA, expected TDs,
  `ff_opportunity`), opponent-vs-position allowances, game/venue (spread, total,
  implied team total, weather, roof, surface, rest, injury status).
- **Point models, one per market, family chosen by an expanding-window bakeoff**
  (challenger must win by > 1 SE; train/test R² gap > 0.35 flagged as
  memorization): rush attempts ridge, rushing yards + receptions elastic net,
  receiving yards random forest, passing yards/attempts/completions histogram
  GBM, TD markets Poisson/RF.
- **Distribution:** five quantile models (pinball loss at q10/25/50/75/90) per
  yardage/volume market; P(under) is read by interpolating the line on the
  quantile ladder. TD markets use a Poisson CDF off the point projection.
- **Side selection is off the MEDIAN, not the mean.** This is load-bearing:
  yardage is right-skewed, the mean sits above the typical game, and comparing
  a line to a mean "invents over value on nearly every prop." Switching to the
  median is what the author credits with fixing side selection.
- **Calibration stack (four layers, each fitted on graded walk-forward picks,
  each shipped only if it improved a held-out period):** isotonic regression on
  P(over) per market; interval recalibration of the ladder levels; median-anchor
  refit; spread calibrator (currently corrects nothing). Separately, the
  **published** probability is a per-side logistic blend
  `logit(P) = a + b·logit(model p) + c·logit(price p)`. The fitted weights are
  the most informative numbers in the repo: **unders — model +0.42, price +0.54;
  overs — model −0.48, price +0.94.** Once the price is known, a more confident
  model over is slightly *less* likely to land. Tier selection, however, is done
  on the model's own (pre-blend) edge, because re-selecting on the corrected
  probability tested worse (+3.9% → +2.9%).

### 1.2 What defines a candidate — three tier systems, and which one produced which number

The repo has run **three** selection rules, and its headline numbers come from
different ones. Any replication that mixes them is testing nothing.

| Rule | Definition | Status in repo | Headline result |
|---|---|---|---|
| **EV tiers** (original, restored) | EV = calibrated P(side) − break-even(price). Value grades: A ≥ +6pp, B ≥ +3pp, C > 0, D < 0. "Elite+strong" = A+B. | Live again (`GAP_TIERS=0`); tiers were cut on EV before Sep 27, 2026 and again after the head-to-head below | **EV elite+strong unders: n=2,931, hit 53.8%, ROI +3.6%, +104.5u** on identical rows (8,548 graded backtest rows, 2023–2025). EV published board (all tiers/sides): n=4,638, +1.9% |
| **Gap-rank tiers** (Sep 27 – Nov 2026) | Within each market, rank the board by `gap = \|median − line\| / max(\|line\|, 0.5)`; elite = top 20%, strong = next 20%, medium = next 20%, small = rest. Direction fitted per market (rushing yards ranks narrowest-first). Market needs ≥ 10 rows. | Was live; per the Nov 9, 2026 record table it produces elite 52.7% vs 51.6% needed (+1.1pp) on 3,094 picks, everything else below its price, board −1.3pp overall | On the full graded record (11,480 picks, 8,548 backtest + 2,932 live) elite is the only tier above water, by ~1 point |
| **\|z\| ladder tiers** (research, `backtest_gap_system.py`) | z = (median − line) / SD of the player's own recent games (window spread, NOT the quantile-ladder spread — using the ladder's spread shrank every z by 1.4–1.9× and was the costliest bug in the project). Asymmetric bars: **elite: under \|z\| ≥ 1.0, over \|z\| ≥ 1.5; strong: under ≥ 0.75, over ≥ 1.0**; medium 0.5/0.75; small 0.25/0.375. Receiving yards floored at \|z\| ≥ 0.75 both sides. Width floor + 6-SD ceiling guard the denominator. | The walk-forward research table; the author states the cut points "are read off the table above, which means they are fitted to it" | **Elite: n=298, hit 60.7% vs 53.9% break-even, ROI +13.3%** (walk-forward on 7,835 priced props). Median/window variant (elite+strong equivalent population): n=1,558, hit 59.1%, ROI +11.0% |

Additional live-now detail (from Week 10, 2026): strong/medium were re-cut on
**price** across all markets together (the book's favourites among his picks);
the author reports they do **not** beat their price (replayed: elite→small by the
price cut = 65.0% / 62.3% / 52.9% / 49.8% — note the top two are the model's
*favourites*, i.e. mostly overs at short prices, which is a different population
from the under tiers). **Best-bet flag = an under in elite or strong**, one
condition: side must be under. Anytime TD is projected but never priced (the
market ranks scorers better than the model, AUC 0.769 vs 0.758; model-edge TD
bets returned −25% on 57 bets).

### 1.3 Markets, books, timing, staking

- **Markets priced:** 11 — rush attempts, rushing yards, receptions, receiving
  yards, passing yards, pass attempts, completions, passing TDs, rushing TDs,
  receiving TDs, anytime TD (never priced). Results concentrate in the four
  volume markets. With the rec_yds floor applied, his per-market table is:
  receptions n=527, +12.5%; rush attempts n=242, +9.3%; receiving yards n=322,
  +6.7%; rushing yards n=153, +4.7%. **Passing yards is excluded from the
  star-under strategy (−10.0%)** — the shade story is a counting-stat story.
- **Books:** DraftKings, FanDuel, BetMGM via The Odds API. All three are
  ParlayAPI-carried for our live leg, and all three are individual books in our
  banked BettingPros partitions (book ids 12 / 10 / 19).
- **Timing:** prices are **bought near kickoff** (~9 Odds API credits per game
  is why). A closing job buys a game's prices when kickoff is within 90 minutes
  and rebuilds the board; a Friday job prices Sunday's slate early so the board
  is live, refreshed near kickoff. Picks are graded against "the price it was
  offered at" — a single near-kickoff price per pick, not an open, not a screen
  of intraday prices. Which of the three books' price grades a pick when they
  differ is not pinned down in MODEL.md (the star-under analysis is reported at
  "best price" and "average price" variants, §2.3) — a genuine extraction gap,
  and one our replication closes by grading per book.
- **Staking:** flat 1 unit per pick. ROI is mean profit per unit staked; results
  are reported in units (+104.5u on the EV arm). No Kelly, no tier-weighted
  staking anywhere in the doc.
- **Validation discipline (his):** forward-only training (models refit on
  earlier data only, historical record rebuilt that way), changes adopted only
  at > 1 SE improvement, placebo controls on corrections, slate-clustered
  bootstrap for uncertainty (per-pick SEs "overstated everything"), and a
  stated rule that a strategy must be positive in each season, not just pooled.

### 1.4 Structural vs predictive — the decomposition that decides what we replicate

**Genuinely structural (price harvesting; no forecasting skill required):**

1. **The under side itself.** Blind unders hit above 50% raw in every market;
   blind *star* unders (biggest lines) hit **55.4%**, model-filtered star unders
   **55.8%** — a 0.4pp difference the author himself calls noise: "the edge is
   structural, not predictive. My models aren't what makes this work."
2. **The dose-response.** Sorted by line size, under edge rises monotonically:
   largest quarter +3.3%, largest half +2.4%, smallest half −1.3%, smallest
   quarter −3.1%. A 1-df trend in a model-free variable (line size) is the
   hardest result in the repo to manufacture by data mining, and it matches the
   stated mechanism (public money backs star overs; books shade those lines up).
3. **Right-skew / median mechanics.** Lines are set near a mean-like centre of
   a right-skewed distribution; the typical game lands under it. This is a
   property of the line-setting convention, not of any model.
4. **Market-error dominance.** Inside every disagreement band, the book's line
   lands closer to the outcome than his median, and the gap grows with the
   disagreement (at avg disagreement 21.7: line error 31.95 vs model 36.02).
   "The profitable picks come from being right about which way the book leans,
   not from out-predicting it." A residual model trained to predict the line's
   error had **negative R² in every market**.

**Predictive modeling in disguise (wearing structural clothing):**

1. **The model stack is a real forecasting system** — per-market ML on 60–80
   nflverse features, quantile ladders, four calibration layers. The tiers are
   model-confidence selection: |z| and EV both rank by how far *the model's*
   median sits from the line. The structural story says the shade is biggest on
   big-name lines; locating it pick-by-pick still uses the model as the
   measuring instrument.
2. **But the instrument's marginal contribution is unproven by his own best
   test** (55.8% vs 55.4% blind). What the model demonstrably adds is ranking
   polish (AUC 0.547) and honest probabilities after calibration — the
   isotonic layer alone moved the board from −0.5% to +0.6%. Calibration is
   measurement hygiene, not forecasting edge.
3. **The published-probability blend is an admission in equation form:** the
   market price gets weight +0.54 (unders) / +0.94 (overs) against the model's
   +0.42 / **−0.48**. On overs the model is anti-information once price is
   known. Any replication that imports his tiers without his calibration stack
   is importing the pre-calibration version whose EVs were ~14pp too high —
   the version that lost money.

**Replication consequence:** the claim to test is not "his model wins." It is
"a frozen under-selection rule, applied at named retail prices, beats
break-even, and beats a model-free star-under control by enough to justify the
model layer." The design in §4 therefore includes the blind control as a
co-primary arm, not a footnote.

---

## 2. Statistical assessment of the asymmetry

### 2.1 The three headline numbers, with their real precision

Per-bet return SD at typical prop prices (≈ −110 to −115, decimal ≈ 1.87–1.91)
is ≈ 0.95 units. Naive per-pick standard errors (slate clustering widens them;
his own slate bootstrap on the comparable star-under variant gives
+3.3% [+0.2, +6.1], i.e. SE ≈ 1.5pp at similar n):

| Claim | n | Point est. | Approx. SE | z vs 0 | Reading |
|---|---:|---:|---:|---:|---|
| EV elite+strong unders ROI | 2,931 | +3.6% | ≈ 1.8pp (≈ 2.2 clustered) | ≈ 1.6–2.0 | Marginal. Clears zero only without clustering |
| \|z\|-ladder elite ROI (hit 60.7% vs BE 53.9%) | 298 | +13.3% | ≈ 5.6pp | ≈ 2
...[truncated 17467 chars]