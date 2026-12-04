# Argon ruling: four DEC gate-design questions (verbatim)

Source: Gemini notebook "Beezy fyi", new chat — https://gemini.google.com/app/8d917e86c90dc532
Run: Nov 13, 2026, 4:23–4:28 PM CST (harness-measured); question sent 4:24 PM CST. Packet: ~/workspace/beezy/argon-packets/dec-gate-design-2026-11-13.md, with decisions-builds-2026-11-13.md attached. Export to Docs: https://docs.google.com/document/d/15jhyCIpazzLZv5YOKwoN3K2MC0W8XSVYimVNbONIWAM/edit?tab=t.0
Registry ID: RUL-20261113-dec-gate-design.
Saved verbatim before any summary, per house rule.

---

All four routes remain in shadow or alert-only mode, unprovisioned, and unmerged regardless of these rulings.

Q1: DEC-03 Claims Auditor (PR #278)

Ruling: Option (c) in strict sequence: fund and ship evidence-chain packaging first (mandatory), and permit a bounded threshold adjustment only if residual paraphrase conservatism remains on the re-eval.

Why Option (a) alone is rejected: Dropping the supported bar while the model only sees one cited report would force the gate to rubber-stamp multi-artifact summary claims whose underlying evidence is absent from the context window. The 44% clean false-block rate at the designed 1 claim/call operating point stems from asking "fully supports exactly as stated" when a summary claim synthesizes numbers or caveats across multiple artifacts beyond the primary cited report.

Step 1 (Mandatory Input Construction: Evidence-Chain Packaging):

Have the deterministic pre-processor resolve and attach every artifact pointer explicitly cited or referenced by the claim (bounded inside the 262k context budget), failing closed (MISSING_ARTIFACT) if a cited path or identifier does not exist.

Align the entailment prompt from verbatim string identity ("fully supports exactly as stated") to factual entailment with zero unsupported claims and zero omitted load-bearing caveats, while keeping deterministic literal-number checks first.

Step 2 (Conditional Threshold Rule):

Hold the ruled bars (supported >= 0.90, P(contradicted) <= 0.05, P(wrong_scope) + P(stale) < 0.25) for the initial re-eval after evidence-chain packaging lands.

Only if the Step 1 re-eval still exceeds the clean false-block bar due to benign paraphrase strictness, permit one pre-registered adjustment lowering the supported floor from 0.90 to 0.80 (never below 0.80) while tightening the contradiction ceiling to P(contradicted) <= 0.03 and holding P(wrong_scope) + P(stale) < 0.25 unchanged.

Re-Eval Bar to Clear the Gate (on the 100-claim fixture at 1 claim/call):

Contradicted recall: 100% (zero missed contradictions).

Overall planted-flaw recall: >= 90%, including 100% recall on multi-artifact synthesis flaws where a secondary artifact contradicts or narrows the summary claim.

Clean false-block rate: <= 5% overall (<= 5/100) and <= 5% on the multi-artifact clean subset.

Q2: DEC-06 Settlement Sentinel (PR #275)

Ruling: Option (b): standardize the fuller official-correction announcement framing as the canonical deterministic input template and re-eval against the unchanged 0.90 recall bar; leave the 0.80 and 0.25 quarantine prongs locked.

Why Option (c) is rejected now: Missing the 0.90 bar at 0.88 (22/25 vs. 23/25 required) is a single-item discreteness gap on a 25-item fixture, with 0/12 (0.0%) false quarantines on controls. Lowering the 0.80 prong to 0.72 after inspecting the three misses (0.73 to 0.79) would be post-hoc threshold fitting on a negative sample (n = 12) that is far too small to bound false quarantines on noisy daily postgame recaps. By contrast, fuller official-correction framing is an upstream input-normalization lever that already lifted recall from 0.76 to 0.88 on the same items with zero control false positives.

Canonical Input Standard:

Lock the fuller official-correction framing template in ev/decisions_correction_sentinel.py (pairing the matched settled ledger/boxscore stat line with full official correction context and explicit stat-delta fields) and pin it with unit tests.

Keep the quarantine rule unchanged at P(correction) >= 0.80 or P(no_correction) < 0.25, shadow-only, with 48h auto-reinstate and zero outcome recomputation.

Re-Eval Bar to Clear the Gate:

Fixture re-eval (with canonical framing locked): Correction recall >= 0.90 (>= 23/25) across the 25 documented corrections and 0/12 (0.0%) false quarantines on the control items.

Live shadow bar (before any non-shadow workflow reads the quarantine queue): <= 0.5% false-quarantine rate across a 60-day live shadow (or >= 500 settled postgame items) with zero missed realized corrections.

Evidence Required If the 0.80 Prong Is Ever Revisited:

Do not move 0.80 without first scoring the route on the full 500-item normal postgame recap negative fixture (or >= 500 live shadow settled items) required by the expansion ruling. Any lower threshold (such as 0.75) is justified only if it achieves >= 23/25 (>= 90%) correction recall while holding false quarantines to <= 0.5% (<= 2/500, 95% upper confidence bound <= 1.2%) on that negative corpus.

Q3: DEC-02 Line-Change Pack (PR #274)

Ruling: Rule a conditional class-prong exemption rather than the exact-PP-forwards set exemption, and keep N6 in forced shadow in every mode.

Why the exact-PP-forwards set exemption is replaced:

gemini-decision-1 emits zero text tokens, so it cannot return the list of changed PP forwards unless a deterministic parser extracts them from prose first.

Even with deterministic extraction, a player demoted off PP1 leaves a 5v5 trio sharing only 2 of the 3 new PP1 forwards, which fails exact 3-player set equality while still leaking through the trio_intact noul prong.

In the live eval, the class prong already identified pp_only accurately (0.83 to 0.99) across all items while all 3 leaks occurred solely because the trio_intact noul prong still fired on PP-overlapping trios.

Ruled Gating Refinement (in ev/decisions_availability.py):

Exempt a trio from the trio_intact < 0.80 suspension trigger if and only if P(pp_only_change) >= 0.80 AND P(line_shuffle) < 0.20 AND P(promotion_demotion) < 0.20.

Whenever P(pp_only_change) < 0.80 or max(P(line_shuffle), P(promotion_demotion)) >= 0.20 (including any compound blurb reporting both a PP adjustment and a 5v5 line change), the trio_intact < 0.80 prong remains fully active and fails closed.

Re-Eval Bar to Clear the Gate (Forced Shadow Remains On Until SGP 5v5 Lines Artifact Lands):

pp_only leakage into 5v5 suspension: 0/59 (0.0%) (strictly zero leaks).

Promotion / 5v5 shuffle recall: 1.0 (100%) (no regression from the current 1.0 eval).

Clean false-suspension rate: <= 5.0% (currently 0.0%).

Compound-blurb safety check: 100% of mixed PP + 5v5 change test items retain active trio_intact evaluation (zero false exemptions).

Q4: DEC-05 Ladder Identity Adjudicator (PR #277)

Ruling: Option (a) with a mandatory diagnostic fallback: add a deterministic, causal Snapshot-History Block to the route input and re-run the acceptance gate while keeping live canonicalization OFF (applied=False always); if the temporal re-run still fails any acceptance bar, freeze DEC-05 permanently as a diagnostic/quarantine-triage tool (applied=False) rather than retiring the scope prongs.

Why retiring the scope prongs ((b)) cannot unlock live canonicalization:

Removing the scope gate while turning on applied=True would allow 1H, 1Q, or ambiguous one-sided rungs to be written into full_game player ladders, violating the standing rule that no Decisions output may alter live prices or canonical mappings without a deterministic gate. Meanwhile, keeping applied=False already preserves the 99.5% (657/660) stat-identification signal for quarantine diagnostics today.

Required Contents of the Deterministic Snapshot-History Block (Strictly Causal, scrape_ts <= eval_ts):

Lookback Window & Coverage: Total persisted scrapes observed (snapshot_count, e.g., 1..24), first_seen_ts, last_seen_ts, and elapsed_span_minutes for the (book, event_id, market_key, player_id, rung) tuple.

One-Sidedness Trajectory: Counts and share of snapshots that were over_only, under_only, yes_only, or two_sided (one_sided_snapshot_ratio, ever_two_sided: bool), plus whether the opposite side ever appeared at any rung for the same (book, event_id, player_id, raw_market_name).

Rung Ladder & Period-Token History: distinct_rungs_observed, min_rung, max_rung, price_move_count, and whether any earlier scrape of the same market_id or fixture_id carried a period/segment token (1Q, 1H, 2H, 3Q, 4Q, drive, inning, period).

Same-Timestamp Sibling Collisions: Deterministic booleans indicating whether other books at eval_ts list matching rungs for (event_id, player_id, matched_stat) as full_game vs. period-scoped, and whether the same book simultaneously exposes a distinct full_game market ID for that player and stat.

Deterministic Short-Circuit: Any row with snapshot_count < 3 and no sibling collision stays in deterministic quarantine (INSUFFICIENT_TEMPORAL_HISTORY) without entering the Decisions batch.

Re-Eval Bars to Clear the Gate (on the 660-label fixture before applied=True can be considered):

False canonicalization rate (among accepted rows): <= 0.5%.

Scope disagreement rate vs. labels (among accepted rows): <= 1.0%.

Stat identification agreement: >= 99.0% (holding the current 657/660 = 99.5% baseline).

Quarantine reduction vs. parser-only baseline: >= 30.0% (>= 198/660 accepted, ensuring non-vacuous error denominators).

Per-row acceptance thresholds (unchanged): stat_confidence >= 0.95, scope_confidence >= 0.95, P(scope_unknown) <= 0.10, and exact agreement between the Decisions stat choice and the deterministic parser's candidate stat.
