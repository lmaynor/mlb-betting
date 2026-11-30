# Projexions.io reverse engineering

Nov 27, 2026. Source: projexions.io, read in full via text fetch on 2026-11-27, plus the
one external document the site links (the MLB strikeout factsheet). Every performance
number below is Mani's own self-tracked figure, reproduced for analysis. None of it is
independently verified, and nothing in this memo treats it as verified.

Evidence tiers used throughout: **STATED** = he says it on the site. **SHOWN** = visible
in the tracker/outputs themselves. **INFERRED** = my reverse engineering, with the basis
named.

## 1. Site inventory

Pages read in full (21 on projexions.io, 1 external):

| Page | URL |
| --- | --- |
| Homepage | https://projexions.io/ |
| Weekly projections / open plays ("ProjeXions") | https://projexions.io/plays |
| Compare-all models index | https://projexions.io/models |
| NFL Player Props model page | https://projexions.io/models/nfl-props |
| MLB Pitcher Strikeouts model page | https://projexions.io/models/mlb-pitcher-ks |
| NBA Player Props model page | https://projexions.io/models/nba-props |
| NFL Halftime Moneyline model page | https://projexions.io/models/nfl-halftime |
| Past results index | https://projexions.io/plays/results |
| MLB results, day-by-day + full pick log | https://projexions.io/plays/results/mlb-pitcher-ks |
| NBA results, day-by-day + full pick log | https://projexions.io/plays/results/nba-props |
| NFL Halftime results, full pick log | https://projexions.io/plays/results/nfl-halftime |
| NFL Player Props results | https://projexions.io/plays/results/nfl-props |
| Projects index | https://projexions.io/projects |
| Post: Building an NBA assists and threes model (Oct 26, 2026) | https://projexions.io/projects/nba-player-props |
| Post: Building an NFL player prop engine from scratch (Oct 10, 2026) | https://projexions.io/projects/nfl-prop-model |
| Post: Pricing NFL games at halftime (Oct 19, 2026) | https://projexions.io/projects/nfl-halftime-model |
| Post: Pricing MLB strikeout props (Jun 5, 2026) | https://projexions.io/projects/mlb-k-model |
| Post: Sportsbook arbitrage scanner (Sep 15, 2026) | https://projexions.io/projects/arb-scanner |
| Post: Prediction market arbitrage tool, "PolyKalshi" (Jun 18, 2026) | https://projexions.io/projects/polykalshi-arbitrage |
| Post: Polymarket whale tracker (Jul 8, 2026) | https://projexions.io/projects/polymarket-whale-tracker |
| About | https://projexions.io/about |
| External: "SVB Risk Management" K-model factsheet (linked from the MLB post) | https://svbstrikeoutedge.netlify.app |

Partially recoverable:

- **NFL Player Props results page.** The pick log is client-rendered JavaScript. The
  text fetch returned only a sample output widget (one receiving-yards distribution:
  model win chance 71.2%, break-even at −104 = 51.0%, median 71 / mean 82.4, middle-80%
  range 12–168, chance he plays 100.0%). No NFL pick rows, dates, prices, or splits are
  recoverable from the public text layer. Everything known about the NFL record beyond
  the headline comes from the model page, the build post, and the compare page.
- **Homepage open-projections table** rendered empty in text fetch; the same table is
  server-rendered at /plays and was read there.

Not found / not read:

- No FAQ or standalone methodology page exists beyond the model pages and posts.
  /about exists and was read (background only: Georgia Tech, started on PrizePicks and
  Underdog because Georgia had no legal books, moved to NoVig, Kalshi, and Polymarket,
  first model was MLB strikeouts).
- Two announced projects have no pages yet: a college football totals model and an
  "MLB Pitcher Leash Project" (a starter hook-point model, "inspired by Bulkbot").
- A podcast appearance (The Noise Podcast, NFL Week 11) covers his CLV evaluation and
  market timing in audio. It exists; it was not reviewed for this memo.
- Public code: **no GitHub or repo for any betting model is linked or findable.** The
  projects index tags the whale tracker "Repo available!" but the repo URL is not
  exposed in the page text, and web search surfaces no repository for it. The
  PolyKalshi tool is "DM for repo," i.e. not public. The whale-tracker post does name
  one script (`ingest_top_wallets.py`) and its full stack (see section 2.5). His X
  handle is @ManiBetz; his X bio references Pikkit tracking (@ManiS), which hints at
  third-party pick tracking off-site, unverified from the site itself (SHOWN only via a
  search-result snippet of his X profile).

Site-wide headline (STATED, homepage and /models, consistent in both places):
1,642 picks tracked, +124.52u, +6.9% ROI. The four model records sum exactly to the
headline: 337 + 472 + 811 + 22 = 1,642 settled picks; +32.68 + 64.70 + 26.72 + 0.42 =
+124.52u (SHOWN, arithmetic checks).

| Model | Record | Win % | Units | ROI | Settled |
| --- | --- | --- | --- | --- | --- |
| NFL Player Props | 186-151 | 55.2% | +32.68u | +9.7% | 337 |
| MLB Pitcher Strikeouts | 249-223 | 52.8% | +64.70u | +9.7% | 472 |
| NBA Player Props | 409-374-28 | 52.2% | +26.72u | +3.4% | 811 |
| NFL Halftime Moneyline | 14-8 | 63.6% | +0.42u | +1.9% | 22 |

## 2. Per-model reverse engineering

### 2.1 NFL Player Props (186-151, +32.68u, +9.7% ROI)

**What the record actually is.** STATED on the homepage card: the record is a
**walk-forward replay**, not a live forward record. STATED in the build post: the
weeks 1–4 replay ran on the base engine, before the personnel layer was added, so the
337-pick record mixes two engine versions. No pick-level log is publicly readable
(section 1), so no splits (by position, market, over/under, week) can be captured.

**Inputs and data (STATED, build post).** A historical warehouse covering "more than a
decade" of NFL: play-by-play, player and team box scores, participation, roster
history, plus historical sportsbook quotes used for pricing only. Every input is
versioned and cached by content hash so any run reproduces exactly. The projection
inputs are football data **as of kickoff**; market-derived inputs are "explicitly
blocked" from the game-environment layer. Personnel uses only information public at
the time.

**Architecture (STATED, model page + post).** A full-game Monte Carlo simulator,
"tens of thousands" of simulated games per slate, in five layers:

1. **Game environment:** projected offensive volume per team and its pass/run split.
2. **Shared uncertainty:** game-script uncertainty carried at the game level, so a
   script that inflates one offense moves the other side too (correlation by
   construction, not by a post-hoc copula).
3. **Personnel:** depth roles and availability as of kickoff; a starter's volume is
   reallocated to whoever inherits the role; defensive absences adjust what the
   opposing offense can do.
4. **Opportunity:** volume allocated **jointly from a fixed budget** per roster. One
   receiver's targets cannot rise without another's falling.
5. **Efficiency:** each player converts opportunities through his own history, "with
   sensible behavior when that history is thin" (INFERRED: shrinkage toward a prior;
   the form is not stated). Passing and receiving come from the same simulated events,
   so a QB's yards reconcile exactly with his receivers' catches.

Output is a full probability distribution for every stat of every QB, RB, WR, and TE;
each posted line is priced from that distribution, with pushes and non-participation
handled explicitly rather than as zeros (STATED).

**Calibration posture (STATED, both pages, unusually candid).** "The model isn't
necessarily calibrated: its raw probabilities run more confident than reality." EV is
used **as a ranking, not a return forecast**: "EV here measures how hard the model
disagrees. Only the strongest disagreements make the card." Players without enough
recent usage history are skipped.

**Selection rule.** STATED: only the strongest model-vs-market disagreements are
played. No numeric EV threshold is published for the NFL model (contrast MLB's 7%).
A second layer: every play is cross-checked against **RunTheSims**, an independent
third-party simulation engine. Agreement raises confidence; divergence is "a flag to
dig into the inputs before betting" (STATED). INFERRED: the RunTheSims check is a
human review trigger, not a hard automated gate, because the described response to
divergence is investigation, not an automatic pass. (The halftime model, by contrast,
has a hard agreement gate; see 2.4.)

**Leakage controls (STATED, post).** As-of data only, with a conservative reporting
delay on prior games; a frozen player pool (the current game's lineup, snaps, and
outcomes never decide who gets projected); perturbation tests (scrambling current and
future outcomes to extreme values leaves every projection unchanged); every market
quote time-checked against kickoff and hashed; a large automated test suite plus
accounting checks on every simulation.

**Staking/grading.** Not stated for the NFL model on any page read. INFERRED from the
absence of a pick log: unverifiable either way.

### 2.2 MLB Pitcher Strikeouts (249-223, +64.70u, +9.7% ROI, 669.1u risked, 472 bets)

**Projection engine (STATED, post + factsheet).** For every probable starter, an
expected strikeout total built from exactly three components:

1. the pitcher's own underlying strikeout rate,
2. the opposing lineup's strikeout tendency, adjusted for handedness,
3. an estimate of how deep into the game he is likely to go (the leash).

Market selection logic (STATED): strikeouts were chosen because they are "mostly a
function of the pitcher, the opposing lineup's tendency to whiff, and how long he's
going to be on the mound," the cleanest signal-to-noise of any pitcher prop, and
because K markets (especially alternates) get less book attention. The distribution
family behind the expected total, the leash model's form, and the handedness
adjustment's form are not stated anywhere (section 6).

**Selection rule (STATED, quantified).** "A bet is only logged when the model sees at
least a **7% edge** over the implied line. Everything below that is noise." SHOWN in
the log: the minimum edge in the first regime is exactly 7.0%, and edges run to 47.3%.

**Staking (STATED + SHOWN).** Flat-to-edge: roughly $10 of risk per 1% of model edge
from a $10,000 starting bankroll (1 unit = $100, so stake = 0.1u per 1% of edge),
"capped so a single number never blows up the bankroll." SHOWN: stake in the log
equals edge × 0.1u to the cent (e.g. edge 17.6% → 1.76u), and the cap binds at exactly
3.00u (stakes of 3.00u appear at edges of 30.6%, 31.3%, 34.7%, 36.4%, 37.7%, 40.6%,
47.3%). INFERRED: the cap is 3.0u; he never prints the number.

**The record is two regimes, and the headline mixes them (SHOWN, the single most
important tracker finding for this model).**

- **Regime 1, Mar 26 – Jun 4, 2026 (361 bets):** the system described in the post.
  Notes read "Edge X% · Actual: N Ks"; stakes are edge-scaled as above. The post and
  factsheet report this chunk exactly: 361 bets, 190-171, 52.6% win rate, $51,893
  staked, +$5,305, +10.2% ROI, max drawdown −$2,263, bankroll $10,000 → $15,305.
- **Regime 2, from Jun 2, 2026 (111 bets):** every row is tagged "Forward test" in the
  Notes column; no edge is shown; stakes are round increments (0.50u–2.25u) unrelated
  to any printed edge; and the market scope quietly widens beyond strikeouts to
  pitching outs, hits allowed, walks allowed, earned runs, and one "to record win"
  bet. The two regimes overlap Jun 2–4 (both appear on the same days).
- The headline "MLB Pitcher Strikeouts, 249-223, +64.70u" pools both regimes and all
  of those pitcher markets. The model page's own month table cross-checks the split:
  its March (34 bets), April (146), and May (157) counts match the post's regime-1
  month counts exactly, while its June count (104) equals regime 1's 24 plus ~80
  forward-test bets (SHOWN by arithmetic on his own tables).

**Splits (STATED/SHOWN, exact).** Units by period, model page: March 15-19, −5.56u,
−10.4% · April 85-61, +61.30u, +26.5% · May 75-82, −6.04u, −2.9% · June 60-44, +20.43u,
+15.3% · July 8-10, −3.16u, −11.8% · August 5-5, −1.14u, −8.1% · September 1-2, −1.12u,
−34.9%. Note the concentration: April alone is +61.30u of the +64.70u total; March,
May, July, August, and September are all negative.

Edge-bucket split for regime 1 (STATED, post): 7–9% edge: 90 bets, 56.7% win rate,
$7,197 staked, +$834 · 9–12%: 80 bets, 52.5%, $8,324, +$691 · 12%+: 191 bets, 50.8%,
$36,372, +$3,780. Profit concentrates in the highest-edge bucket, which is also the
bucket where an overconfident model's stated edge is least trustworthy, a tension he
does not address.

Direction split (STATED): "a clear majority of qualifying bets are unders, and they
hit at a better clip than the overs," attributed to books shading numbers toward
casual over demand. SHOWN: the regime-1 log is visibly under-heavy.

**Data-quality nits (SHOWN).** The log carries name variants for the same pitchers
(Cam Schlittler/Schlitter, Shota/Shoto Imanaga, Connor Prielipp/Prelipp), one row
with no market or line at all ("Trevor Mcdonald," Jun 14), and same-game alt-line
stacking (Jun 16: Eric Lauer Over 4.5 Ks at +300 for 0.50u and Over 3.5 Ks at +150
for 2.00u, both counted). None of this is disqualifying; all of it says the log is a
working bettor's ledger, not an audited export.

**Build note (STATED).** He says he "leaned on Claude heavily" for scaffolding,
feature-selection arguments, and bug-catching ($500 in tokens, per the factsheet),
with all modeling calls his own. The factsheet also claims a complete 2025 backtest
"that performed well," not published in any read page.

### 2.3 NBA Player Props, assists + 3PM (409-374-28, +26.72u, +3.4% ROI, 811 bets)

**Architecture (STATED, model page + post).** Four stages: (1) rosters, availability,
and history "as of tonight"; (2) project **every player inside his team's full
context**; (3) a full probability distribution for every line, pushes priced; (4)
select only the clearest edges at the best available price. The core claim is the
same accounting identity as the NFL engine: a team's production is shared, so when a
starter sits, his assists and threes **move to teammates** rather than vanishing, and
an injury-report change reprices the whole roster, not just the missing player. The
distribution family, the minutes model, and the redistribution mechanics are not
specified (section 6). Whether the NBA model's inputs exclude market data is **not
stated** (the explicit market-input blockade is claimed only for the NFL engine).

**Selection rule (STATED + INFERRED threshold).** STATED: a play makes the card only
when "its edge over the best available price clears a fixed bar," and players whose
current role the data cannot describe are skipped. The bar's value is never printed.
INFERRED: the live bar is approximately **+4% EV at the best available price**. Basis:
across the ~155 settled rows read in full (the Oct 22–23 and Nov 16–19 slates) the
minimum logged EV is +4.0%, several plays sit at +4.0–4.2%, and the 20 open plays on
/plays run from +4.1% to +17.6% with nothing below +4.1%.

**Staking (STATED + SHOWN).** Flat **1 unit each** ("Every play is logged before tip
and graded from the box score, 1 unit each"). SHOWN: every loss in the log is exactly
−1.00u; wins pay the odds. 783.0u risked on 811 bets = the 28 pushes refunded.

**The backtest (STATED, model page + post, identical in both).** Tested against
"several seasons of real sportsbook lines" before any live bet. Rules were written
down before any test season was scored; earlier seasons were used to build and tune;
the final season was held out and scored once.

| Season | Bets | ROI | 95% range |
| --- | --- | --- | --- |
| 2025-26 (held out) | 2,908 | +5.4% | +1.8% to +9.2% |
| 2024-25 (out of sample) | 4,106 | +2.4% | −0.4% to +5.5% |

The ranges come from **resampling whole betting nights** (a cluster bootstrap),
because bets on the same night share the same news (STATED, post). Baselines on the
same board (STATED): betting every under lost 1.2%; betting every over lost 6.8%.
His own audit list (STATED): no leakage (every input checked for post-tip
information); **placebo** (randomized versions of the model never once beat the real
result); price sensitivity (the edge is thin and depends on getting a good number;
"line shopping is part of the strategy, not an afterthought"); concentration (a
meaningful share of profit came from a small group of players, "a reason to stake
small"). His stated conclusions: the model carries real information; the edge is
thin; **threes are stronger than assists** in testing; early season is the weakest
stretch; and "a few hundred live bets is still a small sample; the backtest is the
stronger evidence until the season gets deeper."

**The live record (SHOWN).** 811 bets over 26 slates, **Oct 22 – Nov 19, 2026** (the
first month of the 2026-27 season), graded from box scores. Day-by-day, exact:

| Day | Bets | Record | Units | ROI | Running |
| --- | --- | --- | --- | --- | --- |
| Thu Oct 22 | 20 | 12-8 | +4.39u | +22.0% | +4.39u |
| Fri Oct 23 | 83 | 41-42 | −0.97u | −1.2% | +3.43u |
| Sat Oct 24 | 38 | 24-13-1 | +9.81u | +26.5% | +13.24u |
| Sun Oct 25 | 43 | 23-18-2 | +2.78u | +6.8% | +16.02u |
| Mon Oct 26 | 38 | 21-15-2 | +3.00u | +8.3% | +19.02u |
| Tue Oct 27 | 22 | 10-12 | −1.90u | −8.6% | +17.12u |
| Wed Oct 28 | 24 | 16-7-1 | +8.06u | +35.1% | +25.18u |
| Thu Oct 29 | 13 | 8-5 | +3.87u | +29.8% | +29.05u |
| Fri Oct 30 | 50 | 22-27-1 | −7.01u | −14.3% | +22.05u |
| Sat Oct 31 | 42 | 21-17-4 | +7.17u | +18.9% | +29.21u |
| Sun Nov 1 | 10 | 3-7 | −4.81u | −48.1% | +24.40u |
| Mon Nov 2 | 78 | 36-37-5 | +1.21u | +1.7% | +25.61u |
| Wed Nov 4 | 68 | 34-31-3 | +1.86u | +2.9% | +27.48u |
| Wed Nov 5 | 6 | 2-4 | −2.29u | −38.2% | +25.18u |
| Thu Nov 6 | 13 | 4-7-2 | −3.26u | −29.6% | +21.92u |
| Fri Nov 7 | 25 | 14-11 | +3.36u | +13.5% | +25.29u |
| Sat Nov 8 | 16 | 9-6-1 | +2.26u | +15.1% | +27.55u |
| Sun Nov 9 | 24 | 13-10-1 | +0.99u | +4.3% | +28.54u |
| Mon Nov 10 | 16 | 8-7-1 | +0.42u | +2.8% | +28.96u |
| Tue Nov 11 | 28 | 15-12-1 | +1.86u | +6.9% | +30.82u |
| Wed Nov 12 | 15 | 10-5 | +3.43u | +22.8% | +34.24u |
| Thu Nov 13 | 36 | 17-19 | −0.62u | −1.7% | +33.62u |
| Fri Nov 14 | 20 | 6-13-1 | −8.05u | −42.4% | +25.58u |
| Sat Nov 15 | 9 | 3-6 | −2.78u | −30.8% | +22.80u |
| Sun Nov 16 | 27 | 15-12 | +3.53u | +13.1% | +26.33u |
| Mon Nov 17 | 13 | 7-6 | +1.73u | +13.3% | +28.06u |
| Tue Nov 18 | 25 | 14-9-2 | +5.23u | +22.7% | +33.29u |
| Wed Nov 19 | 9 | 1-8 | −6.57u | −73.0% | +26.72u |

(The results page lists days in reverse chronological order and skips Nov 3; the
table above is re-sorted chronologically, values unchanged.)

**Venue mix (SHOWN).** Every pick names its venue. Ten-plus venues appear, including
three exchanges: **Polymarket, Novig, and Prophet X**, alongside DraftKings, FanDuel,
BetMGM, BetRivers, Fanatics, Caesars, and Fliff. In the ~84 pick rows of the first two
slates (Oct 22–23), exchange venues account for roughly 60% of plays, and nearly
every play with a claimed EV above +15% sits at Polymarket (Murray Over 6.5 assists
+233, EV +34.8%; Fox Over 5.5 assists +186, EV +27.8%; Kris Dunn Over 4.5 assists
+186, EV +23.1%; Nembhard Over 6.5 assists +122, EV +19.9%). The mix varies by day;
later slates read in full (Nov 16–19) are mostly retail-book plays. INFERRED: a
material share of the model's apparent edge is harvested against exchange prop
prices, which are thinner and staler than the sportsbook consensus our own program
grades against. Section 4 develops this.

**Pushes (SHOWN + INFERRED).** The record carries 28 pushes. Several pushes are
graded on half-point lines (e.g. Scottie Barnes Over 4.5 assists, Push; Al Horford
Under 2.5 assists, Push), which cannot push on the number. INFERRED: pushes are
voids, most plausibly did-not-play refunds, recorded as pushes. His NBA post says
non-participation is handled explicitly in pricing (that remark is on the NFL post;
for the NBA the void treatment is visible only in the log).

**Direction mix (SHOWN).** Threes plays lean heavily Under in the rows read; assists
plays are mixed Over/Under. No by-market or by-direction split is published for the
live record, though the log would support computing one.

### 2.4 NFL Halftime Moneyline (14-8, +0.42u, +1.9% ROI, 22 bets, 1u each)

**The setup (STATED).** At halftime, price the **full-game** moneyline from the
halftime state, first-half performance, and what the market expected before kickoff.
The bet is placed on a prediction market at "the price available about a minute into
halftime." The model page notes odds are shown **before exchange fees**; the build
post says results are scored at the price actually takeable **after** the spread and
the exchange's fees, with a check that visible size could fill the bet. The two
statements sit in mild tension (display vs scoring); the units in the log are
consistent with 1u flat stakes at the shown odds.

**Two models, one hard gate (STATED).**

1. **Score simulator:** ridge regression projects each team's second-half points;
   thousands of simulated second halves (including overtime) turn that into a win
   probability. The simulation step resamples "how real games have actually unfolded
   from similar spots" around the ridge expectations (INFERRED: an empirical
   residual/outcome distribution conditioned on game state, rather than a parametric
   noise model; the conditioning set is not specified).
2. **Win-probability model:** logistic regression directly on win probability, in
   log-odds, whose S-curve encodes that a field goal matters more in a tie game than
   in a blowout.

The models were built to be genuinely independent: different targets (points vs win),
different functional shapes, per the post "it isn't a copy of the first one with
tweaks." **A play goes in only when both models see value on the same side, after
fees and spread. Disagreements are passes. Most games are passes.**

**How the gate was earned (STATED, the falsification core).** The first version (the
score simulator alone) "claimed double-digit edges on bet after bet," but measured
honestly it "was only about as accurate as the market, so most of those edges
couldn't be real." Splitting by agreement: when the two models agreed, the bets held
up; when they disagreed, the first model's call "was roughly a coin flip." Hence the
rule: **no agreement, no bet.** The rule was written down, dated, and frozen before
its official results were computed; anything decided after looking is labeled
exploratory.

**Verification protocol (STATED, post).** Walk-forward only (every season predicted
by models trained only on earlier seasons); an untouched holdout (the first version
was tested once on 2026 games it had never seen: "positive but inconclusive, and I
said so instead of rounding it up"); a leakage audit (every feature from the first
half or before kickoff); real costs (takeable price, fees, fill-size check); and
**accuracy grading, not just profit**: each model is scored on how well it predicts
every game against the market itself, because "a model that wins money but predicts
worse than the market is getting lucky." The forward record will be judged on
accuracy against the market and on post-bet price movement, not just wins.

**Records, kept in separate buckets (STATED + SHOWN).** Historical 2024–26, computed
after the seasons helped shape the rule: **131-66, +17% ROI, 197 bets, after exchange
fees**, explicitly labeled "context, not proof." Live forward test: started
**October 15, 2026**, after the rule was frozen; 22 bets through Week 9, 14-8,
+0.42u. Week splits (SHOWN, model page): Week 6: 5-0, +5.43u, +108.7% · Week 7: 4-4,
−2.50u, −31.2% · Week 8: 0-3, −3.00u · Week 9: 5-1, +0.48u, +8.0%. One bet (Steelers
ML +335, Week 6, halftime TB 13–3) contributes +3.35u of the +0.42u total; without it
the live record is negative, which is what a 22-bet sample means.

**Gate margins (SHOWN, pick log).** The log prints both models' win percentages and
the market's implied probability for every pick ("a bet needs both above the
market"). The binding (weaker) model's margin over the market is sometimes small:
Browns +203 (43% · 35% vs market 33%, +2pp on the weaker model), Colts +133 (56% ·
46% vs 43%, +3pp), Vikings +127 (48% · 45% vs 44%, +1pp). INFERRED: after the
agreement condition, the effective edge bar is thin, on the order of 1–3pp of win
probability on the weaker model net of costs, much thinner than the double-digit
edges the single model used to claim. The sample is also favorite-heavy (many picks
at −150 to −669), consistent with halftime states where the leading team is
underpriced by a point or two rather than with longshot hunting.

### 2.5 The non-model projects (method inventory)

**Sportsbook arbitrage scanner (STATED).** Polls odds from multiple books on a
schedule, normalizes markets, and checks every pair of prices for two-way
combinations whose combined implied probability falls below 100%. Each opportunity
shows a $1,000 bankroll split across both sides with the locked return, links
straight to bet slips where supported, and applies a **sane-band guardrail** to
prediction-market quotes so a thin price that would never fill does not surface as a
fake arb. The post's dashboard screenshot claims 51 open arbs across 33,278 markets,
best +4.50% (SHOWN as a screenshot caption, not data). The post discloses a
partnership with **BettorOdds** (an odds/analytics platform giving him API and data
access, with an affiliate offer). Whether BettorOdds data feeds the betting models'
line shopping is not stated.

**PolyKalshi arbitrage (STATED).** Matches equivalent binary markets across Kalshi
and Polymarket, prices the complementary pair (No on one venue + Yes on the other)
using Polymarket's Gamma midpoint, ranks by locked-in edge, filters by keyword,
budget, minimum edge, and a minimum **match-confidence** tier (the UI shows a match
confidence score, e.g. 70%). One-click links to both order tickets. He is explicit
that prices are public-feed indications, not live order books, and every opportunity
is flagged to confirm the actual book before trading. Screenshot: 240 Kalshi and 500
Polymarket markets scanned, 3 opportunities, best 19.50% edge (on an Israel
prime-minister market, Jun 18, 2026).

**Polymarket whale tracker (STATED, the most fully specified build on the site).**
`ingest_top_wallets.py` queries the Polymarket Analytics API across 10 categories,
takes the top 100 traders per category, dedupes by wallet, sums profit across
categories, keeps the **top 50 wallets by total profit**. A background thread polls
the Polymarket Data API for every tracked wallet every two minutes. Filters: sports
markets only, positions resolving within 24 hours, prices no shorter than −250.
Each position gets a **0–100 conviction score**, a weighted blend: size vs the
wallet's own history 25%, size within the category 20%, category skill 25%,
portfolio concentration 15%, sharp consensus (other tracked whales on the same side)
15%. The skill term is published as a formula:

    skill = 50 + (clamp(50 + 2·(win% − 50)) − 50) · min(1, √markets / 10)

i.e. win rate is stretched 2x around 50, clamped, then shrunk toward 50 by a
square-root sample-size term, so "a wallet that's 3-for-3 in a sport" does not look
like a genius. Positions on the same market and side collapse into one card; each
card carries a **suggested tail stake**, a fraction of a base unit scaled by
conviction. Stack: Python + Flask, in-memory position universe (no database),
public APIs only, deploys to Render from a `render.yaml`. This is a complete,
replicable spec; only the code itself is not public.

**Announced, not built (STATED).** A college football totals model (team scoring
from pace, efficiency, matchup) and the MLB Pitcher Leash Project (projecting the
hook point from pitch count, matchup, and bullpen state to price strikeout and
innings props more precisely). The leash project is an admission that the depth
estimate is the K model's soft underbelly, and he is rebuilding it as its own model.

## 3. Tracker and transparency mechanics

**When picks post.** NBA plays carry a snapshot timestamp on /plays (all 20 open
plays for the Nov 20 slate are stamped 2026-11-20T16:00:42Z, one batch run, roughly
11:00 AM ET on game day) and the NBA post states every play is logged before tip.
Halftime picks are inherently in-game (price taken ~1 minute into halftime). The MLB
log shows dates only, no timestamps. The NFL record is a walk-forward replay, so its
"posting" is reconstruction, governed by his stated controls (quotes time-checked
against kickoff and hashed; pool frozen before outcomes).

**What prices he grades against.** His own logged price, stated per model: NBA at
the taken price at the named venue, MLB "at the logged price," halftime at the
prediction-market price ~1 minute into halftime. Each NBA row additionally shows a
**"Good to" price**: the worst price at which the play would still qualify, i.e. his
EV floor restated as a price. That is the single most reader-useful field on the
site; it lets anyone re-grade the card at a price discipline of their own choosing.

**Closing-line discipline.** Not visible on the site. No closing price, no CLV
column, no beat-the-close rate appears on any page read. (His podcast appearance
discusses evaluating CLV; the site does not publish it.) A reader cannot tell from
the site whether his taken prices beat the close, only that they were the best price
he found at snapshot time across his venue set.

**Segmentation.** Records are segmented by model, and within models by day (NBA),
week (halftime), and month (MLB). Not segmented: by market within the NBA record
(assists vs threes), by direction (over/under) anywhere, by venue, by player, by
home/away, or by odds band. The logs are detailed enough for a reader to compute
most of these for the NBA, MLB, and halftime models; the NFL log is not readable at
all (section 1).

**Freshness.** As crawled on Nov 27, 2026, the tracker shows no settled NBA results
after Nov 19 and the Nov 20 slate still sits open on /plays. Either updates lag by
about a week or posting paused; the site gives no status note. The "live" NBA record
should be cited as current through Nov 19, 2026.

**What a skeptical reader cannot verify.**

1. **That the logs are complete.** The site is self-hosted and self-edited. There is
   no third-party timestamping, no append-only ledger, no way to detect a deleted
   play. (His X bio points at Pikkit, which would be a third-party record, but no
   link or cross-reference on the site lets a reader reconcile the two.)
2. **That logged prices were obtainable.** A logged price is a snapshot claim. For
   exchange venues especially, nothing shows the size available at the price, the
   queue position, or whether a 1-unit bet would have moved it. The halftime model
   is the exception: he states a fill-size check against visible size.
3. **That money was actually bet.** The MLB post narrates a real $10,000 bankroll
   ($10,000 → $15,305 through Jun 4); the NBA post says plays are "logged," 1 unit
   each, without stating a dollar bankroll or that every logged play was placed.
   Units are accounting units unless he says otherwise.
4. **Fees.** Halftime odds are displayed before exchange fees (he says results are
   scored after them; a reader cannot check). The NBA log never mentions exchange
   fees at all, and a large share of its plays sit at Polymarket, Novig, and
   Prophet X, where fees and spread are real. The +3.4% NBA ROI is presumably gross
   of at least some transaction costs.
5. **The NFL record.** No readable pick log exists. The replay's integrity rests
   entirely on his stated controls (as-of data, frozen pool, hashed quotes,
   perturbation tests). The weeks 1–4 portion ran on an earlier engine version,
   disclosed, but a reader cannot re-run any of it.
6. **The MLB headline.** Only a reader who cross-checks the post against the tracker
   would notice that the headline record pools a second, differently-staked
   "forward test" regime and four extra pitcher markets (section 2.2). Nothing on
   the model page or the results page separates the regimes in the summary numbers;
   the Notes column is the only tell.
7. **Backtest inputs.** The NBA backtest's line source ("several seasons of real
   sportsbook lines") is unnamed: which books, which timestamps, opening or closing,
   main lines only or alternates. The +5.4% held-out figure is only as good as that
   unstated data.

**What is genuinely strong, for balance.** Frozen rules with dates; an untouched
holdout publicly reported as inconclusive; backtest and live records kept in separate
buckets with the backtest labeled context; confidence ranges that are allowed to
cross zero; day-by-day tables that include the bad days (Nov 19: 1-8, −73.0% ROI);
a "Good to" price on every NBA play; per-pick venue attribution; and a public
statement that concentration in a few players is a reason to stake small. This is
materially more disclosure than the typical public tracker. It is still a
self-graded record.

## 4. The NBA tension

**The two results.** Our program killed NBA assists (MOD-04 walk-forward calibration
slope 0.093, i.e. our model's probability disagreements with the market were roughly
ten times too large) and NBA threes, on banked evidence, and our served NBA numbers
were market-anchored blends in any case (the trained-blend weight for NBA threes was
0.07, meaning the served probability was ~93% market). His NBA assists + 3PM shows
+3.4% ROI over 811 graded live picks, backed by a stated held-out backtest of +5.4%
on 2,908 bets (95% range +1.8% to +9.2%) and a second out-of-sample season at +2.4%
(range −0.4% to +5.5%). Neither result needs the other to be wrong. The differences
that could explain the divergence, in rough order of likely contribution:

1. **Price basis: best-of-everything vs consensus.** He grades and bets at the best
   price across ten-plus venues, including three exchanges (Polymarket, Novig,
   Prophet X) whose prop prices are thin and frequently stale. His largest claimed
   EVs (+20% to +35%) sit almost entirely at Polymarket. Our program graded against
   sportsbook consensus/main lines. A model can have zero edge against consensus and
   a real edge against the worst-priced venue on the board; harvesting venue error
   is a different business from beating the consensus number. If his picks were
   re-graded at consensus prices, much of the +3.4% would likely compress or vanish.
   This single difference can reconcile both results without either being wrong.
2. **Origination vs anchoring.** His distributions are built from roster context
   alone and only compared to prices at selection (explicitly market-free for the
   NFL engine; unstated but architecturally similar for the NBA). Our killed models
   were blends anchored to the market: a blend that is 93–100% market cannot, by
   construction, disagree with the market enough to find edge, and its calibration
   slope measures the blend, not an originated distribution. Our slope-0.093 verdict
   kills *our* assists model. It does not measure what a from-scratch joint
   distribution would do.
3. **Roster-consistency (the accounting identity).** His engine forces a team's
   assists and threes to sum to the team's totals and redistributes a missing
   starter's production to teammates. Our per-player models price each player
   independently, so role changes (the exact spots where stale book prices live) are
   where our model is structurally weakest and his is structurally strongest. This
   is the most plausible source of genuine projection edge, if any exists.
4. **Selection and staking.** He bets a fixed EV bar (~+4% inferred) at the best
   price, flat 1u, high volume (up to 83 plays on one slate). Our gates demanded
   calibration first and killed the family before any rank-based selection was
   tried. His NFL writing shows he knows the "EV as rank, direction over
   calibration" move explicitly; if his NBA probabilities are likewise
   overconfident but directionally sound, a top-slice selection can be profitable
   while a calibration-gated blend is unusable. (Whether he applies that posture to
   the NBA is not stated; the NBA bar is described as a fixed EV threshold.)
5. **Market mix within the family.** He states threes tested stronger than assists,
   and publishes no live split. Our kills were family-specific (assists and threes
   separately). A pooled +3.4% could be threes carrying assists, or the reverse;
   the site does not say. Until split, the live record does not actually contradict
   our assists kill.
6. **Sample composition.** The entire live sample is the first month of a season
   (Oct 22 – Nov 19), with role uncertainty at its peak, exactly when a
   context-driven model should shine against slow-moving prices, and he himself
   calls early season his weakest stretch. 811 bets at ~even money carries a
   standard error on ROI of roughly ±3.5–4 points, so the live +3.4% alone is within
   about one standard error of zero; he says the same thing in his own words ("the
   backtest is the stronger evidence"). The 28 pushes (3.5% of the card, apparently
   including DNP voids) also soften the risk base slightly.
7. **Costs.** The log appears gross of exchange fees on a card where exchanges
   supply a large share of plays. Fees of even 1–2% of stake on the exchange share
   would take a visible bite out of +3.4%.
8. **Record integrity.** Self-tracked, self-hosted, no third-party reconciliation
   available from the site (section 3). This is a caveat on weight, not an
   accusation: the disclosure quality is high, but the record is his.

**What would discriminate between the explanations.**

- **His ROI split by market** (assists only vs threes only) from the public log:
  computable by anyone willing to parse ~811 rows. If assists-only is negative, our
  kill and his record agree outright.
- **Re-grading his log at consensus prices:** replace each taken price with the
  consensus price at the same timestamp and recompute ROI. The share of ROI that
  survives is projection edge; the share that dies is venue shopping. This is the
  single most informative test and needs only his log plus a line history.
- **His taken prices vs the close (CLV):** if his snapshot prices systematically
  beat the close at the same venues, the edge is timing/venue error; if they match
  the close, the edge must be in the projections.
- **Calibration of his implied probabilities by EV bucket,** computable from his
  log (EV and outcome are both printed): if realized win rates track his
  probabilities, origination is real; if they flatten like our slope did, he is
  running a rank strategy that happens to be working on venue prices.
- **Our own controlled test:** run an originated (non-blend), roster-consistent
  distribution for one family (threes is the natural candidate, his stronger
  market) against a best-available-price basis including exchanges, forward, with
  the gate frozen in advance. That tests explanations 1–3 jointly on our own
  banked data instead of arguing from his.

**Verdict in brief.** The divergence is mostly explained by price basis and model
basis: he originates distributions and shops the softest prices on the board
including exchanges, while we graded market-anchored blends against consensus.
Nothing in his public record refutes our family kills on our basis, and nothing in
our kills refutes his record on his basis; the discriminating tests above are all
runnable, and two of them run off his own published log.

**Update, Nov 27, 2026: the two log-based tests were run.** His full
811-pick NBA log was transcribed and validated against the page's own
day-by-day table (exact), then graded two ways: at his prices split by
market and venue group, and regraded at closing cross-book median prices
from the banked BettingPros library (795 of 811 picks matched at their exact
line, 98.0%). Headline: the pooled +3.4% is entirely assists (+7.3% at his
prices; threes are −0.2% even at his prices), and at closing consensus both
markets go negative (assists −1.9%, threes −7.5%), a shopping premium of
8.5 pp and 6.8 pp respectively that shows up at sportsbook venues as well as
exchanges, because his taken prices are intraday, not closes. Verdict: H2
for both markets, with a small positive residual on exchange-venue assists
(+2.0% at consensus, n=131). Full method, tables, and confounders:
`projexions-nba-tests-2026-11-27.md` in this directory.

## 5. Stealable patterns

Each item: the pattern, where it slots into our operation, effort, risk.

1. **Two-model agreement gate (halftime).** Two genuinely independent pricers
   (different targets, different shapes); bet only where both clear the market after
   costs; disagreement is an automatic pass. *Slot:* Kalshi RFQ combo pricer — add
   a second, structurally different pricer for combo legs (e.g. the bayesratings
   witness for game legs, a ridge second-half-style model where applicable) and
   require agreement before quoting at thin shade; disagreement widens the shade or
   passes. Also a candidate gate shape for any future live taker lane. *Effort:*
   medium (the second pricer is the work; the gate itself is a few lines). *Risk:*
   cuts flow substantially, "most games are passes" is his experience too; on the
   RFQ lane that trades directly against the fill-rate problem we are currently
   measuring, so it belongs behind the acceptance data, not ahead of it.
2. **Accuracy-vs-market as the primary judge.** Grade every model on prediction
   accuracy against the market on all games, not just P&L on bets; "a model that
   wins money but predicts worse than the market is getting lucky." *Slot:* MOD
   program and the OPS-20 witness promotion read (mid-January checkpoint): add a
   standing log-loss-vs-market column to the witness grading so promotion cannot be
   carried by a lucky P&L window. *Effort:* low, the witness feed already banks
   timestamp-matched Kalshi mids. *Risk:* none material.
3. **Falsification write-up discipline.** Rules written and dated before scoring;
   untouched holdout reported as inconclusive when it is; post-hoc changes labeled
   exploratory; placebo runs; leakage perturbation tests (scramble future outcomes,
   projections must not move). *Slot:* MOD gate memos and beezy.fyi content. We
   already freeze specs; the stealable upgrades are the explicit "exploratory"
   label for anything decided after looking, the placebo test in the gate
   checklist, and publishing the falsification section as the trust product on the
   subscriber surface. *Effort:* low. *Risk:* none; it is process, and it is the
   part of his operation most worth copying verbatim.
4. **Cluster bootstrap confidence ranges (resample nights, not bets).** *Slot:* all
   ROI reporting in the MOD program, the maker ladder read (MAK-01), and the fill
   test's settlement grading, anywhere bets share a slate's news. *Effort:* low.
   *Risk:* ranges get wider and some of our reads get less comfortable; that is the
   point.
5. **"Good to" price on every published play.** Each play carries the worst price at
   which it still qualifies. *Slot:* beezy.fyi tracker/subscriber surface, and our
   own Daily Card format: a play without a good-to price is advice that expires
   silently; with one, subscribers can act at their own books and the tracker
   self-documents its price discipline. *Effort:* low (one computed field at post
   time). *Risk:* none.
6. **Joint allocation / fixed-budget opportunity.** Projections that must reconcile
   across a roster (targets sum to team attempts; QB yards equal receiver yards).
   *Slot:* MOD NBA work if the family is ever revisited, and conceptually the RFQ
   combo pricer: legs from the same game are currently correlated through a copula
   after independent pricing; a structural allocation pass is the stronger version
   of the same idea for same-game player legs. *Effort:* high for a full sim;
   medium for an accounting-identity post-check that flags internally inconsistent
   leg sets. *Risk:* a full Monte Carlo engine is a program, not a patch; do not
   let it swallow the prop roadmap. The post-check version captures much of the
   value.
7. **EV-as-rank with direction-over-calibration, as an explicit alternative gate.**
   For families where calibration fails but ranking may hold: bet only the top
   disagreement slice, flat size, and say plainly that EV is a rank, not a return.
   *Slot:* a possible shadow lane for killed fringe families (turnovers probe
   readout Dec 3 is the nearest candidate), strictly as a frozen-rule forward test.
   *Effort:* medium. *Risk:* this conflicts with our standing doctrine that
   probability-only gating is earned by calibration evidence. It is a doctrine
   decision for Luc, not an engineering default; listed because his NFL model is a
   worked example of the alternative standard succeeding on its own terms (in a
   replay, with the caveats of section 3).
8. **Snapshot-stamped batch posting with venue attribution.** Every play stamped
   with one snapshot time, venue named per pick. *Slot:* beezy.fyi tracker schema
   (add snapshot timestamp and venue columns; we already bank most of the rest).
   *Effort:* low. *Risk:* none.
9. **Whale conviction score with sqrt sample shrinkage.** Skill shrunk toward 50 by
   min(1, √n/10), blended with relative size, concentration, and cross-whale
   consensus; the full formula is published (section 2.5). *Slot:* any future
   Polymarket/Kalshi flow or copy-signal surface, and the witness toolkit (a
   "who else is on this side" feature for market grading). *Effort:* medium (the
   polling and wallet universe are the work; the scoring is given). *Risk:*
   survivorship in the wallet universe (top-50 by profit is a winner-selected
   set); he mitigates with shrinkage, not elimination.
10. **Sane-band guardrail on prediction-market quotes.** Ignore quotes outside a
    sane odds band when scanning or computing consensus, so unfillable thin prices
    never present as edge. *Slot:* RFQ pricer's consensus/reference construction
    and any arb or cross-venue reference pricing (sharp cross-venue reference is
    already our first resort for unpriced legs). *Effort:* low. *Risk:* a band set
    too tight discards real dislocations; set it from observed fill data.
11. **Content-hash versioned inputs + quote integrity hashing.** Every input
    versioned and cached by content hash; every market quote time-checked against
    the event and hashed. *Slot:* the OPS-20 walk-forward bank already keys by
    code/schema hash; extend the same treatment to quote snapshots in the recorder
    tape so a graded row can prove which quote it was priced against. *Effort:*
    low-medium. *Risk:* none.
12. **Leash as its own model.** He is rebuilding his K model's weakest input (how
    deep the starter goes) as a standalone hook-point model. *Slot:* our MLB K
    work when it resumes (Mar 1 scheduler relaunch): treat workload/depth as a
    first-class model with its own grading, not a feature. *Effort:* medium.
    *Risk:* none beyond scope.

## 6. What cannot be reverse engineered from public material

- **Every model's parameters.** No coefficients, weights, priors, or hyperparameters
  for any model: the NFL simulator's layer parameters and exact sim count ("tens of
  thousands"), the halftime ridge and logistic coefficients and feature lists, the
  K model's rate blend and leash model, the NBA distribution family and minutes
  model.
- **The NBA model's internals.** How minutes are projected, how a missing starter's
  production is redistributed (proportional to usage? to a depth chart?), what
  distribution family carries assists and threes, and whether its inputs exclude
  market data (claimed only for the NFL engine).
- **The exact EV formula.** Which price (best of board is stated for the NBA), how
  vig and exchange fees enter EV at selection time, and the numeric selection bar
  for the NFL and halftime models (the NBA bar is inferable at ~+4%; the NFL bar is
  not published at all).
- **The RunTheSims cross-check.** What agreement metric is used, what divergence
  threshold triggers a review, and how often it vetoes a play in practice.
- **Backtest data provenance.** The sportsbook line source for the NBA backtests
  (books, timestamps, line type), and the equivalent quote history behind the NFL
  replay and the 2024–26 halftime numbers. The headline backtests cannot be
  reproduced or audited without it.
- **Whether bets were placed.** Stakes, fills, limits, and account history for any
  model except the MLB bankroll narrative, which is itself unverifiable. Nothing
  public shows a bet slip, a balance, or a fill.
- **The NFL pick-level record.** The results page is client-rendered; no rows,
  prices, or splits are publicly readable, so the 186-151 cannot be decomposed,
  re-graded, or checked for regime mixing beyond the disclosed weeks 1–4 engine
  change.
- **Code.** No repository for any betting model is public. The whale tracker's repo
  is advertised but its URL is not exposed in the site text; the PolyKalshi repo is
  available only by asking him. The tracker site's own code, and whatever pipeline
  writes the pick logs, is not public.
- **His data vendors.** Beyond "a decade of play-by-play" and the disclosed
  BettorOdds partnership (whose role in the models, if any, is unstated), the
  sources for participation data, injury news, and historical lines are unnamed.
- **Operations.** Posting cadence and automation (the identical snapshot timestamps
  imply a batch job; its schedule and failure modes are not described), how he
  handles getting limited, and why the tracker shows nothing settled after Nov 19,
  2026 as of the Nov 27 read.
