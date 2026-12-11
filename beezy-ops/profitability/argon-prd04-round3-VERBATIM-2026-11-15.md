# Argon ruling, round 3, VERBATIM: RUL-20261115-prd04-officials-scope-R3 (Nov 15, 2026)

Packet: ~/workspace/beezy/argon-packets/prd-04-round3-pushback-2026-11-15.md
Submitted as a new chat in the "Beezy fyi" notebook, Nov 15, 2026, 12:22 PM CT. Response reproduced in full below, exactly as returned.

---

### Point 1: Kalshi and the Prediction Markets

**Ruling: REVISE with a Conditional Reference Role (Option a) — admit Kalshi strictly as a secondary disagreement-check / p_sharp_ref fallback under explicit liquidity filters; KEEP Kalshi permanently excluded from p_cons and SHARP_BOOKS.**

#### Why Blanket Exclusion from Consensus Stands

Multi-book consensus (p_cons) provides the fixed anchor for our residual blend weights (c). Every walk-forward blend in the repository was fitted against a sportsbook consensus denominator. Admitting Kalshi into p_cons or SHARP_BOOKS directly corrupts that anchor:

1. **Asymmetric Fee Distortion:** Kalshi charges quadratic taker fees (0.035–0.07·P(1−P)) and 0.5× maker fees, creating variable contract-dependent bid-ask shading.
2. **Tick-Floor Probability Compression:** At the 1-cent tick floor, a $0.01 / $0.02 quote carries a 100% relative spread, and our longshot-bias audit (longshot_bias_2026-10-14.md) proved that uncorroborated Kalshi retail quotes suffer from reverse longshot bias (realized 16.0% YES rate vs. 9.2% market-implied, losing −5.80¢/contract).

#### Binding Conditions for Kalshi Reference Admission (p_sharp_ref_fallback)

When traditional sharp reference books (Pinnacle, and Novig/ProphetX with hold < 3%) are absent for a prop line (n_sharp = 0), a Kalshi quote earns a conditional reference check (p_sharp_ref_fallback) if and only if all five conditions hold:

- **Two-Sided Spread:** spread = P_ask − P_bid ≤ $0.04 (4.0 percentage points; rejects the 0.10–0.40 wide retail quotes that dominate the tape).
- **Inside Depth:** min(depth_bid, depth_ask) ≥ 500 contracts (≥ $250 posted notional at the inside) to ensure executable depth rather than 10-contract retail bait.
- **Staleness Bound:** age_quote ≤ 900s (15 minutes) with at least one executed transaction in the series within the trailing 30 minutes.
- **Mid-Range Probability Band:** 0.15 ≤ P_kalshi,mid ≤ 0.85 (strictly excludes longshot and heavy favorite tails where the 1¢ floor distorts probabilities).
- **Disagreement Gate Function:** If the quote clears the four filters above, it acts as a fail-closed veto: sharp_agrees = False if |p_blend − P_kalshi,mid| > 0.030 (3.0 pp) or if the bet-side price fails to clear +0.5% EV against P_kalshi,mid. Kalshi never inflates candidate EV; it only acts as an independent sanity check to suppress false dislocations against informed exchange flow.

### Point 2: CLV as a Bar vs. Review Trigger

**Ruling: DEFEND the Intraday CLV Pass Bar (+0.25% pooled, -0.50% per-market floor over 7 days).**

#### The Exact Historical Failure Mode That Ships Live Without It

Luc's premise is that with volume, integrity (status_known, player not ruled Out), and the opener cohort separately barred, intraday CLV is redundant. Repo history disproves this premise across three distinct incidents:

1. **The "Unannounced Rotation/Minutes Haircut" Trap (NBA Assists, Nov 11):** The operational integrity gate catches only binary status: Out / Questionable / Unknown. On Nov 11, NBA assists met all volume, book count (n_books ≥ 5), dispersion (std dev ≤ 0.010), and integrity gates. Yet it delivered a disastrous −18.8% ROI (n=133, 95% CI [−36.6%, −3.0%]) with negative CLV. Why? Beat writers and shootaround reports signaled minutes limits and role reductions that books shaded into the closing line, but the official status flag stayed "Active." The model stubbornly backed the unshaded soft book, taking negative CLV into game time.
2. **The High-Edge Adverse Selection Signature (Task #2 /edge-analysis):** Our adverse-selection audit revealed that as apparent edge grew (≥12%), realized calibration error collapsed from +0.03 to −0.31 and win rate dropped to 49.9%. Books were moving lines toward breaking information; the model viewed the widening gap as "edge" rather than stale exposure.
3. **NHL Board SOG (1–10, −100% ROI, Nov 4–9):** NHL SOG produced 15 candidates passing all confluence gates at Score 40. Because the board engine lacked valid feature alignment, it consistently bet into negative-CLV steam and delivered −100% ROI. If CLV had been a report-only metric, the system would have continued placing those bets live for 7 days before the review trigger fired — the bar is the circuit breaker.

#### What Intraday CLV Catches

Intraday lines (t_post-open) move primarily due to steam and injury/lineup news. When a soft book hangs a rogue line that triggers our edge gate, there are only two possibilities:

- The soft book is slow to update against sharp consensus (positive CLV: the soft book moves toward our position).
- Our model is mispriced or blind to breaking lineup context that the market has already absorbed (negative CLV: the market moves away from our position).

Volume and integrity gates cannot distinguish these two cases. The 7-day CLV bar (+0.25% pooled, with no individual market below −0.50%) is the only mechanism that detects whether newly admitted markets are exploiting lagging books or bleeding into sharp steam.

### Point 3: The Opener Test's Burden of Proof

**Ruling: REVISE — DROP Bar 3 (Paired Log-Loss Gain); DEFEND and LOCK the Two Decisive Comparisons (Prongs 1 and 2).**

#### Why Bar 3 (Log-Loss) Is Erroneous and Dropped

On a sample of n = 150 binary prop outcomes (Y ∈ {0,1}), standard binomial sampling error dominates log-loss differences. A true +1.50% CLV edge translates to a probability gain of roughly Δp ≈ 0.0025 (0.25 pp). To reject the null of equal log loss at p < 0.05 with 80% statistical power on binary prop outcomes requires n ≈ 50,000 settled bets, not n = 150. Requiring p < 0.05 log-loss significance at n = 150 is a mathematical impossibility for any genuine edge (power < 5%), creating a guaranteed false rejection of a valid thesis. Bar 3 is eliminated from the opener proof.

#### Why Prongs 1 and 2 Are Independently Necessary

The remaining two prongs separate Luc's two distinct claims:

| Test Prong | Threshold (n ≥ 150, 14 dates) | What It Measures | What Decision Changes If It Fails |
|---|---|---|---|
| Prong 1: Absolute Opener CLV | Mean price-ratio CLV vs. T-15m Close ≥ +1.50% (t ≥ 2.0) | Do soft books actually move toward our opener positions? | If Fail, Prong 2 Pass: Both model and soft book get run over by subsequent market discovery. Edge does not exist at the opener. Decision: Keep the opener cohort in SHADOW; do NOT promote to live. |
| Prong 2: Model Value-Add Over Line Shopping | Mean CLV(p_blend) − Mean CLV(c=0 control) ≥ +0.50% (+50 bps) | Does our residual model (c > 0) add edge over raw cross-book outlier shopping (c = 0)? | If Fail, Prong 1 Pass: High CLV exists, but the control matches it identically. The edge is pure line shopping. Decision: STRIP the model from the opener card; deploy as a pure soft-opener scraper. |

### Point 4: The Trained-Flag Path for NHL Skater Markets

**Ruling: ADOPT a Dedicated Trained-Model Tier 2 Path (nhl_model == "trained_v1") — board-engine NHL skater models remain BLOCKED in Tier 3; trained NHL skater props advance to Tier 2 only once NHL_TRAINED_PROPS=1 serving is verified.**

#### The Distinction: Board Engine vs. Trained Models

The annex numbers must not be conflated across engines:

- **Board Engine (empirical_ewm_v2):** Fits are dead (c = +0.03 goals, +0.06 assists, +0.03 points; t ≤ 2.7). Replay showed −77.4% ROI on SOG and −100% on assists. Board-engine skater props stay BLOCKED in Tier 3.
- **Trained Models (trained_v1, XGBoost / xG hierarchical):** Nov 1 walk-forward fits carry substantial orthogonal information (c = +0.37 goals, +0.34 assists, +0.175 points; t ≥ 3.5, n ≥ 52k). However, their best-price ROI5 was marginally negative (−0.2% goals, −0.3% assists, −1.5% points) because raw skater props struggle to overcome standard retail hold without role conditioning.

#### Binding Activation Specifications for Trained Skater Props

Trained NHL goals, assists, and points are provisionally admitted to Tier 2 on the Daily Card (ev/model_picks.py) under the following binding constraints:

1. **Engine Invariant:** Must be sourced strictly from nhl_model == "trained_v1" (rejecting any row from empirical_ewm_v2).
2. **Unified Blend Weights:** Apply the unified walk-forward shrinkage weights: goals: c = 0.10, assists: c = 0.12, points: c = 0.12 (with nhl:saves at 0.15 and nhl:sog at 0.30).
3. **Score Floor:** BEEZY_SCORE_FLOOR = 48 (Tier 2 baseline; drops to 42 only if the 7-day shadow cohort achieves mean CLV ≥ +1.00%).
4. **Blended EV & Edge Bounds:** 0.030 ≤ blend_ev ≤ 0.100 (enforcing the unified blended-EV cap) and 0.030 ≤ market_ev ≤ 0.100.
5. **Skater Odds Ceiling:** Bet-side American odds must be ≤ +250 (decimal ≤ 3.50). This prevents the engine from backing extreme-odds goalscorers (+400 to +1000) where model overconfidence and proportional de-vig inflation manufacture false EV.
6. **Lineup & Role Integrity Check:** Hard-block any skater prop if status_uncertain == True or if forward line changes/scratches are detected in the morning-skate blurbs without confirmation.

### Binding Summary for PRD-04 Build Configuration

```
1. KALSHI REFERENCE:
   - p_cons weight = 0.0 (permanently excluded from consensus).
   - p_sharp_ref_fallback active ONLY IF:
       n_sharp == 0 AND spread <= 0.04 AND min_depth >= 500 contracts
       AND age_sec <= 900 AND 0.15 <= p_mid <= 0.85.
   - Veto gate: Fail-closed if |p_blend - p_kalshi_mid| > 0.030.

2. INTRADAY CLV PASS BAR (SHADOW WEEK):
   - Mandatory pass bar retained.
   - Day 8 Cutover: Pooled mean CLV >= +0.25% (n >= 20); per-market floor >= -0.50%.
   - Day 30 Sustaining: Pooled mean CLV >= +1.00% (t >= 1.65).

3. OPENER ATTACK PROOF (14-DAY COHORT):
   - Sample: n >= 150 opener sightings across >= 14 game dates.
   - Bar 1 (Viability): Date-clustered mean price-ratio CLV >= +1.50% (t >= 2.0).
   - Bar 2 (Attribution): Mean CLV(p_blend) - Mean CLV(c=0 control) >= +0.50% (+50 bps).
   - Bar 3 (Log-Loss): DROPPED (underpowered at n = 150).

4. NHL SKATER TRAINED PATH:
   - Engine: nhl_model == "trained_v1" only (board engine BLOCKED in Tier 3).
   - Placement: Tier 2 (Score Floor 48; drops to 42 if shadow CLV >= +1.00%).
   - Weights: goals c=0.10, assists c=0.12, points c=0.12.
   - Bounds: 3.0% <= blend_ev <= 10.0%, odds <= +250, zero unconfirmed scratches.
```

🏒 We can verify that the Cloud Run worker environment has NHL_TRAINED_PROPS=1 exported in its runtime template before initiating the 7-day shadow pass.
