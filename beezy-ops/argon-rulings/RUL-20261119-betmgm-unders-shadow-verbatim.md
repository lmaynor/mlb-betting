# RUL-20261119 — BetMGM unders shadow design (Neon, web lane)

Packet: ~/workspace/beezy/argon-packets/betmgm-unders-judgment-2026-11-19.md
Chat: "BetMGM Unders Shadow Design Protocol", https://gemini.google.com/app/b521ef04d655baa9 (notebook "Beezy fyi")
Model: Neon ("Deeper analysis / Neon"). Per Luc's Nov 19, 2026 direction, Neon in the web browser is interchangeable with Argon for consults, and is routed the complex problems first.
Delivered: Nov 19, 2026, ~00:39–00:48 CT, complete in a single generation.

Iggy's verification flags (Nov 19, 2026):
- Labeling discipline followed: figures are traced to packet sections or labeled "[Argon estimate — basis: ...]" throughout.
- FLAG — notebook citations: the answer carries "[cite: 7, 9, 11]"-style markers. Those reference the Gemini notebook's own sources, NOT our packet. Claims resting on them — a "standing repository T-15m close standard", a "standing 12.0pp upper anomaly/winner's-curse ceiling", a "standing 4-book closing consensus floor" — were not in the packet and are UNVERIFIED as standing repo standards until checked against the repo. (The game-day-clustered estimator and the ECE ≤ 0.015 doctrine ARE packet-sourced, §3.)
- Arithmetic spot-checked: Dec 29, 2026 is Nov 24 + 35 days; 144 two-sided pairs × 15–25% fire rate ≈ 22–36, stated as ~20–35 triggers/day; the 3-family Holm thresholds (0.0167 / 0.025 / 0.05) are the standard step-down values.
- Persistence: verified by direct-URL reload (twice, full answer intact). The chat did not appear in the sidebar Recents list or in Search chats results — a notebook-listing quirk also seen tonight; the URL above is the record.
- Fidelity note: the Q3 table's n/G cells were blank in text extraction and were read visually from the page by the delivery task (pooled n ≥ 200, G ≥ 10; assists n ≥ 60, G ≥ 10; trio n ≥ 140 with diagnostic n ≥ 35/stat, G ≥ 10; NHL n ≥ 75, G ≥ 10); a few long basis clauses were re-queried in fuller form.

---

Supersedes / Revisions:
None. This ruling establishes a net-new pre-registered forward shadow protocol for the BetMGM under family, dispositioned CANDIDATE per RES-15 [packet: §1]. It does not modify PRD-04, RES-11, or any existing live bar [packet: §3]. All RES-10 figures remain confirmation candidates, not validated edges [packet: §3].

Q1. Shadow design
The shadow rides the existing BNK-11 daily banking partitions and existing RES-10 screen machinery with no new standing jobs [packet: §3], logging zero-stake under-only rows whenever BetMGM posts a two-sided main-line prop in the four NBA stats (points, rebounds, assists, threes) or the two NHL stats (assists, points) [packet: §2].
Per-trigger logged schema (deduplicated to first qualifying BNK-11 sighting per (game_key, player_id, stat, line_mgm) per slate day):
Identity & timing: game_date, game_key, sport, stat, player_id, side = UNDER, line_mgm, t_trigger (BNK-11 capture timestamp), commence_ts, minutes_to_start.
BetMGM quote & hold telemetry: odds_under_mgm, odds_over_mgm (two-sided quote required to verify hold), p_imp_under_mgm (1 / dec_under), p_imp_over_mgm, two_sided_sum_mgm (monitoring the 1.070–1.071 baseline [packet: §2]), and p_devig_under_mgm.
Line-placement telemetry (tests the book-specific premise [packet: §2]): line_cons (leave-BetMGM-out modal consensus line), line_diff = line_mgm - line_cons, line_eq_cons (boolean tracking the 24–58% baseline [packet: §2]), n_ref_books (leave-BetMGM-out two-sided count), p_cons_under_at_mgm_line (de-vigged consensus probability at line_mgm when peers quote that exact line; NULL when off-line), cons_dispersion, and cons_median_age_min.
Model & gate fields: p_dist_under (frozen distribution fair probability at line_mgm), gate_delta = p_dist_under - p_imp_under_mgm (net probability edge over BetMGM's vig-included price), ev_net = (p_dist_under * dec_under_mgm) - 1, and gate_bucket (3pp [packet: §2], 5pp [packet: §2], 8pp [packet: §2], or OVERFLOW > 12pp [Argon estimate — basis: standing 12.0pp upper anomaly/winner's-curse ceiling[cite: 8, 11]]).
Paired closing snapshots (populated at settlement from existing pre-commence BNK-11 / closing banker [packet: §3]): t_close (T-15m pre-start closing snapshot [Argon estimate — basis: standing repository T-15m close standard[cite: 7, 9, 11]] or last pre-commence BNK-11 partition), mgm_present_at_close (boolean), line_mgm_close, odds_under_mgm_close, p_imp_under_mgm_close, line_cons_close, and p_cons_under_close (leave-BetMGM-out at line_mgm when ≥ 4 reference books [Argon estimate — basis: standing 4-book closing consensus floor] quote it).
Outcome record: Graded against the canonical official league box-score settler used by PRD-04 / RES-10 [packet: §2]: actual_stat, outcome_under ∈ {0, 1, push/void}, flat_pnl_1u at odds_under_mgm; pushes and DNPs voided).
Snapshots:
Primary actionable snapshot: First qualifying BNK-11 daily-banking partition on the slate day (tests executable forward edge).
Closing snapshot: Last pre-commence / T-15m closing partition [Argon estimate — basis: standing T-15m close standard[cite: 7, 9, 11]] (paired onto every trigger, plus a separate closing-only screen pass to detect closing-snapshot artifacts in Q4).
Gate grid vs. single governing gate: Log the full 3pp / 5pp / 8pp grid [packet: §2] (capped at 12pp [Argon estimate — basis: standing 12.0pp winner's-curse cap[cite: 8, 11]], with > 12pp logged in a non-gating overflow bucket) to maintain exact comparability with RES-10. Single governing gate for PASS/KILL: the 3pp gate (gate_delta ∈ [0.03, 0.12]) [Argon estimate — basis: 3pp is the only gate where all four NBA under stats and NHL assists are Bonferroni-grade [packet: §2]]. Report 5pp and 8pp [packet: §2] strictly as diagnostic monotonicity checks, never as alternative pass paths.

Q2. Primary grading metric
Governing metric: Settled Flat-Stake ROI at the logged BetMGM trigger prices on the governing 3pp gate [Argon estimate — basis: Q1], evaluated with two-sided 95% game-day-clustered Student-t confidence intervals on G − 1 degrees of freedom [Argon estimate — basis: standing repository clustering estimator[cite: 4, 9, 11]].
Why settled ROI governs over CLV here:
Benchmark doctrine: We only need to beat soft lines, not closing lines [packet: §3]. If BetMGM's independent line placement (matching consensus only 24–58% of the time [packet: §2]) stays soft through tip-off, genuine edge manifests as positive settled ROI even when BetMGM's close moves against us.
Hold reality: Grading at logged prices automatically charges BetMGM's full ~7% two-sided hold (1.070–1.071 [packet: §2], ~3.5% per side [Argon estimate — basis: half of 1.070–1.071 two-sided overround]).
Off-line CLV circularity: On the 42–76% of rows where line_mgm != line_cons [Argon estimate — basis: complement of 24–58% line-equals-consensus rate [packet: §2]], no direct multi-book consensus quote exists at line_mgm; translating consensus across half-points re-injects our own distribution model into the benchmark.
Dual CLV benchmarks (reported separately, never blended [packet: §3]):
BetMGM Same-Book Close CLV (dec_under_mgm / dec_under_mgm_close - 1 on same-line closes, plus directional line-move rate when line_mgm_close != line_mgm): Tests whether BetMGM itself corrects toward or against our under before tip-off, guarding against adverse steam.
Leave-BetMGM-Out Consensus Close CLV (p_cons_under_close / p_imp_under_mgm - 1, restricted to the subset where ≥ 4 reference books [Argon estimate — basis: standing 4-book close standard[cite: 9, 11]] quote line_mgm, paired with consensus line drift Δ line_cons): Tests whether the broader market confirms our direction.
Why sharp close is excluded as primary: Sharp/Pinnacle coverage on off-consensus player-prop half-points is too thin to serve as a governing denominator, and our doctrine does not require beating sharp closes [packet: §3].

Q3. Accrual targets and hard calendar backstop
On a present day, BetMGM banks 291 NBA rows and 144 two-sided pairs across the four stats [packet: §2], accruing at ~1 day in 3 [packet: §2]. Assuming ~15–25% of two-sided pairs fire at the 3pp under gate [Argon estimate — basis: typical 3pp tail-trigger rate on off-consensus retail lines], each present BetMGM NBA day yields ~20–35 pooled NBA triggers (~5–9 per stat) [Argon estimate]. At standard retail under pricing (~-115 / ~1.87 decimal, single-bet σ ≈ 0.95u [Argon estimate]), n = 200 triggers across G ≥ 10 present days produces a cluster-adjusted SE of ~7.5–8.5% [Argon estimate] — sufficient to separate a realistic forward-shrunk +8% to +12% edge [Argon estimate — basis: 60–70% shrinkage from the +16.3% to +28.9% RES-10 pops [packet: §2]] from zero and decisively kill a flat/negative slice.
Table — Family | Settled Trigger Floor (n) | Present Game-Day Floor (G) | Basis:
Pooled NBA Unders (4 stats) | n ≥ 200 | G ≥ 10 | [Argon estimate — basis: ~10 present days at ~20–35 triggers/day; stabilizes clustered Student-t df at G − 1 ≥ 9]
NBA Assists Unders (Lead cell) | n ≥ 60 | G ≥ 10 | [Argon estimate — basis: ~1/4 of pooled NBA volume; powers detection of the +28.9% screen lead cell [packet: §2]]
NBA Tier-1 Trio Unders (Pts/Reb/3s) | n ≥ 140 (diagnostic n ≥ 35/stat) | G ≥ 10 | [Argon estimate — basis: ~3/4 of pooled NBA volume across three Bonferroni-grade stats [packet: §2]]
NHL Unders (Assists + Points) | n ≥ 75 | G ≥ 10 | [Argon estimate — basis: minimum power floor for +16.3% to +19.2% screen pops [packet: §2]; accrual-blocked at near-zero current NHL rows [packet: §2]]
Shadow Start: Nov 24, 2026 (aligned with the priced confirmation cohort [packet: §2]).
Hard Calendar Backstop: Dec 29, 2026 (35 calendar days from Nov 24 [Argon estimate — basis: analogous to the Day-21 RFQ backstop [packet: §4], scaled by ~1.67x for BetMGM's 1-day-in-3 accrual rate [packet: §2] to yield ~11–12 expected present days]).
Backstop Disposition: Any family hitting its n and G floors on or before Dec 29 is judged immediately. Any family still short of n or G on Dec 29 receives an automatic INSUFFICIENT_N / SHELVED_FOR_COVERAGE verdict (no promotion, no indefinite extension without a separate BNK-11 coverage ticket).

Q4. Pass / kill bars and closing-snapshot artifact detection
All bars apply to the governing 3pp gate (gate_delta ∈ [0.03, 0.12] [Argon estimate — basis: Q1]) using two-sided 95% game-day-clustered Student-t CIs (G − 1 df [Argon estimate — basis: standing repo clustering estimator[cite: 4, 9, 11]]).
PASS (ALL required to graduate to capped pilot proposal):
Accrual: Meets Q3 n and G floors for the family.
Settled Flat ROI (Primary): Point estimate ≥ +4.0% AND 95% lower CI > 0.0% [Argon estimate — basis: clears BetMGM's ~3.5% per-side vig from its 1.070–1.071 hold [packet: §2]], clearing the Q5 Holm-Bonferroni step-down p-value.
Calibration & Winner's-Curse Check: Overall served probability calibration across all priced BetMGM under rows: ECE ≤ 0.015 [packet: §3]. Fired-slice hit-rate bias (ȳ_under − p̄_dist,under): ≥ −2.0pp [Argon estimate — basis: confirms RES-10's no-winner's-curse finding [packet: §2] survives forward].
Same-Book Non-Reversal Guardrail: Mean BetMGM Same-Book Close CLV ≥ −0.5% [Argon estimate — basis: allows sticky 0% CLV lines while blocking consistent adverse steam before tip-off].
KILL (ANY ONE kills the family permanently):
ROI Failure: At full accrual (or Dec 29 backstop if n ≥ 100, G ≥ 7 [Argon estimate]), mean Settled Flat ROI < +1.0% OR 95% upper CI < +4.0% [Argon estimate — basis: rules out viable net-of-friction retail edge].
Winner's-Curse Emergence: Fired-slice hit-rate bias < −4.0pp with 95% upper CI < −1.0pp [Argon estimate — basis: reproduces the RES-08 winner's-curse failure mode [packet: §2]].
Calibration Failure: ECE > 0.015 [packet: §3] on BetMGM under rows that persists after standard recalibration.
(Narrow HOLD/ADJUST grey zone: Only if n, G are met, mean ROI ∈ [+1.0%, +4.0%) with 95% lower CI ≤ 0.0%, and calibration/CLV pass — allow one 14-day extension to Jan 12, 2027 [Argon estimate], then hard PASS or KILL.)
Detecting a "closing-snapshot artifact" specifically: Because RES-10 is a closing snapshot where BetMGM is only 2.6% of NBA main rows [packet: §2], a closing-snapshot artifact occurs either if mispriced unders only appear minutes before tip-off (stale late lines) or if BetMGM pulls its board before close on losing/steamed rows (survivorship bias).
Diagnostic signature: Actionable BNK-11 triggers post ROI ≤ 0.0% and Same-Book Close CLV < −1.0% [Argon estimate], while (a) the retrospective closing-snapshot-only pass posts ROI_close_only - ROI_actionable >= +5.0pp [Argon estimate], OR (b) triggers where mgm_present_at_close == False (board pulled) post materially worse realized ROI (≥ 5.0pp lower [Argon estimate]) than triggers where mgm_present_at_close == True.
Detection mechanism: Every verdict report outputs three stratified cuts: (1) All actionable BNK-11 triggers, (2) mgm_present_at_close == True vs. False, and (3) Closing-snapshot-only triggers replicating RES-10.

Q5. One judgment or three?
Ruling: Three verdicts — two hierarchically structured NBA families (pooled-with-per-family-floors) plus one strictly separate NHL family.
Family 1 — NBA Assists Unders (Standalone Lead Verdict, n ≥ 60, G ≥ 10 [Argon estimate]): Assists overs are dead (PRD-04 weight 0.00; LAD-04 and LAD-05 both NO [packet: §2]), making this the stat's sole live claim and the screen's strongest cell (+28.9% ROI, n = 481, Bonferroni survivor at 3/5/8pp [packet: §2]). Giving it a standalone verdict prevents weaker stats from masking or dragging it down.
Family 2 — NBA Tier-1 Trio Unders (Points / Rebounds / Threes pooled, n ≥ 140, G ≥ 10 [Argon estimate]): All three are Bonferroni survivors at 3pp [packet: §2] and share the active PRD-04 over-model distribution surface [packet: §3]. Judge them as one pooled family, with a per-stat drop rule: if the Trio passes overall but a single stat posts ROI < −5.0% at n ≥ 35 [Argon estimate], exclude that stat rather than killing the trio.
Family 3 — NHL Unders (Assists + Points, Strictly Separate, n ≥ 75, G ≥ 10 [Argon estimate]): Never pool NHL into NBA. NHL points is not Bonferroni-grade [packet: §2], and BetMGM has near-zero forward NHL presence [packet: §2]; pooling would either stall NBA waiting for NHL or let NBA volume auto-promote an untested NHL slice. NHL Assists must clear PASS independently before NHL Points (non-Bonferroni [packet: §2]) can graduate.
Multiplicity vs. masking trade-off: Splitting into three families (rather than six individual stats, and rather than one pooled family) avoids cross-sport masking while keeping multiplicity cost modest. Control family-wise error across the three governing Student-t tests (α = 0.05 → strongest family p < 0.0167, second p < 0.025, third p < 0.05 [Argon estimate — basis: standard 3-family Holm step-down]).

Q6. Early kill
No early kill fires before n ≥ 75 pooled NBA triggers across G ≥ 5 distinct present BetMGM game days (or n ≥ 35, G ≥ 5 for NBA Assists standalone) [Argon estimate — basis: blocks 1–2 day variance kills while enabling mid-window termination around Dec 4–8], except for the structural regime-shift kill below.
Early Kill 1 — Negative ROI Excluding Screen Edge: At n ≥ 75, G ≥ 5 (pooled NBA) or n ≥ 35, G ≥ 5 (NBA Assists), mean Settled Flat ROI ≤ −2.0% AND 95% upper CI < +8.0% [Argon estimate — basis: excludes the +20.8% lower bound of the assists screen pop [packet: §2] and rules out a viable >+8% edge].
Early Kill 2 — Winner's-Curse Emergence: At n ≥ 75, G ≥ 5, fired-slice realized hit rate trails p_dist_under by > 5.0pp (ȳ_under − p̄_dist,under < −0.050) with 95% upper CI < −0.015 [Argon estimate — basis: confirms RES-08-style winner's curse on the forward slice [packet: §2]].
Early Kill 3 — Line-Placement Convergence (Premise Kill): Evaluated on all banked BetMGM NBA two-sided pairs (N ≥ 400 pairs across G ≥ 4 consecutive present days [Argon estimate]): if BetMGM's line_eq_cons rate rises from its 24–58% baseline [packet: §2] to ≥ 75% (converging toward DraftKings/FanDuel's 80–94% [packet: §2]), suspend and early-kill immediately. The candidate's premise is BetMGM's independent line placement [packet: §2]; once BetMGM copies consensus, the edge mechanism is gone.
Early Kill 4 — Active Adverse-Selection / Closing Artifact: At n ≥ 75, G ≥ 5, actionable triggers post ROI ≤ 0.0% AND Same-Book Close CLV ≤ −1.5% [Argon estimate — basis: confirms BetMGM systematically steams against our entries before tip-off].

Q7. Cadence sensitivity and hold drift
Cadence changes (relative to current ~1 day in 3 [packet: §2]):
Improves to daily: Keep all n and G floors unchanged (n ≥ 200 pooled NBA, G ≥ 10 [Argon estimate]). The family simply reaches its floors earlier (roughly Dec 4–8, 2026 [Argon estimate]), triggering an earlier verdict without waiting for Dec 29. Keep G ≥ 10 strictly binding so high daily volume cannot force a verdict on fewer than 10 slates.
Degrades below 1 day in 3: Do not lower n or G floors and do not extend the Dec 29 backstop. Add a Day-15 Cadence Circuit-Breaker (Dec 9, 2026): if fewer than 4 present days [Argon estimate — basis: < 4 days in 15 cannot reach G = 10 by Dec 29], issue an early PAUSED_INSUFFICIENT_COVERAGE verdict rather than tying up priority bandwidth on a non-accruing book.
Median two-sided implied sum drift (baseline 1.070–1.071 [packet: §2]):
Within 1.060–1.080 (±1.0pp around 1.070 [Argon estimate]): Fully comparable to the screen panel; no protocol change.
Widens above 1.085 (≥ +1.5pp above 1.070 [packet: §2] [Argon estimate]): Invalidates raw-ROI comparability with the screen panel because BetMGM is charging ≥ 0.75pp extra vig per side [Argon estimate]. Keep raw settled ROI as the governing economic kill bar (if higher vig eats the edge, it is unplayable) — but file a HOLD_REGIME_SHIFT and report a diagnostic hold-normalized ROI (re-centered to 1.070 [packet: §2]) to distinguish vig-compression from line-placement decay.
Tightens below 1.055 [Argon estimate]: Improves player economics, but immediately audit line_eq_cons — a sudden hold drop often signals a pricing-engine change toward consensus-copying. Stratify pre- vs. post-drift ROI, and early-kill per Q6 Early Kill 3 if line_eq_cons crosses ≥ 75% [Argon estimate].
