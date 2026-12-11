# RES-08 — Consensus-outlier harvesting, stage-1 offline replay

**Work item:** RES-08 (consensus-outlier replay). "P4" is the path label inside
Argon ruling RUL-20261116-profitable-markets-paths (Q2 Rank 1, spec at Q3 item 1).
**Run:** Nov 16, 2026, at Luc's direction. Stage 1 only; stage 2 (14-day forward
shadow) was not dispatched and, per the ruling's gate, does not proceed on this
record.
**Code:** `scripts/p4_consensus_outlier_replay.py` + `tests/test_p4_consensus_outlier_replay.py`
(branch `feat/res-08-p4-consensus-outlier-replay`, PR opened unmerged).
**Panels:** Action Network backfill (BNK-11) for prices; banked outcome masters
for settlement. Every number below names its panel.

## Verdict

**KILL — the ruled kill criterion fires on the ROI prong at every delta, and the
test also fails its own sample bar.** On the Action Network closing-snapshot
panel, the sharp-anchored leave-target-out rule (config A, the ruled form)
produced at most **859 settled triggers** (δ = 0.03) against a sample bar of
**2,500** (dates 241 ≥ 150 and leagues 4 ≥ 4 both met; the trigger count is
34% of the bar). Pooled game-clustered ROI by delta: **+2.36% at δ = 0.03,
−5.54% at δ = 0.04, +2.96% / +3.53% / +5.59% / +6.87% / +8.49% at δ = 0.05–0.09**,
but the 95% lower confidence bound is **below 0 at every delta** (−5.5% to
−27.5%). The criterion kills if ROI < +2.0% **or** its lower CI < 0.0% at every
delta: the CI clause fires at all seven non-empty deltas, and the ROI clause
also fires outright at δ = 0.04. The CLV prong is **not measurable on this
panel** (see caveats) and is not needed for the verdict; the ROI prong is
sufficient under the ruling as written.

What this does and does not settle:

- It kills the strategy **as testable on a closing-state board**. At the close,
  books have converged: across sampled 4+ book groups the median within-group
  implied-probability range is **2.7pp**, and a trigger needs a book sitting
  ≥ 3pp beyond a de-vigged consensus that already sits ~3pp inside the raw
  prices (the vig offset). The phenomenon the path targets — a stale or soft
  quote standing away from a sharp consensus — is intraday by nature, and a
  once-a-day closing snapshot is the worst vantage point for it.
- It does **not** falsify the intraday form of the strategy. This panel cannot
  express quote age, staleness, or entry-versus-close CLV at all. The wave-2
  evidence (+4.7% sharp-anchored vs −2.7% average-anchored) came from intraday
  screens; nothing here contradicts or confirms it.
- Per the ruling, stage 2 was gated on a stage-1 pass. There is no pass, so
  stage 2 does not proceed on this record. The live decision item is whether
  to re-spec stage 1 on an intraday panel (OddsAccum snapshot banks, or the
  AUT-01 funnel's own dislocation records) rather than treat the path as
  closed. That call is Luc's, with Argon if wanted.

## Headline results (Action Network panel, config A — the ruled form)

Flat 1-unit stakes at the target book's quoted price; game-clustered (CR1)
standard errors; edge = pfair − pbook ∈ [δ, 0.10]; anchor dispersion ≤ 0.06.

| δ | n | dates | ROI | 95% CI | hit rate |
|---|---|---|---|---|---|
| 0.03 | 859 | 241 | +2.36% | [−5.47%, +10.20%] | 50.9% |
| 0.04 | 429 | 145 | −5.54% | [−15.98%, +4.89%] | 46.9% |
| 0.05 | 257 | 97 | +2.96% | [−9.77%, +15.68%] | 49.4% |
| 0.06 | 175 | 61 | +3.53% | [−11.85%, +18.92%] | 49.7% |
| 0.07 | 115 | 43 | +5.59% | [−12.20%, +23.39%] | 49.6% |
| 0.08 | 75 | 33 | +6.87% | [−16.71%, +30.45%] | 49.3% |
| 0.09 | 39 | 20 | +8.49% | [−27.48%, +44.46%] | 48.7% |
| 0.10 | 0 | 0 | — | — | — |

The δ = 0.10 cell is empty by construction: with the edge gap capped at
≤ 0.10, the top delta is a single point, not a band. Rising point estimates
with δ are what selection on a noisy anchor produces mechanically (bigger
claimed edge = bigger anchor error share); the confidence intervals, which
widen as fast as the estimates rise, are the honest read. The second-largest
sample (δ = 0.04) is negative, and no delta's interval excludes zero.

### Per-league, config A

| league | δ = 0.03 n | ROI | 95% CI lo | δ = 0.04 n | ROI |
|---|---|---|---|---|---|
| NBA | 530 | +3.19% | −5.83% | 248 | −3.95% |
| MLB | 231 | −1.02% | −12.68% | 138 | −0.59% |
| NFL | 74 | +7.25% | −49.16% | 38 | −36.16% |
| NHL | 24 | +1.64% | −39.34% | 5 | +11.48% |

NBA is the only league with a meaningful sample, and it straddles the bar the
same way the pool does. NFL's 74 bets sit in 5 game clusters and NHL's 24 in
23; neither league's read carries information beyond "rarely fires" (see
panel-shape notes). No per-market cell at δ = 0.03 has a confidence interval
excluding zero in either direction except MLB hits_allowed (n = 10, +79%,
noise-grade) and MLB stolen_bases (n = 40, +8.06%, lower bound +0.02%, a
graze). The volume markets: NBA rebounds n = 200 (+1.36%), NBA assists
n = 153 (+3.56%), NBA threes n = 151 (+6.29%), MLB hits n = 97 (−4.03%),
NFL receptions n = 61 (+0.51%).

### The control (first-class output, as ruled)

The no-model control — the identical trigger anchored on the plain market
average (all quoted books including the target, equal weights, de-vigged) —
fired **2 bets in total** across all deltas (n = 2, ROI −10.0%, no interval
computable). The control arm is degenerate on this panel, for a mechanical
reason: the anchor includes the target's own price, and the comparison is a
de-vigged average against a vig-inclusive target price, so a bet needs a
> 3pp true outlier against the whole market including itself, at a converged
close. That essentially never happens. Consequence, stated plainly: **the
wave-2 anchor contrast (+4.7% sharp-anchored vs −2.7% average-anchored) cannot
be reproduced or refuted on this panel, because the average-anchored arm is
empty here.** The sharp anchor's 859 triggers against the control's 2 do show
the anchor choice changes what fires by orders of magnitude; they do not show
the sharp anchor's selections are good — the ROI table above is that test,
and it fails the bar.

### Anchor-form sensitivity (config B) and eligibility sensitivities

Config B (leave-target-out over the five real books only, equal weights — no
AN consensus/open series in the anchor) fired more and scored the same:
δ = 0.03 n = 1,455, ROI +2.47% [−2.89%, +7.83%]; δ = 0.04 n = 714, −4.39%;
δ = 0.05–0.08 between −0.46% and −3.99%; lower CI below 0 at every delta.
Including AN's consensus/open at 2x (config A) cut trigger volume by ~40%
without improving ROI: the AN consensus series tracks the real books closely
enough that doubling its weight mostly pulls the anchor toward the target's
own level.

- Strict eligibility (≥ 5 total books, config A): δ = 0.03 n = 627, ROI
  +4.64% [−4.27%, +13.55%]; δ = 0.04 n = 305, +0.38%; δ = 0.05 n = 195,
  +6.84%. Same verdict shape.
- Relaxed eligibility (≥ 4 total books, ≥ 2 real books): config A δ = 0.03
  n = 1,384, ROI +2.55% [−3.17%, +8.27%]; δ = 0.04 n = 610, −1.19%;
  δ = 0.05 n = 330, +5.23% [−5.89%, +16.35%]. Still short of the sample bar
  and the kill prong still fires at every delta. Config B under relaxed
  eligibility is the largest sample this panel can produce under any variant
  (δ = 0.03 n = 4,070, over the 2,500 bar) and it fails the ROI bar outright:
  +0.88% (< +2.0%) with lower CI −1.50%. So the two failures are independent:
  the sharp-anchored form cannot reach the sample bar on this panel at any
  eligibility tested, and no anchor/eligibility variant reaches the ROI bar
  at any delta.

### Descriptive splits (not ruled gates; reported because they are the mechanism)

- **Side split, config A at δ = 0.03:** overs n = 458, ROI **−6.34%**
  [−18.87%, +6.19%]; unders n = 401, ROI **+12.30% [+2.50%, +22.11%]**. The
  pooled positive point estimate is entirely an under-side artifact, and the
  under slice is the only cell in the replay whose interval excludes zero in
  the positive direction at meaningful n. It is a **post-hoc split, not a
  pre-registered gate**: it does not change the pooled verdict, and it is
  exactly the kind of cell that multiplicity produces in a grid this size.
  Read it as a hypothesis with a mechanism (at the close, books shade overs
  toward public demand, so a "cheap over" against consensus is systematically
  a trap while soft unders can be genuinely stale), worth pre-registering if
  the path is ever re-spec'd — not as a found edge.
- **Winner's-curse check:** on config A's δ = 0.03 selections, the anchor's
  mean fair is 0.547 against a realized hit rate of 0.509. Selecting on
  (anchor − book) selects the anchor's own errors; the ~3.8pp gap is the same
  signature LAD-04 and LAD-05 measured on the alt-rung surfaces.
- **By target book, config A at δ = 0.03:** DraftKings n = 98, +17.31%
  (lower CI +1.94%, the only book cell excluding zero; small-n, descriptive);
  FanDuel n = 118, +3.49%; BetMGM n = 235, −2.33%; bet365 n = 352, +3.86%;
  Caesars n = 56, −15.89%.

## Method as run

- **Market unit:** one (slate date, event, player, market, line) group. A book
  counts only if it quotes **both sides at that same line**. Books disagree on
  the line itself for most player-markets, which fragments groups: of 987,215
  groups panel-wide, 137,141 (13.9%) met eligibility. This fragmentation, not
  trigger rarity alone, is the main sample-bar constraint.
- **Eligibility (primary):** ≥ 4 two-sided books in total and ≥ 3 real books.
  The ≥ 4 figure is the ruling's own coverage language for the path; the
  ≥ 3-real sub-rule is this replay's operationalization (a target needs ≥ 2
  other real books in its real-only anchor) and is sensitivity-tested above.
- **Anchor (config A, the ruled form):** leave-target-out weighted mean of the
  other books' de-vigged side probabilities. Standing doctrine's sharp set is
  Pinnacle / Novig / ProphetX at 2x; **none of the three exists in the AN
  panel**, so the sharpest available references — AN's own consensus series
  (book 15) and opening series (book 30) — carry the 2x weight, real books 1x.
  This substitution is the single largest deviation from the ruled form and is
  flagged as such: the AN consensus is itself a cross-book average, not an
  independent sharp book, so config A is "consensus-anchored," not
  Pinnacle-anchored. Config B (real books only) bounds the substitution's
  effect; it does not change the verdict.
- **De-vig:** per book pair, Power (the house `log` method, verified to
  machine precision against `mlb_core.odds.utils.devig_two_way`) when either
  side's raw implied probability is ≤ 0.35 or ≥ 0.65, proportional otherwise.
- **Trigger:** target ∈ {DraftKings 68, FanDuel 69, BetMGM 75, Caesars 123,
  bet365 79}; pfair − pbook ∈ [δ, 0.10] for δ ∈ {0.03, …, 0.10}; anchor
  dispersion (max − min of anchor books' de-vigged side probs) ≤ 0.06. Both
  sides of a group can fire, at multiple books; each (group, book, side) is
  one trigger, matching the sample bar's counting.
- **Settlement:** flat 1 unit at the target's quoted American odds; win/loss
  on the realized stat vs the line; exact-line pushes return 0; DNP players
  void (excluded, counted). Inference is game-clustered CR1 throughout.
- **Outcomes, by league (all banked; no live pulls):** NBA —
  `NBA/player_boxscores_master.csv` (points/rebounds/assists/threes made;
  pra/pr/pa as sums). NHL — `NHL/skater_boxscores_master.csv` (shots on goal,
  points, assists) + `NHL/goalie_boxscores_master.csv` (saves). NFL —
  `NFL/nflverse/player_stats_*.parquet` dated via `NFL/nflverse/schedules`;
  tackles_assists = solo + with-assist + assist columns. MLB —
  `Statcast/statcast_master.parquet` PA-terminal rows for batter
  hits/singles/doubles/triples/home runs/total bases and pitcher strikeouts/
  hits allowed/pitching outs (outs via the outs_when_up delta within a
  half-inning, events-map fallback for a game's final PA)/walks allowed, plus
  `Scoring/sb_boxscore_master.csv` for stolen bases and the batter
  MLBAM→name crosswalk.

## Data-shape caveats (what the AN panel cannot support, stated not approximated)

1. **Quote age ≤ 15m and "≥ 30m pre-game": NOT MEASURABLE.** The AN panel is
  one closing-state snapshot per (league, market, date) with no timestamps.
  Nothing in this replay approximates intraday timing; entries are evaluated
  at the close, which is the state the ruled T-15m snapshot would be compared
  against, not a substitute for it.
2. **Price-ratio CLV: NOT MEASURABLE on this panel.** Entry price and closing
  price are the same board by construction, so CLV against this panel's own
  close is identically zero. No other banked panel carries intraday snapshots
  for these leagues and markets at this breadth (BettingPros panels are
  NBA/NHL player props at snapshot cadence for a different window; OddsAccum
  coverage is the Odds API book set, not this one), so no honest CLV number
  exists for stage 1. The kill verdict above therefore rests on the ROI prong
  alone, which the ruling makes sufficient ("ROI < +2.0% **or** lower CI <
  0.0%"). Verdict strength: the ROI prong is measured on 859 clustered bets,
  below the design's own 2,500-trigger power target, so the correct reading
  is "fails the bar as specified, on an underpowered sample, on the panel
  least favorable to the strategy" — a kill of this stage-1 as specified, not
  a proof that no intraday form can work.
3. **Leagues scored: 4 of the panel's 14.** NCAAB, WNBA, NCAAF and the soccer
  leagues have **no banked outcome source** in the warehouse, so they cannot
  be settled and are excluded. The sample bar's "≥ 4 leagues" is met exactly
  (NBA, NHL, NFL, MLB), not exceeded.
4. **NFL panel shape:** the AN scoreboard surface returns a rolling featured
  board (~21 players, ~10 events) that the harvest banked under every
  calendar date. Only partitions dated on a player's actual game date resolve
  (59 of 149 dates have any resolved player); the rest are the same upcoming
  board on non-game days. NFL contributed 29,739 eligible groups but only
  2,396 resolved (8.1%), and its triggers concentrate in a handful of games.
  NFL numbers are panel-shape artifacts as much as strategy reads.
5. **MLB panel shape:** BNK-11's MLB shards banked 112 dates, concentrated at
  season starts (from 2024-03-20), not full seasons. MLB reads are
  early-season reads. Separately: AN's `walks` market is pitcher walks
  allowed (verified by player-day composition, ~24 pitchers/day); rbis, runs
  scored, and earned runs are excluded because they are not derivable from
  the banked pitch master without runner-responsibility tracking.
6. **Identity resolution:** NBA/NHL outcomes join by normalized name + date
  candidates + team filter against the masters. NBA ambiguous cases (same
  player resolvable on two candidate dates, e.g. two-game series on
  consecutive days) are dropped and counted (3,713 groups), as are MLB
  doubleheader player-days (344). NBA resolution 90.6% of eligible groups,
  NHL 79.4%, MLB 92.9%.
7. **The anchor substitution (again, because it bounds the verdict):** with
  no Pinnacle/Novig/ProphetX in-panel, "sharp-weighted" here means
  AN-consensus-weighted. A stage-1 rerun on a panel carrying a true sharp
  book could legitimately differ; that is a different test, not a correction
  to this one.

## Coverage accounting (Action Network panel)

| league | AN rows | groups | eligible | resolved ok | DNP void | ambiguous | unresolved | no stat |
|---|---|---|---|---|---|---|---|---|
| NBA | 1,864,006 | 375,199 | 46,094 | 41,779 | 87 | 3,713 | 515 | 0 |
| NHL | 1,223,724 | 164,275 | 30,054 | 23,856 | 13 | 2,369 | 3,816 | 0 |
| NFL | 1,075,333 | 256,168 | 29,739 | 2,396 | 0 | 0 | 27,343 | 0 |
| MLB | 1,308,604 | 191,573 | 31,254 | 29,046 | 0 | 344 | 942 | 922 |
| total | 5,471,667 | 987,215 | 137,141 | 97,077 | 100 | 6,426 | 32,616 | 922 |

Markets in scope: NBA points/rebounds/assists/threes/pra/pr/pa; NHL
saves/shots_on_goal/points/assists; NFL 15 passing/rushing/receiving/kicking/
defensive counting markets (longest_* excluded — nflverse weekly stats carry
no longest-play fields); MLB 11 markets listed under Method. Milestone
(one-sided) markets and game lines are out of scope by the ruling's design.

## Bottom line for the queue

RES-08 stage 1 is a KILL as specified, on the ROI prong, with the sample bar
also unmet and the CLV prong unmeasurable on the only panel broad enough to
run it. The result pattern (positive point estimates that never clear their
own intervals, an under-side-only artifact, a winner's-curse gap between
anchor fair and realized hits) matches LAD-04/LAD-05's alt-surface findings:
on closing prices, apparent soft outliers are mostly anchor error. The
strategy's live hypothesis is intraday staleness, which no banked panel can
currently test at breadth; if Luc wants the path kept alive, the honest next
step is a re-spec'd stage 1 on intraday snapshots (or folding the question
into the AUT-01 live window's dislocation records), not a stage-2 shadow
launched off a failed stage 1.
