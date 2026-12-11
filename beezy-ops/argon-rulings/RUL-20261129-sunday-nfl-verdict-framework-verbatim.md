# RUL-20261129-sunday-nfl-verdict-framework — VERBATIM

Source: Gemini web UI consult, Neon High (most capable reasoning model offered).
Chat: https://gemini.google.com/app/29809721cb33534e ("Sunday NFL Slate Verdict Framework")
Run: Sat Nov 28, 2026, 11:59 PM – Sun Nov 29, 12:02 AM CT (runtime-measured).
Prompt: operator's consult on Sunday NFL readiness, the fill-test verdict rule, Novig NFL progress, and pre-kickoff changes (full prompt in the browser task record).

---

Overall Ruling: You are making operational progress (freeze fixed, 24-hour tape completing in an hour, NBA rebounds live in shadow), but you are not yet set up for a clean, unconfounded NFL Sunday verdict. Month 1 of your two-consecutive-month $500/month hurdle begins on December 15, 2026 (16 days from tonight), so you cannot afford a wasted Sunday that ends in "maybe." Two targeted fixes before 10:00 AM CT turn tomorrow from passive monitoring into a hard decision day.

Q1. Readiness (Lane by Lane)

Plain language: Only two of your four lanes (NBA Rebounds and the RFQ Tape Recorder) are fully ready right now. Your live-money RFQ fill test has a silent collateral-lock trap that can taint a zero-fill read during the noon NFL rush, and your Novig capture VM is too unstable to guarantee clean closing-line data. Both are fixable before kickoff.

Lane | Verdict Tonight | Decisive Read Possible Tomorrow? | Mandatory Pre-Kickoff Action (Before 10:00 AM CT)
Kalshi RFQ Fill Test (Live, $271.32) | Yellow (Confounded Risk) | Only if collateral starvation is ruled out. Two $125 Tier A quotes lock $250 (92% of your $271 cap) for 300 seconds. On Saturday's college slate you already hit $270.92 committed. Across 6 simultaneous noon CT NFL games, 5-minute holds on abandoned sessions will starve live flow and muddy a zero-fill verdict. | 1. Pull a 15-minute diagnostic from the 12:58 AM CT 24h tape: measure % of eligible RFQs blocked by cap, p95 time-to-fill on executed RFQs, and whether your 460 Saturday quotes were outpriced or ignored. 2. Cut quote TTL via config from 300s to 45-60s (no code rewrite). 3. Verify telemetry logs cap_blocked_count alongside quotes_landed.
Novig Singles Study (Paper, Read-Only) | Red (Data Gaps) | No for model edge; yes for market-relative harvestability if stabilized. Hourly restarts mean up to 59-minute blind spots right through Sunday inactives (10:30 AM CT) and noon kickoff closes. | 1. Replace the hourly watchdog with immediate auto-restart (systemd Restart=always, RestartSec=10 or 1-minute watchdog) and check VM RAM/disk OOM logs. 2. Confirm whether resting top-of-book size (dollar depth) is being recorded; do not rewrite the scraper tonight if it is not.
NBA Rebounds Shadow (Paper, $1,000) | Green (Ready) | Yes (Proof-of-Life Track). Day 1 is complete, Quarter Kelly (5% cap) has exact parity, and Day 1 grades at 7:00 AM CT. | 5-minute check at 7:05 AM CT confirming the graded summary wrote cleanly. Zero code or config edits.
Kalshi RFQ Tape Recorder | Green (Ready) | Yes. Completes its clean 24-hour tape at 12:58 AM CT and lifts the freeze on Kalshi singles code work. | At 7:00 AM CT, verify zero gaps across the 24h file and copy/archive a read-only backup off the unstable VM.

Q2. The Fill-Test Verdict Rule

Plain language: Modify the operator's proposed rule. Bare "zero fills = dead slice" is too fragile if the quoter freezes or spends noon kickoff pinned at the $271 cap, and it leaves "a handful of fills" open to endless debate tomorrow night. Replace it with a two-step mechanical rule evaluated at 8:00 PM CT Sunday (after Sunday Night Football kicks off at 7:20 PM CT).

Step 0: Test Validity Gate (All 3 Must Pass)

Tomorrow's Sunday slate (10 Week 12 games: 6 at noon CT, 3 in the afternoon window, 1 at 7:20 PM CT) counts as a VALID test only if:

Uptime: Quoter heartbeat uptime is ≥95% from 10:00 AM to 7:30 PM CT, with zero continuous stalls exceeding 15 minutes during the 11:00 AM to 12:15 PM CT peak.

Sample Size: At least 300 quotes land on Sunday (bringing the Sat+Sun sample to ≥760 landed quotes).

Unstarved Access: Eligible Tier A/B RFQs skipped due to the $271 collateral cap are <40% during the 11:00 AM to 12:15 PM CT window.

If any validity gate fails, the verdict is INVALID (Ops Failure), not a market kill. Fix the specific bottleneck Monday and re-run on Monday Night Football / NBA.

Step 1: Mechanical Verdict Bands (Evaluated at 8:00 PM CT Sunday, Assuming Valid Test)

Let F equal total accepted fills on Sunday, Nov 29 (00:00 to 20:00 CT).

F = 0 (Zero Fills): KILL THE SLICE.

Conclusion: Across ≥760 weekend landed quotes at near-breakeven shade (2c mid-range, 1c at 86-92c, 0c tail), the 95% upper bound on your acceptance rate is <0.4% (3/760 = 0.39%). Either the RFQ flow is overwhelmingly abandoned sessions or faster/tighter makers are taking 100% of executable flow below your positive-EV floor (especially with Kalshi combo maker fees running at 50% of taker rates).

Mechanical next move: Freeze all engineering on Tier A/B combo RFQ quoting on Monday morning. Do not run a Tier B empirical-prior experiment to chase fills on a $10-capped tier when Tier A ($125 cap) cleared zero. Pause the combo quoter, keep the $271.32 balance intact on Kalshi, and shift 100% of Kalshi engineering to Kalshi singles maker work (unblocked at 12:58 AM CT).

1 ≤ F ≤ 4 (Handful of Fills): PULSE ONLY, GATE ON TOXICITY.

Conclusion: The pipe works, so buyers can hit your quotes, but 1 to 4 fills on an NFL Sunday peak cannot move the needle on a $500/month hurdle. Thin-shaded rare fills also carry severe adverse selection risk (getting filled only when your fair value is stale).

Mechanical next move: Ignore raw win/loss on 1 to 4 bets. Grade every fill's leg-implied CLV / 5-minute markout against sharp consensus by Monday noon:

Mean markout <0c: KILL immediately. Adverse selection confirmed; reallocate all effort to singles.

Mean markout ≥0c: Leave the combo quoter running on zero-maintenance autopilot (cap engineering time at 0 hours/week) and still shift ≥80% of engineering bandwidth to Kalshi singles and NBA Rebounds.

F ≥ 5 (Executable Flow): KEEP 7 DAYS, GATE ON MARKOUT AND RUN-RATE.

Conclusion: Real executable retail demand exists on this slice.

Mechanical next move: Grade leg-level CLV / markout by Monday noon:

Mean markout <0c: SHUT OFF immediately. You are paying adverse selection with live capital.

Mean markout ≥+1.0c (positive net EV after fees) and zero toxic injury sweeps: Run 7 more days through Sunday, Dec 6. Set a hard Dec 6 continuation bar of ≥$50/week in realized expected EV. Below $50/week, demote it to passive sidecar status and do not let it delay singles deployment.

Q3. NFL Progress Beyond the Fill Test (Novig Capture)

Plain language: The honest answer is fill test plus data banking, full stop. Do not spend a single minute tomorrow trying to patch nine failed NFL prop models or revive the down projection board.

However, data banking on Novig tomorrow can still deliver a high-value strategic answer without any NFL model at all. Because Novig charges $0 taker and $0 maker fees on pregame straight trades, a genuine +1.84c mean edge against sharp consensus is potentially harvestable as a pure market-relative (consensus-following) taker strategy, requiring zero proprietary NFL projection models.

The catch is that a single-instant census (+1.84c mean, 56.7% at ≥+0.5c) cannot separate real edge from mirage liquidity (a $3 resting order or a stale consensus feed lagging behind a sharper Novig maker). To answer whether Novig's off-consensus NFL prices are harvestable later, tomorrow's game-day capture must record five specific things across the 10:00 AM to 3:25 PM CT windows:

Resting Dollar Depth at Top-of-Book (and Levels 2-3): Price without size is un-tradeable. You need the distribution of dollars available at ≥+1.0c vs sharp consensus to verify whether daily capacity can realistically contribute toward $500/month.

Edge Persistence (Half-Life): Timestamped snapshots at ≤60-second intervals showing how long a ≥+1.0c discrepancy survives. If median survival is <15 seconds, free-data polling cannot harvest it; if ≥2 minutes, it is cleanly harvestable.

Convergence Direction Through Kickoff Close (T-0): Aligned timestamps of Novig top-of-book and sharp consensus from T-120 min through kickoff. If Novig converges toward sharp close, the edge is real (positive realized CLV). If sharp consensus moves toward Novig, your free consensus feed was stale and taking Novig is negative EV.

Pregame-to-Live Cutoff Timestamp: Exact flip time when each market transitions from $0 pregame fees to Novig's live taker fee (0.06 × P × (1 − P) per contract), preventing false pregame backtests after kickoff.

Explicit Uptime/Gap Log: Any outage longer than 5 minutes during 10:30 AM to 12:00 PM CT invalidates closing-line scoring for the 6 noon games.

If your current scraper already writes depth and aligned consensus timestamps, stabilizing the VM before 10:00 AM CT turns tomorrow into a decisive go/no-go read on Novig pregame taking by Monday. If it only writes top price without depth, do not code a rewrite overnight: stabilize the VM, bank the tape through Dec 2, and accept that tomorrow's NFL scope is strictly the fill test plus raw capture.

Q4. Pre-Kickoff Changes (Highest Leverage Only, Max 2)

Change: Check the 12:58 AM CT 24-hour tape this morning and cut Kalshi RFQ quote TTL from 300s to 45-60s (while keeping Tier B's pricing bound frozen).

Why: With 16 days until Month 1 of the Feb 14 profit hurdle begins, a confounded Sunday fill test is your most expensive possible failure mode. Dropping TTL via config frees locked collateral 5x faster during the 6-game noon rush so tonight's 8:00 PM CT kill/keep verdict is ironclad. Leaving Tier B's strict worst-case bound untouched avoids introducing an untested pricing variable 12 hours after fixing a production freeze.

Change: Tighten the Novig/Kalshi capture VM watchdog from hourly (60 min) to immediate auto-restart (RestartSec=10 or 1-minute cron) before 10:00 AM CT.

Why: If the RFQ combo slice dies at 8:00 PM CT tonight, your fastest live-profit bridge before December 15 is NBA Rebounds plus either Kalshi singles or Novig zero-fee pregame singles. An hourly restart loop on an unstable VM will blow holes straight through the Sunday 10:30 AM to 12:00 PM CT NFL closing window and cost you a full week of calendar time you do not have. Ten minutes of process-supervision hygiene before kickoff protects the only clean NFL dataset you can collect all week.

---

## Follow-up (same chat, Nov 29, 2026, 12:04-12:05 AM CT, runtime-measured)

Operator pushed back on the Q4 TTL cut with tape evidence (131s median time-to-trade; 60s covering ~28% of venue executions; venue-gone + reconciliation releases active; Saturday's $270.92 a peak, not a pin; the <40% cap-blocked validity gate already measuring starvation; TTL not a verified config-only flip). Response verbatim:

Ruling: Withdraw the TTL cut. Hold TTL at 300 seconds untouched through Sunday, and let the <40% cap-blocked validity gate carry the starvation check.

Your tape evidence overturns the premise of my Q4 cut. My original 45 to 60s recommendation assumed passive collateral lock on dead sessions and fast execution on real ones. Given a measured 131-second median time-to-trade (with 60s capturing only ~28% of venue executions) and active venue-gone plus reconciliation releases already moving collateral back off the ledger, cutting TTL is strictly negative EV for tomorrow's test.

Why Withdraw (Not Modify)

1. You would trade a guarded risk for an unguarded confound. Cutting to 45 to 60s, or even a middle number like 150s, shears off a large share of real venue executions right in the middle of the fill distribution. That creates a mechanical false-zero that the verdict framework cannot distinguish from dead demand. By contrast, if 300s causes real collateral starvation during the noon rush, the <40% cap-blocked validity gate catches it cleanly and blocks a false kill.

2. No conditional mid-morning cut either. Modifying a deployed parameter live during the 11:00 AM ramp splits the slate into two regimes and puts a freshly stabilized quoter back at regression risk right before peak NFL volume. Leave the fixed binary alone.

3. If collateral does starve at 300s, TTL is the wrong lever anyway. When venue executions naturally take ~2+ minutes, shortening TTL breaks the product. The right fix for a collateral crunch is more capital, smaller per-quote size, or a concurrency cap — not a shorter window on a slow venue.

Locked Parameters for Sunday (Nov 29)

- Quote TTL: 300s (frozen; zero code or binary deploys to the live quoter before the 8:00 PM CT verdict)
- Starvation Validity Gate: Cap-blocked share of eligible Tier A/B RFQs must stay <40% across 11:00 AM to 12:15 PM CT (alongside ≥95% uptime and ≥300 Sunday quotes landed).
- Read-Only Check Before 10:00 AM CT: Verify from tonight's existing log schema that you can calculate cap_blocked / eligible_rfqs post-hoc for that 11:00 AM to 12:15 PM CT window without touching the running build.
- Mechanical Monday Fallback (Only if Cap-Blocked ≥40%): Sunday scores INVALID (Ops/Capacity Failure), not a market kill. On Monday, keep TTL at 300s and cut the per-quote cap (for example, Tier A $125 → $75) or raise aggregate capital — do not touch TTL.

With the TTL change withdrawn, your only mandatory pre-kickoff ops action before 10:00 AM CT is tightening the capture watchdog to immediate auto-restart (systemd Restart=always, RestartSec=10 or 1-minute cron). Let the Kalshi quoter run clean as deployed and grade the numbers at 8:00 PM CT.

---

## Second follow-up (same chat, Nov 29, 2026, 12:12-12:15 AM CT, runtime-measured)

Operator presented the zero-fill diagnosis evidence pack (memo ~/workspace/beezy/fill-test-zero-fill-diagnosis-2026-11-29.md) and the owner's "bad prices" hypothesis. Response verbatim:

Overall Ruling: Hold the live quoter and Sunday's 8:00 PM CT verdict rule completely untouched. The owner's "bad prices" read is right in substance — your NO fair is sitting under the market's clearing price, not because you are padding margin, but because your fair model itself is mispriced. Zero fills are not a latency or collateral story; they are a pricing story. The tape join will tell you whether to kill the slice or rebuild the fair model on Monday.

Q1. Cause Ranking

Plain language: Zero fills across roughly 1,900+ landed quotes (95% upper bound on fill rate: 0.16%) is not a coin-flip miss. It is a structural zero. Something in the flow is systematically filtering your quotes out before a buyer can ever choose them.

1. Primary Cause (#1): Our NO bid sits under the market's clearing price. You already proved from the venue tape that real executions do happen (median 131s). Your quotes then rest through that full window — 801 released venue-gone at 109s median rest, 70 running to TTL — and still get zero. A resting quote that survives the venue's normal execution window and dies unfilled is, by definition, too cheap to clear. The +4.0c median submitted-minus-bar proves you are not overcharging vs your own bar; it does not prove your bar is anywhere near the market. If your fair is 3-5c under the clearing NO, your thin 0-2c shade leaves you permanently 1-3c out of the money. The funnel proves the pipe is not clogged: 367 quote attempts in 3 hours, 252 landed, and only 1,616 cap rejections (0.3%) — the quotes are getting there. They are just not good enough to win.

2. Secondary Cause / Amplifier (#2): Dead and preview flow. Heavy UI preview churn shrinks the denominator of real buyers. Your 244,632 in-play legs, 131,971 uncovered legs, and 78,383 stale-queue rejections show the venue is flooded with RFQs that were never executable. The 555,635 evaluations in 3 hours (250,585 in the last 30 min) are dominated by slip-building, abandoned, or in-play previews. Even if 10% of that flow were real buyers, you would still expect fills at a clearing price — so preview flow alone cannot explain 0/1,900. It amplifies the pricing miss by diluting the real-buyer pool.

3. Minor / Non-Causal (#3): The 24% rfq_closed submit leak. At a 1.41s median RFQ age, most of those 284 failed submits are rapid slip-building cancellations, not a slow quoter. Even if you recovered all 284, your landed count would rise from 888 to ~1,172 in 6 hours — still 0 fills. A leak that big is worth fixing on Monday for efficiency, but it cannot explain a 0% fill rate on the 888 quotes that did land and rest.

4. Ruled Out Tonight (#4): Collateral cap starvation. At 1,616 cap rejections out of 555,635 evaluations (0.3%), the $271 cap is not the binding constraint. Saturday's $270.92 peak was a transient spike with active venue-gone and reconciliation releases cycling collateral back. Your <40% validity gate will catch it if it becomes binding for peak NFL traffic anyway.

Q2. The Owner's "Bad Prices" Read and Prime Fair-Value Suspects

Plain language: The owner is right in substance, wrong only if they think we are padding margin. Showing +4.0c submitted-minus-bar with 0.0% at or under bar proves your submitted prices are more generous than your own demanded-edge bar. That is the opposite of padding. The problem is one level deeper: the bar itself — your fair — is sitting below the market's clearing price. You gave up 4c of edge and still did not clear, which means your fair is at least 4c under the market, and probably more.

If fair is sitting below the clearing market, here is the suspect ranking based on tonight's mix (Tier A: 697 of 888 quotes, 78.5%; Tier B: 191, 21.5%):

1. Prime Suspect (#1): Leg-book pricing. Because Tier A is nearly four-fifths of all landed quotes and has no strict-bound distortion, Tier A's zero is a pure leg-pricing signal. Your NO fair is 1 - P(all YES). If leg YES probabilities carry residual sportsbook vig, stale books, or a bad best-price selection, P(all YES) is overstated and NO fair is understated. A 1-2c error per leg compounds across a 3-4 leg parlay into a 3-6c NO miss — exactly the size of the gap your +4c shade could not close.

2. Co-Suspect (#2, tied with #1 if active in Tier A): Unpriced-leg handling. Admitting up to 3 unpriced legs forces the pricer to guess or bound them. If those guesses are systematically low (treating an unpriced leg as near-certain YES), P(all YES) is inflated and NO fair collapses. This is tied with leg-book pricing if unpriced legs are common in Tier A; it is the prime suspect if the tape join shows zero fills concentrated in quotes with ≥1 unpriced leg.

3. Secondary Suspect (#3): The copula. Over-penalizing positive correlation pushes P(all YES) up and NO fair down on same-game parlays (SGPs). However, uncorrelated multi-game combos are unaffected by correlation penalties. Unless almost all 697 Tier A quotes are correlated SGPs, the copula alone cannot explain zero fills across the full Tier A book.

4. Ruled Out as Primary (#4): Tier B strict worst-case bound. Tier B is only 21.5% of landed quotes. Even if the strict bound makes Tier B 100% unfillable, it cannot explain 0/697 on Tier A.

Q3. Pre-Verdict Changes?

Plain language: No. Make zero price or code changes before 8:00 PM CT Sunday. The locked mechanical verdict rule stands unchanged: zero fills on a valid Sunday kills the ratified combo RFQ slice.

Three reasons this holds even if fair is the culprit:

1. No blind repricing on live capital. You are already quoting near-zero shade (2c mid, 1c at 86-92c, 0c tail) with Kalshi maker fees still to clear. Raising NO bids blindly without knowing competitor clearing prices is how you convert zero fills into negative-EV adverse selection fills on a $271 bankroll.

2. Being outpriced by sharper makers IS a valid kill. Under your free-data constraint and a Dec 15 Month-1 start for the Feb 14 profit hurdle, if your ratified fair + thin shade sits several cents below clearing prices, there is no positive-EV margin left in this slice. You do not fix a negative-margin market by weakening your fair model to force fills; you shut it down and move to a better lane (Kalshi singles, NBA Rebounds, Novig pregame).

3. Zero regression risk. You fixed a production freeze tonight. Leaving the binary untouched guarantees an unconfounded Sunday test.

Q4. Timing of the Tape Measurement

Plain language: Run it before the 8:00 PM CT verdict, strictly read-only and offline, Sunday morning or afternoon. Do not push it to Monday.

The clean 24-hour RFQ tape closes at 12:58 AM CT (under an hour from now) and already overlaps your 888+ recent landed quotes. Copy the archived tape off the VM and run the join locally so there is zero load or risk on kalshi-quoter-1 or the Novig capture VM.

Why Sunday afternoon beats Monday:

- With 16 days until Dec 15, running a 30-minute read-only script Sunday afternoon prevents burning Monday morning on a decision you could have made before the verdict.
- It kills any Sunday-night rationalization ("maybe we just tweak Tier B and run one more week") by pairing the zero-fill verdict with a cause: dead flow vs. outpriced vs. something else.
- It is the only measurement that can distinguish "no buyers" from "buyers, but not at your price" before you reallocate capital Monday.

Mechanical Read for the Read-Only Tape Join (Stratified by Tier A vs Tier B, and 0 vs ≥1 Unpriced Legs):

- Venue execution rate on our quoted RFQs <5%: Dead/preview flow dominates. If Sunday fills = 0, kill the slice permanently; there is no tradeable volume to chase, even at a better price.
- Venue execution rate >=5%, and median (venue_exec_NO - our_submitted_NO) > +2.0c: Competitors are consistently clearing >2c above your already-thin fair. Under free data, you have no cheap fix for a 2c+ fair gap on a $271 bankroll — kill the slice Monday and reallocate to singles/NBA Rebounds/Novig, where your edge is measurable.
- Venue execution rate >=5%, and median (venue_exec_NO - our_submitted_NO) <= +1.0c (or negative, meaning trades cleared at or worse than your bid): Stop assuming it is a pricing problem. The venue is executing near your price, so the zero is a flow/visibility problem (your quotes are not reaching live buyers, or RFQs are preview-only). Do not kill on price; fix distribution/visibility first, then re-test with a 1-week extension.

---

## Third follow-up (same chat, Nov 29, 2026, 12:59-1:01 AM CT, runtime-measured)

Operator presented the tape-join results (memo ~/workspace/beezy/tape-join-results-2026-11-29.md) for a check before reporting them as final: the direct RFQ-level join was impossible (banked decision log holds only 103 of ~1,900 quotes; the tape contains exactly 1 of those 103, the rest dropped at recorder intake), so the headline rests on a market-level proxy join of the recorder's ADMITTED_FIRE RFQs to captured combo-market trades. Response verbatim:

Overall Ruling: Clear to report these numbers as final, with two mandatory framing adjustments: label the join as a market-level proxy with explicit coverage caveats, and correct the "lottery premium" phrasing in Q2 before presenting it to the owner. The "outpriced beyond a cheap fix" conclusion stands cleanly on this evidence. Sunday's 8:00 PM CT mechanical verdict rule stays untouched, Monday's fork does not change, and the planned 72-hour combo tape read is canceled.

Q1. Mechanical Read on Proxy Evidence

Plain language: Yes, the "outpriced beyond a cheap fix" read stands, even on the closest call (excluding the top 2 tickers). The proxy caveats are real and should be disclosed plainly, but none of them can rescue the economics.

Here is why the +2.8c ex-top-2 margin against the +2.0c threshold still clears the kill bar:

1. The uplift sample is stronger than 103 quotes, and the ceiling stress-test still fails. The 103 banked quotes gave median +4.0c (range +1c to +6c), which matches the full 888-quote live decision log from earlier tonight (median +4.0c, mean +3.84c, range +1c to +6c). Even if you throw out the median and apply the absolute maximum +6.0c uplift to every single one of those 478 ex-top-2 executions, the median trade (+6.79c vs bar) still clears +0.79c above your submitted price.

2. You are losing against your own fair value, not just your shade. Thin pricing already compressed your shade to 2c mid-range, 1c at 86-92c, and 0c at the tail. When the ex-top-2 market clears at +2.8c above submitted, the median winning maker is bidding +0.8c to +2.8c above your model's fair value before Kalshi combo maker fees. Closing that gap is not a cheap config tweak; under your current fair model, matching the market puts you into negative EV immediately.

3. Proxy bias cuts both ways, and neither rescues the slice.

Where the proxy can look harsher than reality: Market-level matching over 300s picks up trades on continuously active tickers (median 1.6s to first print) and reflects the winning price, not rejected quotes. However, in a winner-take-all RFQ, the clearing price IS the hurdle you have to beat.

Where the proxy understates the problem: The 4.14% follow-up attach rate makes the 6.8% Tier A execution rate a strict floor. Real volume is clearly clearing across 146+ tickers, and your live quoter went 0 for 1,900+ against it.

One reporting hygiene check: Clarify in your final report that the "99% above +2c" figure on the 478 ex-top-2 executions is measured against bar (parallel to the pooled "100% > +2c above bar"), not against estimated submitted price. Even vs bar, seeing virtually zero trades clear near bar + 1c to bar + 2c rules out a hidden competitive pocket.

Q2. The Mechanism and Monday's Fork

Plain language: Fix the economic explanation before sending it to the owner, because "lottery premium" points in the wrong direction here. This mechanism does not change Monday's fork, and building a combo-market-implied fair is circular for one-sided NO quoting.

Correcting the mechanism: A retail lottery premium means bettors overpay for longshot YES tickets (pushing YES prices up and NO prices down). When a 9-to-10-leg NBA SGP prints NO at 99.4c (YES at 0.6c) against your 85c leg-implied bar (~89c submitted, ~89c to 91c fair, implying 9% to 11% YES), the market is pricing YES roughly 15x lower than your model. Makers selling YES at 0.6c may still be collecting a hefty lottery markup over a true 0.1% event, but your leg-book + copula/bound/unpriced-leg pricer is wildly overstating joint hit probabilities on deep SGPs.

Why this does not change Monday's fork (Kill vs Rebuild):

The problem is not isolated to 9-to-10-leg longshots. Stripping out those top 2 tickers still leaves 146 tickers where the market clears +2.8c above your submitted price (above your fair value).

Capital efficiency at 99.4c NO is terrible on $271.32. Even with a perfect tail model, risking $99.40 of collateral to capture ~0.4c of theoretical edge minus fees is a balance-sheet game for six-figure market makers, not a $271 account trying to clear $500/month starting December 15.

Rebuilding SGP tail correlation under free data is a multi-week research sink. With 16 days until Month 1 begins, Monday's rule holds: 0 Sunday fills = kill the combo slice and move 100% of Kalshi engineering to singles.

Why a combo-market-implied fair is circular:
On one-sided NO-only RFQs, you cannot capture a two-sided bid-ask spread. If you define fair value from Kalshi's own combo prints, bidding above recent NO prints to win RFQs is negative EV by construction, and bidding below recent NO prints puts you right back at zero fills. The only legitimate uses of combo prints are as a sanity/circuit-breaker filter (abort quoting when your independent fair disagrees with the tape by >3c) or as an offline calibration check to diagnose model bugs. They cannot serve as your alpha engine.

Q3. Recorder Coverage and the 72-Hour Tape Read

Plain language: Dropping 102 of 103 of your own quotes at intake (99% loss) and capturing only 4.14% of follow-ups destroys the recorder's value for quantitative grading. Cancel the planned 72-hour combo tape read and do not spend Monday repairing the combo recorder.

What this recorder can and cannot support going forward:

Evidentiary Use | Valid on Current Recorder? | Why
Coarse directional diagnostics & execution floors (e.g., +6.8c to +14.4c gap, >=6.8% Tier A activity) | Yes | Signal is an order of magnitude larger than sampling error; missing follow-ups only make execution rates conservative floors.
RFQ-level quote attribution / fill-rate forecasts / monthly EV sizing | No | 99% intake drop on your quotes and 95.9% missing follow-ups break attribution. Queue-full drops are non-random: they peak during burst windows (like NFL kickoff), biasing any volume or edge extrapolation.
Adverse-selection markouts or tight (<2c) pricing audits | No | Selection bias from dropped burst windows can easily swing a 1c to 2c read.

Actionable ruling for Monday:

Drop the 72-hour combo read. Collecting 48 more hours from a 4.14%-attached pipe adds zero decision value to a slice that is already structurally outpriced by +2.8c to +10.4c. The clean 24-hour tape already served its purpose by unblocking Kalshi singles code work at 12:58 AM CT.

Do not patch the combo recorder unless that exact process is being reused for Kalshi singles. If you reuse it for singles, filter subscriptions upstream of the queue so you only ingest target markets instead of drinking 705k raw RFQs into a saturated queue, and require >= 90% targeted intake capture and >= 80% follow-up/book-update capture before trusting any tape-based singles grade.


---

## Fourth follow-up (Nov 29, ~06:23-06:26 CT): pricer-correction architecture ruling

Overall Ruling: Keep Lane (1) running at full speed, but halt the tape-fitted haircut in Lane (2) immediately. Fitting a leg-count haircut to Kalshi's 1,043 combo executions reintroduces the exact circularity we ruled out last turn, and the current train/validation split has a structural flaw. Rank hard scope limits and upstream sharp-panel leg repricing above any statistical patch. If tonight's verdict is F=0, the Monday morning kill on the live combo quoter still stands; Lane (1) transfers directly to Kalshi singles, and any corrected combo pricer only earns a single micro-stakes retest if it clears four non-circular gates without delaying singles by a day.

Q1. Correction Architecture

Plain language: Your current Lane (2) prototype is not the right correction architecture, and it contains two methodology bugs that will produce a false green light. You should fix the structural scope and upstream leg inputs first, and scrap the tape-fitted haircut completely.

Why Lane (2) fails as currently framed:

1. Circularity disguised as calibration: Fitting a leg-count correlation haircut to minimize error against Kalshi's 1,043 combo prints optimizes your fair value to match competitor bids, not true event probabilities. When you then backtest "fraction of executions won and at what margin," measuring margin against a fair value that was fitted to those same prints is circular. It proves you can bid high enough to get filled; it proves nothing about whether those fills have positive EV after Kalshi combo maker fees.

2. Broken train/validation split: Earlier numbers showed 1,043 total executions minus 478 ex-top-2 executions equals 565 executions, which is literally the top 2 tickers (both 9-to-10-leg NBA SGPs printing NO near 99.4c). If your training slice is those 565 prints (or heavily dominated by them), you are fitting a leg-count parameter on 2 extreme NBA markets and calling 146 mostly shorter tickers your holdout. Even with a random split inside the 1,043, all executions come from a single 24-hour window with a 4.14% follow-up attach rate, which introduces severe burst-window selection bias.

Ranked Structural Architecture (Execute in This Order):

Rank #1: Hard Scope Ceiling (Abandon deep SGPs and unpriced legs immediately). Before tuning a single parameter, impose three hard eligibility cutoffs: maximum 4 legs (2 to 4 legs only), 0 unpriced legs (kill the "up to 3 unpriced legs" rule, which forces defensive probability inflation that destroys competitiveness), and maximum NO bid ≤88c. On a $271.32 balance, tying up $95 to $99 per contract to fight specialized SGP correlation engines for sub-1c margins on 9-leg NBA longshots is structurally dead capital regardless of model accuracy.

Rank #2: Upstream Leg-Book Repricing Against Sharp Closing Consensus (Lane 1). This is your highest-leverage analytical work. Reprice individual legs directly off devigged sharp consensus mids (calibrated strictly against sharp closing lines and realized leg outcomes, never against Kalshi combo tape). If a family shows systematic multiplicative bias against the sharp closing panel, fix the devigging formula, source-book weighting, or stale-feed cutoff at the leg layer. Everything built here transfers 100% to Kalshi singles and Novig pregame singles.

Rank #3: Isolate Correlated SGPs Instead of Rebuilding the Copula. Once #1 and #2 are applied, test uncorrelated cross-game 2-to-4-leg combos separately from correlated same-game parlays (SGPs). If cross-game combos price competitively and only SGPs remain outpriced, drop SGPs entirely instead of spending weeks trying to rebuild a tail copula on free data with 16 days left before December 15.

Rank #4 (Guardrail Only, Not Pricing): Keep the >3c Disagreement Circuit Breaker, Drop the Tape Haircut. Use Kalshi combo tape strictly as an external circuit breaker (abort quoting when your independent fair disagrees with recent combo prints by more than 3c) and as a market-access benchmark. Never fit fair-value parameters to it.

Q2. Validation Evidence Required to Gate Live Deployment

Plain language: Winning simulated fills on Saturday's tape is not a deployment gate. Any corrected pricer must clear four sequential, non-circular gates proving external leg accuracy, realistic fill access without overbidding fair, positive net EV against an independent closing truth, and bounded adverse selection.

Gate 1. External Leg Calibration — Out-of-time leg fairs vs sharp closing panel and settled outcomes — Hard Pass Bar: ≥500 resolved legs per active league/family across ≥3 separate days; mean signed bias (model_YES - sharp_close_YES) within ±0.5c; Brier/log-loss equal to or better than raw sharp consensus. — Why It Exists: Guarantees the correction fixes real leg mispricing rather than overfitting Kalshi tape noise.

Gate 2. Held-Out Sample & Price Gap — Market-access and fair alignment on target scope (2 to 4 legs, 0 unpriced legs, NO ≤88c) — Hard Pass Bar: ≥250 held-out combo executions across ≥50 distinct tickers spanning ≥3 separate slates/days (zero ticker or date overlap with any calibration set). Simulated win rate ≥20% at submitted_NO ≤ independent_fair_NO - combo_maker_fee - 1.0c. Median (corrected_fair_NO - exec_NO) inside +1.5c to +3.0c (equivalently, absolute gap vs execution-implied fair ≤2.0c, with corrected fair sitting above execution print rather than below it). — Why It Exists: Below +1.5c above exec_NO, you cannot beat clearing prices and still clear maker fees plus 1c edge. Above +3.0c above exec_NO, your model is screaming adverse selection or missed correlation against the market.

Gate 3. Independent Net EV (Markout) — Closing-line value on every simulated won fill (corrected_submitted_NO ≥ exec_NO) — Hard Pass Bar: Grade every won fill against T-0 sharp closing leg consensus (strictly after the RFQ timestamp) minus Kalshi combo maker fee. Mean net closing markout ≥+1.0c, with a game-clustered 95% lower confidence bound >0.0c. — Why It Exists: Proves the fills you actually win are profitable against independent closing truth, accounting for winner's curse.

Gate 4. Toxic Tail Bound — Adverse selection on simulated won fills + live kill-switch — Hard Pass Bar: Share of won fills with net closing markout <−3.0c must be ≤10%; share <−5.0c must be ≤3%. Worst-decile (p10 / CVaR-10%) mean markout ≥−4.0c. No single game or ticker contributes more than 25% of total won fills or total negative markout. Live build must ship with the >3c disagreement breaker plus an auto-pause kill-switch (halt if rolling 10 live fills average 5-minute leg markout <−1.0c or 3 consecutive fills print <−2.0c). — Why It Exists: Winner-take-all RFQs concentrate your fills on your worst mistakes; bounding the left tail prevents stale-line sweeps from draining $271.32.

Important check on today's data: The current 24-hour v5 tape (478 ex-top-2 executions across 146 tickers, 4.14% follow-up attach rate) fails Gate 2's multi-day out-of-time requirement and cannot grade T-0 sharp closing markouts unless joined to timestamped closing leg panels. Use today's tape strictly as a fast kill screen: if your structural fixes (#1 + #2) cannot clear Gate 2 on today's tape, kill the combo rebuild immediately without waiting for more data.

Q3. Does a Validated Corrected Pricer Change Monday's Fork if Tonight Is F=0?

Plain language: No. If tonight ends at F=0 on a valid Sunday, the Monday kill on the live combo quoter stands. Do not pause Kalshi singles on Monday to chase a combo rebuild. Instead, split your work cleanly between shared leg infrastructure (which continues) and combo-specific deployment (which is frozen unless it clears a tight, time-boxed re-entry bar).

Here is the exact mechanical Monday plan if tonight closes at F=0:

Monday 8:00 AM CT: Shut off the live combo RFQ quoter. Zero fills across a full valid NFL Sunday plus 1,900+ prior quotes confirms the current slice is dead. Leave the $271.32 balance intact on Kalshi.

Transfer Lane (1) directly into core shared pricing. Decomposing leg mispricing against the sharp closing panel is not combo-specific engineering; it is the exact pricing foundation required for Kalshi singles and Novig pregame singles. Keep Lane (1) running as part of your primary singles track.

Commit at least 75% of Monday-through-Wednesday engineering bandwidth to Kalshi singles and NBA Rebounds oversight. Month 1 of your two-month $500/month profit hurdle begins December 15, 2026 (16 days away). You cannot afford to burn Week 1 of December iterating on a combo slice that has generated $0 across four days while Kalshi singles (unblocked at 12:58 AM CT today) and NBA Rebounds sit waiting.

One Narrow Re-Entry Exception for a Combo Live Retest (Not a Monday Priority): Because genuine multi-day Gate 1 to 4 validation cannot mathematically complete by Monday morning anyway, there is no Monday deployment exception. A corrected combo pricer may earn one final 48-hour micro-stakes live retest (caps reduced to $25 Tier A, $100 aggregate, 2 to 4 legs, 0 unpriced legs, NO ≤88c, live >3c circuit breaker and toxicity kill-switch active) only if all three conditions are met:

Purely structural build: Zero tape-fitted haircuts; corrections come exclusively from upstream sharp-panel leg calibration and the hard scope ceiling.

All four Q2 gates passed: Verified out-of-time against T-0 sharp closing lines with net markout ≥+1.0c and toxic tail inside bounds.

Strict resource and calendar cap: Requires ≤4 hours of combo-specific code work, causes zero delay to Kalshi singles reaching its first live/shadow milestone, and clears all four gates by Thursday, December 3, 2026 at 5:00 PM CT.

If those gates are not cleared by Thursday evening, permanently shelve Kalshi combo RFQs until after the February 14, 2027 profit hurdle is met.
