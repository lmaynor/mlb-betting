# Neon Ruling — OPS-226 (S2) Postmortem

Provenance: Gemini web UI consult, conversation "Neon Consult Pack", Dec 29, 2026, run 21:10–21:17 CT (browser-task measured). Model selector verified Neon High, thinking level High, at start and re-checked immediately before the final part; no drift. NotebookLM "Beezy.FYI" notebook attached. Pack: 5 parts (timeline; the eight verified Dec 29 defects; Luc's Dec 29 decision set with Astra's rulings and the fuzzy soundness demonstration; what is not yet true; questions Q1–Q6). Luc's request, Dec 29, 9:09 PM CT: "Then let's take it to neon for a postmortem."

Fidelity note from the consult run: a few table cells in Gemini's rendered view were truncated by the page's own formatting; those cells are reproduced as shown, and the ruling's filing note restates the affected term (the ≤3.0c FV-vs-market per-leg clamp).

---

# Neon Postmortem Ruling: Kalshi Combo RFQ Quoting Arm (S2, Registry OPS-226)

Date: December 29, 2026

Target: OPS-226 (S2, Kalshi combo RFQ quoting arm; launched Dec 26, 2026 inside frozen $500 pot envelope; quotes stop Jan 17, 2027; Jan 20 read bar >= $250/mo projected net on >= 100 fills, LB95 > 0; 0 confirmed sends and 0 fills through Dec 29)

Prior rulings cross-checked: Prior Neon rulings in Beezy.FYI (Nov 13 Ladders Tab Redesign, Nov 26 Concurrency Change, Nov 26 RFQ Gate Audit, Nov 26 Novig & ProphetX Safety Reviews, Nov 27 RFQ Quoting Optimization, Nov 29 Sunday NFL Slate Verdict) and earlier Dec 29, 2026 W-P3 ruling.

Supersedes / Revisions: Contains [REVISION OF 2026-11-29 Sunday NFL Slate Verdict] (superseding the shelf-until-Feb-14 bar to govern Luc's active Dec 26 launch under strict Jan 3 / Jan 20 kill rules) and [REVISION OF 2026-12-29 W-P3 Q5] (allowing the 0.07 -> 0.035 fee bug fix inside S2's current pre-activation restart before live accrual begins).

## Q1: Root-Cause Synthesis

Ruling: This is ONE primary systemic failure accounting for 6 of the 8 defects, compounded by ONE secondary operational failure (Defects 2 and 8). Name the primary class precisely: UNEXERCISED CONTRACT BOUNDARY VERIFICATION (specifically, presence-and-mock verification substituting for live-semantic boundary proof). Name the secondary class: UNCONTROLLED RUNTIME AND RELEASE HYGIENE.

1. Why "presence instead of behavior" is directionally right, and why UNEXERCISED CONTRACT BOUNDARY VERIFICATION is the exact failure class:
Defect (1) (DDMMMDD vs. YYMMMDD): Not merely a presence check; verification passed on a coincidental fixed point (Dec 26, 2026 -> 26 == 26) because no test exercised Kalshi's ticker date grammar across day != year or asserted non-zero leg-join yield on a multi-day slate.
Defect (3) (Assembly time passed as observation time): Semantic type conflation (assembled_at impersonating observed_at). The staleness guard executed, saw ages below 600s, and passed, because the contract never verified monotonic timestamp provenance from upstream print to guard. (12 of 14 quotes had true ages 611-1,758s.)
Defects (4) & (5) (HTTP 400 -> send-uncertain latch; unfiltered quotes-list -> 403): Both error classification and latch recovery were verified only against synthetic mocks of Kalshi's API, never against the venue's real error and recovery semantics.
Defect (6) (Shard-0 cash vs. shard-1 quoting): Verified aggregate account equity ($405.47 cash / $504.74 total) instead of the venue's shard-scoped collateral reserve contract.
Defect (7) (ESPN proxy timeouts blocking 919 baskets / 32 quotable in 34 minutes): Verified the gate's logic, not the gate's live upstream dependency reliability under the estate's egress proxy.

2. The distinct secondary class (UNCONTROLLED RUNTIME AND RELEASE HYGIENE):
Defect (2) (Rust witness binary deleted by disk-quota cleanup) is unprotected host-state mutation (no immutable deployment artifact, no protected-binary guard, no heartbeat proving the witness was live).
Defect (8) (Live code 4 commits ahead of GitHub) is broken release provenance (deploying unpushed local commits, so the branch record cannot reproduce the running system).
Compounding governance root: Launching Dec 26 without Astra sign-off bypassed independent pre-live verification — the one control that could have caught the primary class before live accrual.

3. The most expensive second-order consequence (Diagnostic Misattribution):
Because Defects (1) and (2) blinded the runner for three days (~620,000 RFQs, 0 quotes), the estate treated a plumbing blindness outage as an overly tight pricing/coverage policy and loosened pricing (1.0c floor, FV-first, fuzzy odds) before fixing the plumbing. That misattribution is why a verification failure became a pricing-policy risk, and why the 0.035 fee correction and the fuzzy-odds soundness test had to be run after the loosening rather than before it. (The record also notes the fee point: the frozen code had been reserving at twice the verified fee — 0.07 vs. verified 0.035 fees.)

## Q2: Ruling on Luc's Dec 29 Decision Set as a Whole

Ruling: NOT COHERENT AS A CONTROLLED EXPERIMENT TO OBTAIN AND EVALUATE FILLS. Reject live fuzzy game legs and unanchored model-implied FV-first live quoting; keep the 1.0c after-fee floor and ParlayAPI fallback strictly on exact, fresh anchors after fixing the 2x fee bug (0.07 -> 0.035); keep both safety gates while fixing ESPN proxy reliability.

### Why the Bundle Fails as a Controlled Test

1. Confounded multi-variable launch: Changing floor, FV-first admission, fuzzy anchors, and ParlayAPI simultaneously — on top of the YYMMMDD fix + restored Rust witness + 0.035 fee + shard-1 cash — destroys attribution. Any Jan 20 loss cannot distinguish thin-floor adverse selection from fuzzy-anchor error from model-implied mispricing from venue plumbing.
2. Direct mathematical contradiction between a 1.0c floor and live fuzzy game legs: In the estate's own preregistered soundness test, even the best fuzzy cell (game-line last-known at 0-300s ordinary) posted 1.98c p95 error (1.79c at 60s) against a 0.5c bar, with 22.7% of legs exceeding the entire 1.0c net floor. Zero systematic bias (<= 0.24c) does NOT save a maker in a winner-take-all RFQ auction: competing makers and informed requesters select the 1.5c-2.0c wrong tail, turning expected fill EV negative.

### Component-by-Component Verdicts, Astra Alignment, Replacements & Settling Measurements

Decision: 1.0c after-fee floor (caps unchanged)
Verdict & Astra Alignment: ACCEPT CONDITIONALLY AS FILL-DISCOVERY TEST (AGREE WITH ASTRA: logical as test, not established profitable). Condition: fix the 0.07 -> 0.035 fee first.
Named Replacement (Where Rejected/Amended): Pair with a hard adverse-selection circuit breaker: auto-halt if mean 5-min or T-0 leg-implied markout on >= 15 fills falls below -0.5c.
Settling Measurement: Over 48h clean exact-only quoting: landed quotes/day, fills/day, executed-while-resting rate, and T-0 Net Closing Markout (target mean >= +0.75c net of 0.035 fee).

Decision: Split fuzzy policy (fuzzy game legs live; exact-only prop legs)
Verdict & Astra Alignment: REJECT LIVE FUZZY GAME LEGS (AGREE WITH ASTRA; DO NOT AVERAGE WITH LUC'S SPLIT). Exact-only prop legs are the one part of the split that survives (prop news-window tails 11-16c make any prop approximation live-unacceptable; the 22.7% > 1.0c game-leg tail is already fatal at a 1.0c floor).
Named Replacement (Where Rejected/Amended): Exact-only live anchors on BOTH game legs and prop legs (Pinnacle on BestBook already boosts exact game-line coverage). Fuzzy classes stay shadow-journaled until a class earns live eligibility at a widened buffer (>= 2.5c after fees), never 1.0c.
Settling Measurement: (1) 48h clean exact-only quote/fill velocity; (2) >= 50 shadow-executable fuzzy game-leg quotes graded vs. T-0 Pinnacle/BestBook close proving p95 error <= 0.5c OR positive adverse-selection-adjusted markout at the widened buffer.

Decision: FV-first pricing (market coverage demoted from gate to witness)
Verdict & Astra Alignment: REJECT UNANCHORED MODEL-IMPLIED LIVE (TIGHTER DISAGREEMENT WITH ASTRA, who gave a conditional logical direction). The model-implied class's 12-15c median disagreement with the market is fatal pick-off exposure in RFQs.
Named Replacement (Where Rejected/Amended): Market-anchored and clamped FV: Allow lowering book-count gates (e.g., >= 1 exact sharp/BestBook anchor on game lines; >= 2 books on props), but require an exact live market anchor (<= 600s true age) on every live leg PLUS a hard per-leg clamp on |p_fv - p_market|.
Settling Measurement: (Per the ruling's table, the FV-vs-market clamp and markout measurement govern; see Registry Filing Note: live policy locked through Jan 17 includes <= 3.0c FV-vs-market per-leg clamp.)

Decision: ParlayAPI fallback behind BestBook
Verdict & Astra Alignment: ACCEPT WITH CONDITIONS (AGREE WITH ASTRA).
Named Replacement (Where Rejected/Amended): Enforce true upstream quote observation timestamp (never assembly/poll time), exact-match only, <= 600s age cap, and mandatory anchor_source tag (bestbook, bestbook_pinnacle, parlayapi) on every leg.
Settling Measurement: Overlapping-leg error vs. BestBook (p95 <= 1.0c, median bias within +/- 0.3c) plus stratified post-fill markout by anchor_source.

Decision: ESPN decision-time gate + 500s send-freshness guard
Verdict & Astra Alignment: KEEP BOTH GATES (AGREE WITH ASTRA); REJECT UNREPAIRED PROXY-ROUTED ESPN POLLER.
Named Replacement (Where Rejected/Amended): Replace single proxy-routed ESPN dependency with direct-egress/dual-source game-state check + cached pregame-state allowance for games > T-15m during transient ESPN HTTP drops while failing closed strictly inside T-15m or on unknown/live state.
Settling Measurement: < 1% false-block rate on verified pregame games (> T-15m) over 24h AND 0 live-game quote leaks past tip/kickoff.

## Q3: The Pre-Arm Proof Problem (Future Arms & Current S2 Activation)

Ruling: ALL FOUR candidate proofs PLUS two release/dependency proofs are MANDATORY before any future live arm is called live. For the CURRENT S2 arm (staged, shard transfer of $300 in flight), DO NOT flip straight to full $25 live quoting on transfer completion: gate activation behind FIVE mandatory pre-activation proofs (~4 hours of work, blocking the single activation step).

### Part A: Mandatory Pre-Arm Proof Suite (All Future Live Arms)

1. Proof 1 — Shard-Scoped Balance & Fee-Schedule Proof: Runner queries spendable cash on the exact quoting shard and asserts shard_cash >= aggregate_cap, and logs the verified venue fee coefficient (0.035 combo maker on Kalshi) for every target series.
2. Proof 2 — Live Micro-Stake End-to-End Send Proof ($1-$5 Real Venue Round-Trip): Execute one real minimum-size live quote against the production venue proving venue acceptance (HTTP 201), shard-local collateral reservation matching predicted reserve to the cent, and clean cancel/expiry.
3. Proof 3 — Live Fault-Injection & Recovery-Release Proof: Against the real venue API, verify (a) a terminal 4xx rejection classifies as TERMINAL_REJECT (never SEND_UNCERTAIN), and (b) a synthetic SEND_UNCERTAIN latch runs its actual venue REST lookup, receives HTTP 200 (never 403), accrues absent-proof rounds, and self-clears cleanly.
4. Proof 4 — Multi-Date Traced Gate Proof (day != year + True-Age Provenance): Trace >= 5 real RFQs across >= 2 dates where day != year through every gate, asserting non-zero leg-join yield (>= 80% on covered games) and verifying observed_at != assembled_at end-to-end.
5. Proof 5 (Added for Defect 8) — Reproducible Git-Clean Deploy Proof: Boot assertion confirms running git_sha is clean (dirty == false) and exists on the remote GitHub branch (ahead == 0).
6. Proof 6 (Added for Defect 2) — Live Dependency Coverage Heartbeat: Boot and runtime monitors verify every live dependency (Rust witness binary present, tape freshness <= 60s, non-zero active line count), and maintenance/disk-cleanup scripts protect active binary and state paths.

### Part B: Mandatory Blockers Before CURRENT S2 Activation

Hold S2 live activation until all five clear:
1. Shard-1 cash read verified by the runner itself after the $300 transfer (shard_1_cash >= $300).
2. Live recovery-path HTTP 200 proof & self-clearing latch verification (prove the fixed quotes-list filter returns 200, prove HTTP 400 does not re-latch, and clear the latch via recovery code rather than manual state deletion).
3. Multi-leg traced audit on Dec 29/30 live RFQs (day != year) proving YYMMMDD prop lookups hit live tape, true observation timestamps govern <= 600s, 0.035 fee is active, and exact-only live policy (Q2) is enforced.
4. Single-quote micro-canary (<= $5 cap) until 1 venue-confirmed HTTP 201 send lands on shard 1 and reserved cash matches predicted collateral to the cent; only then restore the $25 per-quote cap.
5. Push the 4 diverged local commits to GitHub so live code matches the remote branch before arming. (Non-blocking note in the ruling: ESPN proxy repair is required before quoting more than 10% of pregame baskets.)

## Q4: Institutional Mechanism Against Cross-Arm Knowledge Loss

Ruling: Prose memos, chat transcripts, and lane memory DO NOT propagate across arms in a multi-agent estate. Three machine-enforced layers replace them:

1. Layer 1: Single Shared Venue Execution SDK (beezy_exec/venues/<venue>/) + CI Import Ban.
Move every venue invariant into one shared library: kalshi.get_shard_balance(shard_id), kalshi.classify_send_error(resp_or_exc), kalshi.list_open_quotes(scoped_filter), and kalshi.get_fee_rate(series, role, is_combo).
Add a CI AST/import-linter rule that hard-fails any PR under arms/ or runners/ making direct venue HTTP calls or implementing local error classifiers/balance checks outside beezy_exec/venues/.

2. Layer 2: Numbered VENUE-INVARIANTS.yaml + Parameterized Cross-Arm Contract Suite (tests/venue_contracts/) + 48-Hour Sibling Fan-Out Rule.
Every verified venue quirk or defect class receives an immutable ID (KALSHI-INV-001 shard-local cash, KALSHI-INV-002 YYMMMDD ticker grammar, KALSHI-INV-003 filtered quotes-list / no 403, KALSHI-INV-004 terminal 4xx vs. SEND_UNCERTAIN, KALSHI-INV-005 0.035 combo maker fee) paired with a parameterized regression test executed against every active and staged arm.
Closure rule: No P0/P1 venue-defect ticket (such as Dec 26's sibling kill-recovery 403) may be marked closed until its regression test is added to tests/venue_contracts/ and passes across all sibling arms within 48 hours.

3. Layer 3: Machine-Enforced Pre-Arming Receipt (python -m beezy_exec.pre_arm_check --arm <id>).
Live mode refuses to arm unless a fresh pre-arm receipt JSON (git_sha, shard_balance, recovery_http_200, canary_quote_id, traced_rfq_ids, boss_signoff_or_owner_override) is generated by executing Q3 Proofs 1-6 and committed to git. Owner overrides remain permitted at the receipt level with an explicit --owner-override-reason rather than silently bypassing verification.
Settling Measurement: 0 repeat occurrences of any cataloged VENUE-INV-* defect across any arm over the next 90 days; 100% pass rate of tests/venue_contracts/ across all registered arms in CI.

## Q5: Operating Plan Through Jan 17 & Decision-Grade Jan 20 Read

Ruling: Lock ONE clean exact-only baseline (0.035 fee, 1.0c floor, exact anchors, Q2 clamps) immediately after clearing Q3's 5 blockers, run a mandatory Jan 3 pulse check, and replace the Jan 20 bar with a fill-count-conditioned decision matrix (below) so the read is a decision, not a ceremony.

### Between Dec 29 and Jan 17 (19 Calendar Days Remaining)

1. Dec 29-30: Clear Q3's 5 blockers, land the 0.07 -> 0.035 fee bug fix, arm exact-only live quoting with shadow logging for fuzzy/model-implied classes, and freeze the live policy until the first HTTP 201 quote lands (no mid-window tinkering).
2. Mandatory Telemetry on Every Quote and Fill: Record (a) full funnel (evaluated -> quotable -> sent -> 201_landed -> accepted -> confirmed), (b) executed_while_resting rate, (c) 5-minute post-fill markout, and (d) T-0 Net Closing Markout (p_fair_close_no - p_quoted_no - 0.035_fee using Pinnacle/BestBook closing consensus) stratified by anchor_source and worst_leg_true_age.
3. Jan 3, 2027 (Day 5 Mid-Window Pulse Check — Operational & Toxicity Gate Only):
If landed quotes/day < 10: Audit remaining plumbing/coverage gaps (do not relax anchor quality before fixing plumbing).
If landed quotes/day >= 30 AND F = 0 across 5 clean slates (including NFL Week 18): Stop live quoting early; exact 1.0c-floor NO bids are uncompetitive against faster/tighter makers.
If F >= 15 AND mean 5-minute or T-0 Net Closing Markout < -1.0c: Trigger immediate adverse-selection kill; preserve the $500 pot.

### Binding Jan 20 Decision Matrix (If 100 Fills Is Unreachable)

The original bar (>= 100 fills, >= $250/mo projected net, LB95 > 0) remains the sole authorization to scale capital above $500. On < 100 fills, binary combo settlement variance is too wide to judge P&L alone; T-0 Net Closing Markout governs instead.

- F = 0 (>= 10 clean slates, >= 200 landed quotes): Primary statistic: Acceptance upper bound (< 1.5%) & executed-while-resting rate. Binding Jan 20 decision: HARD KILL / SHELVE S2 through Feb 14, 2027. Reallocate 100% of Kalshi engineering to singles / Novig.
- 1 <= F < 30: Primary statistic: T-0 Net Closing Markout + 5-min pickoff drift + fill-rate capacity projection (ignore raw binary W/L). Binding Jan 20 decision: KILL if mean Net Closing Markout < 0.0c OR projected capacity at $500 pot < $100/mo at +2.0c edge. PASSIVE SIDECAR ONLY (0 hrs/wk eng, no scale) iff mean Net Closing Markout >= +1.0c and clean ops.
- 30 <= F < 100: Primary statistic: Co-primary: T-0 Net Closing Markout (game-day-clustered LB95 > 0, mean >= +0.75c net of 0.035 fee), 5-min drift (<= +0.50pp adverse), and calibration sanity (Z_cal >= -1.5). Binding Jan 20 decision: KILL if mean Net Closing Markout < +0.25c or toxic 5-min drift confirmed. ONE 14-DAY EXTENSION AT $500 POT (NO SCALE) ONLY if Net Closing Markout clears LB95 > 0 (>= +0.75c) AND run-rate projects >= $150/mo net at $500 pot.
- F >= 100: Primary statistic: Original Jan 20 bar (Line B verified net-of-0.035-fee binding per W-P3) + Net Closing Markout sanity check. Binding Jan 20 decision: PASS & ELIGIBLE FOR SCALE PROPOSAL iff projected net >= $250/mo AND LB95 > 0 on Line B. Otherwise KILL / DEMOTE.

## Q6: Contradictions With Prior Neon Rulings

Five concrete contradictions exist between this record and my prior rulings in Beezy.FYI and earlier today:

1. HTTP 400 Marked SEND_UNCERTAIN vs. Nov 26 Concurrency Ruling (Reviewing Concurrency Change for Quoting Engine):
Contradiction: My Nov 26 ruling explicitly specified that definitive 4xx rejections (400, 409, 422) are terminal and must release immediately, reserving pending_reconcile strictly for timeouts, transport drops, and 5xx. S2 latched all sends on a structured HTTP 400.
Disposition: THE CODE CHANGES; MY NOV 26 RULING STANDS VERBATIM (codified as KALSHI-INV-004 in Q4).

2. Dec 26 Live Launch of S2 vs. Nov 29 Shelving Ruling (Sunday NFL Slate Verdict Framework):
Contradiction: My Nov 29 ruling required shelving Kalshi combo RFQs until after the Feb 14, 2027 profit-bar / structural re-entry gates were cleared; F = 0 and structural re-entry gates were not cleared by Dec 3. Luc explicitly tapped S2 live on Dec 26 inside the $500 envelope.
Disposition: MY NOV 29 RULING CHANGES ([REVISION OF 2026-11-29 Sunday NFL Slate Verdict]) to recognize the owner's launch override and govern S2 cleanly through Q5's Jan 3 pulse check and Jan 20 decision matrix.

3. 0.07 (2x) Fee Reservation & Pre-Activation Fix vs. Prior Audit & Earlier Dec 29 W-P3 Freeze Clause:
Contradiction: My earlier codebase audit flagged fee_mult = 1.0 as a 2x overcharge against Kalshi's 0.035 combo maker rate, yet S2 launched with the 2x overcharge intact; meanwhile, my earlier Dec 29 W-P3 ruling barred modifying live S2 code before Jan 17, 2027.
Disposition: BOTH CHANGE ([REVISION OF 2026-12-29 W-P3 Q5]): Because S2 is currently down with 0 fills and already taking a pre-activation restart, fix the verified 0.07 -> 0.035 accounting bug before restarting so the 1.0c floor is not silently distorted into ~1.88c, then re-lock the freeze until Jan 17 with Line B net-of-fee reporting binding on Jan 20.

4. Missing Shard-Balance, Live Send, and Live Recovery Proofs vs. Nov 26 Sibling Safety Rulings (Novig Trading Bot Safety Review, ProphetX Quoter Code Review):
Contradiction: My Nov 26 rulings made live venue balance/open-order hydration, single-order live smoke tests, and live recovery-path verification mandatory pre-arm proofs for sibling arms; S2 launched Dec 26 with none of them.
Disposition: THE PROCESS CHANGES; MY NOV 26 RULINGS STAND and harden into Q3's 5 pre-activation blockers and the pre_arm_check.py gate.

5. Live Fuzzy Game Legs, Unanchored FV-First, and Flat 1.0c Floor vs. Nov 13/26/27 Anchor, Staleness, and Shade Rulings (Beezy's Ladders Tab Redesign, Kalshi RFQ Quoter Gate Audit, Kalshi Parlay RFQ Quoting Optimization):
Contradiction: Prior rulings barred uncorroborated fallback fair values, mandated separating true observation time from assembly time, and warned that a flat 1.0c NO-side shade leaves thin adverse-selection buffer and steep tail markups.
Disposition: THE DEC 29 SPLIT FUZZY & UNANCHORED FV-FIRST POLICIES CHANGE (REJECTED IN Q2); MY NOV 27 1.0c-SHADE WARNING IS NARROWLY RELAXED strictly for this exact-anchor fill-discovery test under Q2/Q5's markout circuit breaker and Jan 3 pulse check.

### Registry Filing Note

File this ruling at beezy-docs/argon-rulings/2026-12-29-ops226-s2-postmortem-NEON-RULING.md and link it on OPS-226 (S2):
Activation state: HOLD STAGED UNTIL Q3 BLOCKERS 1-5 CLEAR (shard-1 balance read >= $300, live HTTP 200 recovery proof + self-clearing latch + 400 classifier check, multi-date day != year traced gate audit with 0.035 fee and exact-only live policy, <= $5 single-quote live send canary, and 4 diverged commits pushed to GitHub).
Live policy locked through Jan 17: Exact-only live anchors (game + prop, BestBook/Pinnacle + ParlayAPI fallback, <= 600s true age), <= 3.0c FV-vs-market per-leg clamp, 0.035 verified combo maker fee, 1.0c after-fee floor, all fuzzy and model-implied classes shadow-journaled only, Jan 3 pulse check, and per the Q5 decision matrix.
