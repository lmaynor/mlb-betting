# Verification of Argon's audit answers — Nov 18, 2026

Answers verified: `RUL-20261118-argon-audit-answers-verbatim.md` (Bites D, E, I). Checks run by Iggy against the repo and the archive on Nov 18, 2026.

## Fix 4 (waterfall queue rule) — his conditional is TRIGGERED; the tightening is real

Argon said: if `ev/novig/waterfall.py` admits ties (rejects only `p_bid < p_novig_bid`), the equality case sits at the back of the queue and the guard needs to become `<=`.

Checked `~/workspace/mlb-betting-res12/ev/novig/waterfall.py` (the RES-12 branch copy, merged via PR #342): line 210-211 reads `# Queue position Q = 0 rule: only emit if P_bid >= P_novig_bid` / `if p_bid_candidate >= p_novig_bid:` — the code DOES admit the equality case, emitting a maker quote whose bid exactly matches the book's bid (back of the FIFO queue, not Q=0). His diagnosis is correct against the built code. The fix, if Luc approves it: change that emission guard from `>=` to `>` so a tie falls through to MAKER_BEHIND_BOOK_BID. Caveats: his diff is schematic, not literal (the built function's parameters, mode names, and reason_code field differ from his sketch; the candidate bid is also capped at `p_novig_bid + 0.010` at line 161). The substance — one comparison operator — is exactly as he described. NOT applied; fixes land only on Luc's direction.

## Finding 1.4, the 44.5c / 37.1% figures — his rebuttal VERIFIED; the audit's framing is corrected

Argon claimed the figures came from the Nov 12 Novig market-making consult, not the Kalshi seat. Checked our own packet `~/workspace/beezy/argon-packets/novig-market-making-consult-2026-11-12.md`, lines 34 and 36: "Novig was the largest best-price source (527 of 1,653 gated bets; next FanDuel 316) and best on at least one side of 37.1% of all matched props" and "median yes spread 0.445 in November cross-snapshot data" — both about Novig. His sourcing checks out.

Correction to our audit: Finding 1.4 framed 44.5c as "a Kalshi number migrated venues." The figure exists in our records attached to BOTH instruments: Luc's RES-12 packet used a 44.5c median spread for the killed Kalshi resting seat (NOV-04), and the Nov 12 packet used 0.445 as Novig's median yes spread. The sustainable finding is the one Argon admitted: an unlabeled cross-packet carry into RES-12, where the only 44.5c in that packet's evidence was the Kalshi one. His 0.5c tick attribution (an Oct 12 review) was not verified in this pass.

## Checked, consistent

- Bite E headline values match the audit's verified record: trained fits 0.37 / 0.34 / 0.175; saves 0.35 in the live trained table and +0.75 as the study fit. His admission (the 0.10/0.12/0.12 triplet was invented in-turn; the 0.15 saves figure mixed the empirical board prior into a trained spec) is consistent with everything the audit found.
- Question 1: his 67% pooled move rate and +1.62% moved-quote figure match our coded acceptance run. His "309 deduplicated" and "281 post-regime fills" figures were not in the audit's evidence and are unverified.
- Question 7: the withdrawn exhibits stay withdrawn. His corrected SOG pair (0.6815 vs 0.6823) differs slightly from our record (0.6806 vs 0.6823) on the first figure; not material to the withdrawal.

## Not verified in this pass (Argon-asserted, treat accordingly)

- The +12.5c origin story (Nov 11 consult; his corrected split of +9.0c resting / +12.5c SGP lay-at-market).
- Bite E's t-statistics, sample sizes, empirical-engine fits (0.03/0.06/0.03), and the Appendix B settlement table.
- Question 2's five maker-study evidence bars (15% opportunity rate, 70% queue retention, +1.50c markout, etc.): these are his proposed bars, labeled as such by their framing; they are proposals, not measurements.

## Still unanswered (as of Nov 18, 2026)

Finding 1.1 + Fix 1 + Question 4 (the drag's exact code prescription and whether the dual bar / venue split / age caps survive — Argon admitted the drag was invented and withdrew it in Question 1, but Fix 1 itself is unanswered); Finding 1.2 + Question 5; Finding 1.3 + Question 6; Finding 1.6 + Question 10; Finding 1.7 + Question 11; Finding 1.8 + Fix 2 + Fix 3 + Question 8.

---

## Part 2 verification addendum — Nov 18, 2026, ~11:35 CT

The six remaining sections were answered in a fresh notebook chat ("Autopilot CLV Ruling and Fix") after generations in the original chat kept timing out. Verbatim appended to the answers file (Answers 4–9 there). Checks run against our own records:

1. **Fix 1 (the drag) — prescription verified against the code facts.** The audit established `ev/autopilot/config.py:89` carries `fill_cost_drag = 0.0037` and `ev/autopilot/closes.py` subtracts it from all three net CLV forms. Argon's answer: remove it, set zero, never replace with another estimate; the dual bar, venue split, and age caps from the same Nov 15 ruling are all withdrawn (derived from the invented populations). His proving test's core assertions (drag == 0.0; net == gross on all three forms) genuinely prove the change; its population and CLV-range assertions test the backtest data rather than the code. Consequence he states explicitly and we concur: Dec 1 AUT-01 scoring under the Nov 15 figures is invalid; scoring must run on the restated definition (417 signals, gross CLV, net == gross). Applying the code change is a methods correction awaiting Luc's direction.

2. **Fix 2 (proxy correlation) — no code change; value confirmed, basis honestly thin.** The code carries rho_true 0.22 (`nba_reb_ast_10_10`) and 0.18 (`nba_dd_proxy`), verified during the RES-12 build. Argon confirms +0.22 as the true value, withdraws Response 4's inversion, and labels 0.22 as his estimate, not a measurement. That satisfies the labeling discipline; the number remains an estimate until a measured rebounds-assists correlation is banked from player-game data.

3. **Fix 3 (production gap) — 8.0 stands; evidence is precedence, not data.** The code already gates at 8.0 (`ev/capability_mask.py:205`, verified at build). His basis is that the compiled spec is the governing document and the tightening direction suits a fat-tail gate; he flags the weakness himself and offers to reverse if evidence for 6.0 exists. Neither 6.0 nor 8.0 was ever data-derived in the record. Resolution accepted with that caveat; zero code churn.

4. **Question 6 glide path — withdrawals complete; his new line items NOT adopted.** The delete order for the NFL executor and the 50.6% hurdle figure are formally withdrawn, and his restated arithmetic reconciles on its own inputs ($125.80 − $35 − $15 = $75.80). But the −$15/mo maker-study line is a new figure produced by rescaling, and it conflicts with our own OPS-15 measurement (the maker study is the stack's largest single cost, ~$66–68/mo list, ending Nov 28); his −$35/mo "immediate savings" bucket is likewise unitemized. Our OPS-13/14/15 numbers remain the record for the real steady state (~$83–85/mo lowest honest). Do not cite his glide-path line items.

5. **Question 10 (RES-06 bars) — reconciled by staging.** Bake-off on the 7-date panel is the selection gate; Bar 1's 35 dates is the production admissibility gate; the LOO threshold is unified at 250 skewed units across ≥15 dates (300 withdrawn). Coherent, changes no standing code (the bars never reached it, verified during packet construction). The post-Nov 24 RES-06 re-run should use the unified bars if it uses his bars.

6. **Question 11 (Prelec/power) — restated as asked.** Two distinct candidates with separate gates plus a head-to-head; Constantinou citation corrected. Consistent with the verified production fact: the power form is the shipped de-vig; no Prelec implementation exists.

7. **Question 5 (Arm T process) — a forward commitment, recorded.** Fit-set identity, then coefficients, then computed (not inferred) prediction identity, then metrics recomputed on the canonical frame, with fail-open gate encoding. Same class as the Q1 labeling discipline and Q13 revision marking: commitments to hold him to in future packets.

8. **Finding 1.8 resolutions.** Ladders default resolved to the Structure ruling's verified-dislocation default, which matches what actually shipped. The PRD-04 6.5% vs <3% pair is resolved as two gates (sharp-weight gate vs fallback trigger); he flags this as his coherent reading and invites correction if a single threshold was intended. The weight-gate half matches our live consensus doctrine (sharp weight at hold ≤6.5%).

**Consult status: COMPLETE.** Every finding (1.1–1.8), every fix (1–4), and every question (1–13) has an answer on record. Two code changes await Luc's direction: Fix 1 (zero the drag in the AUT-01 evaluator before Dec 1 scoring) and Fix 4 (the waterfall tie-case tightening in `ev/novig/waterfall.py`, verified in Part 1 of this memo). Fixes 2 and 3 require no code change.

**Outcome (Nov 18, 2026, ~12:21 CT):** Luc directed "Apply both code fixes now" via agy. Both fixes are built and packaged as PR #343 (branch `fix/argon-audit-fixes-2026-11-18` off main f7a6028), OPEN and unmerged, merge is Luc's call. Fix 1: `fill_cost_drag` zeroed with the restated-ruling comment in `ev/autopilot/config.py`; the subtraction removed from all three net CLV forms in `ev/autopilot/closes.py` (net == gross; no functions or fields renamed); the one existing test that asserted the old −0.37 net was updated to the restated behavior, and a new proving test asserts drag == 0.0 and net == gross on all three forms. Fix 4: the waterfall emission guard changed from `>=` to strict `>` with the corrected queue comment; a new test covers the tie (MAKER_BEHIND_BOOK_BID) and one-tick-above cases. Coordinator's own run on the final tree: 223 passed, 0 failed across the autopilot, waterfall, SGP, tail/combo, Kalshi RFQ, capability-mask, and lambda-crossing suites; remote branch verified byte-identical to the tested tree. One stale docstring line remains by design in `ev/autopilot/evaluate.py` (still describes the net forms as "drag-subtracted"; fenced out of this fix, cleanup whenever that file is next touched).
