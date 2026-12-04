# RUL-20261124 — Non-main lines / "+130 cluster" consult (Neon, Gemini web app)

Consult run Nov 24, 2026, 2:41–2:52 PM CT, in the Gemini web app (chat 5aa1b723ab8429da), model picker verified "Neon High" (Deeper analysis — 4 Neon, thinking High), signed in as Luc Maynor (Pro). Attachments: MASTER-PROMPT.md + pack-2026-11-24.md + nonmain-lines-brief-2026-11-24.md. Brief: ~/workspace/beezy/aistudio/nonmain-lines-brief-2026-11-24.md. The response below is verbatim.

---

Overall Ruling: Luc's observation is mechanically verified, but the fix must not be loosening the existing gates into a model-only free-for-all. Under the mission test (RUL-20261116-mission-refined: reach at least $500/month in sustained combined net profit within 90 days of Nov 16, 2026 across automated exchange betting, Luc's logged recreational book bets, and subscriptions, before unlocking any faster data spend), only two changes pass right now — both in shadow mode first:

1. Fix the percentage-EV (Expected Value — expected percentage profit per dollar risked) distortion and score bias on market-confirmed plays so genuinely mispriced heavy favorites (down to −600) can surface without dropping market confirmation.
2. Build a dedicated, strictly two-way Alternate-Line Lane using the alternate rungs already ingested in ev/odds_board.py (zero new vendor spend).

Two proposals FAIL the mission test today and are rejected for live Officials: (i) promoting unanimous-market model-only plays (where all sportsbooks agree on −400 and only our projection model disagrees) directly onto live Officials or Luc's real-money card, because it repeats the Nov 9 calibration failure (full candidate pool −11.1% ROI, where ROI is Return on Investment — net profit divided by total dollars risked — and model-edge-only scoring lost money at every cut; registry ID for the Nov 9 calibration is not in pack), and (ii) raising or removing the +500 official ceiling, +250 NHL skater ceiling (PRD-04, RUL-20261115), or +300 automated-bettor ceiling (AUT-09, full registry row not in pack). A unanimous-market Model-Driven Lane is approved only as a low-priority, shadow-only test restricted to markets that first prove high independent model weight (c ≥ 0.25, matching RES-01).

(Registry note: the board, card, and scoring modules discussed below — ev/daily_projections.py, ev/daily_card.py, ev/model_picks.py, ev/odds_board.py, and mlb_core/alerts/beezy_score.py — do not yet have a dedicated registry ID for this redesign in pack-2026-11-24.md; this brief is consult-only.)

(a) Mechanism Ranking: What Creates the "+130 Cluster"

Verdict: The "+130ish" cluster is created by a two-step vise, not a single filter. Rank #1 is B1 (requiring market_ev > 0 for confluence), which kills heavy favorites at the front door and pushes the entire surviving population into plus-money odds. Rank #2 is B3/B4 together with B2's EDGE_CAP (percentage-EV floors/ceilings and the min() / probability-capped beezy_score), which then chops off the longshot tail that B1 amplified, pinning the survivors inside +100..+160. Rank #3 is main-line-only pricing (pick_main_line, B1/C), which starves total non-even supply across the app by discarding all alternate lines (is_alt) before pricing starts. Rank #4 is B5 (model-to-market blend shrinkage and blend_ev >= 2.5% / Kelly criterion staking), which acts as a fatal secondary lock on Officials specifically, even though B1 and B3/B4 have already eliminated almost all heavy favorites upstream.

The Evidence in the Numbers

Using the archived Nov 22–23, 2026 NBA+NHL projection boards (n = 1,064 priced rows; 252 confluence rows, an overall pass rate of 252/1,064 = 23.7%), we can calculate the implied pass rate into confluence for every price band directly from the brief's percentages:

| Best-book price band | ALL board rows (% / est. count) | Confluence rows (% / est. count) | Confluence pass rate (arithmetic) |
|---|---|---|---|
| ≤ −300 | 10.9% (116 exact) | 0.4% (1 exact) | 0.9% (1/116) |
| −299 to −150 | 15.9% (~169) | 5.2% (~13) | 7.7% (13/169) |
| −149 to −101 | 35.2% (~375) | 20.6% (~52) | 13.9% (52/375) |
| −100 to +120 | 17.4% (~185) | 28.6% (~72) | 38.9% (72/185) |
| +121 to +160 | 10.7% (~114) | 20.2% (~51) | 44.7% (51/114) |
| +161 to +300 | 5.9% (~63) | 11.5% (~29) | 46.0% (29/63) |
| >+300 | 3.9% (~41) | 13.5% (~34) | 82.9% (34/41) |

(Band counts except ≤ −300 and totals are rounded products of the reported percentages and 1,064 or 252; they sum to 1,063 and 252.)

Ranked Breakdown

Rank #1 — B1: Consensus-deviation definition of confluence (market_ev > 0 in ev/daily_projections.py):

Why it is #1: The table above proves the massive shift happens right at the confluence gate. The median price jumps from −109 (decimal 1.917, implied probability 52.2%) on the raw board to +115 (decimal 2.150, implied probability 46.5%) after confluence — a 5.6 percentage-point (pp, raw difference between two probabilities) shift toward underdogs in a single step. Heavy favorites (≤ −300) collapse from 10.9% of supply to 0.4% (a 0.9% pass rate vs. 23.7% overall), while >+300 underdogs pass at 82.9%.

Mechanical cause: market_ev = p_mkt × best_book_decimal − 1, where p_mkt is the consensus de-vigged fair probability (the sportsbook margin — vigorish, or "vig" — stripped out). To get market_ev > 0, at least one book must post a price better than the consensus fair midpoint by enough to clear half the vig. Two things kill favorites here: (a) a unanimous-market model edge (model 88% vs. all books at −400) has market_ev ≤ 0, so it is rejected outright; and (b) for any given probability gap Δp = p_mkt − p_book between consensus fair and the best book, percentage EV is EV = Δp / p_book. Dividing by p_book = 0.80 at −400 shrinks EV, whereas dividing by p_book = 0.20 at +400 quadruples it — so small book-to-book pricing noise pushes underdogs across market_ev > 0 easily while favorites almost never clear the vig cushion.

Rank #2 — B3/B4 (plus B2 EDGE_CAP): Percentage-EV bands ([3%, 10%] Tier-1, 15% cap) and the min() / probability-capped beezy_score:

Why it is #2: Notice that B1 alone does not produce a "+130 cluster" — B1 actually inflates >+300 longshots to 13.5% of confluence rows. What pinches the survivors into "+130ish" on the Daily Card and Officials views is the downstream percentage-EV corridor and score formula:

Squeezing from below (favorites): Clearing ev/daily_card.py's Tier-1 3.0% market_ev floor at a −400 fair line (p_mkt = 0.800, decimal 1.250) requires a best book at decimal 1.03/0.800 = 1.2875 (−348 American, p_book = 0.7767) — a 2.33 pp (52-cent) book dislocation. At a +130 fair line (p_mkt = 0.4348, decimal 2.300), the exact same 3.0% floor requires only decimal 1.03/0.4348 = 2.3690 (+137 American, p_book = 0.4221) — just a 1.27 pp (7-cent) move. Worse, mlb_core/alerts/beezy_score.py scores edge on min(model_edge, market_ev) in percentage EV while capping the hit-probability bonus at p ≥ 0.50. A −400 (p = 0.80) gets zero extra credit for winning 80% of the time instead of 50%, while taking a massive denominator penalty on percentage EV.

Squeezing from above (longshots): At +350 (p_mkt = 0.2222, decimal 4.50), a modest 2.3 pp edge (p = 0.245) already produces +10.3% EV — killed by Tier-1's 10.0% EV ceiling and PRD-04's MAX_BLEND_EV = 10.0%. At +500 (p_mkt = 0.1667, decimal 6.00), a 2.5 pp edge hits +15.0% EV and triggers EDGE_CAP, forcing beezy_score to 0.

Together, B1 removes favorites, and B2/B3/B4 shears off the longshot tail and boosts mid-plus-money scores, manufacturing the +100..+160 peak.

Rank #3 — B1/C: Main-line-only pricing (pick_main_line() in ev/daily_projections.py):

Why it is #3 for the "+130 cluster" (even though it is #1 for alternate-line absence): Sportsbooks intentionally set main lines near 50/50, so 68.5% of all priced board rows already sit between −299 and +120 (15.9% + 35.2% + 17.4%, median −109). Dropping all is_alt rungs eliminates the primary natural supply of −400 and +300 props before pricing begins. However, main-line supply does contain 10.9% ≤ −300 (116 rows in two days) and 26.8% ≤ −150. If pick_main_line() were the main cause of the cluster, surfaced plays would cluster near the main-line median (−109), not +115 (confluence) or +130ish (cards). pick_main_line() causes thin non-main inventory; B1 and B3/B4 sculpt the inventory that exists into +130.

Rank #4 — B5: Blend shrinkage (c = 0.07–0.14) and blend_ev >= 2.5% / Kelly arithmetic (ev/model_picks.py):

Why it is #4 overall, yet a hard mathematical wall on Officials: Because p_blend = (1 − c)·p_mkt + c·p_model, algebraically:

blend_ev = (1 − c)·market_ev + c·model_ev

With live model weights of c = 0.14 (NBA rebounds) and c = 0.07 (NBA threes), blend_ev is 86% to 93% market_ev. On a unanimous −400 (market_ev = 0, decimal 1.25, p_mkt = 0.80), clearing blend_ev >= 2.5% requires p_blend ≥ 1.025/1.25 = 0.8200 (+2.0 pp blended edge):

For NBA rebounds (c = 0.14): the raw model must predict 0.80 + 0.020/0.14 = 94.3% (+14.3 pp raw edge).

For NBA threes (c = 0.07): the raw model must predict 0.80 + 0.020/0.07 = 108.6% — mathematically impossible (even a 100% model yields p_blend = 0.8140, or +1.75% blend_ev, failing the 2.5% bar).

B5 ranks #4 only because B1 and B3/B4 already eliminate 99%+ of ≤ −300 rows before qualifies() runs (and the two-day window had only n = 2 officials total vs. 252 confluence rows and 495 Kelly-triggered public ledger rows). If you fixed B1 and B3/B4 without touching B5, Officials at −400 would still stay near zero.

What Additional Measurement Would Change This Ranking

The following diagnostics are not in pack and should be pulled from a 14-day archive before any build:

- Sequential gate-by-gate waterfall by price band: Starting from raw ev/odds_board.py (including is_alt rungs), log exact row counts surviving each filter in order: pick_main_line() → n_books >= 4 → model_edge > 0 → market_ev > 0 → NOT edge_capped (<= 15%) → beezy_score >= 40 → Daily Card Tier-1 (3% <= market_ev <= 10%) → qualifies() (blend_ev >= 2.5%, allowlist, sharp_agrees) → PRD-04 shadow gates (MAX_BLEND_EV = 10%, +500/+250 caps).
- Leave-one-out drop counts: Specifically measure how many of the 115 dropped ≤ −300 rows failed market_ev > 0 alone versus n_books >= 4 or model_edge > 0, and how many >+160 rows were killed by EDGE_CAP (15%) versus Tier-1's 10% ceiling versus beezy_score < 40.
- Full upper-band breakdown of the public ledger and Daily Card: The brief reports ≤ −300 (0.0%), ≤ −150 (5.5%), median (+106), and +121..+160 (16.4%) for the n = 495 ledger, omitting +161..+300 and >+300 (not in pack), and only n = 2 officials were reachable in the two-day window (also masked on the site by the PRD-02 200-row fetch cap).

What would change my mind on the ranking:

If the waterfall showed most of the 115 dropped ≤ −300 rows actually failed n_books >= 4 or model_edge > 0 rather than market_ev > 0, B1 would drop behind B3/B4 or book coverage.

If EDGE_CAP (15%) and Tier-1 (10%) were shown to eliminate more non-main rows than market_ev > 0, B2/B3/B4 would move to #1.

If an audit of raw is_alt rungs showed that >75% of genuinely mispriced extreme-odds lines exist only on alternate rungs (and main-line ≤ −300 rows rarely hold real edge), pick_main_line() would move to #1 for edge-bearing non-main coverage.

(b) Admissibility Design and Replacement Guards

Verdict:

(i) Unanimous-market heavy favorite (model far above market at −400, all books agree): NO to surfacing on live Officials or Daily Card today (fails the mission test — risks repeating Nov 9's −11.1% ROI loss and poisoning the public record). YES to two targeted changes in shadow mode: (1) immediately fix the probability-space math on market-confirmed (confluence) favorites down to −600 (passes the mission test: zero data spend, unlocks real heavy-favorite edges for Luc's recreational book workflow), and (2) optionally shadow-test a separate Model-Driven Lane strictly restricted to markets with proven high model weight (c ≥ 0.25) — low priority behind the PRD-04 day-8 shadow read (Nov 24) and RES-05 NBA judgment (Dec 15).

(ii) Alternate lines (is_alt) with a real edge: YES to building a dedicated Two-Way Alternate-Line Lane in shadow mode (passes the mission test: alternate lines are already ingested in ev/odds_board.py and banked in BNK-11, recreational books price alternates less efficiently than main lines, and broader coverage sharpens both Luc's book workflow and the waitlist front end without new vendor cost). NO to de-vigging one-sided ladders or promoting alternate lines to live Officials before forward proof.

Longshot ceilings (PRD-04 +500/+250 and AUT-09 +300): KEEP ALL THREE UNCHANGED. Raising them fails the mission test during the 90-day $500/month hurdle window.

1. Probability-Space (pp) Bands Replacing Pure Percentage-EV Bands

Using flat percentage-EV bands (3% to 10%) across all odds is mathematically distorted because the exact same probability error Δp = p_fair − p_book gets divided by p_book. Replace flat percentage-EV floors and ceilings on the Confluence and Officials paths with dual probability-space + percentage-EV guards, plus a hard heavy-favorite floor of −600 (p_book = 0.857; estimate, based on >6:1 payout asymmetry and vig-to-edge noise beyond −600):

Replacement Floor (Confluence / Daily Card Tier-1): Require market_dp >= 1.5 pp AND market_ev >= 1.5% (plus model_dp >= 1.0 pp, replacing flat model_edge >= 1.5%). For Officials (ev/model_picks.py), replace flat blend_ev >= 2.5% with blend_dp >= 1.2 pp AND blend_ev >= 1.5% (where blend_dp = p_blend − p_book).

Replacement Ceiling (Anti-Winner's-Curse / Bad-Print Cap): Replace flat 10% Tier-1 EV ceiling and 15% EDGE_CAP with a dual ceiling: market_dp <= 4.5 pp AND market_ev <= 12.0% (and model_dp <= 8.0 pp for hard EDGE_CAP, so legitimate −400 edges aren't zeroed out while stale-line traps stay blocked).

Here is the exact arithmetic of how these dual guards behave across the odds spectrum (defined at best-book price p_book = 1/d_bet):

| Best-book odds | Implied p_book | New Floor (dp >= 1.5 pp & EV >= 1.5%) | New Ceiling (dp <= 4.5 pp & EV <= 12%) | Old Tier-1 (3%–10% EV) for comparison |
|---|---|---|---|---|
| −600 (new hard cap) | 85.7% | 1.50 pp (1.75% EV) | 4.50 pp (5.25% EV) | 2.57 pp – 8.57 pp |
| −400 | 80.0% | 1.50 pp (1.88% EV) | 4.50 pp (5.63% EV) | 2.40 pp – 8.00 pp |
| −200 | 66.7% | 1.50 pp (2.25% EV) | 4.50 pp (6.75% EV) | 2.00 pp – 6.67 pp |
| −110 | 52.4% | 1.50 pp (2.86% EV) | 4.50 pp (8.59% EV) | 1.57 pp – 5.24 pp |
| +130 | 43.5% | 1.50 pp (3.45% EV) | 4.50 pp (10.35% EV) | 1.30 pp – 4.35 pp |
| +300 | 25.0% | 1.50 pp (6.00% EV) | 3.00 pp (12.0% EV) | 0.75 pp – 2.50 pp |
| +500 | 16.7% | 1.50 pp (9.00% EV) | 2.00 pp (12.0% EV) | 0.50 pp – 1.67 pp |

Notice how cleanly this solves both ends simultaneously:

At −110 to +130, the new band (2.86%–8.59% EV at −110; 3.45%–10.35% EV at +130) preserves the exact behavior that already worked on the core board.

At −400, a real 1.5 pp dislocation (1.88% EV) now passes instead of needing an almost-never-seen 2.4 pp gap, while a suspicious 6 pp bad print (7.5% EV) is capped out.

At +300 to +500, noisy 0.6 pp rounding edges can no longer sneak through, while real 1.5–3.0 pp edges aren't unfairly crushed by a 10% ceiling.

Replacing beezy_score edge scaling (mlb_core/alerts/beezy_score.py): Replace raw percentage EV inside min(model_edge, market_ev) with the single-bet Sharpe ratio (expected profit divided by the standard deviation of profit on a binary bet):

Sharpe_bet = Δp / √(p_book(1 − p_book))

Because decimal odds cancel out of this ratio, a 2.0 pp edge at −400 (Sharpe = 0.02 / √(0.80 × 0.20) = 0.050) scores higher than a 2.0 pp edge at −110 (0.02 / 0.499 = 0.040) and equal to a 2.0 pp edge at +400 (0.02 / 0.40 = 0.050). Pair this by removing the artificial p ≥ 0.50 saturation cap on the hit-probability component (or letting the Sharpe term carry the variance reward directly, calibrated against RES-05's score-floor 45 scale from PRD-04).

De-vig method upgrade: Compute p_mkt using Power de-vig (method="log") — matching DEC-09's ruling (RUL-20261116-profitable-markets-paths). Standard proportional de-vig understates favorite fair probability and overstates longshot fair probability (ignoring favorite-longshot vig bias), which artificially depressed market_ev on heavy favorites and inflated it on underdogs.

2. Model-Driven Lane (Unanimous Market, market_ev <= 0): Evidence Bar

When every sportsbook agrees on −400, betting against consensus means paying full vig into a sharp market. On Nov 9, model-edge-only scoring lost money at every cut because big model-vs-market gaps usually signal unmodeled news (injuries, minutes limits, rest) or tail distribution error, not free money. Therefore, a unanimous-market lane must NEVER merge into Confluence and must NEVER go live without clearing shadow proof in (c). Every single one of these six guards is mandatory:

- High proven model-weight gate (c >= 0.25): Only markets with out-of-sample calibrated blend weight c ≥ 0.25 (matching RES-01's discovery promotion bar) are eligible. Under live weights, NBA rebounds (c = 0.14) and NBA threes (c = 0.07) are disqualified. (Exact measured c for NHL saves is not in pack — verify before allowing NHL saves into this lane.) Check the arithmetic at c = 0.25 on a unanimous −400 (p_book = 0.80, decimal 1.25): hitting blend_dp >= 1.5 pp (blend_ev >= 1.88%) requires p_model ≥ 0.80 + 0.015/0.25 = 86.0% (+6.0 pp raw edge) — achievable only on genuine outliers, never routine noise.
- Blended edge (never raw model edge) must clear vig + buffer: Require blend_dp >= 1.5 pp AND blend_ev >= 2.0% against the best-book price (p_blend shrunk toward p_mkt using the market's measured c).
- Anti-hallucination / stale-news upper cap: Reject any row where |p_model − p_mkt| > 12.0 pp (estimate, based on typical unmodeled-news divergence in player props). A 15–20 pp clash against four unanimous books is almost always a scratched player, role change, or broken projection — not a smash.
- Freshness and injury/lineup gate: Apply the PRD-04 assists guardrail (RUL-20261115-prd04-officials-scope): verified injury/lineup snapshot ≤ 60 minutes old with zero unresolved Q/D (Questionable/Doubtful) status on the player or key teammates/goalie.
- Pre-verified tail calibration: Before enabling any market in this lane for ≤ −300, confirm on holdout data (e.g., via RES-04 after its Dec 21 unfreeze or existing out-of-sample splits; current tail-calibration curves are not in pack) that predictions in the p ≥ 0.80 bucket actually hit at or above their predicted rate.
- Market depth and non-adverse sharp check: Require n_books >= 4, tight cross-book dispersion (disp <= 0.025, estimate tightened from Tier-1's 0.035 dislocation cap to ensure the market is truly stable, not mid-steam), and sharp_agrees not False (no sharp book actively moving against our side).

3. Alternate-Line (is_alt) Fair Price and Consensus Design

Alternate rungs are already ingested in ev/odds_board.py (tagged is_alt, modal gap ≥ 1.0) and in BNK-11 (195,459 NBA milestone rows banked), but one-sided ladders cannot be de-vigged directly and fewer books quote each rung. (Actual two-way book depth per is_alt rung is not in pack and must be measured before coding.) Use a strict two-path architecture:

Direct Two-Way Alt Consensus (eligible for Shadow Confluence Lane — the ONLY alt path that can ever graduate to Officials):

- Minimum two-way depth: At least n_books ≥ 3 distinct books (estimate, relaxed by 1 from the main-line bar of 4 because fewer books post two-way alternates) posting both Over and Under simultaneously on the exact same line rung, with per-book two-way overround (total implied probability minus 100%) ≤ 8.5% (estimate; rejects predatory high-vig alt ladders where de-vigging amplifies noise).
- Fair price construction: Strip vig on each qualifying book using Power de-vig (method="log"), then take the median across the qualifying books (median rather than mean so a single stale book among 3 cannot pull consensus). Require cross-book fair-probability dispersion ≤ 0.025 (estimate).
- Cross-rung monotonicity check (mandatory data-quality guard): For every (player, stat), fair probability must decrease strictly as the line threshold rises (e.g., P(Over 14.5) > P(Over 19.5) > P(Over 24.5)) relative to the main line and any adjacent two-way rungs. Any violation kills the row as a feed/matching error (consistent with the adapter/name-key bugs logged under BNK-12).

Hard rule on one-sided ladders: Books posting only an Over (no Under) are never allowed to enter consensus p_mkt. However, once ≥ 3 other books establish a valid two-way consensus p_mkt, a one-sided recreational quote on that exact same rung can be evaluated as a candidate best_book execution price (with a stricter buffer: market_dp >= 2.0 pp to guard against unfillable stale prints).

Anchored Distribution Interpolation (research-only / Luc's manual screen — NEVER Officials or AUT-09):

For rungs with < 3 two-way books (or one-sided-only milestone ladders), do not guess a vig rate. Instead, anchor a stat-appropriate discrete distribution (e.g., Negative Binomial/Poisson for count props) so its cumulative probability matches the multi-book two-way main-line consensus exactly, using model variance/shape solely to extrapolate to the alternate rung. Tag these rows alt_anchored (research-only, excluded from Officials and automated execution) until out-of-sample tail accuracy is proven.

One-Play-Per-Player Deduplication (Correlation Guard):

Pricing multiple rungs per (player, stat) creates severe correlation risk (one bad projection firing 4 rungs at once). Enforce at most ONE surfaced play per (player, stat, direction) — select the single rung maximizing single-bet Sharpe (Δp / √(p(1 − p))) among rungs passing all guards, and archive the remaining eligible rungs for audit only.

4. Ruling on the +500 / +250 (PRD-04) and +300 (AUT-09) Ceilings

Keep AUT-09 price_min = 0.25 (+300 ceiling) UNCHANGED. AUT-09 bets Luc's own bankroll automatically via resting limit orders. Below 25¢ (>+300), resting orders face acute adverse selection (informed takers sweep stale longshots on news) and high variance that directly threatens the 90-day $500/month sustained profit hurdle (RUL-20261116-mission-refined). (Note: whether AUT-09 also has a heavy-favorite cap price_max is not in pack; if heavy favorites ≤ −300 are ever routed to AUT-09, verify per-bet risk is capped at quarter-Kelly or a fixed max-loss-per-event so a single −400 loss cannot erase four wins.)

Keep PRD-04 +500 official ceiling and +250 NHL skater ceiling UNCHANGED. Table A proves longshots (>+300) are not starved — they pass confluence at 82.9%. Those ceilings exist because RUL-20261115 (PRD-04 Round 1) already ruled "longshots: no lane" on adverse-selection evidence. Moreover, PRD-04 is at day 8 of its live shadow run today (Nov 24); changing its odds ceilings mid-read would invalidate the shadow test. After the PRD-04 shadow read concludes, replace its flat MAX_BLEND_EV = 0.100 with the dual ceiling (blend_dp <= 4.5 pp AND blend_ev <= 12.0%), while keeping the +500 and +250 hard odds caps intact.

What would change my mind on (b):

On Model-Driven unanimous favorites: Forward holdout evidence across n ≥ 150 plays in a c ≥ 0.25 market showing positive CLV (Closing Line Value — beating the final pre-game fair price) and positive ROI at ≤ −300 would justify promoting that specific market from shadow to Officials.

On +500/+250 and AUT-09 +300: Nothing until (1) Beezy clears the $500/month hurdle for two consecutive months (RUL-20261116-mission-refined), AND (2) Power-de-vigged shadow logs in +301..+500 prove positive CLV (t_clustered ≥ 1.65) and positive flat-risk ROI across n ≥ 300 graded plays.

(c) Pre-Registerable Proof Protocol (Forward Validation)

Verdict: No change graduates from shadow to live Officials based on "better coverage" alone; every new lane and price band must pass a pre-registered, price-band-stratified forward proof gate led by Power-devigged Closing Line Value (CLV) and confirmed by game-clustered flat-risk ROI, with hard early-kill rules designed to catch Nov 9-style winner's curse before real money is risked.

1. Population Definitions (Strictly Separated; Logged at Fire Time)

Log four non-overlapping forward shadow populations simultaneously, with one-row-per-(player, stat, direction) deduplication enforced:

- P0 (Incumbent Control): Concurrent plays qualifying under the existing PRD-04 shadow rules — verifies that the redesign does not degrade the existing −149..+160 core.
- P1 (Main-Line Re-Geometry — Incremental): Main-line rows that failed the old percentage-EV / beezy_score rules (B1/B3/B4/B5) and pass the new dual probability-space Confluence rules (market_dp >= 1.5 pp, market_ev >= 1.5%, blend_dp >= 1.2 pp, blend_ev >= 1.5%, dual ceiling 4.5 pp / 12%, Power de-vig, odds ≥ −600). Primary focus: incremental heavy and moderate favorites.
- P2 (Direct Two-Way Alternate-Line Lane): is_alt rows priced via ≥ 3 two-way books with Power de-vig, monotonicity pass, and the same dual Confluence guards. (Any alt_anchored research rows are logged separately as P2b and never pooled into P2.)
- P3 (Unanimous-Market Model-Driven Lane — Optional/Deferred): Rows with market_ev <= 0 passing all six Model-Driven guards (c >= 0.25, blend_dp >= 1.5 pp, blend_ev >= 2.0%, |p_model − p_mkt| <= 12 pp, clean ≤ 60-min injury snapshot, tail-calibrated market, sharp_agrees not False).

2. Price-Band Stratification and Required Metrics

Grade every population separately across five best-book odds bands:

- Band 1 (Heavy Favorites): −600 to −300 (p_book ∈ [75.0%, 85.7%])
- Band 2 (Moderate Favorites): −299 to −150 (p_book ∈ [60.0%, 74.9%])
- Band 3 (Core Band — Control Check): −149 to +160 (p_book ∈ [38.5%, 59.9%])
- Band 4 (Moderate Underdogs): +161 to +300 (p_book ∈ [25.0%, 38.3%])
- Band 5 (Longshots — Shadow-Watch Only under +500 cap): +301 to +500 (p_book ∈ [16.7%, 24.9%])

Track four pre-registered metrics per (Population, Band) cell (all standard errors, SE, clustered by game as established in DEC-09 to account for correlated player props in the same game):

- Primary Leading Indicator — CLV_pp and CLV_ev%: CLV_pp = p_close, Power-devig − p_bet and CLV_ev% = p_close, Power-devig × d_bet − 1, using closing two-way consensus captured by the closing banker (BNK-01, PR #221). (Prerequisite check: whether BNK-01 currently archives closing two-way quotes for is_alt rungs is not in pack; P2's forward clock cannot start until two-way closing capture for is_alt is verified live.)
- Primary Realized Metric — Flat-Risk ROI (1 unit risked per play): Net profit divided by total units risked, paired with game-clustered SE. (Also log 1-unit-to-win ROI and fractional-Kelly growth as secondary diagnostics so favorite/underdog bankroll drag is visible.)
- Adverse-Selection Residual (Realized Hit Rate minus p_close): Measures whether our selected rows win less often than even the closing fair price predicts — the cleanest statistical fingerprint of picking off stale/bad lines or fighting informed money.
- Coverage and Execution Availability (Diagnostic Only): Non-main share of surfaced plays (target diagnostic: Band 1 + Band 2 share rising from today's 5.6% of confluence / 5.5% of ledger toward ≥ 15%–25%, estimate based on 26.8% raw main-line supply at ≤ −150) plus a spot-check of actual recreational-book fillability (≥ 80% of sampled best-book prices live at click time).

3. Minimum Samples Per Band (With Variance Arithmetic)

For a binary wager at breakeven (0% true ROI) with decimal odds d, the standard deviation (SD) of flat-risk return on a single bet is exactly σ_ROI = √(d − 1):

- At −400 (d = 1.25): σ_ROI = √0.25 = 0.50 (50% per bet). At n = 150, unclustered SE(ROI) = 0.50/√150 = 4.1%.
- At −200 (d = 1.50): σ_ROI = √0.50 = 0.71. At n = 200, unclustered SE(ROI) = 0.71/√200 = 5.0%.
- At +115 (d = 2.15): σ_ROI = √1.15 = 1.07. At n = 250, unclustered SE(ROI) = 1.07/√250 = 6.8%.
- At +225 (d = 3.25): σ_ROI = √2.25 = 1.50. At n = 250, unclustered SE(ROI) = 1.50/√250 = 9.5%.
- At +400 (d = 5.00): σ_ROI = √4.00 = 2.00. At n = 300, unclustered SE(ROI) = 2.00/√300 = 11.5%.

(Game clustering typically inflates SE by roughly 1.15×–1.25×, an estimate because game-level correlation for these bands is not in pack. For CLV_pp, assuming a prop closing-line movement SD of ≈ 2.5 pp — an estimate, actual prop closing SD is not in pack — n = 75 gives unclustered SE(CLV_pp) ≈ 2.5/√75 = 0.29 pp, tight enough to detect +0.50 pp real CLV early.)

Because heavy favorites carry one-quarter the per-bet ROI standard deviation of +400 longshots, sample bars scale cleanly by band:

| Odds Band | Emergency Stop Check | Interim Read (Early Kill) | Full Promotion Gate | Minimum Distinct Games (Full) |
|---|---|---|---|---|
| Band 1 (−600..−300) | n=40 | n=75 (≥30 games) | n=150 | ≥50 games |
| Band 2 (−299..−150) | n=40 | n=100 (≥30 games) | n=200 | ≥50 games |
| Band 3 (−149..+160, ctrl) | n=50 | n=150 (≥40 games) | n=250 | ≥60 games |
| Band 4 (+161..+300) | n=50 | n=150 (≥40 games) | n=250 | ≥60 games |
| Band 5 (+301..+500, watch) | n=50 | n=200 (≥50 games) | n=300 | ≥75 games |

Calendar Volume Backstop: If any (Population, Band) fails to reach its Interim sample within 45 calendar days of shadow launch, freeze and review; a lane generating fewer than ~2 plays/day cannot materially move Luc toward the $500/month self-funding hurdle (RUL-20261116-mission-refined).

4. Promotion Bars and Hard Kill Criteria

Promotion Bar (graduate a (Population, Band) from Shadow to Live Officials — ALL four must hold at Full Gate):

- Statistically Positive Power-Devigged CLV: Mean CLV_pp >= +0.50 pp (equivalent to CLV_ev% >= +0.63% at −400, +1.15% at +130, +2.00% at +300) AND game-clustered one-sided t ≥ 1.65 (p < 0.05).
- Positive Realized Flat-Risk ROI: Realized flat-risk ROI >= +1.5% in Band 1 and >= +2.5% in Bands 2–4, with realized hit rate not trailing p_close by more than 1.5 game-clustered SEs.
- No Core Degradation: Combined (P0 + new lane) CLV and ROI are non-inferior to P0 alone over the matched window.
- Execution Integrity: ≥ 80% of spot-checked best-book prices are genuinely fillable at recreational books, and ≥ 95% of P2 alternate plays have clean two-way closing grades and zero monotonicity faults.

Hard Kill Criteria (Immediate Halt and Archive — triggered if ANY condition hits):

Emergency Winner's-Curse Stop (at n = 40 in Bands 1–2; n = 50 in Bands 3–5):

- Mean CLV_pp <= -0.50 pp with game-clustered t ≤ −1.65 (statistically confirmed adverse line movement — the sharp market is moving against us), OR
- Realized flat-risk ROI <= -10.0% AND mean CLV_pp <= 0.0 pp (trending straight toward the Nov 9 −11.1% pool failure without positive CLV to excuse it as variance).

Interim Kill (at n = 75 / 100 / 150 / 200):

- Mean CLV_pp <= 0.0 pp (zero or negative closing-line value after a meaningful sample means no durable pricing edge), OR
- Realized flat-risk ROI <= -5.0% in Band 1 (<= -7.0% in Band 2; <= -10.0% in Bands 4–5) AND mean CLV_pp < +0.30 pp, OR
- Adverse-selection signature: Realized hit rate trails p_close by more than 2.0 pp with game-clustered t ≤ −1.65 (proves the specific extreme-price lines we select suffer hidden winner's curse even when closing lines look benign), OR
- P2 Alternate Data-Quality Kill: > 5% of logged P2 rows exhibit monotonicity violations, ungradeable one-sided closes, or unfillable ghost prints on spot check.

Full-Gate Kill: Any (Population, Band) that reaches its full sample and misses any of the four Promotion Bars is permanently archived rather than tweaked post-hoc; the prior filters remain in force.

What would change my mind on (c): If BNK-01 shows actual prop closing-line SD is materially wider than the estimated 2.5 pp (e.g., ≥ 4.0 pp on alternate rungs), I would increase the Interim sample for Band 1/2 from 75/100 to 125/150 so CLV noise does not trigger a false kill; conversely, if closing-line SD on −400 main lines is tighter (≤ 1.5 pp), the Interim read can fire reliably at n = 60.
