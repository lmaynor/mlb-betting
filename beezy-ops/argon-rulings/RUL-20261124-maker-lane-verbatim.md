# RUL-20261124 — Maker-Lane Architecture & Governance (Neon consult, verbatim)

- Date: Nov 24, 2026 (consult ran 9:22–9:32 PM CT)
- Surface: Gemini web app, NEW chat, model "Neon High" (verified in picker and composer)
- Chat: https://gemini.google.com/app/4736154dd6eef594
- Inputs: ~/workspace/beezy/aistudio/MASTER-PROMPT.md + ~/workspace/beezy/aistudio/packs/pack-2026-11-24-maker.md (brief + diagnosis memo, questions (a)–(h))
- Fidelity note: transcribed from the live chat page; where the page renders math as LaTeX, formulas are rendered in equivalent plain notation — all numbers, thresholds, dates, and table contents match the page.

---

Maker-Lane Architecture & Governance Ruling (2026-11-24)

Overarching Verdict: Proceed with a three-lane parallel market-making architecture across Novig, Kalshi, and ProphetX, but with strictly differentiated market roles driven by each venue's fee mechanics rather than a copy-paste quoting bot. Two structural realities govern the entire build:

1. No new quoting window — paper, shadow, or live — opens anywhere until automated settlement and fee/credit capture is built and verified (the portfolio currently has zero realized maker profit and loss, or P&L).
2. Venue fees invert the intuitive lane roles: Kalshi's maker fee (~0.88% of notional at 50¢) makes thin 1c-spread quoting unviable without confirmed Liquidity Incentive Program (LIP) rebates, while ProphetX's 2%-of-net-gains-per-market fee (pending direct verification) actually taxes one-sided 50¢ bets more heavily (~1.00% expected cost) than Kalshi, yet makes ProphetX by far the cheapest venue for two-sided netted quoting (~0.04%–0.06% of round-trip turnover).

Evidence-Base & Governance Notes: The full text of MISSION.md and Luc's actual live cash bankroll are not in pack (only the $500/month sustained combined net profit hurdle binding since Nov 16, 2026, the ~$500/month fast-data unlock condition, and NOV-03's $1,000 notional paper bankroll are in pack). All dollar caps below are therefore stated both as percentages of live maker bankroll (B) and as concrete dollars assuming a $1,000 starter bankroll (labeled as a baseline assumption anchored to NOV-03). The following items have no registry ID in the pack: the Window 1/2 Request-for-Quote (RFQ) combo operation and recorder, the proposed shared settlement-capture module, the NOV-03 offset-ladder successor study, the ProphetX book probe, the Kalshi singles shadow quoter, and the new Multi-Lane Maker Governance Framework.

Key Definitions Used Throughout:

Pickoff drift (percentage points, pp): how much the multi-book consensus fair price moves against our fill between quote posting and market close (T−15m); positive values mean better-informed traders picked us off.

Closing markout (cents per contract, c): closing consensus price minus our fill price (a price-quality measure, not cash profit).

Net Closing Markout (NCM): closing markout minus actual or modeled venue maker fees plus venue credits/rebates.

Winner's-curse gap (pp): mean pickoff drift on filled quotes minus mean drift on unfilled quotes; positive values mean fills were systematically worse than the quotes nobody took.

Closing Line Value (CLV): our fill price compared against the venue's own closing price (p_novig_close on Novig).

Time-To-Live (TTL): maximum duration a resting quote stays open before automatic cancellation.

Confidence Interval (CI): statistical range (95% day-clustered unless noted) capturing uncertainty around an average.

(a) Parallel Three-Lane Architecture

Verdict: Run all three venues in parallel as distinct specialists — Novig as the one-sided prop & offset-ladder anchor, Kalshi as the RFQ combo engine plus fee-clearing singles surface, and ProphetX as a probe-first candidate for two-sided sports-native game lines. Keep live-money promotion floors economically identical across lanes (every lane must clear >0.25% net edge after fees and show clean adverse-selection metrics), while staging each lane's intermediate proof bars to match its current evidence gap.

Venue Economics Check (Arithmetic Driving Role Assignment)

A critical arithmetic check separates where thin-edge compounding passes or fails the mission test (making Luc validated profit toward $500/month):

Novig: Maker fee = 0c. Pregame taker flow is free (0c maker credit); live straight fills earn a Maker Credit of 25% of the taker fee (0.25 × 0.06 · P(1−P) = 0.015 · P(1−P), max 0.375c at P = 0.50, ~0.37c at P = 0.535). Mission-test ruling: Novig's Taker Rebate Program (Tier 1 requires $100,000 trailing-30-day Effective Volume, ≈400,000 contracts at 50¢, versus ~$3/month currently) fails the mission test as a launch input and must play zero role in launch pricing.

Kalshi: Maker fee = ⌈0.0175 · C · P(1−P)⌉, max 0.44c/contract on singles at P = 0.50 (~0.88% of 50¢ notional; 1.40% at 20¢; 0.35% at 80¢) and max 0.875c on combos (KXMVE). Because 0.88% of notional already exceeds the 0.25%–0.50% net-edge targets in the compounding table, Kalshi singles cannot make money on passive 1c-offset quoting unless either (1) gross dislocation from fair exceeds ~1.5c, or (2) Liquidity Incentive Program (LIP) rebates offset the fee (eligibility for our markets is not in pack).

ProphetX: Documented (secondhand via Covers; direct help-center verification not in pack) as 2% of net gains per market on straights, 0% on parlays. Look closely at the math:

One-sided unhedged fill at P = 0.50 (cost 50¢ to win 50¢ profit): winning pays 2% × 50c = 1.00c; losing pays 0¢ (no tax refund on losing markets). Expected fee = 0.50 × 1.00c = 0.50c/contract (1.00% of notional — more expensive than Kalshi's 0.44c!).

Two-sided matched round trip in the same market (buy 49¢, sell 51¢ → +2¢ locked net gain): fee = 2% × 2c = 0.04c on $1.00 round-trip notional (0.04% of turnover — 22× cheaper than Kalshi's 2 × 0.44c = 0.88c round-trip fee).

Implication: ProphetX is the friendliest fee model only when inventory nets inside the same market. For thin one-sided quoting, it carries a ~1.0% fee drag at mid prices.

Market-Type Leadership Matrix

Market Type | Lead Lane | Secondary Lane | Economic & Evidence Basis
Player Props (NHL SOG, NBA/NFL props) | Novig | Kalshi (KXNBAPTS only) | Novig holds the only proven clean fills (31/31 NHL shots on goal in NOV-03) and 0c maker fee. Kalshi KXNBAPTS has $23 median ask / 2c spread (AUT-13); Kalshi KXNBAREB ($2) and KXNBA3PT ($1) are too thin at launch.
Game Moneylines (ML) | ProphetX (post-probe, two-sided) | Kalshi (KXNBAGAME, directional/wide only) | KXNBAGAME has $3,512 median ask (AUT-13) but 1c spread cannot clear Kalshi's 0.88c round-trip maker fee. ProphetX's net-gains fee suits two-sided ML market making once book depth is verified.
Game Spreads & Totals | ProphetX (post-probe, two-sided) | Kalshi (KXNBASPREAD, KXNBATOTAL, ≥1.5c dislocation only) | Kalshi spreads/totals show 1c median spreads and $28–$34 median ask (AUT-13) — viable only when leave-Kalshi-out consensus differs from Kalshi's touch by ≥1.5c.
Milestone / Alt Ladders | Novig (pregame wide books) | Kalshi (high-price / low-fee tail strikes, P ≥ 0.70) | At P = 0.80, Kalshi's maker fee drops to 0.35% of notional (0.28c/80c), making high-probability ladder rungs viable on Kalshi alongside Novig's zero-fee surface.
Combos / Parlays (KXMVE) | Kalshi (Window 1/2 RFQ, registry ID not in pack) | ProphetX (0% parlay fee — post-probe evaluation only) | Kalshi RFQ machinery is already built and pre-registered (Nov 19 / Nov 24 ratifications). ProphetX parlays have zero observed data.

Effort Sequencing, Capital Split, and Per-Lane Proof Bars

Build-Effort Sequence (Weeks 1–4, zero collision with NOV-03 through Nov 28 or Window 1 RFQ recorder):

Priority 1 (40% effort): Shared settlement/fee-capture module (registry ID not in pack) + NOV-03 retroactive settlement backfill + NOV-03 offset-ladder successor pre-registration (registry ID not in pack).

Priority 2 (30% effort): Direct help-center audit of ProphetX's fee/netting rules + 7-day read-only ProphetX book probe (modeled on AUT-13, registry ID not in pack).

Priority 3 (30% effort, gated after Window 1 RFQ recorder lands and Dec 2 checkpoint resolves AUT-13): Kalshi fee-rounding & LIP desk check + Kalshi singles shadow quoter (registry ID not in pack) with leave-Kalshi-out anchor.

Initial Live Capital Split (deployed only as each lane individually clears its live gate; never park idle capital on unready lanes):

Novig: 45% ($450 on a $1,000 live maker bankroll baseline) — expected first to reach live micro-stake.

Kalshi Singles: 35% ($350 on $1,000; strictly separate from Window 1 RFQ combo bankroll) — absorbs deeper game-line / KXNBAPTS volume once fee-clearing edge is proven.

ProphetX: 20% ($200 on $1,000) initially, re-allocating up to 35%–40% if the probe and two-sided paper study confirm real netted turnover.

Per-Lane Proof Bars (Staged Readiness, Identical Live-Money Economic Floor):

Lane | Readiness / Probe Bar (Pre-Quoting) | Paper / Shadow Promotion Bar (Pre-Live)
Novig | Already passed baseline (NOV-03: 5/6 bars passing, −0.19pp drift). Prerequisite: settlement capture + p_novig_close capture ≥ 90%. | Pass offset-ladder gate in (b) and (g): ≥160 settled fills, ≥14 game-days, NCM ≥ +0.50c (lower 95% CI ≥ +0.13c), drift within rung cap, calibration Z > −2.0.
Kalshi (Singles) | Dec 2 RUL-20261122 verdict on AUT-13 + confirm exact fee rounding on 1–50 contracts + build leave-Kalshi-out anchor + log top-3 depth levels. | Same live-money economic floor as Novig (≥160 settled shadow fills, ≥14 game-days, NCM ≥ +0.50c after 0.44c fee, lower 95% CI ≥ +0.13c, calibration Z > −2.0).
ProphetX | Direct verification of 2% net-gains & netting rules + 7-day read-only probe showing ≥50% of sampled contracts with two-sided books, ≥$25 touch depth, and median spread ≥2c (if two-sided) or ≥4c (if one-sided). | Same live-money economic floor (≥160 settled paper fills, ≥14 game-days, NCM ≥ +0.50c after exact net-gains fee simulation, calibration Z > −2.0) + net inventory ratio check (net residual ≤ 35% of gross volume on two-sided markets).

What would change this ruling: (1) If direct ProphetX help-center verification shows fees are charged per winning bet rather than netted per market, remove ProphetX's two-sided leadership and treat it strictly as a high-dislocation one-sided lane. (2) If Kalshi confirms LIP payouts ≥ 0.35c/contract equivalent on KXNBAGAME/KXNBASPREAD/KXNBATOTAL, promote Kalshi to co-lead on tight-spread game lines.

(b) Offset Ladder Design

Verdict: Run a 4-rung simultaneous cluster-randomized offset ladder on Novig first (immediately after NOV-03 closes Nov 28 and settlement capture is live) across 1.0c, 2.0c, 3.0c, and Control (NOV-03 incumbent formula), assigned at the (event × stat family) level so rungs never steal each other's fills. Run a parallel fee-shifted shadow ladder on Kalshi at 1.5c, 2.5c, 3.5c, and 5.0c after the Dec 2 checkpoint. Require 160 usable settled fills per rung across ≥ 14 game-days to promote a rung clearing +0.50c net, extending to 400 fills across ≥ 21 game-days if a rung lands in the thin +0.25c to +0.50c band.

Experimental Architecture

Chosen Method — Simultaneous Cluster-Randomized Arms (Not Sequential Windows, Not Same-Contract Layering):

Why not sequential windows? Week-to-week slate changes (injury regimes, competitor liquidity) confound drift comparisons across rungs.

Why not posting all four rungs simultaneously on the same contract? The 1.0c rung sits ahead of the 2.0c, 3.0c, and Control rungs and absorbs all benign retail flow, leaving deeper rungs to get filled only during large toxic sweeps — creating artificial adverse selection on deeper rungs.

Chosen design: Deterministic hash randomization at the (event_id, stat_family) cluster level assigning each eligible market to exactly one rung for the full pregame window. Allocation split: 30% to 1.0c, 30% to 2.0c, 20% to 3.0c, 20% to Control (tilted toward the unmeasured sub-3c arms while keeping 40% combined in 3.0c/Control as a concurrent clean-flow benchmark).

Population & Stratification (Novig Launch):

Lower DELTA_FLOOR in the new study config from 0.030 to 0.010 (do not edit NOV-03 before Nov 28).

Keep rung offsets clean: on the 1c, 2c, and 3c arms, post at consensus − rung_offset whenever cross-book dispersion ≤ 2.0pp and ≥ 4 leave-Novig-out reference books exist; if dispersion > 2.0pp, pause rather than adding variable surcharges that blur rung boundaries (Control keeps the exact NOV-03 surcharge formula).

Three logged strata: (1) NHL SOG with Novig spread ≥ 8c (direct NOV-03 continuity), (2) NHL SOG with Novig spread 5c–7.9c (testing medium-width books), and (3) NBA points/rebounds/threes + NFL receiving/rushing/receptions with spread ≥ 5c.

Kalshi Shadow Ladder (Post-Dec 2): Because Kalshi's 0.44c maker fee consumes 44% of a 1.0c offset at P = 0.50, a 1.0c Kalshi rung fails the mission test before any drift occurs. Test Kalshi rungs at 1.5c, 2.5c, 3.5c, and 5.0c under leave-Kalshi-out consensus on KXNBAPTS and dislocated game lines.

Sample-Size Arithmetic (Distinguishing Net Edge from 0.25% of Turnover)

Basis for markout dispersion (estimate derived from NOV-03): On n = 30 usable fills across 9 game-days, NOV-03 measured pickoff drift CI [−1.04, +0.65] (half-width 0.845pp) and closing markout CI [+3.92, +5.94] (half-width 1.01c). Dividing by t(0.975, df=8) = 2.306 gives a standard error (SE) of 0.37pp–0.44c, implying an effective day-clustered per-fill standard deviation (SD) of SE × √30 ≈ 2.0c–2.4c. Rounding up conservatively gives σ_eff = 2.5c per fill (estimate).

Converting 0.25% of turnover into cents per contract: At P = 0.50 ($0.50 notional per contract), 0.25% of turnover = 0.0025 × 50c = 0.125c/contract (at NOV-03's 53.5¢ average price, 0.134c/contract).

Required fills per rung on Net Closing Markout (primary estimator):

To separate a healthy rung earning +0.625c net (1.25% of turnover) from the 0.125c (0.25%) hurdle (Δ = 0.50c, one-sided α = 0.05, 80% power, z_α + z_β = 1.645 + 0.842 = 2.487):

n = (2.487 × 2.5 / 0.50)² = (12.435)² ≈ 155 fills (ruling: 160 fills / rung)

To separate a thin rung earning +0.375c net (0.75% of turnover) from the 0.125c (0.25%) hurdle (95% two-sided CI half-width ±0.25c):

n = (1.96 × 2.5 / 0.25)² = (19.6)² ≈ 384 fills (ruling: 400 fills / rung)

(For full 80% one-sided power at Δ = 0.25c, n = (2.487 × 2.5 / 0.25)² ≈ 619 fills.)

Why binary realized settlement cannot power the rung test: On a 50¢ binary contract, settlement outcome SD is √0.50 × 0.50 = 50c (20× noisier than markout). Separating 0.125c from 0c on settlement alone would require (2.487 × 50 / 0.125)² ≈ 990,000 fills! Therefore, Net Closing Markout powers rung selection, while realized settlement enforces model calibration (catching severe anchor bias such as the 8.7–19.6pp overconfidence observed in ROTTEN_LEG_V2).

Per-Rung Promotion & Kill Bars (Novig Base Case; Kalshi Applies Same NCM Floor After Fee)

Rung | Promotion Bar (All Must Pass; n≥160 fills, ≥14 game-days) | Early-Kill Bar (Any One Trips; n≥40 fills, ≥5 game-days)
1.0c | NCM ≥+0.50c (lower 95% CI ≥+0.13c); Drift ≤+0.50pp; Winner's-curse gap ≤+0.75pp; News pickoff ≤10%; Settlement Z >−2.0 | Drift ≥+1.50pp, OR NCM ≤0.00c (upper 90% CI <+0.25c), OR Winner's-curse gap ≥+2.00pp
2.0c | NCM ≥+0.50c (lower 95% CI ≥+0.13c); Drift ≤+1.00pp; Winner's-curse gap ≤+0.75pp; News pickoff ≤10%; Settlement Z >−2.0 | Drift ≥+2.00pp, OR NCM ≤0.00c (upper 90% CI <+0.25c), OR Winner's-curse gap ≥+2.00pp
3.0c | NCM ≥+0.50c (lower 95% CI ≥+0.13c); Drift ≤+1.50pp; Winner's-curse gap ≤+1.25pp; News pickoff ≤10%; Settlement Z >−2.0 | Drift ≥+2.50pp, OR NCM ≤0.00c, OR Winner's-curse gap ≥+2.50pp
Control (NOV-03 formula) | Concurrent drift & volume benchmark (not required to hit 160 fills; used to confirm whether adverse selection shifted globally on the slate) | Drift ≥+2.00pp (signals broken consensus feed or market-regime shift affecting all rungs)

(Note: tighter drift bars on 1.0c and 2.0c are mandatory because a 1.0c quote has only 1.0c of gross cushion — +0.75pp of drift erases 75% of the edge.)

Rule Declaring Sub-3c Quoting Unsafe at Any Size

Rule sub-3c quoting unsafe at any size on a given venue/family if — after implementing the refresh and news-guard upgrades in (c) — both the 1.0c and 2.0c rungs (with ≥60 usable fills each across ≥7 game-days) produce mean Net Closing Markout ≤ +0.125c (<0.25% of turnover at 50¢) AND pickoff drift ≥ +1.25pp on 1.0c and ≥ +1.75pp on 2.0c (or winner's-curse gap ≥ +1.50pp on both) while the 3.0c/Control benchmark stays clean (≤ +0.50pp drift).

What would change this ruling: If Novig fill velocity on 1.0c and 2.0c combined is below 8 fills/day after 7 days (making 160 fills/rung unreachable within 30 days), merge 1.0c and 2.0c into a single 1.5c arm (50% allocation) vs 3.0c (30%) and Control (20%) to cut time-to-decision in half.

(c) Surface and Quote-Lifetime Rules

Verdict: Restrict initial quoting strictly to pregame windows (T−4h to T−15m) on proven deep/active families, exclude thin $1–$2 touch props on Kalshi and all live (in-game) quoting at launch, and replace NOV-03's 15-minute hard TTL with a 60-minute price-band quote lifetime backed by a ≤ 2-minute consensus heartbeat and automated news-spike kills.

First-Entry Surface by Venue

Novig (Launch Surface):

NHL SOG (all 31 fills in NOV-03; proven counterparty flow).

NBA props (points, rebounds, threes) and NFL props (receiving yards, rushing yards, receptions) — observed in NOV-03 with 0 fills only because discounts averaged 4.9c–13.7c; enter immediately under the 1c–3c ladder.

Novig game lines (ML, spreads, totals): Book data is not in pack; run a 3-day read-only book scan first to verify spreads and liquidity before adding to the ladder.

Kalshi (Launch Shadow Surface, Post-Dec 2):

KXNBAPTS (NBA points): 76.9% two-sided, 49.1% samples ≥ $25 ask, 2c median spread, $23 median ask / $15 median bid (AUT-13) — best combination of depth and fee-clearing spread width.

KXNBAGAME ($3,512 ask), KXNBASPREAD ($34 ask), KXNBATOTAL ($28 ask): Enter only when our leave-Kalshi-out consensus differs from Kalshi's touch by ≥ 1.5c (skipping 1c-spread touch-joining, which fails the mission test after the 0.44c fee).

Excluded at launch (fail the mission test): KXNBAREB ($2 median ask, 4c spread) and KXNBA3PT ($1 median ask, 3c spread) — $1–$2 touch depth cannot compound toward $100K/month turnover; NHL (no SOG series per AUT-11, saves cut); NFL (unprobed — requires a 2-slate AUT-13-style probe before quoting).

ProphetX (Launch Deliverable — Probe Only): Zero quoting until a 7-day read-only book probe (registry ID not in pack, modeled on AUT-13) samples NBA, NHL, and NFL game lines and major player props every 10–15 minutes from T−6h to T−5m, recording top-3 order-book levels (closing AUT-13's touch-only gap).

Replacing the 15-Minute TTL & Stale-Snapshot Cancel Cascade

In NOV-03, 290 of 315 cancels were reference_snapshot_stale (median quote lifetime 14.4 min, while filled quotes filled in a mean of 5.7 min). Killing valid quotes every 15 minutes destroys queue position and cuts exposure time without protecting against real news. (Note: whether the upstream consensus data source currently allows polling faster than 15 minutes is not in pack; if upstream refreshes only every 15 minutes, increasing poll cadence to ≤ 2 minutes is a hard prerequisite for extending quote life.)

New Four-Part Quote-Lifetime Policy:

Reference Heartbeat: Poll multi-book consensus every 60–120 seconds (hard maximum 3 minutes).

Price-Band Persistence (Up to 60-Minute Max TTL): Keep resting orders live for up to 60 minutes (hard stop at T−15m pregame) without canceling as long as the refreshed consensus stays within ±0.5c of the quote's anchor price (±0.3c on the 1.0c rung).

If consensus moves > 0.5c against our quote: cancel/reprice immediately within 5 seconds.

If consensus moves > 1.0c in our favor: cancel/reprice to capture the better price.

Stale-Feed Hard Kill: If the consensus feed misses 2 consecutive heartbeats (≥ 4 minutes without fresh data on a 2-minute poll), automatically cancel all resting quotes on the affected markets within 15 seconds.

News & Lineup Shock Guard: Immediately cancel and apply a 5-minute cooldown on a game/player whenever:

Cross-book dispersion jumps by > +1.5pp in a single poll, OR

≥ 2 reference books move in the same direction by ≥ 1.5pp within 5 minutes, OR

Any reference book pulls/suspends the market (off-board status), OR

Inside peak lineup-announcement windows (NBA T−35m to T−20m, NHL warmups T−30m to T−15m), automatically widen sub-3c quotes by +1.0c or pause 1.0c quoting until dispersion settles ≤ 1.5pp.

Pregame vs. Live Windows (Addressing Novig's Maker Credit)

Verdict: Pregame ONLY (T−4h to T−15m) on all three venues at launch.

Reasoning: We have zero observed in-game books on any venue (AUT-13 was pregame-only; NOV-03 was pregame-only) and no low-latency websocket feed (gated behind hitting $500/month profit). Quoting live games on slow snapshots exposes resting quotes to courtside and sub-second automated takers — repeating the +6.71pp pickoff failure of the killed Kalshi resting seat.

Novig's Live Maker Credit (~0.37c at 53.5¢): Chasing 0.37c of live credit without a fast feed fails the mission test because a single live scoring/penalty/foul latency event causes 5c–20c of adverse pickoff.

What would change this ruling: Once pregame making is live and profitable, run a read-only probe specifically during clock-stopped breaks (NHL 1st/2nd intermissions and NBA halftime, 15–18 minutes of static game state). If Novig intermission books show ≥ 50% two-sided coverage and < 0.5pp 10-minute consensus volatility, intermission-only live quoting can be tested in shadow to harvest the Maker Credit without needing a fast data feed.

(d) One-Sided vs. Two-Sided Quoting at Our Scale

Verdict: Quote opportunistic one-sided on Novig and Kalshi at launch (posting whichever side — bid or ask — has genuine edge vs. consensus, rather than NOV-03's rigid bid-only rule), and designate ProphetX (post-probe) as the first venue for two-sided quoting.

Venue-by-Venue Ruling

Kalshi — Strictly One-Sided (Two-Sided Fails the Mission Test):

Round-trip maker fee at P = 0.50 is 2 × 0.44c = 0.88c per contract.

On 1c-spread NBA game lines (KXNBAGAME, KXNBASPREAD, KXNBATOTAL), capturing the entire 1c spread leaves 1.00c − 0.88c = 0.12c before any adverse selection. On 2c-spread KXNBAPTS, capturing the full spread leaves 1.12c before pickoff on both sides.

Posting two-sided on Kalshi forces you to quote the unfavorable side of your fair value while paying 0.88% on every round trip. Stay strictly one-sided on dislocations ≥ 1.5c unless LIP rebates are verified.

Novig — Opportunistic One-Sided First; Two-Sided Only After Both Sides Pass:

Novig's 0c maker fee makes two-sided quoting structurally free of round-trip fees.

However, NOV-03 only ever tested bids, and §D proves flow is strongly asymmetric by side (e.g., creator-selected NCAAF overs hit 0.788 vs 0.517 raw).

Launch Novig opportunistic one-sided (quoting Bid or Ask depending on which side of the wide book sits further from our consensus, tracking Over vs. Under pickoff separately). Graduate Novig to two-sided quoting on wide markets (spread ≥ 8c) only after both Over and Under arms independently clear the promotion bar in (b).

ProphetX — Primary Home for Two-Sided Quoting (Post-Probe):

Because ProphetX's documented 2%-of-net-gains-per-market fee taxes unhedged one-sided 50¢ bets at ~1.00% expected cost but taxes netted two-sided round trips at ~0.04%–0.06% of turnover (see arithmetic in (a)), two-sided quoting is the only way ProphetX delivers its fee advantage.

Launch two-sided paper quoting on ProphetX only after the 7-day probe confirms two-sided liquid game lines (spread ≥ 2c, ≥ $25 touch depth) and direct help-center verification confirms market-level netting.

Mandatory Inventory Limits for Any Two-Sided Quoting (ProphetX Post-Probe or Novig Later)

Per-market net inventory cap: ≤ 2× base quote size (e.g., $20 net exposure on $10 quotes). Once net inventory hits ±2×, immediately pull the inventory-increasing quote and post only the inventory-reducing side.

Inventory price skew: Shift both bid and ask reservation prices by −0.5c per unit of base quote size held long (and +0.5c per unit held short) so resting quotes naturally attract offsetting flow.

No panic crossing: Never cross the spread as a taker to flatten small pregame residual inventory (taker fees and spread crossing destroy thin-edge compounding); keep per-market net caps small enough (≤ 2% of bankroll) to carry residual inventory cleanly to settlement.

What would change this ruling: Confirmed Kalshi LIP rebates covering ≥ 50% of round-trip maker fees would allow a two-sided shadow test on Kalshi KXNBAPTS and KXNBASPREAD.

(e) Settlement Capture as a Hard Prerequisite

Verdict: Automated per-fill settlement, outcome, and fee/credit capture is a hard, non-waivable prerequisite across all three lanes before any new paper, shadow, or live quoting window opens. Zero waivers (read-only book probes like ProphetX's initial scan are exempt only because they simulate no fills). As an immediate dry run, retroactively backfill settlements on NOV-03's 31 NHL SOG fills (Nov 14–24) before Nov 28.

Mission-Test Basis: NOV-03 recorded zero settlements and zero p_novig_close captures. Without settlement capture, an undetected bias in the consensus anchor (like the 8.7–19.6pp overconfidence flagged by ROTTEN_LEG_V2 on holdout) can print positive markout forever while burning real cash. Running any new quoting study without settlement fails the mission test.

Minimum Required Per-Fill Ledger Schema

Every banked fill record (paper, shadow, or live; registry ID for module not in pack) must store:

Identity: fill_id, order_id, venue, lane_id, rung_id, event_id, market_ticker, family, side, window_type (PREGAME/LIVE), mode (PAPER/SHADOW/LIVE).

Execution & Reference: post_ts, fill_ts, fill_price, filled_contracts, notional_cost_usd, consensus_at_post, consensus_at_fill, venue_touch_at_post, venue_spread_at_post, consensus_book_count.

Markout & Same-Book CLV: consensus_plus_5m, consensus_plus_30m, consensus_close (T−15m), venue_close_mid (fixing NOV-03's 0/31 p_novig_close gap), pickoff_drift_pp, gross_closing_markout_c.

Settlement & Realized Economics (Hard Prerequisite):

settlement_status (PENDING, SETTLED_WIN, SETTLED_LOSS, VOID_PUSH, UNRECONCILED)

settlement_ts (UTC) and outcome_source (exchange settlement feed or official box-score resolver)

settlement_price (1.00, 0.00, fill_price on void/push, or fractional on dead-heat)

gross_realized_pnl_usd = (settlement_price − fill_price) × filled_contracts

venue_fee_assessed_usd and venue_credit_or_rebate_usd (tagged ACTUAL from exchange payload in live mode, or SIMULATED from exact verified fee formula in paper/shadow)

net_realized_pnl_usd = gross_realized_pnl_usd − venue_fee_assessed_usd + venue_credit_or_rebate_usd

net_closing_markout_usd = ((consensus_close − fill_price) × filled_contracts) − venue_fee_assessed_usd + venue_credit_or_rebate_usd

Reconciliation & Anti-Conflation Reporting Rules

Closing the UNKNOWN Order Leak: NOV-03 left 19 of 336 orders (5.7%) in UNKNOWN state. Add an automated T+2h and T+24h reconciliation job querying venue order history; require ≥ 98% of filled orders settled within 24 hours and UNKNOWN order rate ≤ 1.0% (live halt if > 2.0%).

Mandatory Dual-Track Scorecard (Never Combine Into One Headline Number): Every report must print two visually separated blocks:

Block A — Price Quality (Markout): Gross Closing Markout, Fee/Credit Load, Net Closing Markout (c/contract and % of turnover), Pickoff Drift, Winner's-Curse Gap — explicitly footnoted: "Model-expected value assuming unbiased closing consensus; NOT cash profit."

Block B — Cash Reality (Settlement): Settled Fill %, Actual Win Rate vs. Expected Win Rate (mean consensus_close), Gross Realized P&L ($), Fees & Credits ($), Net Realized P&L ($ and % of turnover), and Realized Calibration Z-Score:

Z_cal = Σ(settlement_price − consensus_close) / √[ Σ consensus_close · (1 − consensus_close) ]

If Z_cal < −2.5 on ≥100 settled fills, freeze promotion and audit the consensus anchor immediately.

(f) Size Scaling and Inventory Caps

Verdict: Start live micro-stake at $5 liability per quote (scaling to $10 after 100 clean live fills), and design steady-state compounding around $25 average fill notional (~133 fills/day for $100K/month turnover at 0.50% net = $500/month). Reserve $50 average fill notional exclusively for deep game moneylines (KXNBAGAME or verified ProphetX moneylines) once bankroll and live proof support it.

Target Fill Notional Choice ($5 vs. $25 vs. $50)

Why NOT $5 steady-state: Requires 20,000 fills/month (~666 fills/day) for $100K turnover. Worse, Kalshi's roundup(0.0175·C·P·(1−P)) formula penalizes tiny fills if rounding applies per fill to the nearest cent: a 1-contract fill at 50¢ rounds up from 0.4375c to 1.00c (2.00% of notional — more than double the headline 0.88% rate), and even a 10-contract ($5) fill rounds from 4.375c to 5c (1.00%). (Exact per-fill rounding increment is not in pack and must be verified on Kalshi before live launch.)

Why $25 is the operational target: Requires 4,000 fills/month (~133 fills/day) across three venues — achievable (~45–50 fills/day per active lane across NBA/NHL/NFL slates) with manageable monitoring load and negligible Kalshi rounding drag (50 contracts at 50¢ = ⌈21.875c⌉ = 22c = 0.88%). Fits inside Kalshi's observed median touch depth on KXNBAPTS ($23 ask), KXNBATOTAL ($28 ask), and KXNBASPREAD ($34 ask).

Why NOT $50 at launch: Exceeds median touch size on Kalshi points ($23), totals ($28), and spreads ($34), making our quote the largest visible target on the book and inviting toxic sweeps.

Size-Scaling Milestones (Earned Per Lane Independently)

(Basis: actual live bankroll B is not in pack; dollar equivalents shown for a $1,000 starter bankroll anchored to NOV-03. Never exceed the stated % of B.)

Sizing Level | Max Quote Liability | Unlock Milestone (On That Lane)
Paper / Shadow | $10 notional | Settlement capture live (measures realistic fill-through above NOV-03's $5 test)
Live Micro-Stake Entry | $5 (≤ 0.5% of B) | Passes Entry Gate in (g) + Luc's explicit go
Live Micro-Stake Proven | $10 (≤ 1.0% of B) | ≥ 100 live settled fills (≥ 10 game-days); NCM ≥ +0.35c; Drift ≤ rung cap; Z_cal > −2.0; live NCM within 0.50c of paper baseline
Compounding Target | $25 (≤ 1.5% of B; requires B≥$1,650, else cap at 1.5% of B) | ≥ 400 live settled fills (≥ 21 game-days); NCM lower 95% CI > +0.13c (>0.25% turnover); Net Realized P&L positive OR within −1.0 SD of expected markout; 0 unresolved operational errors
Deep-ML Scale (Game MLs only) | $50 (≤ 2.0% of B; requires B≥$2,500) | ≥ 1,000 live settled fills (≥ 45 game-days) + 1 full calendar month of positive Net Realized P&L on that lane

Inventory Caps & Automated Circuit Breakers

Per-Market Net Cap: 2× current quote size (never > 2.5% of B; e.g., $10 at Micro-Stake Entry, $50 at Compounding Target).

Per-Game Correlated Net Cap (summing spreads, totals, moneylines, and player props on the same game): 4× current quote size (never > 5.0% of B; prevents an overtime or blowout from hitting correlated props simultaneously).

Per-Lane Caps: Max 15% of B in open unfilled resting quotes simultaneously; max 25% of B in filled unsettled inventory per lane; max 50% of B in aggregate filled unsettled inventory across all three lanes combined.

Four Automated Circuit Breakers (Zero Human Delay):

Daily Loss Breaker: Halt lane for the remainder of the UTC day if daily realized + mark-to-market loss hits 3.0% of lane allocation (or 2.0% of total B across all lanes — $20 on $1,000 — during Micro-Stake Entry/Proven; 4.0% at Compounding Target).

Rolling Drift Breaker: Auto-halt a rung/family if rolling 30-fill mean pickoff drift exceeds +1.50pp or rolling 50-fill NCM drops below 0.00c.

Game-Sweep Breaker: Auto-cancel all open quotes on a game for 10 minutes if ≥ 3 distinct quotes in the same game fill within 60 seconds (hallmark of a lineup/injury sweep).

Operational Breaker: Auto-halt lane if UNKNOWN order rate exceeds 2.0%, consensus feed stalls > 4 minutes, or 3 consecutive API errors occur.

(g) Promotion and Kill Bars for a First Live Micro-Stake Step

Verdict: Amend and supersede RUL-20261112 (NOV-03's pre-registration) with a new Multi-Lane Maker Governance Framework (registry ID not in pack) for all post-Nov 28 work, while leaving NOV-03 untouched under RUL-20261112 until it closes Nov 28. Nothing in this design pre-authorizes live money — opening the gate requires Luc's explicit go.

Why RUL-20261112 Is Replaced (Not Carried Over Unchanged)

RUL-20261112 proved its worth on adverse-selection diagnostics (pickoff drift, winner's-curse gap, news-window pickoff), and those three metrics carry forward. However, it fails the multi-lane compounding mission in four ways: (1) it omits settlement capture and realized calibration, (2) it measures gross markout rather than fee-adjusted Net Closing Markout, (3) its +1.50pp drift bar is too loose for a 1.0c offset rung, and (4) its +1.50c closing markout floor would reject a highly profitable 1.0c–1.5c compounding rung earning +0.50c–+0.75c net.

Entry Gate for First Live Micro-Stake (Whichever Lane Earns It First — Expected: Novig)

All seven bars must pass on the candidate rung(s) before requesting Luc's go:

Sample Size: ≥ 160 usable settled paper/shadow fills across ≥ 14 game-days spanning at least 2 calendar weeks.

Net Closing Markout (NCM): Mean ≥ +0.50c/contract (≥ 1.0% of turnover at 50¢) AND 95% day-clustered lower CI ≥ +0.13c/contract (≥ 0.25% of turnover at 50¢), after fees and credits.

Pickoff Drift: Mean ≤ +0.50pp (1c rung), ≤ +1.00pp (2c rung), or ≤ +1.50pp (≥ 3c rung), with upper 95% CI ≤ rung limit + 0.50pp.

Winner's-Curse Gap: ≤ +0.75pp (sub-3c) or ≤ +1.25pp (≥ 3c).

News-Window Pickoff Share: ≤ 10% (tightened from NOV-03's 12%).

Realized Settlement & Accounting Integrity: ≥ 98% of fills settled; UNKNOWN order rate ≤ 1.0%; Realized Calibration Z-Score Z_cal > −2.0; Net Realized P&L within −1.5 SD of Net Closing Markout.

Why not require positive Net Realized P&L on 160 fills? Arithmetic check: on 160 fills at P = 0.50 with a true +0.50c (+1.0%) net edge, expected profit is +80c, while binary outcome SD is √160 × 50c = 632.5c (z = +0.13). A genuinely profitable +1% compounding engine still finishes negative ~45% of the time over 160 fills! Demanding positive realized P&L on 160 fills would kill valid lanes nearly half the time; requiring Z_cal > −2.0 catches real anchor/model failure without rejecting good math on coin-flip noise.

Venue Pre-Live Verification: p_novig_close capture ≥ 90% (Novig); exact fee-rounding & leave-Kalshi-out anchor verified (Kalshi); direct fee/netting rules verified (ProphetX).

First Live Micro-Stake Window Caps, Kill Bars, and Cadence

Window Scope & Stake Caps (14-Day Live Validation Window):

Max live allocation: $250 (or 25% of B, whichever is smaller).

Quote size: $5 liability per quote (venue minimum order sizes are not in pack — verify before live launch; if a venue's minimum exceeds $5, pause and get Luc's sign-off on the adjusted minimum).

Exposure caps: $10 per market, $20 per game, $50 hard cumulative realized stop-loss (20% of the $250 micro-stake cap).

Live Kill Criteria (Any Single Tripwire Halts Live Quoting Immediately → Revert to Paper):

Drift Kill: Rolling 40-fill pickoff drift ≥ +1.50pp (1c/2c) or ≥ +2.00pp (≥ 3c) across ≥ 5 game-days.

Markout & Paper-to-Live Degradation Kill: Rolling 50-fill NCM ≤ 0.00c, OR live NCM degrades by > 1.00c below the paper baseline on the identical rung (catches real-world queue/latency leakage that paper didn't see).

Realized Loss / Calibration Kill: Cumulative net realized loss reaches $50, OR Z_cal < −2.5 on ≥ 60 settled live fills.

Operational Kill: UNKNOWN order rate > 2.0%, any duplicate/runaway order loop, settlement reconciliation lag > 24 hours, or actual exchange fees exceeding modeled fees by > 10%.

Review Cadence: Automated morning scorecard every day after settlements post; Day 7 Checkpoint (early kill & paper-vs-live slippage audit); Day 14 Gate (formal review to promote to $10 quotes, hold, or kill — requiring Luc's sign-off).

(h) Interaction with Window 1 RFQ and the Dec 2 Checkpoint

Verdict: Protect Window 1 RFQ recorder provisioning as the #1 engineering priority (nothing on Kalshi singles may compete with it), do not overload the Dec 2 own-bettor checkpoint (RUL-20261122) with the full three-lane maker design, and establish a dedicated Maker-Lane Pre-Registration Gate on Dec 4, 2026 immediately after NOV-03 (Nov 28), AUT-01 (Dec 1), and RUL-20261122 (Dec 2) have all read out.

Strict Sequencing Rules (No Collision with Window 1 RFQ)

Must NOT compete with Window 1 RFQ: Window 1 already has a locked pre-registration (Nov 19) and Nov 24 ratifications ($10-preview exclusion, spam flag, ROTTEN_LEG_V2 shadow-only); recorder provisioning is the sole open step. Delaying it delays the fastest active Kalshi revenue path and fails the mission test. Freeze all Kalshi singles code deploys, new Kalshi API polling, and Kalshi credential changes until the Window 1 RFQ recorder is live and banking cleanly for 24 hours.

Safe to execute in parallel right now (zero Kalshi infra contention):

Desk verification of ProphetX's direct fee/netting schedule and Kalshi's LIP eligibility & small-fill fee rounding.

Offline settlement backfill on NOV-03's 31 NHL SOG fills (zero touch to running NOV-03 scheduler through Nov 28).

Building the shared settlement-capture module and ProphetX's 7-day read-only book probe (separate credentials/venue from Kalshi).

Reuse vs. Build Separately from RFQ Machinery

Component | Ruling | Reasoning
Multi-book consensus fair-value engine | REUSE — with mandatory modification | Must enforce leave-venue-out exclusion on every lane (leave-Kalshi-out on Kalshi; leave-ProphetX-out on ProphetX; leave-Novig-out on Novig) to close Diagnosis Memo §8 gap #7 so a lane never anchors to its own venue's price.
Kalshi auth, rate-limit wrapper, fee math, GCS Parquet banking & CI evaluator | REUSE | Proven infrastructure (ev/novig/maker_study.py day-clustered CI pattern and gs://concrete-crow-445205-m4-mlb-data/ banking pattern). Add singles 0.0175 vs. KXMVE 0.035 fee-switch.
Holdout calibration audit pattern (ROTTEN_LEG_V2-style) | REUSE (methodology only) | Separate calibration Z-score from raw P&L on every scorecard so model overconfidence is caught early.
RFQ trust book & ROTTEN_LEG_V2 creator-scoring filters | BUILD SEPARATELY (do NOT reuse) | RFQ combo adverse selection depends on creator identity and selected-leg correlation; anonymous CLOB singles quoting has no counterparty ID and requires price-drift, dispersion-spike, and game-sweep guards instead. Reusing RFQ trust logic on CLOBs fails the mission test.
Order-lifecycle & inventory state machine | BUILD SEPARATELY | RFQ is ephemeral quote-on-request; CLOB market making requires persistent resting quotes, partial-fill reconciliation, heartbeat cancel/replace, and per-market/per-game inventory caps.
Bankroll ledger & risk circuit breakers | BUILD SEPARATELY | Isolate Window 1 RFQ combo P&L and risk limits from singles market-making P&L; aggregate only at the top-level $500/month mission tracker.

Governance Calendar & Dedicated Gate

Dec 2 Checkpoint (RUL-20261122): Owns only its scheduled scope — ruling on AUT-13's admission bar #2 disagreement (39.0%–41.1% per sample-row vs. 95.3% per unique contract ever showing ≥ $25 ask) and deciding whether the Kalshi own-bettor redesign converts into or hands off surface to the Kalshi singles maker lane.

Dedicated Maker-Lane Gate — Dec 4, 2026 (Pre-Registration Lock): Lands cleanly after NOV-03 closes (Nov 28), AUT-01 scores (Dec 1), and RUL-20261122 rules (Dec 2).

Target Window | Deliverable / Milestone
Nov 25 – Nov 28 | Complete Window 1 RFQ recorder provisioning (priority #1); NOV-03 closes untouched Nov 28; offline settlement backfill on NOV-03 fills; desk audit of ProphetX fees & Kalshi LIP/rounding.
Nov 29 – Dec 2 | Build & verify shared settlement-capture module; launch 7-day ProphetX read-only book probe; AUT-01 scores Dec 1; Dec 2 RUL-20261122 checkpoint rules on AUT-13.
Dec 4 (Dedicated Gate) | Maker-Lane Pre-Registration Lock: lock Novig 4-rung offset ladder + Kalshi singles shadow config (informed by Dec 2) + Multi-Lane Governance Framework.
Dec 5 – Dec 19 | Run Novig offset ladder (≥14 game-days) and Kalshi KXNBAPTS/dislocated game-line shadow ladder in parallel; read out ProphetX probe (~Dec 7–8) and launch ProphetX paper quoter (~Dec 10); PRD-04 read Dec 16 untouched.
Dec 20+ | First Live Micro-Stake Gate Review (expected Novig first; Luc's explicit go required).

What would change this ruling: If Window 1 RFQ recorder provisioning hits an external blocker past Dec 2, decouple Novig and ProphetX completely — launch the Novig offset ladder on Dec 3 (zero Kalshi dependency once settlement capture is verified) while keeping Kalshi singles shadow quoting held until Window 1 is banking cleanly.

[End of Gemini response. The page footer reads "Gemini is AI and can make mistakes." and the model badge reads "Neon High".]
