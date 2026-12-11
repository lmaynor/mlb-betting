# RUL-20261126 — Neon gate-relaxation review (fill test zero-quote day) — VERBATIM

Consult run by Iggy via the Gemini web app (new chat, Neon High verified in the model picker) on Thu Nov 26, 2026, 4:23–4:30 PM CT, at Luc's direction ("Work with neon to relax the gates responsibly"). Chat: "Kalshi RFQ Quoter Gate Audit", https://gemini.google.com/app/0b46b953c450a130

The consultation text (funnel decomposition from the quoter's Nov 26 decision log, the gate inventory, and seven candidate changes with hard constraints: live-game blocker stays, aggregate cap stays hard at funded balance, every relaxation config-reversible, test purpose = pipeline validation and fill-rate measurement) is preserved in the browser task record for task 85e23ef3.

---

Your quoter did not fail to find edge across 4,222 full-day evaluations (note: 4,222 was your full-day partition total, not an hourly rate, after two host reboots missed the main pregame windows and dual-session partitioning cut delivery roughly in half). It produced zero quotes because four compounding bottlenecks—two operational/engineering bugs and two structural micro-bankroll constraints—eliminated 100% of the funnel:

| Funnel Stage | Count | Share | What Actually Happened |
|---|---|---|---|
| Evaluated in live partition | 4,222 | 100.0% | Already ~50% of venue flow due to dual-session partitioning; main pregame windows missed by 2 reboots |
| COMBO_LEG_UNVALIDATED | −3,672 | 87.0% | ~39% uncovered sports (~1,432), ~38% in-play legs (~1,395), ~23% leg count (~845); benign missing-book slice is tiny |
| Other admission filters | −385 | 9.1% | Edge/EV floor, staleness, explicit live-game blocker |
| Admitted fires | 165 | 3.9% | 46 Tier A (27.9%), 119 Tier B (72.1%) |
| SIZE_UNKNOWN | −111 | 67.3% of admitted | Likely cash-denominated (target_cost) RFQs—where small retail tickets disproportionately live |
| KELLY_CEILING (and >$5 cap) | −54 | 32.7% of admitted | Required collateral min $8.56, median $295, max $9,100 vs. Kelly ceiling median $1.86 / max $4.70 |
| Quotes sent | 0 | 0.0% | 0 of the 54 sized fires fit under even the $5 cap |

The decisive insight sits in the last two rows: NO-side parlay making has extreme collateral leverage. On a parlay priced at p_YES, the maker's required NO-side collateral is:

C_NO = C_YES ⋅ (1 − p_YES) / p_YES

A modest $1.00 retail bet on a 10:1 parlay (p_YES = 0.09, P_NO = 0.91) demands $10.11 of maker NO collateral. Under a $5.00 per-quote collateral cap, you can only quote retail tickets ≤ ~$0.50 on such combos. Your sized population was dominated by large-ticket retail flow, so Kelly and the $5 cap were not marginal throttles—they were structurally incompatible with the flow you were actually seeing. The 111 SIZE_UNKNOWN fires are the only population where small, quotable tickets could plausibly hide. Fixing SIZE_UNKNOWN and restoring full pregame delivery are prerequisites before any gate relaxation can even touch your quote rate.

## Rulings on Each Candidate Change

### 1. Sizing Regime for a Micro-Bankroll Test

**(d) Size DOWN to the ceiling — REJECT.** Kalshi's RFQ Communications API (POST /communications/quotes) is price-only (rfq_id, yes_bid, no_bid, rest_remainder); it does not expose a maker-side contract quantity or partial-size parameter. Quotes are all-or-nothing against the requester's full requested size (and your collateral obligation is determined by the requester's target_cost at your quoted price). Verify against your pinned Kalshi OpenAPI client spec to confirm no recent revision, but on the current documented interface, partial sizing is not a lever you can pull.

**(a) Keep quarter-Kelly as the sizer — REJECT (for the $21 test only).** On a $21 bankroll with discrete all-or-nothing RFQs, quarter-Kelly (f* = q − c/(1 − c), scaled by 0.25) gives a $1.86 median ceiling and selectively censors moderate-edge quotes (e.g., +2¢ edge) you most need to learn from. It is the right sizer for a scaled bankroll; it is the wrong sizer for a $21 pipeline-validation test, where a single $5 fill is already 24% of bankroll and the Kelly ceiling is below the minimum viable quote on your observed flow.

**(b) Raise the Kelly fraction for the test — REJECT.** A higher fraction (e.g., 0.5x–1.0x) is a worst-of-both-worlds half-measure: it still censors moderate-edge quotes while materially raising ruin risk on a $21 bankroll, and it leaves the binding constraint (all-or-nothing $8.56+ tickets) largely intact. Do not tune the fraction; change the regime.

**(c) Demote Kelly to a reporting metric; size by hard caps alone — ADOPT WITH CONDITIONS.**

Quantified effect: 0 additional quotes on today's 54 sized fires (all 54 were ≥ $8.56, above the $5 cap). On the morning recorded tape (608 Kelly refusals), unlocks every fire with collateral ≤ $5.00 (up to 16 quotes in that dry-run, $20.16 total) and, once SIZE_UNKNOWN is fixed, prevents small newly-parsed fires in the $1.86–$5.00 band from dying immediately.

Conditions: Config-gated (sizing_mode: "caps_only_test"), enforced by a startup assertion that refuses this mode if configured bankroll exceeds a micro-test limit (e.g., $50); retain full Kelly calculation as shadow log fields (kelly_ceiling_usd, would_pass_kelly) for counterfactual grading; keep the admission EV/edge floor untouched.

Risk admitted: Single-fill risk rises from ~9% median of bankroll ($1.86) to up to 24% ($5.00), increasing variance and worst-case drawdown on a bad fill. This is acceptable only because the aggregate $21 cap bounds total loss and the test's purpose is pipeline validation, not profit.

### 2. The SIZE_UNKNOWN Population (111 of 165 Admitted Fires)

**Ruling: ADOPT — fix BEFORE any gate relaxation.**

Quantified effect: Recovers 111 of 165 admitted fires (67.3%), more than tripling the flow reaching the caps check. Your hypothesis is almost certainly correct: the 54 sized fires all carried explicit contract counts, while the 111 unknowns are likely cash-denominated RFQs (target_cost) rather than integer contracts, which explains why the 54 fires with explicit contract counts skewed large. The ≤ $5 population is very likely sitting inside these 111 records.

**Required payload fields & computation:** Audit 10+ raw JSON payloads from today's 111 logged SIZE_UNKNOWN records first, then require either:

- Contract-denominated path: positive numeric contracts (or contracts_fp if fixed-point string) ⟹ collateral_NO = contracts × P_NO.
- Cash-denominated path: positive target_cost_centi_cents (divide by 10,000 for USD) or target_cost_dollars, evaluated after your pricer produces P_NO (so P_YES = 1 − P_NO). Verify in the Kalshi spec and logs whether target_cost maps to requester YES cost and how Kalshi rounds contracts, then compute conservatively with a +1 contract buffer:

implied_contracts = ⌊ target_cost / (1 − P_NO) ⌋ + 1, collateral_NO = implied_contracts × P_NO

(If any RFQ allows two-sided acceptance against target_cost, check worst-case collateral across the quoted side(s) and include any non-zero maker fee.)

**Safe fallback:** Fail-closed (SIZE_UNKNOWN rejection + raw-payload alert). Never assume a default contract count when size cannot be parsed.

Risk admitted: Unit or rounding bugs (e.g., centi-cents vs. cents off by 100x) could understate required collateral and breach the $5 cap. Mitigate with recorded-payload unit tests and a live 1-quote balance check before enabling the full flow.

### 3. The Leg-Count Gate (Pricer >16 vs. Ratified Filter)

**Ruling: ADOPT WITH CONDITIONS — reconcile the spec conflict into one config-controlled parameter, keeping min_legs = 2 and max_legs = 16 for the micro-test (REJECT removing the upper cap completely right now).**

Quantified effect: Roughly 0 quotes lost under a $5 cap today. The 10–16 leg bucket (the bulk of the 27% of flow in 10+ leg combos) is already admitted by the pricer; the >16 leg bucket is a small slice of the ~23% of 3,672 leg-count rejections, and those combos carry the most extreme collateral leverage (a 17-leg parlay at P_NO ≈ 0.99, where a $5 collateral cap limits you to 5 contracts (a 5¢ retail ticket)). Single-leg RFQs must stay excluded (straight bets carry much sharper adverse selection than parlays in this flow).

**Interaction with Tier B's 3-unpriced-leg cap:**

If Tier B uses the strict Fréchet bound (P(unpriced | priced) = 1.0, effectively dropping unpriced legs from the intersection), the bound is mathematically exact at any leg count, since P(A ∩ B) ≤ P(A) holds regardless of correlation.

If Tier B instead plugs a marginal upper bound < 1.0 into the Gaussian copula, positive correlation on same-game legs can break the bound—and the effect worsens with leg count, since each additional unpriced leg adds another correlated dimension. Verify which bound your Tier B actually implements before raising max_legs.

Risk admitted by removing the cap: Gaussian copulas have zero upper-tail dependence (λ_U = 0). On 17+ leg parlays—especially same-game correlated alt-props—a Gaussian copula systematically understates joint-hit probability, and the error compounds multiplicatively across legs. At p = 10^-4 per-leg miscalibration, a 20-leg combo can be mispriced by orders of magnitude. Unify both documents on config.max_legs = 16 now; only test raising it to 20–25 post-canary after validating tail calibration and copula precision at that leg count.

### 4. The Benign Missing-Book Slice (Covered Pregame, 1–3 Missing-Book Legs)

**Ruling: REJECT for Phase 1 (do not route into Tier B yet; first split the telemetry code and measure the live partition's true rate).**

Quantified effect: Negligible on current evidence—~6 records per audited window, likely yielding 0–2 quotes even after SIZE_UNKNOWN is fixed.

**Does the live partition change the calculus? Yes, in two opposing ways:**

- Mix shift: If Kalshi partitions RFQs deterministically by market/ticker hash rather than randomly—or your dual-session split is not random—the live partition's missing-book rate could differ materially from the tape's. You cannot assume ~6/window; you must measure it with a distinct COVERED_PREGAME_MISSING_BOOK code.
- Live adverse selection: On a live pregame slate, a missing consensus book on a covered game is often not benign—it is frequently a pulled line (injury news, lineup change). Routing those legs to Tier B at P = 1.0, the other priced legs from that same game may still be sitting on stale pre-news lines.

Risk admitted: Code complexity (not pure config) plus elevated adverse-selection risk on injury-pulled lines. Revisit only after you have measured the live rate with split telemetry, and then only with the strict P = 1.0 Fréchet bound plus a tighter staleness check on same-game sibling legs.

### 5. Staleness Taper: Sizing Haircut vs. Pure Reporting Weight

**Ruling: ADOPT WITH CONDITIONS — demote the 15–45 min sizing haircuts (0.50x / 0.25x) to reporting weights via config (taper_apply_to_size: false), but KEEP the 45+ min zero cutoff as a hard admission blocker (max_book_age_min: 45).**

Quantified effect: 0 on today's 54 sized fires (all >$5), but on the morning tape (where tapered Kelly ceilings were binding), and on the 111 SIZE_UNKNOWN fires, dropping the 0.50x/0.25x haircut removes a hidden $2.50 / $1.25 sub-cap on 15–45 min books.

Why the 45+ min cutoff still protects something real at $5: The $5 cap bounds dollar loss, not data-integrity risk. A 45+ minute-old book on a pregame slate is not just stale—it is very likely a dead or pulled market (game moved, line withdrawn). Quoting it at any size risks quoting a price that no longer exists anywhere, which is a model-integrity failure, not a sizing failure.

Operational check: Verify whether book_age measures poll/ingest age (how recently your pipeline confirmed the book is live) or bookmaker last_update age (last price tick). Poll age must remain a hard cutoff at ≤ 45 min; if book_age reflects static pregame line-change age on confirmed-live polls, make the cutoff configurable (e.g., 60 min) rather than hard-coded.

Risk admitted: Quotes on 15–45 min aged pregame lines size up to the full $5 cap instead of $2.50/$1.25, increasing exposure to stale-line adverse selection. Mitigated by the admission EV floor and the 45+ min hard kill.

### 6. Tier B 0.75x Sizing Multiplier

**Ruling: ADOPT — fold into Item 1(c) by setting tier_b_size_mult: 1.0 in caps_only_test mode via config.**

Quantified effect: Applies to 72.1% of your admitted fires (119/165 today), preventing an arbitrary $3.75 sub-cap on Tier B quotes once SIZE_UNKNOWN is fixed.

Why: Tier B already enforces its conservatism in the price/probability domain (strict upper bound on unpriced legs), so a second sizing haircut double-counts the same uncertainty. Keep tier logged on every quote so Tier A and Tier B fill rates and settlement accuracy are graded separately, and restore 0.75 when graduating back to Kelly sizing.

Risk admitted: Up to $1.25 additional collateral per Tier B quote, contingent on Tier B's upper bound being correctly implemented (see Item 3).

### 7. Gate-Stack Re-Sequencing, Operational Fixes, and the $5 Cap Shape

**Is the $5 per-quote collateral cap the wrong shape? No—its shape is right, its level is what binds.** On a $21 bankroll, collateral is the correct risk unit (it is the cash you must post, N × P_NO). Switching to a worst-case loss cap changes nothing; switching to a contract cap is strictly worse, since contracts are not fungible across prices (5 contracts at P_NO = 0.99 is $4.95 collateral; 5 contracts at P_NO = 0.50 is $2.50). Keep collateral as the cap unit.

**What to do with the $5 level (ADOPT WITH CONDITIONS):** Keep per_quote_collateral_cap_usd = 5.00 for Day 1 after fixing SIZE_UNKNOWN, dual-session delivery, and caps_only_test—because $5 caps maximize concurrent fills (4+ observations per $21 slate) if small cash-staked RFQs appear inside the 111 SIZE_UNKNOWN fires. Pre-register a single config trigger: if one full clean slate still yields fewer than 5 eligible quotes after Ranks 1–4, raise per_quote_collateral_cap_usd to $10.00 (keeping the $21 aggregate cap hard; today's $8.56 minimum immediately clears $10, trading more fills for fewer concurrent observations).

**Fix dual-session RFQ partitioning (ADOPT — highest zero-risk volume win):** Consolidate to one active Kalshi RFQ consumer session with local pub-sub fan-out to any other consumers. This is a pure operational fix with $0.00 added trading risk and ~2x flow recovery.

**Re-sequence the gate stack & split COMBO_LEG_UNVALIDATED (ADOPT):**

1. Hard Live-Game Blocker (+10-min buffer, fail-closed)—move before consensus book lookup so the ~38% (~1,395) in-play legs are rejected with a distinct code and never consume pricing compute.
2. Uncovered Sport/Category Filter (~39% / ~1,432).
3. Unified Leg-Count Gate (min_legs = 2, max_legs = 16, ~23% / ~845).
4. Hard Poll-Staleness Cutoff (45+ min).
5. Consensus Pricing & Tier A/B Admission + Edge Floor (emit distinct COVERED_PREGAME_MISSING_BOOK code on misses).
6. Size Parse (contracts or post-price target_cost) + Hard Caps Check + Shadow Kelly/Taper Logging.

**Tighten concurrent-quote reservation (ADOPT):** Count all open, unexpired active quotes—not just filled positions—against the $21 aggregate cap (per-quote worst-case collateral, not expected value). Otherwise a burst of 5 concurrent $5 quotes can over-commit the $21 balance before any fill settles, since RFQ quotes remain live and fillable until expiry.

## Recommended Package — Ranked by Expected Learning per Dollar of Added Risk

| Rank | Change | Ruling | Config-Only? | Expected Learning / Volume Gain | Added Trading Risk |
|---|---|---|---|---|---|
| 1 | Fix SIZE_UNKNOWN parser (target_cost + contracts + raw-payload audit, fail-closed fallback) | Adopt | Bug fix | Very High — unblocks 111/165 (67.3%) of admitted fires, likely housing the retail flow | Near-zero (unit/rounding risk mitigated via recorded-payload tests & 1-quote balance check) |
| 2 | Consolidate to single Kalshi RFQ session (local fan-out) + pregame uptime alert | Adopt | Ops/config | Very High — ~2x flow (~8,400 RFQs/day) + captures missed pregame peaks | $0.00 |
| 3 | Re-sequence gates (live-game blocker first), split 4-in-1 telemetry, unify max_legs = 16, enforce pessimistic open-quote reservation | Adopt | Small cleanup + config | High diagnostic value — clean attribution, removes spec contradiction, prevents $21 cap race | $0.00 (net risk reduction) |
| 4 | Demote Kelly to shadow metric (caps_only_test), fold Tier B mult to 1.0x, demote 15–45m taper to reporting weight (keep 45+ min hard kill) | Adopt w/ conditions | Yes | High — unlocks the entire $1.86–$5.00 collateral band (and removes selection bias against fillable moderate-edge quotes) | Low — bounded strictly at $5/quote and $21 aggregate; admission EV floor & 45+m circuit breaker intact |
| 5 | Conditional bump of per-quote cap ($5 → $10) only if clean slate post-Ranks 1–4 produces <5 eligible quotes | Adopt w/ conditions | Yes | Medium-High — unlocks ~$1 retail tickets on 8:1–10:1 parlays (including today's $8.56 min) | Low-Moderate — same $21 aggregate ceiling, but concentrates bankroll into 2 fills instead of 4 |
| — | Remove >16 leg cap | Reject (for now) | — | Near-zero under $5 cap | High tail-copula model risk (99¢ risk for 1¢ win) |
| — | Route benign missing-book slice to Tier B | Reject (Phase 1) | — | Tiny (~6/window audited) | Injury-pull adverse selection + code complexity |
| — | Size down quotes to ceiling (1d) | Reject | — | N/A | Unsupported by Kalshi's price-only RFQ protocol |

Execute Ranks 1–4 as one clean release, run a single full pregame slate with zero reboots and full shadow logging, and only then decide on Rank 5. If the clean slate still yields <5 eligible quotes, the $10 trigger fires; if it yields 5+ quotes, hold at $5 and let the fill-rate data accumulate.

### Next steps to lock in this release:
- Write the exact SIZE_UNKNOWN parser spec and unit test matrix
- Define pass/kill metrics for the clean-slate live fill test

---

[End of verbatim. Note from the browser report: mathematical formulas were transcribed in plain-text notation from Gemini's rendered math.]
