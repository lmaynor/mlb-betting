# Argon packet: where the next profitable markets come from — diagnosis and a path list to check

Date: Nov 16, 2026. The owner asks three things: are there other paths to push,
creatively, toward profitable markets with good coverage; do we need more data
sources; and what is actually the problem, given a large research and quant output
and a thin proven-edge portfolio. Below is our evidence base, our diagnosis, and a
candidate list. Rule on all of it: rank, kill, amend, and add anything we missed.

## The scoreboard, honestly

One statistically proven edge: NHL saves (blend c +0.75, t 7.3, n=7,350; log loss
0.6879 vs market 0.6920), and it is decaying (ROI +12.2% in 2024, -1.5% in 2025);
promotion decision Dec 21 at n=400. One verified near-edge: NHL SOG (model log loss
0.6806 vs Pinnacle close 0.6823, n=16,267; soft-layer ROI +5.1% [+0.2, +10.0] at the
3-12pp gate, n=1,653), not yet in the production trained bundle. Everything else is
gated, in shadow, or dead:

- NBA points/rebounds/threes: historical +5-6% median ROI 2022-25, blend c decays
  ~40% across the window, and the Oct-Nov 2026 forward audit loses at nearly every
  bin. Dec 15 confluence gate (n=75). An accelerated walk-forward backtest with a
  separately judged forward window was dispatched tonight, plus a PRD-04 shadow week
  that started tonight.
- NBA assists / PRA: dead forward (ROI -18.8% n=133 / -26.5% n=107).
- Kalshi resting seat (NOV-04): KILLED Nov 11 on your own pre-registered test —
  Prong 2 pickoff +6.71pp vs the <= +2.0pp bar, n=49. Responder seat permanently
  closed before that (measured negative).
- Novig maker study (NOV-03): running paper-only to Nov 28 (first fills banked).
- Autopilot Phase 0 (AUT-01): consensus-confirm CLV clears (+2.88% pooled) but
  post-entry drift is negative in every market on the coded population; the 14-day
  live shadow started tonight; a separate consult on the drift/classification
  contradiction is with you in parallel.
- Alt ladders: the fade-the-deviation version is dead with controls (SOG fade ROI
  -6.9%, no better than a coin flip); the model-distribution version (price the
  +150 to +300 rungs from our own distribution, rebounds and SOG first) was
  dispatched tonight. On Novig's true ladders, tail deviations are smaller than at
  the main line and rung overround rises from ~2pp to ~8-9pp.
- Soccer state-space, Prelec de-vig, DEC-03, minutes arms: all tested, all no
  promotion, each on its own pre-registered bars.
- Game lines in every sport: closed on a two-instrument null (our sweeps plus an
  independent 16-source adversarial survey reached the same conclusion).

## Our diagnosis (check this, do not just accept it)

The constraint has rarely been ideas or model quality. The failures cluster in
three places:

1. Forward decay and adverse selection, not discovery. Edges that verify
   historically decay forward (saves, the NBA trio, assists), and execution-side
   tests die by pickoff/drift (resting seat, autopilot drift). The market adapts;
   an edge's shelf life looks like weeks to a season, so the RATE of finding and
   the speed of harvesting may matter more than any single find.
2. Sample starvation on the structurally promising surfaces. RES-06's bake-off
   panel had 7 game dates against a 35-date bar. The first-basket family only
   became gradeable once banking was provisioned (Nov 13; interim read at n=150
   priced+settled, grade at n=300). Retail alt ladders remain untestable: no
   banked feed carries DK/FD alt rungs, and the one feed that does (BestBook) is
   gated on a browser cookie only the owner can supply.
3. Measurement gaps we created ourselves. No depth is banked anywhere, so fill
   realism and slippage bars are untestable (AUT-01 named gap). Until tonight the
   site had no Web Analytics, so human demand was unmeasured. Several surfaces
   were screened for a year against the sharp close before the owner's Nov 11
   doctrine correction (the soft layer is the opponent; the close is a yardstick),
   which undercounted soft-class candidates by construction; the retro-check under
   the corrected benchmark reversed zero verdicts but reclassified one (WNBA
   in-play, a beat at n=83).

On data sources specifically: our feed is ParlayAPI ($20/mo, 100k credits,
WebSocket, Kalshi/Novig coverage). The Odds API ($30/mo) is a benched fallback.
PropLine is in a gated trial evaluation. The one paid item we evaluated and
rejected was Pinnacle history via The Odds API historical credits, because our
own multi-book consensus measured sharper than Pinnacle's close (0.6815 vs
0.6823 on the SOG panel) — the paid yardstick was worse than the free one. The
known source gaps are specific, not general: archived BestBook (cookie-gated,
$0), OddsAccum full-tier NBA alternates (turned on tonight), Kalshi/Novig depth
and tape (not exposed on our current routes), and decision-time live/in-play
prices (nothing banked).

## The candidate paths (our list — rank, kill, amend)

P1. Novig maker expansion. NOV-03's falsification study runs to Nov 28. If it
    passes, making markets on a 0%-fee venue with our fairs is a structural seat,
    not a signal. Extensions: NBA markets, longer quoting windows, saves-anchored
    quoting. Coverage: Novig v3 API, our own subaccount, live today.
P2. First-basket / first-TD classifier. Banking has run since Nov 13 (prices at
    T-120/T-30/T-5, outcomes derivable back to 2019 NBA / 2018 NFL). The grading
    build is the only missing piece; bars are pre-registered (at n=300: Decision 1
    beats base rates by >= 0.02 LL, blend beats book-only by >= 0.010 LL,
    top-choice staking >= +3% ROI; interim read n=150). Coverage: thin by nature
    (one carrier for first basket; player_1st_td has full book lists).
P3. Alt-rung model-distribution surface. In flight tonight (see scoreboard). If
    the tail test confirms on Novig rungs, ladders become a selection product;
    DFS milestone ladders (Sleeper/Underdog) are a second, one-sided surface.
P4. Consensus-outlier harvesting with no sport model. The Kaunitz pattern,
    validated in the wave-2 sweep only in its sharp-anchored form (SportsLabs:
    +4.7% ROI anchored on a Pinnacle fair; -2.7% anchored on the market average).
    Our anchor candidate is our own consensus, which out-measured Pinnacle's
    close on the one panel where both exist. The rule (bet the best soft price
    when it beats the anchored fair by a set gap) needs no player model and runs
    on any market with >= 4-book two-sided coverage in the ParlayAPI panel —
    the broadest coverage of anything on this list, including sports we do not
    model at all.
P5. In-play markets. The retro-check's one reclassification was WNBA in-play, a
    soft-class beat at n=83 against a live-midpoint benchmark. ParlayAPI claims
    sub-5s WebSocket latency. Nothing is banked at decision time for live prices;
    this is a banking-first path with a small proven hint behind it.
P6. Cross-exchange dislocation. Same event priced on Kalshi, Novig, and ProphetX
    simultaneously; AUT-01 is building adjacent machinery. Honest sizing needs
    depth/tape we do not have; Kalshi quotes on our feed carry no depth.
P7. Slow markets: futures, win totals, awards. Season-long soft prices, our
    season simulations exist, prices are not banked. Cheap to bank, slow to
    learn: the feedback loop is a season.
P8. The discovery screen as a standing engine. RES-01 (blocked shots, rushing
    attempts, pitcher outs) judges Nov 24 on the screen standard (c >= 0.25 and
    median-book ROI5 >= +3%). The path is cadence: auto-screen every stat with
    banked outcomes and >= 4-book coverage on a quarterly cycle, instead of
    hand-picking candidates one study at a time.
P9. SGP / combo selection (not resting). Cross-game parlays measure overpriced
    vs leg-product fair, growing in leg count (Moshrefi, ~23M trades); our leg
    fairs and copula controls exist from the resting work. Books' SGP prices are
    not banked, so this is data-gated today.

## Questions

Q1. Is our diagnosis right? Rank the three failure clusters (forward decay /
    adverse selection, sample starvation, self-created measurement gaps) by how
    binding each actually is, and say what evidence would change the ranking.
Q2. Rank P1-P9 for expected value per unit of effort over the next 90 days.
    Kill any that repeat a proven failure mode, and name the failure mode.
Q3. For your top two paths: the cheapest decisive test, its sample bar, and its
    kill criterion, in operational form.
Q4. What is NOT on this list that fits our actual assets: banked multi-book
    panels with outcomes, a consensus that out-measured Pinnacle's close once,
    workload models for NHL skater/goalie stats, Novig and Kalshi access, a
    paper-execution stack, and a pre-launch product with no users yet?
Q5. The data question, answered directly: is any missing source actually
    binding? Name it, what it unlocks, and its cost class. If the answer is
    "no, the constraint is elsewhere," say so and name the elsewhere.
Q6. Given the shelf-life problem in cluster 1: should the portfolio shift weight
    from finding new edges toward harvesting infrastructure (maker seats,
    execution, faster promotion pipelines), and if so, in what proportion?

## Not reopened

Game lines, the RFQ responder seat, the Kalshi resting seat as designed
(killed on its own test), soccer state-space promotion, and any spend beyond
reallocating the existing ParlayAPI pool. The owner will not pay for PropLine;
it stays a feature-for-access trial evaluation.
