# Argon ruling: Decisions-API expansion (verbatim)

Source: Gemini notebook "Beezy fyi", new chat "Gemini Decisions API Evaluation Packet" — https://gemini.google.com/app/25c64bfe4bbbb804
Run: Nov 13, 2026, 12:13–12:21 AM CST. Packet: ~/workspace/beezy/argon-packets/decisions-api-expansion-2026-11-13.md (attached in full; SEND TEXT sent verbatim; verdicts for all 10 uses plus the sequencing ruling, no truncation).
Transcription note from the session: Argon's response literally contains the token "noul" in several places where a probability expression would be expected (e.g. "noul >= 0.95"); the text below reproduces it exactly as it appeared, verified against the session's exported Google Doc.
Saved verbatim before any summary, per house rule.

---

### Summary Verdict Matrix

| ID | Candidate | Verdict | Mode / Disposition | Key Gate / Precondition |
| D7 | Injury return-timeline scoring | DEFER | Deferred (no shadow yet) | Reopens only after Arm T passes on 386/386 NBC corpus AND official injury-report ingestion lands |
| D10 | Support and Discord triage | KILL | Killed outright | PRE_LAUNCH still true, zero load, no sandboxing design; alignment fixes root cause |
| D11 | Screenshot & bet-slip verification | KILL | Killed outright | No OCR pipeline, no intake surface, no tamper dataset, and no parlay-dispersion consumer |
| D12 | Promo & boost fine-print grading | KILL | Killed outright | /tools Boost EV calculator deleted in PR #249; CLV infra (PR #221) still unprovisioned |
| N1 | Ladder market-identity adjudicator | ADOPT | Standalone | Hourly ambiguity-set batch; deterministic rung/side check + noul >= 0.95; gated on 500-label fixture |
| N2 | Game-event state prose gate | ADOPT | Merge into Build #2 | Runs inside Build #2's single batched call; noul >= 0.75 → witness/off; <= 1.0% false-flag bar |
| N3 | Research-claim evidence auditor | ADOPT | Standalone | Internal packet/brief gate; deterministic numeric check + noul >= 0.90; 100-claim fixture |
| N4 | Surface identity & population auditor | KILL | Killed outright | Static React strings and ia.ts manifests belong in deterministic Jest/TS tests |
| N5 | Post-settlement correction sentinel | ADOPT | Shadow-only | Nightly quarantine flag only; >= 25-correction historical fixture + <= 0.5% live false-quarantine bar |
| N6 | NHL late line-change prose verifier | ADOPT | Merge into Build #2 (shadow-only) | Question pack inside Build #2; shadow-only until SGP 5v5 lines artifact lands; <= 5% false-shuffle bar |

### 1. Adjudication of the Deferred Four (D7, D10, D11, D12)

#### D7 (was Item 7). Injury return-timeline scoring

**Verdict: DEFER**

**Ruling on Arm T Discharge:** Neither the proposed decision-time shadow start nor a passed Arm T grade discharges any part of D7's 60-day calibration precondition. Arm T classifies single-game workload ramp-up at T-60 for the missed>=4 return cohort, whereas D7 predicts multi-week return timelines across a broader injury population from coach pressers and beat summaries that are far more adversarial. Passing Arm T proves only that the PR #243 loader and gemini-decision-1 can extract structured signals from NBC prose in this stack; it provides zero calibration evidence for multi-week return timelines. Do not spin up a separate D7 shadow runner while Builds #1–#4 are unbuilt and official injury-report ingestion remains unbuilt in the backlog.

**Missing Evidence:** (1) A completed, passing Arm T graded run on the full 386/386 NBC corpus; (2) production ingestion of official T-60 injury reports (currently unbuilt in the backlog) so return/active ground truth is verified deterministically rather than inferred from box-score absence; and (3) a 60-day read-only shadow log (scores frozen at decision time, zero consumer in discovery or pricing) plus a historical usage/pricing backtest proving the timeline rubric improves prop pricing or discovery filtering over baseline priors.

**Reopening Trigger:** Arm T passes its pre-registered bar on the 386/386 NBC corpus AND official injury-report ingestion lands in production, at which point D7 reopens strictly as a 60-day read-only shadow test before any pricing or discovery consumer may read it.

#### D10 (was Item 10). Support and Discord triage

**Verdict: KILL**

**Rationale:** Both November 11 triggers remain completely absent: PRE_LAUNCH is still true, subscriber and support volume are zero, and no sandboxing architecture exists to protect alert queues from prompt-injection attacks in untrusted public Discord messages. Moreover, tonight's product-alignment audit confirmed that early user confusion comes from UI surface drift—which is fixed structurally in code rather than by placing a probabilistic classifier in front of an empty inbox. Keeping a trivial post-launch operational route on a permanent deferral list adds backlog noise; re-propose from zero if post-launch support load ever exceeds 15 minutes per day and a strict untrusted-text sandbox is designed.

#### D11 (was Item 11). Screenshot and bet-slip verification (multimodal)

**Verdict: KILL**

**Rationale:** gemini-decision-1 emits zero text tokens and cannot extract odds strings or compute independent-leg payout products. Every single component required to make even the narrowed authenticity/leg-presence version viable—an upstream structured OCR/extraction pipeline, a live slip-intake surface, a labeled corpus of genuine versus doctored slips, and the parlay-dispersion consumer—is unbuilt and absent from the roadmap. Re-propose from scratch only if a structured OCR stage and a validated downstream consumer are built for another primary reason.

#### D12 (was Item 12). Promo and boost fine-print grading

**Verdict: KILL**

**Rationale:** Tonight's deletion of the /tools tab in PR #249 removed the Boost EV calculator that served as D12's only legitimate deterministic consumer; no promo surface exists on any product roadmap, and the CLV measurement infrastructure (PR #221) that outranks new subscriber surfaces remains unprovisioned. If a promo-evaluation tool is ever re-introduced post-launch, re-propose boolean restriction-flag extraction (is_bonus_bet_payout, requires_sgp, opt_in_required) only after the deterministic EV calculator exists.

### 2. Adjudication of the Six New Candidates (N1–N6)

#### N1. Ladder raw-payload market-identity adjudicator

**Verdict: ADOPT (standalone)**

**Doctrine & Risk Assessment:** Exact deterministic matches never touch the API; only the parser's ambiguity set (the quarantined rows that would otherwise sink into EVSweep/nfl_props/raw/{day}/) enters an hourly batch, and any doubt quarantines the row rather than inventing a mapping or touching a price. However, because gemini-decision-1 cannot perform numeric parsing reliably, trusting a noul alone on milestone versus alt-line strings ("50+ Yds" vs. "Over 49.5 Yds") risks silent rung or side corruption.

**Tightened Threshold & Gate:** Deterministic Python must independently parse and match the numeric line/rung/side (Over/Under/Yes/No) before the Decisions call; any row lacking an exact numeric rung match stays quarantined regardless of noul. Raise the acceptance bar from noul >= 0.90 to noul >= 0.95, require exact agreement between the choice stat and the parser's candidate stat, and quarantine any scope-sensitive market where choice is unknown or P(unknown) > 0.10.

**Kill Criterion (Measurable — Confirmed):** Evaluate on a hand-labeled fixture of >= 500 historical ambiguous ladder labels across books before allowing any live quarantined row into the live sink. Kill if false canonicalization exceeds 0.5%, if scope disagreement with hand labels exceeds 1.0%, or if the quarantine rate drops by less than 30% versus parser-only.

#### N2. Game-event state prose gate

**Verdict: ADOPT (as a merge into Build #2, PlayerAvailabilityClassifier in ev/decisions_availability.py)**

**Doctrine & Risk Assessment:** Running N2 as a separate standalone job call would violate the standing rule of one batched Decisions call per job run. N2 consumes the exact same RotoWire/ESPN wires over the exact same active slate in the exact same time window as Build #2, so folding N2 into Build #2's single batched forward pass costs zero incremental API calls and closes a time-window trap in existing pre-game availability checks.

**Tightened Threshold & Gate:** Require deterministic slate/team matching first (never a model relevance call). Tighten the fail-closed trigger from 0.70 to noul >= 0.75 (or P(no_change) < 0.30 with a concrete disruption class in {postponed, suspended, venue_change, format_change, completed_early}), moving the game to witness/off for the executor and flagging the board event-unconfirmed until the deterministic schedule feed confirms or contradicts.

**Kill Criterion (Tightened for Measurability):** The proposed 45-day live shadow alone is unmeasurable on these events. Gate N2 on a two-part test: (1) an offline fixture of >= 50 historical/seeded game-disruption items (weather postponements, venue issues, relocations, shortened games) paired with 200 normal game-day blurbs, requiring 100% recall on postponements/suspensions and <= 1.0% false material-change rate; plus (2) a live shadow requiring false material-change flags <= 1.0% of slate games (tightened from 2%) and positive median lead time (> 0 min) over the structured schedule feed across n >= 5 realized schedule-change events.

#### N3. Research-claim evidence auditor (internal)

**Verdict: ADOPT (standalone)**

**Doctrine & Risk Assessment:** Directly closes a documented operational failure mode—delegated summaries and AI-generated packets have already made critical attribution and scope errors that were caught only by human audit. Because gemini-decision-1 emits zero text tokens and cannot verify exact numeric tables by arithmetic, N3 must pair deterministic literal-number checks (for structured counts/metrics where manifests exist) with gemini-decision-1 entailment, quote-fidelity, and scope checks (for unstructured prose).

**Tightened Threshold & Gate:** Block any packet or build brief where a load-bearing claim scores noul < 0.90 supported, P(contradicted) > 0.05, or P(wrong_scope) + P(stale) >= 0.25. Any blocked packet requires human rewrite and re-verification before resubmission; do not let gemini-decision-1 auto-repair claims or rewrite text it has flagged.

**Kill Criterion (Measurable — Confirmed):** Evaluate offline on a seeded fixture of 100 claims containing all four failure classes (unsupported, contradicted, stale, wrong_scope). Kill if recall on contradicted claims is < 100%, overall planted-flaw recall is < 90%, or the false-block rate on clean claims exceeds 5%.

#### N4. Surface identity and population-claim auditor

**Verdict: KILL**

**Rationale:** Violates the standing doctrine that deterministic code owns deterministic artifacts. Every defect cited from tonight's alignment audit (F1–F7: Top Signals linking to Graded History, contradictory "Official play" + "SHADOW - CALIBRATING" badges on the same row, missing dispersion fields on served rows, missing Daily Picks filter) is a static href route, a conditional React render, or a manifest-type mismatch between beezy-vip/components and beezy-vip/lib/ia.ts. Pin those invariants in deterministic Jest/TypeScript tests (beezy-vip/tests/) against ia.ts and the population manifest types with zero false positives and zero API calls.

#### N5. Post-settlement correction sentinel

**Verdict: ADOPT (shadow-only)**

**Doctrine & Risk Assessment:** Deterministic game/player matching runs first, and a positive flag only quarantines a settled row for human review—it never recomputes or republishes graded outcomes, CLV, or results. This protects Graded History, Results, and the CLV record against silent postgame stat reversals.

**Tightened Threshold & Gate:** Quarantine for review when noul >= 0.80 or P(no_correction) < 0.25 on a matched postgame item. Reinstate automatically under the original graded result if no correction materializes within 48 hours of the game's credited boxscore; route to a human for any persisted correction.

**Kill Criterion (Tightened for Measurability):** Because live stat corrections have a low base rate, a 60-day live shadow alone creates an underpowered reliability test. Require both: (1) a historical reconstruction fixture of >= 25 documented league stat corrections / scoring reversals, killing N5 if recall is < 90% or if it fails to flag prose-announced corrections ahead of delayed boxscore updates; and (2) a 60-day live shadow, killing N5 if false quarantines exceed 0.5% of settled rows (tightened from 1.0%) or if it misses any realized correction during the shadow window.

#### N6. NHL late line-change prose verifier (for SGP line mates)

**Verdict: ADOPT (as a merge into Build #2, PlayerAvailabilityClassifier in ev/decisions_availability.py, shadow-only until the SGP 5v5 lines artifact lands)**

**Doctrine & Risk Assessment:** Merging N6 as a team/trio question pack inside Build #2's single pre-game batched call costs zero additional Decisions calls. It fails closed by suspending line-mate eligibility (line_shuffle or promotion_demotion >= 0.80, or trio noul < 0.80) rather than inventing lines from prose, and isolates pp_only_change so power-play changes never suppress 5v5 line-mate eligibility.

**Tightened Threshold & Gate:** Keep strictly shadow-only until the in-flight SGP 5v5 lines artifact lands. Before enabling live combo suspension, require passing a pre-launch fixture of >= 100 historical NHL morning-skate blurbs (with explicit pp_only_change items and >= 25 5v5 line shuffles) with 0% leakage of pp_only_change into 5v5 suspension.

**Kill Criterion (Tightened):** Score shadow flags against realized NHL shift charts across >= 100 team-games. Kill if prose flags do not improve 5v5 line-mate accuracy over the trailing-10-game artifact alone by >= 2% relative (tightened from "any lift"), if prose flags trigger false 5v5 suspensions on more than 5% of team-games, or if pp_only_change leaks into even-strength suspension even once.

### 3. Sequencing Ruling (PR #242/#243 & Builds #1–#4)

**(a) Queue Order:** Nothing in this packet jumps ahead of Build #1 (SettlementRulesAuditor) or Build #2 (PlayerAvailabilityClassifier). Build #1 remains #1 because cross-venue settlement divergence directly threatens CLV measurement integrity by mislabeling winning/losing bets at scale. N2 and N6 enter at Build #2's slot for free because they merge directly into Build #2's single batched call. N3 (internal offline packet auditor) is a developer CLI/review tool rather than a scheduled production job and can be built in parallel immediately after PR #243 merges without contending for production runner slots. N1 (ladder identity adjudicator, gated on the 500-label fixture and pending ladders-tab consult) and N5 (nightly post-settlement correction sentinel) sit behind Build #3 (PublicationComplianceGate) alongside or after Build #4.

**(b) PR #242/#243 Hard Prerequisite:** Merging PR #242 and PR #243 is a hard prerequisite for all adopted route code. Do not replicate the November 11 sentinel's bespoke request construction to bypass PR #243; proliferating one-off HTTP envelopes creates duplicate timeout/retry/token-logging code that must immediately be rewritten once PR #243 lands. However, the distinction between API-calling route code and non-API prep work is 100% real and mandatory: design specs, question schemas, deterministic join/ambiguity filters, and all hand-labeled validation fixtures (the 500-label N1 fixture, 50+200 N2 fixture, 100-claim N3 fixture, 25-correction N5 reconstruction set, and 100-blurb N6 fixture) should be built immediately while PR #242/#243 finish merge review.

**(c) Shadow Start Condition:** Split shadow execution into two clocks so no time is wasted while keeping client code clean:

1. **Deterministic Input & Ground-Truth Capture (Starts NOW, before PR #243 merges):** Begin logging decision-time inputs paired with realized ground truth immediately in deterministic Python—specifically (settled ledger row, postgame ESPN/RotoWire item timestamp, first-final vs. +24h/+48h boxscore diff) for N5, and (T-60 morning-skate NHL blurbs, realized night-of shift-chart 5v5 trios) for N6.

2. **Live gemini-decision-1 Shadow Scoring (Starts ONLY after PR #242/#243 merges):** Live shadow classification calls wait for PR #242/#243 to merge so all shadow telemetry runs on the canonical, token-audited client; the already-banked decision-time inputs from step 1 can then be replayed through the merged client on Day 1 without hindsight leakage.
