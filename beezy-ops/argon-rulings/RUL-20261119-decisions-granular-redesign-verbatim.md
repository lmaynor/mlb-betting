# RUL-20261119 — Granular atomic redesign of the Decisions API (Jev) question sets — VERBATIM

- Reviewer: Neon, High thinking (Gemini web UI, "Beezy.FYI" notebook)
- Chat: "# Packet for Neon — Granular atomic redesign of the Decisions API (Jev) question sets" — https://gemini.google.com/app/e5d4332313e24327
- Packet: ~/workspace/beezy/argon-packets/decisions-granular-redesign-2026-11-19.md
- Persistence: verified by direct-URL reload and by the chat's presence at the top of the notebook's "Past chats in this notebook" list; it does not appear in the general Recents sidebar (the known notebook-listing quirk).
- Delivery: the packet was sent as ONE message, exactly as written. One rendering problem was found in the main answer: the math in Q4(c) rendered garbled/truncated. ONE follow-up was sent asking for a plain-text restatement of only those affected cells; that follow-up answer is appended after the main answer below, clearly marked.
- Origin: Luc shared Nathan Flurry's X post (Nov 19, 2026) — "Jev does not reason — by design": ask tiny single-fact yes/no questions, each returning its own probability, and draw the conclusion in your own deterministic ordered logic.

## Iggy's verification flags (added on save; not part of the answer)

1. Labeling discipline held throughout: every number is traced to the packet by section, labeled "[Argon estimate — basis: ...]", or labeled "[Unverified — not in packet]".
2. ARITHMETIC FLAG: the answer's headline totals do not match its own per-build counts. It states "Total across all builds: 25 → 74 atoms" and gives the sum "11+1+9+6+7+11+3+5+10+7+8+7 = 74". That sum is 85, not 74 (the per-build new counts are DEC-01 11, Goalie 1, Status 9, N2 6, N6 7, DEC-03 Stage 1 11, Stage 2 3, DEC-04 Explanation 5, Social 10, Weather 7, DEC-05 8, DEC-06 7). The per-build designs, thresholds, and rules are unaffected; only the headline totals are wrong.
3. No prior ruling is silently revised: all eight revisions are declared in the answer's own Supersedes Block (S1–S8), including one revision of RUL-20261113-dec-gate-design Q3 (the N6 pp_only exemption ceiling, S5).
4. Items the answer itself labels [Unverified — not in packet]: the DEC-04 explanation 5-factor cap and deterministic rejection above it; the DEC-04 weather 3-degree magnitude bar; whether question text is billed as input tokens (Q5(c)).
5. The Q2(b) judgment approves the divergence-monitor corroborating-flag consumer with two conditions (binary at the point of consumption; gated on the Q4(b) per-atom calibration check). The pricing fence is reaffirmed throughout: no atom probability may be wired into pricing, staking, or quote construction.

---

# Supersedes Block

| # | Rule / Threshold | Old Value (packet) | New Value (this design) | Basis |
|---|---|---|---|---|
| S1 | DEC-03 supported threshold | P(supported) < 0.90 → block [packet: §3, DEC-03] | **Delete the supported prong entirely.** Do not threshold P(supported) at any value. | Supported is a bundled entailment conclusion (§3, DEC-03; §4 item 1). It is the prong that produces the 44% clean false-block rate [packet: §4 item 1]. The failure-class atoms in Q1 replace it. |
| S2 | DEC-03 wrong_scope + stale sum | P(wrong_scope) + P(stale) ≥ 0.25 → block [packet: §3, DEC-03] | **Delete the summed prong.** Each atom is thresholded separately (see Q1, DEC-03, R3–R4). | Summing two independent probabilities is not a probability of anything. It double-counts the same evidence and is a second bundled-prong failure mode. |
| S3 | DEC-03 Stage 2 confirm threshold | Block iff P_confirm(direct_conflict) > 0.20 [packet: §3, DEC-03] | **Raise to > 0.50, and require a named span.** Block iff P_confirm > 0.50 AND the Stage 2 slice names the same contradicting span as Stage 1. | At 0.20, Stage 2 re-asks the same bundled question at a lower bar and cannot rescue the 44% false-block rate [packet: §4 item 1]. The 0.50 bar plus span agreement is the minimum that makes Stage 2 a confirmation rather than a second roll of the same dice. |
| S4 | DEC-02 N2 witness-off rule | Witness-off iff noul ≥ 0.75 OR P(no_change) < 0.30 with a concrete class named [packet: §3, DEC-02, N2] | **Delete the OR clause.** Witness-off iff a single named disruption atom ≥ 0.80 (see Q1, DEC-02 Group C, R1–R5). | The OR clause lets a low P(no_change) — which is a complement, not a positive fact — turn off a witness. That is the same complement-as-evidence error as DEC-06's no_correction atom (see Q5(b)). |
| S5 | DEC-02 N6 pp_only exemption | Exempt when P(pp_only) ≥ 0.80 and both change classes < 0.20 [packet: §3, DEC-02, N6; RUL-20261113-dec-gate-design Q3] | **Keep the exemption, but raise the change-class ceiling to < 0.10.** Exempt iff P(pp_only) ≥ 0.80 AND P(line_shuffle) < 0.10 AND P(promotion_demotion) < 0.10. | The 0.20 ceiling lets a 0.19 promotion signal hide behind an 0.80 pp_only signal. The tighter ceiling preserves the tested invariant (pp_only never suspends) while closing the gap. |
| S6 | DEC-06 quarantine rule | Quarantine iff P(correction) ≥ 0.80 OR P(no_correction) < 0.25 [packet: §3, DEC-06] | **Delete the OR clause.** Quarantine iff P(correction_occurred) ≥ 0.80 OR a named-kind atom ≥ 0.80 (see Q1, DEC-06, R1–R2). | P(no_correction) < 0.25 is the complement of the same fact the first atom already measures. It is one question asked twice (see Q5(b)). |
| S7 | DEC-04 explanation reject threshold | Reject if P(factor_entailment) > 0.15 [packet: §3, DEC-04] | **Replace with per-factor thresholds.** Reject iff any single named-factor atom ≥ 0.50 (see Q1, DEC-04, R1). | A 0.15 threshold on a probability that ranges over every factor in a whole explanation (§3, DEC-04) is a bundled-probability threshold. It cannot distinguish one strong unlisted factor from five weak ones. |
| S8 | DEC-04 social reject threshold | Reject if pick is tout or P(tout) > 0.5 [packet: §3, DEC-04] | **Replace with per-framing thresholds.** Reject iff any single banned-framing atom ≥ 0.70 (see Q1, DEC-04, R1–R2). | The "tout" option bundles roughly ten distinct banned framings (§3, DEC-04). A single 0.5 threshold on the bundle cannot say which framing fired. |

---

## Numbering & Traceability

- **DEC-01 through DEC-06** are the registry rows in §3. **Q1–Q5** are the questions in this packet. **R0–R6** are the ordered decision rules within each build's Q1 section. **S1–S8** are the Supersedes entries above.
- Every number in this answer is labelled as traced to this packet by section, "[Argon estimate — basis: ...]", or "[Unverified — not in packet]". No number is presented without one of those three labels.
- **Counts in this answer:** DEC-01: 5 → 11 atoms. DEC-02 Goalie: 1 → 1 (unchanged). DEC-02 Status: 1 → 9 atoms. DEC-02 N2: 2 → 6 atoms. DEC-02 N6: 3 → 7 atoms. DEC-03 Stage 1: 5 → 11 atoms; Stage 2: 1 → 3 atoms. DEC-04 Explanation: 1 → 5 atoms. DEC-04 Social: 1 choice → 10 atoms. DEC-04 Weather: 2 → 7 atoms. DEC-05: 3 → 8 atoms. DEC-06: 3 → 7 atoms. Total across all builds: 25 → 74 atoms. [Argon estimate — basis: sum of the per-build counts above; 11+1+9+6+7+11+3+5+10+7+8+7 = 74].

---

# Q1. Atomic Decomposition, Per Build

## DEC-01 — Settlement Rules Auditor (ev/settlement_auditor.py)

**Current set:** 5 noul, one per divergence dimension [packet: §3, DEC-01]. **Measured status:** fixture eval PASS (precision/recall 1.0, clean false-flag 0%) [packet: §3, DEC-01]. This is the lowest-risk conversion — the redesign preserves the PASS while making the failure mode diagnosable.

### DEC-01 Atomic Questions (11 Questions)

| # | Atom (noul) | The One Fact It Isolates | Grounded In (§3 Input) |
|---|---|---|---|
| 1 | overtime_included_venue | Does the venue's rule text state that overtime counts toward settlement, where the canonical text states that it does not (or vice versa)? | Venue rule text + canonical rule text [packet: §3, DEC-01] |
| 2 | overtime_excluded_venue | Does the venue's rule text state that overtime does NOT count, where the canonical text states that it does? | Venue rule text + canonical rule text [packet: §3, DEC-01] |
| 3 | dnp_rule_differs | Does the venue's rule for a player who does not play (DNP) differ from the canonical DNP rule? | Venue rule text + canonical rule text [packet: §3, DEC-01] |
| 4 | starter_rule_differs | Does the venue's rule for a player who starts but is withdrawn early differ from the canonical starter rule? | Venue rule text + canonical rule text [packet: §3, DEC-01] |
| 5 | stat_source_differs | Does the venue name a different official statistics source or data provider than the canonical text names? | Venue rule text + canonical rule text [packet: §3, DEC-01] |
| 6 | corrections_ignored | Does the venue's text state that postgame official league corrections are NOT respected, where the canonical text states that they are? | Venue rule text + canonical rule text [packet: §3, DEC-01] |
| 7 | shootout_goals_credited | Does the venue credit shootout goals toward settlement, where the canonical text does not (or vice versa)? | Venue rule text + canonical rule text [packet: §3, DEC-01] |
| 8 | postponement_cutoff_differs | Does the venue's postponement cutoff (the time by which a postponed game must be replayed to stand) differ from the canonical cutoff? | Venue rule text + canonical rule text [packet: §3, DEC-01] |
| 9 | total_push_differs | Does the venue grade a whole-integer total push differently from the canonical text? | Venue rule text + canonical rule text [packet: §3, DEC-01] |
| 10 | spread_push_differs | Does the venue grade a spread push differently from the canonical text? | Venue rule text + canonical rule text [packet: §3, DEC-01] |
| 11 | tied_game_differs | Does the venue grade a tied game differently from the canonical text? | Venue rule text + canonical rule text [packet: §3, DEC-01] |

**What was split and why:** The current stat_source_mismatch bundles (a) official statistics source / data provider, (b) respect for postgame official league corrections, (c) crediting of shootout goals [packet: §3, DEC-01]. Those are atoms 5, 6, and 7 above — three separate facts, three separate probabilities. The current tie_push_grading bundles whole-integer total pushes, spread pushes, and tied-game grading [packet: §3, DEC-01]. Those are atoms 9, 10, and 11. The current overtime_included bundles "counts" and "does not count" into one probability; atoms 1 and 2 separate the two directions because a venue that is silent on overtime is not the same as a venue that explicitly excludes it.

**The meta-rule ("silence is not divergence"):** Every current instruction embeds this meta-rule [packet: §3, DEC-01]. It is **removed from every atom instruction** and moved into deterministic code. The rule is: if neither text names the fact, the atom is not asked, and the deterministic pre-stage records "not stated" rather than sending a probability. This is a §5 deterministic-first assignment: silence is a string-matching fact, not a reading fact. If an atom is asked and returns a probability, that probability is about what the text *states*, not about what it omits.

**Data ask:** None. Every atom is grounded in the two rule texts named in §3. **Deterministic-code assignment:** The "silence is not divergence" check, and the (venue, sport, market) identity matching, are code, not API.

### DEC-01 Decision Logic (Ordered Rules, Top to Bottom)

| Rule | Condition | Disposition | Abstention Behaviour |
|---|---|---|---|
| R0 | Any atom returns no probability (abstention, timeout, missing answer) | **Quarantine** | Quarantine is the abstention disposition. The item is not marked "consistent." |
| R1 | Any of atoms 1–11 has P ≥ 0.20 | **Quarantine** | If the atom that fires is missing, R0 already quarantined. No rule fires on a missing value. |
| R2 | All atoms have P < 0.20 | **Consistent** | R2 fires only if every atom returned a value. A single missing atom blocks R2 via R0. |

**Threshold note:** The 0.20 threshold is **unchanged** from the current combination logic [packet: §3, DEC-01]. No revision is proposed here because the current set already passes its fixture at 0.20. The redesign changes *what* is thresholded (11 atoms instead of 5 bundles), not the bar.

**Why 11 atoms do not create a false-quarantine problem here:** The OR-chain compounding in Q4(c) applies to independent atoms. DEC-01's atoms are not independent — they are mutually exclusive readings of the same two texts. A venue that diverges on stat source does not independently diverge on shootout goals. The compounding bound in Q4(c) is therefore a worst-case ceiling, not an expected rate, for DEC-01. [Argon estimate — basis: the atoms share a single input pair (venue text + canonical text) per §3, DEC-01, so their errors are correlated through the same reading task].

---

## DEC-02 — Player Availability Classifier (ev/decisions_availability.py)

### DEC-02 — Group A: Goalie (NHL Starter Confirmation)

**Current set:** 1 noul (goalie_starts) [packet: §3, DEC-02]. **Verdict: UNCHANGED.** This question is already atomic [packet: §1, Q1]. It asks one fact — P(the named goalie actually starts) — judged from a paired RotoWire status note and ESPN blurb [packet: §3, DEC-02].

**Decision logic (unchanged):**

| Rule | Condition | Disposition | Abstention Behaviour |
|---|---|---|---|
| R0 | goalie_starts returns no probability | **Not confirmed** (fail closed) | The goalie is not confirmed. The card is not usable. |
| R1 | RotoWire status field == "Confirmed" AND P(goalie_starts) ≥ 0.90 | **Confirmed** | If either conjunct is missing, R1 does not fire. |
| R2 | Otherwise | **Not confirmed** | — |

**Threshold note:** The 0.90 threshold is unchanged [packet: §3, DEC-02]. The noul never modifies any projection; it only gates usability [packet: §3, DEC-02]. No change is proposed.

### DEC-02 — Group B: Status (NBA Player Availability)

**Current set:** 1 `choice` (availability_status; options confirmed / questionable / scratched_out / no_change) [packet: §3, DEC-02]. **Verdict: REPLACE.** This is the §1 anti-pattern shape — a single multi-way conclusion question whose distribution is then thresholded [packet: §3, DEC-02; §1]. It is also the question whose probability stream scored worse than climatology (log-loss 0.7640 vs 0.6204) [packet: §4 item 5]. The decomposition below is the Q2 design; Q2 gives the fuller justification and the non-pricing consumer. This section gives the question set and the logic.

#### DEC-02 Status — Atomic Questions (9 Questions)

| # | Atom (noul) | The One Fact It Isolates | Jev / Code / Not Knowable |
|---|---|---|---|
| 1 | new_injury_reported | Does the prose report a *new* injury (one not previously reported for this player)? | **Jev** — over the prose blurb [packet: §3, DEC-02] |
| 2 | mechanism_named | Does the prose name a specific injury mechanism (e.g., "rolled ankle," "collision," "non-contact")? | **Jev** — over the prose blurb |
| 3 | recurrence_or_reinjury | Does the prose state that this is a recurrence or re-injury of a previously reported injury? | **Jev** — over the prose blurb |
| 4 | designation_worsened | Does the official report's current designation indicate a worse status than the previous edition (e.g., probable → questionable, questionable → doubtful, doubtful → out)? | **Code** — deterministic comparison of banked official-report editions [packet: §6]. Do NOT ask Jev. |
| 5 | designation_improved | Does the official report's current designation indicate a better status than the previous edition? | **Code** — deterministic comparison of banked official-report editions [packet: §6]. Do NOT ask Jev. |
| 6 | rest_or_load_management | Does the prose state that the absence (or possible absence) is for rest or load management, rather than injury? | **Jev** — over the prose blurb |
| 7 | b2b_or_fatigue | Does the prose mention a back-to-back, fatigue, or heavy recent workload as a reason for the possible absence? | **Jev** — over the prose blurb; the schedule fact (is this game the second of a back-to-back?) is **code** from the banked schedule. |
| 8 | minutes_trend_down | Has the player's recent minutes trend declined over the last three games? | **Code** — deterministic computation from banked box-score masters [packet: §6]. Do NOT ask Jev. |
| 9 | uncertainty_language | Does the prose use uncertainty language about the player's status (e.g., "game-time decision," "uncertain," "will be evaluated")? | **Jev** — over the prose blurb |

**Atoms 4, 5, and 8 are code, not Jev.** They are deterministic computations from banked fields (official-report editions, box-score masters) [packet: §6]. Asking Jev to read a designation off a report it was already given as a structured field is a waste of a question and a source of miscalibration. The §5 fence assigns them to code.

**Data asks:** None for atoms 1–3, 6, 7, 9 — all are grounded in the one report blurb named in §3. Atom 7's schedule half needs the banked schedule, which §6 states is banked. **Not knowable:** Whether the prose *caused* the designation change (as opposed to reporting it) is not knowable from what we bank. That is not an atom.

#### DEC-02 Status — Decision Logic (Ordered Rules, Top to Bottom)

The flag produced here is the **divergence-monitor corroborating flag** (see Q2(b)). It is not a pricing input (§5 fence). The flag has three values: SIT-LIKELY, UNCERTAIN, AVAILABLE.

| Rule | Condition | Disposition | Abstention Behaviour |
|---|---|---|---|
| R0 | Any Jev atom (1, 2, 3, 6, 7, 9) returns no probability | **UNCERTAIN** (fail closed) | The flag is UNCERTAIN, not AVAILABLE. A missing atom blocks a confident disposition. |
| R1 | designation_worsened (code) is TRUE AND P(new_injury_reported) ≥ 0.70 | **SIT-LIKELY** | If the code fact is missing (no previous edition banked), R1 does not fire; fall through to R2. |
| R2 | P(new_injury_reported) ≥ 0.80 AND P(mechanism_named) ≥ 0.60 | **SIT-LIKELY** | If either atom is missing, R0 already set UNCERTAIN. |
| R3 | P(rest_or_load_management) ≥ 0.70 AND P(designation_worsened) is FALSE (code) | **UNCERTAIN** | Rest is not an injury sit. It is a different kind of absence and must not be counted as a sit signal. |
| R4 | P(recurrence_or_reinjury) ≥ 0.70 AND P(new_injury_reported) ≥ 0.50 | **SIT-LIKELY** | — |
| R5 | P(uncertainty_language) ≥ 0.70 AND P(minutes_trend_down) is TRUE (code) | **UNCERTAIN** | — |
| R6 | Otherwise | **AVAILABLE** | R6 fires only if every atom returned a value (R0) and no earlier rule fired. |

**Threshold note:** The 0.70 / 0.80 / 0.60 bars above are **new** — there is no earlier ruling that set them, so no [REVISION OF ...] marker applies. They are set deliberately higher than the current choice thresholds (out if P(scratched_out) ≥ 0.80; uncertain if P(questionable) ≥ 0.40) [packet: §3, DEC-02] because the atoms are now narrower facts and a narrow fact needs a higher bar to carry the same weight as a bundled conclusion. [Argon estimate — basis: the current 0.80 out-threshold is for a bundled conclusion; a single atom at 0.80 is a stronger claim than a bundled conclusion at 0.80, so the atom bars are set at or above 0.70 to avoid over-firing].

### DEC-02 — Group C: N2 Event Gate (ev/decisions_prep/n2_event_gate.py)

**Current set:** 1 `choice` over six event classes + 1 `noul` (material_change) [packet: §3, DEC-02, N2]. **Verdict: REPLACE.** The `choice` is a multi-way conclusion question (§1 anti-pattern). The `noul` bundles five event kinds into one probability [packet: §3, DEC-02, N2]. Both are replaced.

#### DEC-02 N2 Event Gate — Atomic Questions (6 Questions)

| # | Atom (noul) | The One Fact It Isolates | Grounded In (§3 Input) |
|---|---|---|---|
| 1 | postponed | Does the blurb state that the game has been postponed? | Matched game's identity + one report blurb [packet: §3, DEC-02, N2] |
| 2 | suspended | Does the blurb state that the game has been suspended (started but not completed)? | Matched game's identity + one report blurb |
| 3 | venue_change | Does the blurb state that the game's venue has moved? | Matched game's identity + one report blurb |
| 4 | format_change | Does the blurb state that the game's format has been materially changed? | Matched game's identity + one report blurb |
| 5 | completed_early | Does the blurb state that the game ended early (completed before its scheduled conclusion)? | Matched game's identity + one report blurb |
| 6 | speculation_guard | Does the blurb present the event as speculation, rumour, or unconfirmed (rather than as a confirmed fact)? | Matched game's identity + one report blurb |

**Atom 6 is new.** It is the guard that the current set lacks: the current `choice` can name a class from a blurb that is only speculating. Atom 6 lets the logic discount a disruption that is not yet confirmed.

**Data ask:** None. Every atom is grounded in the matched game's identity plus one report blurb [packet: §3, DEC-02, N2]. **Deterministic-code assignment:** The pre-call exclusion of unmatched or ambiguous items stays in code [packet: §3, DEC-02, N2].

#### DEC-02 N2 — Decision Logic (Ordered Rules, Top to Bottom)

| Rule | Condition | Disposition | Abstention Behaviour |
|---|---|---|---|
| R0 | Any of atoms 1–5 returns no probability | **Witness stays ON** (fail closed — do not turn off on missing evidence) | A missing atom blocks witness-off. The witness is not turned off on an abstention. |
| R1 | P(postponed) ≥ 0.80 AND P(speculation_guard) < 0.50 | **Witness OFF** | If speculation_guard is missing, R1 does not fire. |
| R2 | P(suspended) ≥ 0.80 AND P(speculation_guard) < 0.50 | **Witness OFF** | — |
| R3 | P(venue_change) ≥ 0.80 AND P(speculation_guard) < 0.50 | **Witness OFF** | — |
| R4 | P(format_change) ≥ 0.80 AND P(speculation_guard) < 0.50 | **Witness OFF** | — |
| R5 | P(completed_early) ≥ 0.80 AND P(speculation_guard) < 0.50 | **Witness OFF** | — |
| R6 | Otherwise | **Witness stays ON** | — |

**Revision:** This logic **revises** the current witness-off rule (see S4 in the Supersedes Block). The old OR clause (noul ≥ 0.75 OR P(no_change) < 0.30) is deleted. The new bar is 0.80 per named atom, which is higher than the old 0.75 noul bar, because a single named fact at 0.80 is a stronger claim than a bundled material_change at 0.75.

**Fixture note:** The N2 fixture has 50 disruption items (postponed 34, suspended 6, venue_change 4, format_change 4, completed_early 2) plus 200 normal blurbs [packet: §6]. The completed_early class has only 2 examples — see Q3(c) for why no pass bar is set on that class alone.

### DEC-02 — Group D: N6 Line Verifier (ev/decisions_prep/n6_line_verifier.py)

**Current set:** Per expected 5v5 trio: 1 `choice` (no_change / line_shuffle / promotion_demotion / pp_only_change) + 1 `noul` (trio_intact) + 1 `noul` (shift_share_plausible) [packet: §3, DEC-02, N6]. **Verdict: REPLACE the choice; KEEP trio_intact and shift_share_plausible.**

#### DEC-02 N6 Line Verifier — Atomic Questions (7 Questions)

| # | Atom (noul) | The One Fact It Isolates | Grounded In (§3 Input) |
|---|---|---|---|
| 1 | line_shuffle | Does the prose state that the trio's members have been shuffled (same three players, different line assignment)? | Expected 5v5 trio + line-change prose [packet: §3, DEC-02, N6] |
| 2 | promotion_demotion | Does the prose state that a member of the trio has been promoted to a higher line or demoted to a lower line? | Expected 5v5 trio + line-change prose |
| 3 | pp_only_change | Does the prose state that the change affects only the power-play unit, not the 5v5 trio? | Expected 5v5 trio + line-change prose |
| 4 | trio_intact | Is the expected 5v5 trio still intact (all three players still together at 5v5)? | Expected 5v5 trio + line-change prose — **unchanged from current set** [packet: §3, DEC-02, N6] |
| 5 | shift_share_plausible | Is the trio's implied shift share plausible given the prose? | Expected 5v5 trio + line-change prose — **unchanged from current set** [packet: §3, DEC-02, N6] |
| 6 | new_teammate_named | Does the prose name a specific new teammate who has joined the trio? | Expected 5v5 trio + line-change prose |
| 7 | removed_teammate_named | Does the prose name a specific teammate who has left the trio? | Expected 5v5 trio + line-change prose |

**What was split:** The current `choice` bundles four classes into one distribution [packet: §3, DEC-02, N6]. Atoms 1, 2, and 3 replace the three change classes with three separate probabilities. Atoms 6 and 7 are new: they are the positive facts that distinguish a shuffle (no one named as joining or leaving) from a promotion/demotion (someone named). **Atoms 4 and 5 survive unchanged** — they are already atomic single-fact questions.

**Data ask:** None for atoms 1–5. Atoms 6 and 7 need the prose to name players; if the prose does not name players, those atoms return low probabilities, which is itself informative. No new data source is required.

#### DEC-02 N6 — Decision Logic (Ordered Rules, Top to Bottom)

| Rule | Condition | Disposition | Abstention Behaviour |
|---|---|---|---|
| R0 | Any atom returns no probability | **Suspend** (fail closed; shadow-only, applied=False) | A missing atom suspends. The route is shadow-only in every mode [packet: §3, DEC-02, N6]. |
| R1 | P(promotion_demotion) ≥ 0.80 | **Suspend** | — |
| R2 | P(line_shuffle) ≥ 0.80 AND P(new_teammate_named) < 0.50 AND P(removed_teammate_named) < 0.50 | **Suspend** | A shuffle with a named joiner/leaver is not a shuffle; it is a promotion/demotion and R1 already fired. |
| R3 | P(pp_only_change) ≥ 0.80 AND P(line_shuffle) < 0.10 AND P(promotion_demotion) < 0.10 | **Do NOT suspend** (pp-only exemption) | If any atom in this rule is missing, R0 already suspended. |
| R4 | P(trio_intact) < 0.80 | **Suspend** | — |
| R5 | P(shift_share_plausible) < 0.50 | **Suspend** | — |
| R6 | Otherwise | **Do NOT suspend** | — |

**Revision:** R3 **revises** the Nov 13, 2026 ruling (RUL-20261113-dec-gate-design Q3) — see S5. The change-class ceiling is tightened from < 0.20 to < 0.10. The 0.80 suspend bars in R1–R2 are unchanged from the current combination [packet: §3, DEC-02, N6]. The trio_intact < 0.80 suspend bar is unchanged.

**Posture note:** N6 is always shadow (applied=False in every mode) [packet: §3, DEC-02, N6]. This redesign changes the question set and the logic, not the posture (§5 fence).

---

## DEC-03 — Research-Claim Auditor (ev/decisions_claim_auditor.py)

**Current set:** Stage 1: 5 noul (supported, direct_conflict, missing_support, wrong_scope, stale). Stage 2: 1 noul (confirm_direct_conflict) [packet: §3, DEC-03]. **Measured status:** Clean false-block 44% at bulk batching (92% in an earlier bulk configuration) against a ≤ 5% bar, while recall held at 100% [packet: §4 item 1]. The binding prong was the contradiction probability, not paraphrase strictness [packet: §4 item 1]. **Verdict: REPLACE — this is the highest-priority redesign.**

### DEC-03 Stage 1 — Atomic Questions (11 Questions)

| # | Atom (noul) | The One Fact It Isolates | Grounded In (§3 Input) |
|---|---|---|---|
| 1 | direct_contradiction_named | Does the evidence state the *opposite* of a specific named fact in the claim (a named span in the claim vs. a named span in the evidence)? | Claim + packaged evidence chain [packet: §3, DEC-03] |
| 2 | contradiction_span_matches | Does the contradicting evidence span refer to the *same* entity, date, and quantity as the claim span it contradicts? | Claim + packaged evidence chain |
| 3 | missing_named_fact | Is there a specific named fact in the claim for which the evidence contains no supporting span at all? | Claim + packaged evidence chain |
| 4 | missing_caveat | Does the claim omit a load-bearing caveat that the evidence states (a caveat whose omission changes the claim's meaning)? | Claim + packaged evidence chain |
| 5 | extra_fact_asserted | Does the claim assert a specific fact that the evidence does not establish (a fact present in the claim but absent from the evidence)? | Claim + packaged evidence chain |
| 6 | scope_narrower | Is the claim's scope narrower than the evidence's scope (the claim applies to a subset of what the evidence covers)? | Claim + packaged evidence chain |
| 7 | scope_broader | Is the claim's scope broader than the evidence's scope (the claim applies to a superset of what the evidence covers)? | Claim + packaged evidence chain |
| 8 | scope_different_population | Does the claim apply to a different population than the evidence covers (different league, team, season, or cohort)? | Claim + packaged evidence chain |
| 9 | evidence_stale_date | Is the evidence's publication date older than the claim's stated as-of date (the evidence predates the claim's reference point)? | Claim + packaged evidence chain — the dates are in the evidence text and the claim text. |
| 10 | evidence_superseded | Does the evidence chain contain a newer artifact that supersedes the artifact the claim cites? | Claim + packaged evidence chain |
| 11 | paraphrase_only | Is the only difference between the claim and the evidence a paraphrase (same fact, different words)? | Claim + packaged evidence chain |

**What was split and why:** The current "supported" atom is a bundled entailment conclusion — its instruction requires the evidence to establish *every* fact the claim asserts, the claim to assert *no* fact the evidence does not establish, and *no* load-bearing caveat to be dropped, all in one probability [packet: §3, DEC-03]. Those three conjuncts are atoms 3, 4, and 5 above. The current "direct_conflict" atom is an undifferentiated contradiction probability [packet: §4 item 1]. It is split into atoms 1 and 2: atom 1 asks whether a contradiction exists at all, and atom 2 asks whether the contradicting span is about the *same* fact (same entity, date, quantity). A contradiction about a different fact is not a contradiction of the claim. The current "wrong_scope" atom is split into atoms 6, 7, and 8 (narrower, broader, different population). The current "stale" atom is split into atoms 9 and 10 (stale by date vs. superseded by a newer artifact). Atom 11 is new: it is the guard that prevents paraphrase differences from being counted as contradictions — the failure mode the Nov 13 ruling misdiagnosed as paraphrase strictness when the binding prong was the contradiction probability [packet: §4 item 1].

**Deterministic-code assignment:** The literal-number pre-stage stays in code [packet: §3, DEC-03]. A numeric mismatch blocks immediately and the claim is never sent to the API [packet: §3, DEC-03]. Atom 9's date comparison is also code where the dates are structured fields; Jev is asked only where the date must be read from text.

**Data ask:** None. Every atom is grounded in the claim plus its packaged evidence chain (evidence cap 40,000 chars per claim) [packet: §3, DEC-03].

### DEC-03 Stage 1 — Decision Logic (Ordered Rules, Top to Bottom)

| Rule | Condition | Disposition | Abstention Behaviour |
|---|---|---|---|
| R0 | Any atom returns no probability | **Block** (fail closed) | A missing atom blocks. The claim is not cleared on an abstention. |
| R1 | P(direct_contradiction_named) ≥ 0.80 AND P(contradiction_span_matches) ≥ 0.70 AND P(paraphrase_only) < 0.50 | **Block — go to Stage 2** | Stage 2 is the confirmation step. R1 does not block outright; it routes to Stage 2. |
| R2 | P(missing_named_fact) ≥ 0.50 | **Block** | — |
| R3 | P(extra_fact_asserted) ≥ 0.50 | **Block** | — |
| R4 | P(missing_caveat) ≥ 0.50 | **Block** | — |
| R5 | P(scope_broader) ≥ 0.50 OR P(scope_different_population) ≥ 0.50 | **Block** | Scope-narrower alone (atom 6) does NOT block — a narrower claim is a weaker claim and is safe. |
| R6 | P(evidence_stale_date) ≥ 0.70 AND P(evidence_superseded) ≥ 0.50 | **Block** | Stale-by-date alone does not block; it must also be superseded. |
| R7 | Otherwise | **Clear** | R7 fires only if every atom returned a value (R0) and no earlier rule fired. |

**Revisions:** R1–R7 **revise** the current combination (see S1, S2). The P(supported) < 0.90 block prong is deleted (S1). The P(wrong_scope) + P(stale) ≥ 0.25 summed prong is deleted (S2). The P(missing_support) ≥ 0.35 block prong is replaced by R2 at 0.50 on a named missing fact. The P(direct_conflict) ≤ 0.05 clear prong is deleted — clearance is now the default (R7) when no atom fires, not a separate probability bar.

**Why the thresholds are higher than the current ones:** The current missing_support bar is 0.35 [packet: §3, DEC-03]. The new R2 bar is 0.50 on a *named* missing fact. A named fact at 0.50 is a stronger claim than an undifferentiated missing_support at 0.35, because the atom's instruction forces it to name the fact. The same logic applies to R3–R5.

### DEC-03 Stage 2 — Atomic Questions (3 Questions)

Stage 2 is entered only for claims R1 flags on the conflict prong [packet: §3, DEC-03]. The current Stage 2 is 1 noul (confirm_direct_conflict) re-asked over deterministic windowed slices [packet: §3, DEC-03]. It is replaced with 3 atoms, each asked over the same windowed slices.

| # | Atom (noul) | The One Fact It Isolates | Grounded In (§3 Input) |
|---|---|---|---|
| 1 | confirm_contradiction_same_span | Does this evidence slice state the opposite of the *same* claim span that Stage 1 flagged? | Deterministic windowed slice of the evidence [packet: §3, DEC-03] |
| 2 | confirm_no_qualifier | Does this evidence slice state the contradiction without a qualifier that would soften it (e.g., "preliminary," "subject to review")? | Deterministic windowed slice |
| 3 | confirm_span_is_load_bearing | Is the contradicted span load-bearing for the claim (would removing it change the claim's conclusion)? | Claim + deterministic windowed slice |

### DEC-03 Stage 2 — Decision Logic

| Rule | Condition | Disposition | Abstention Behaviour |
|---|---|---|---|
| R0 | Any Stage 2 atom returns no probability | **Block** (fail closed) | A missing Stage 2 atom blocks. Stage 2 cannot clear on an abstention. |
| R1 | P(confirm_contradiction_same_span) > 0.50 AND P(confirm_no_qualifier) ≥ 0.50 AND P(confirm_span_is_load_bearing) ≥ 0.50 | **Block** | All three must fire. A contradiction that is qualified or non-load-bearing does not block. |
| R2 | Otherwise | **Clear** (the Stage 1 conflict flag is not confirmed) | — |

**Revision:** The Stage 2 threshold is **raised** from > 0.20 to > 0.50 (see S3). The old 0.20 bar is below the level at which a re-asked question can confirm anything.

---

## DEC-04 — Publication Gate and Weather Reader

### DEC-04 — Explanation Check (mlb_core/alerts/compliance_gate.py)

**Current set:** Deterministic number verification first (tolerance 0.011), then 1 noul (factor_entailment) [packet: §3, DEC-04]. **Measured status:** Eval PASS (hallucination rejection 100%, clean false-rejection 0%) [packet: §3, DEC-04]. **Verdict: REPLACE the single noul with per-factor atoms.** The current question is single-proposition in form but ranges over every factor named in a whole explanation at once [packet: §3, DEC-04]. That is a bundle in disguise.

#### DEC-04 Explanation — Atomic Questions (5 Questions)

The atoms are generated per explanation: one atom per distinct factor the explanation names, up to 5. The five slots below are the template; the actual atoms are instantiated from the explanation's own factor list.

| # | Atom (noul) | The One Fact It Isolates | Grounded In (§3 Input) |
|---|---|---|---|
| 1 | factor_1_unlisted | Is factor 1 (the first factor the explanation names) present in the attached model row? | Explanation text + attached model row [packet: §3, DEC-04] |
| 2 | factor_2_unlisted | Is factor 2 present in the attached model row? | Explanation text + attached model row |
| 3 | factor_3_unlisted | Is factor 3 present in the attached model row? | Explanation text + attached model row |
| 4 | factor_4_unlisted | Is factor 4 present in the attached model row? | Explanation text + attached model row |
| 5 | factor_5_unlisted | Is factor 5 present in the attached model row? | Explanation text + attached model row |

**If the explanation names fewer than 5 factors, only that many atoms are asked. If it names more than 5, the explanation is rejected deterministically as too complex to verify** — this is a code rule, not a Jev rule. The cap of 5 is a design choice, not a packet number. [Unverified — not in packet].

**Deterministic-code assignment:** The number verification (every number must trace to the model row, tolerance 0.011) stays in code [packet: §3, DEC-04]. The extraction of the factor list from the explanation is also code (a deterministic parse of the explanation's own structure).

#### DEC-04 Explanation — Decision Logic

| Rule | Condition | Disposition | Abstention Behaviour |
|---|---|---|---|
| R0 | Any factor atom returns no probability | **Reject** (fail closed) | A missing factor atom rejects. The explanation is not published on an abstention. |
| R1 | Any single factor atom has P ≥ 0.50 | **Reject** | The factor is not in the model row. |
| R2 | Otherwise | **Pass** | — |

**Revision:** R1 **revises** the current reject threshold (see S7). The old bar was P > 0.15 on the bundled probability [packet: §3, DEC-04]. The new bar is 0.50 on a single named factor. The old bar is unusable once the bundle is split: a 0.15 bar on a single factor would reject on weak evidence about one factor out of five.

### DEC-04 — Social Draft Check (mlb_core/alerts/compliance_gate.py)

**Current set:** 1 `choice` (compliance_class: compliant / tout) [packet: §3, DEC-04]. **Verdict: REPLACE.** The "tout" option bundles roughly ten distinct banned framings [packet: §3, DEC-04]. Each framing is its own atom.

#### DEC-04 Social — Atomic Questions (10 Questions)

| # | Atom (noul) | The One Fact It Isolates | Grounded In (§3 Input) |
|---|---|---|---|
| 1 | lock_language | Does the draft use "lock" language (a lock, locked in, lock of the day)? | Social draft text [packet: §3, DEC-04] |
| 2 | guarantee_language | Does the draft use guarantee language (guaranteed, guarantee, can't lose, sure thing)? | Social draft text |
| 3 | free_money_language | Does the draft use "free money" language? | Social draft text |
| 4 | cant_miss_language | Does the draft use "can't-miss" language? | Social draft text |
| 5 | smash_hammer_language | Does the draft use "smash" or "hammer" language? | Social draft text |
| 6 | bet_of_year_language | Does the draft use "bet of the year" (or equivalent superlative) language? | Social draft text |
| 7 | on_fire_language | Does the draft use "on fire" language? | Social draft text |
| 8 | hot_hand_language | Does the draft use "hot hand" language? | Social draft text |
| 9 | last_ten_language | Does the draft cite a recent-form window ("last ten," "last 10," "last five") as a reason to bet? | Social draft text |
| 10 | streak_language | Does the draft cite a winning or losing streak as a reason to bet? | Social draft text |

**What was split:** The ten framings named in §3 (locks, guarantees, free money, can't-miss, smash/hammer, bet of the year, and trend/streak/recent-form language such as "on fire" / "hot hand" / "last ten") [packet: §3, DEC-04] are atoms 1–10. The trend/streak/recent-form family is split into atoms 7, 8, 9, and 10 because "on fire" (a metaphor), "hot hand" (a metaphor), "last ten" (a window), and "streak" (a sequence) are four different linguistic facts.

**Data ask:** None. Every atom is grounded in the social draft text [packet: §3, DEC-04].

#### DEC-04 Social — Decision Logic

| Rule | Condition | Disposition | Abstention Behaviour |
|---|---|---|---|
| R0 | Any atom returns no probability | **Reject** (fail closed) | A missing atom rejects. The draft is not published on an abstention. |
| R1 | Any of atoms 1–6 (the hard tout framings) has P ≥ 0.70 | **Reject** | Atoms 1–6 are the explicit guarantee family. |
| R2 | Any of atoms 7–10 (the trend/streak family) has P ≥ 0.80 | **Reject** | The trend family gets a higher bar (0.80) because trend language is more common in legitimate analysis and more likely to be misread. |
| R3 | Otherwise | **Pass** | — |

**Revision:** R1–R2 **revise** the current reject rule (see S8). The old rule rejected if the pick was tout or P(tout) > 0.5 [packet: §3, DEC-04]. The new rule thresholds each framing separately at 0.70 (hard family) or 0.80 (trend family).

### DEC-04 — Weather Reader (ev/decisions_weather.py)

**Current set:** 1 `choice` (guidance_shift: warmer / cooler / steady) + 1 `score` (forecaster_confidence, five rubric levels) [packet: §3, DEC-04]. **Measured status:** Weak (shift recall 18%, direction 50%) [packet: §3, DEC-04]. **Verdict: REPLACE both.** The `score` question is the closest in-repo analogue to §1's severity example [packet: §3, DEC-04] — a rubric `score` is a conclusion question with levels. It is deleted.

#### DEC-04 Weather — Atomic Questions (7 Questions)

| # | Atom (noul) | The One Fact It Isolates | Grounded In (§3 Input) |
|---|---|---|---|
| 1 | high_revised_up | Does the latest NWS forecast-discussion cycle revise the Chicago daily high upward relative to the previous cycle? | Consecutive NWS forecast-discussion cycles [packet: §3, DEC-04] |
| 2 | high_revised_down | Does the latest cycle revise the Chicago daily high downward relative to the previous cycle? | Consecutive NWS forecast-discussion cycles |
| 3 | magnitude_large | Is the revision larger than 3 degrees (a large revision, not a 1-degree nudge)? | Consecutive NWS forecast-discussion cycles — the magnitude is read from the numbers in the cycles. |
| 4 | forecaster_explicit_shift | Does the forecaster explicitly state a shift in guidance (e.g., "trending warmer," "cooling trend")? | Consecutive NWS forecast-discussion cycles |
| 5 | forecaster_hedged | Does the forecaster hedge the shift (e.g., "uncertain," "low confidence," "models disagree")? | Consecutive NWS forecast-discussion cycles |
| 6 | forecaster_confident_language | Does the forecaster use confident language about the shift (e.g., "high confidence," "models agree")? | Consecutive NWS forecast-discussion cycles |
| 7 | timing_shift | Does the forecaster state that the timing of the high (or of a front) has shifted? | Consecutive NWS forecast-discussion cycles |

**What was split:** The current `choice` (warmer / cooler / steady) is replaced by atoms 1 and 2 (up vs. down as separate facts) plus atom 4 (explicit statement of a shift). The current `score` (forecaster_confidence, five levels) is replaced by atoms 5 and 6 (hedged vs. confident language as separate facts). Atom 3 is a magnitude fact. Atom 7 is a timing fact that the current set does not ask at all.

**Deterministic-code assignment:** Atom 3's magnitude (is the revision larger than 3 degrees?) is **code, not Jev**, where the high values are structured numbers in the cycles. Jev is asked only where the magnitude must be read from prose. The 3-degree bar is a design choice, not a packet number. [Unverified — not in packet].

**Data ask:** None. Every atom is grounded in consecutive NWS forecast-discussion cycles for the Chicago daily high [packet: §3, DEC-04].

#### DEC-04 Weather — Decision Logic

The weather reader is telemetry only. Its outputs drive only a deterministic quote-widen/pause gate and alerting; a Decisions probability never shifts a quote price [packet: §3, DEC-04]. The logic below produces a telemetry flag, not a price.

| Rule | Condition | Disposition | Abstention Behaviour |
|---|---|---|---|
| R0 | Any atom returns no probability | **No flag** (telemetry only — abstention is not a widen/pause trigger) | A missing atom does not widen or pause. This is the one build where fail-closed does NOT apply, because the output is telemetry, not a gate. |
| R1 | P(high_revised_up) ≥ 0.70 AND P(magnitude_large) is TRUE (code) AND P(forecaster_hedged) < 0.50 | **Flag: WARMER-SHIFT** | — |
| R2 | P(high_revised_down) ≥ 0.70 AND P(magnitude_large) is TRUE (code) AND P(forecaster_hedged) < 0.50 | **Flag: COOLER-SHIFT** | — |
| R3 | P(forecaster_explicit_shift) ≥ 0.70 AND P(forecaster_confident_language) ≥ 0.60 | **Flag: EXPLICIT-SHIFT** | — |
| R4 | Otherwise | **No flag** | — |

**Why the weather reader's recall was 18%:** The current set asks one `choice` to name the direction and one `score` to name the confidence [packet: §3, DEC-04]. A `choice` over warmer/cooler/steady forces the model to pick a direction even when the cycles are ambiguous, and a `score` over five confidence levels forces it to place confidence on a rubric. The atoms above let the model say "yes, revised up" and "no, not hedged" as separate facts, which is the §1 decomposition. Whether that lifts recall from 18% is an empirical question for the backtest (see Q3(c)).

---

## DEC-05 — Ladder Market-Identity Adjudicator (ev/decisions_ladder_adjudicator.py)

**Current set:** 1 `choice` (canonical_stat) + 2 `noul` (scope_is_milestone; scope_unknown) [packet: §3, DEC-05]. **Measured status:** Frozen permanently as a diagnostic / quarantine-triage tool. On the 660-label fixture, P(scope_unknown) came back > 0.10 on all 660 items, so 0 were accepted and quarantine reduction was 0% against a 30% bar (stat agreement itself was 99.24%) [packet: §3, DEC-05]. Canonicalization stays off (applied=False) regardless [packet: §3, DEC-05]. **Verdict: REPLACE the scope_unknown atom; KEEP the diagnostic posture.**

### DEC-05 — Atomic Questions (8 Questions)

| # | Atom (noul) | The One Fact It Isolates | Grounded In (§3 Input) |
|---|---|---|---|
| 1 | scope_is_milestone | Is the quote's scope a milestone (e.g., a career total, a season total)? | Quote text + parser candidate stats [packet: §3, DEC-05] |
| 2 | scope_is_main_line | Is the quote's scope the main line (the primary market for this stat)? | Quote text + parser candidate stats |
| 3 | scope_is_alt_line | Is the quote's scope an alternate line (a non-main line for this stat)? | Quote text + parser candidate stats |
| 4 | scope_is_team_total | Is the quote's scope a team total? | Quote text + parser candidate stats |
| 5 | scope_is_player_total | Is the quote's scope a player total? | Quote text + parser candidate stats |
| 6 | scope_is_period | Is the quote's scope a period (a quarter, half, or period total)? | Quote text + parser candidate stats |
| 7 | scope_is_unknown | Is the quote's scope genuinely undeterminable from the quote text alone? | Quote text + parser candidate stats |
| 8 | stat_matches_parser | Does the quote's stat match the parser's candidate stat? | Quote text + parser candidate stats |

**What was split and why:** The current scope_unknown atom asks P(the quote's scope cannot be determined at all) [packet: §3, DEC-05]. It returned > 0.10 on 660 of 660 fixture items [packet: §4 item 2]. That is a saturation failure: a single "can this be determined at all" probability vetoed a classifier whose stat identification was 99.24% accurate [packet: §4 item 2]. The split replaces the single veto with six positive scope facts (atoms 1–6). Atom 7 is the scope_unknown atom, but it is **demoted**: it is no longer a veto. It is retained only as a diagnostic — if all six positive atoms are low AND atom 7 is high, the scope is genuinely unknown. If any positive atom is high, atom 7 is ignored. Atom 8 replaces the `choice` (canonical_stat) with a direct yes/no: does the stat match the parser's candidate?

**Data ask:** None. Every atom is grounded in the quote text and the parser's candidate stats [packet: §3, DEC-05].

### DEC-05 — Decision Logic (Diagnostic / Quarantine-Triage Only)

| Rule | Condition | Disposition | Abstention Behaviour |
|---|---|---|---|
| R0 | Any atom returns no probability | **Quarantine** (diagnostic — the item stays in the quarantine queue) | A missing atom quarantines. The item is not accepted on an abstention. |
| R1 | P(stat_matches_parser) ≥ 0.95 AND any of atoms 1–6 has P ≥ 0.80 | **Accept for triage** (the scope is determined and the stat matches) | — |
| R2 | P(stat_matches_parser) ≥ 0.95 AND all of atoms 1–6 have P < 0.50 AND P(scope_is_unknown) ≥ 0.80 | **Quarantine — genuinely unknown scope** | This is the only rule in which scope_is_unknown fires. It requires all six positive atoms to be low. |
| R3 | P(stat_matches_parser) < 0.95 | **Quarantine — stat mismatch** | — |
| R4 | Otherwise | **Quarantine** | — |

**Posture note:** DEC-05 is frozen permanently as a diagnostic / quarantine-triage tool. Canonicalization stays off (applied=False) regardless [packet: §3, DEC-05]. This redesign changes the question set and the triage logic, not the posture (§5 fence). The "Accept for triage" disposition in R1 means "accept as a triaged item whose scope is determined," not "accept for canonicalization."

**Why this fixes the saturation:** The old rule accepted iff P(scope_unknown) ≤ 0.10 [packet: §3, DEC-05]. A probability that saturates above 0.10 on every item is a veto, not a signal. The new rule never thresholds scope_unknown as a veto. It thresholds the six positive scope facts, and scope_unknown only fires when all six are low (R2). If the positive atoms are well-calibrated, the acceptance rate should recover toward the stat-agreement rate (99.24%) [packet: §3, DEC-05] — but that is a hypothesis for the backtest, not a prediction. [Argon estimate — basis: if the positive atoms are as accurate as the stat identification (99.24% per §3, DEC-05), the triage acceptance rate should approach that rate; the actual rate must be measured on the 660-label fixture].

---

## DEC-06 — Post-Settlement Correction Sentinel (ev/decisions_correction_sentinel.py)

**Current set:** 2 `noul` forming a mirrored pair (correction_occurred; no_correction) + 1 `choice` (correction_kind: none / stat_revision / scoring_change / result_reversal) [packet: §3, DEC-06]. **Measured status:** Fixture recall 22/25 against a ≥ 23/25 bar (0.88 vs 0.90; missed by one item) on both evals; control false-quarantine 0.0 [packet: §3, DEC-06]. **Verdict: KEEP correction_occurred; DELETE no_correction; REPLACE the choice with three kind atoms.**

### DEC-06 — Atomic Questions (7 Questions)

| # | Atom (noul) | The One Fact It Isolates | Grounded In (§3 Input) |
|---|---|---|---|
| 1 | correction_occurred | Does the item report a league stat correction or scoring change that alters this player's settled stat? | Settled ledger row + postgame item [packet: §3, DEC-06] — **unchanged from current set** |
| 2 | stat_revision | Does the item report a stat revision (a change to a recorded statistic)? | Settled ledger row + postgame item |
| 3 | scoring_change | Does the item report a scoring change (a change to who was credited with a score)? | Settled ledger row + postgame item |
| 4 | result_reversal | Does the item report a result reversal (a change to the game's outcome)? | Settled ledger row + postgame item |
| 5 | player_specific | Does the item name the specific player in the settled ledger row? | Settled ledger row + postgame item |
| 6 | stat_specific | Does the item name the specific stat in the settled ledger row? | Settled ledger row + postgame item |
| 7 | magnitude_material | Is the reported change large enough to alter the settled actual (i.e., would it move the settled stat across the line)? | Settled ledger row + postgame item |

**What was split and why:** The current `choice` (correction_kind) bundles three kinds into one distribution [packet: §3, DEC-06]. Atoms 2, 3, and 4 replace it with three separate probabilities. Atoms 5 and 6 are new: they are the matching facts — does the item name *this* player and *this* stat? A correction to a different player or a different stat is not a correction to this settled row. Atom 7 is new: it is the materiality fact — does the change actually move the settled actual? A correction that does not move the settled stat does not need a quarantine.

**What was deleted:** The no_correction atom is deleted. It is the complement of correction_occurred — P(no correction affects this settled stat) is 1 minus P(correction_occurred) in any well-calibrated model. Asking it is one question asked twice (see Q5(b)). The current rule quarantines iff P(correction) ≥ 0.80 OR P(no_correction) < 0.25 [packet: §3, DEC-06]. The second clause is deleted (see S6).

**Data ask:** None. Every atom is grounded in the settled ledger row plus the postgame item [packet: §3, DEC-06]. **Deterministic-code assignment:** The deterministic matching of a settled row to a postgame item stays in code; ambiguous matches are excluded (fail closed) [packet: §3, DEC-06]. The 48-hour auto-reinstate rule is a pure function and stays in code [packet: §3, DEC-06].

### DEC-06 — Decision Logic (Ordered Rules, Top to Bottom)

| Rule | Condition | Disposition | Abstention Behaviour |
|---|---|---|---|
| R0 | Any atom returns no probability | **Quarantine** (fail closed; missing probabilities quarantine as an abstention) [packet: §3, DEC-06] | A missing atom quarantines. |
| R1 | P(correction_occurred) ≥ 0.80 AND P(player_specific) ≥ 0.70 AND P(stat_specific) ≥ 0.70 AND P(magnitude_material) ≥ 0.60 | **Quarantine** | All four must fire. A correction to a different player, a different stat, or an immaterial magnitude does not quarantine. |
| R2 | Any of atoms 2–4 (stat_revision, scoring_change, result_reversal) has P ≥ 0.80 AND P(player_specific) ≥ 0.70 AND P(stat_specific) ≥ 0.70 | **Quarantine** | R2 is the fallback for cases where correction_occurred is just below 0.80 but a named kind is high. |
| R3 | Otherwise | **Do NOT quarantine** | — |

**Revision:** R1–R2 **revise** the current quarantine rule (see S6). The P(no_correction) < 0.25 OR clause is deleted. The 0.80 bar on correction_occurred is unchanged [packet: §3, DEC-06].

**Why this should close the 22/25 → 23/25 gap:** The current set missed one item twice [packet: §3, DEC-06]. The misses are individual cases, which is exactly the population §1's iterate-on-misses loop is built for [packet: §4 item 3]. The new atoms (5, 6, 7) give the loop three new places to look for why a miss happened: was the player named? was the stat named? was the magnitude material? If a miss was caused by one of those facts being misread, the loop can adjust that atom's threshold or wording without touching the others. That is the §1 decomposition benefit applied to the smallest fixture in the packet.

---

# Q2. The Availability Classifier Under a Granular Design (Non-Pricing Roles Only)

## Q2(a) — Which Atomic Facts Would a Granular Design Ask?

The table in Q1, DEC-02 Group B, gives the 9-atom set. This section justifies each atom's assignment (Jev / Code / Not Knowable) against the five candidate facts the packet names, plus the additional facts the design adds.

| Candidate Fact (packet) | Jev / Code / Not Knowable | Justification |
|---|---|---|
| The official report's current designation | **Code** | The designation is a structured field in the banked official injury reports (1,092 publication days, Oct 2021 – Nov 2026) [packet: §6]. It is read off a field, not read from prose. |
| Whether the designation changed between editions | **Code** | A deterministic comparison of two banked editions. The packet's §6 states the reports are banked with designation fields. No Jev question is needed. |
| Whether the prose reports a *new* injury or re-reports an old one | **Jev** — atom 1 (new_injury_reported) and atom 3 (recurrence_or_reinjury) in Q1 | This is a reading fact. It requires comparing the prose blurb against the player's injury history, which is in the prose itself and in the banked RotoWire archive (71,193 items for 258 players) [packet: §6]. |
| Whether the prose names a mechanism or a recurrence | **Jev** — atom 2 (mechanism_named) and atom 3 (recurrence_or_reinjury) in Q1 | A mechanism ("rolled ankle") is a fact stated in prose. A recurrence is a fact stated in prose. Both require reading. |
| Rest / back-to-back pattern | **Split:** the schedule fact is **code**; the prose fact is **Jev** | Whether the game is the second of a back-to-back is a deterministic computation from the banked schedule. Whether the prose *cites* rest or fatigue as a reason is a reading fact (atoms 6 and 7 in Q1). The two must not be conflated: a player can be on a back-to-back without the prose citing it, and the prose can cite fatigue without a back-to-back. |
| The player's recent minutes trend | **Code** | A deterministic computation from banked box-score masters [packet: §6]. Atom 8 in Q1 (minutes_trend_down) is code. Asking Jev to compute a minutes trend from prose is a waste of a question. |

**Additional atoms the design adds (beyond the packet's five):** Atom 4/5 (designation_worsened / designation_improved) are the code facts that make the designation-change candidate operational. Atom 9 (uncertainty_language) is a Jev fact the packet does not name but the current choice's "questionable" option implicitly relies on — the current thresholds treat P(questionable) ≥ 0.40 as an uncertainty signal [packet: §3, DEC-02], and uncertainty_language is the atomic fact behind that signal.

**Not knowable from what we bank:** (1) Whether the prose *caused* the designation change (as opposed to reporting it). The prose and the report are both banked, but causation between them is not observable. (2) Whether the player will actually sit, as opposed to whether the signals point that way. The realized outcome is banked (7,905 player-games with realized outcomes) [packet: §6], so the *accuracy* of the flag is measurable, but the flag itself is a prediction, not a fact. (3) The precise time the prose was published within the day. Prose timestamps are day-granular only (100% are a midnight fallback) [packet: §6]. This is the lead-time ceiling (see Q2(c)).

## Q2(b) — Deterministic Ordered Logic, and What the Flag Is For

**The logic** is in Q1, DEC-02 Group B, R0–R6. It produces a three-valued flag: SIT-LIKELY, UNCERTAIN, AVAILABLE.

**What the flag is for — the candidate consumer, judged on its merits:**

The packet offers as a question (not a premise) a binary corroborating flag inside the divergence monitor's check (ii), which today compares our fair against a trailing empirical rate and treats its evidence as corroborating only [packet: Q2(b)].

**Judgment: YES, this is a real consumer — with two conditions.**

1. **The flag must be binary, not three-valued, at the point of consumption.** The divergence monitor's check (ii) treats its evidence as corroborating only. A three-valued flag (SIT-LIKELY / UNCERTAIN / AVAILABLE) cannot be consumed as corroborating-only evidence without a mapping. The mapping is: SIT-LIKELY = corroborating (the prose supports the divergence direction); UNCERTAIN = neutral (no corroboration either way); AVAILABLE = not corroborating (the prose does not support the divergence direction). The UNCERTAIN value must be treated as "no evidence," not as "evidence against." If the monitor cannot represent a neutral value, the flag must be collapsed to a binary (SIT-LIKELY vs. not-SIT-LIKELY) before it enters check (ii).

2. **The flag must be gated on the calibration check in Q4(b).** The current single-choice distribution scored worse than climatology (log-loss 0.7640 vs 0.6204) [packet: §4 item 5]. A flag built from atoms that have not passed the per-question calibration check would inherit that miscalibration. The flag enters check (ii) only after each atom in Q1 Group B has passed its calibration gate on the RES-13 grading population (7,905 player-games) [packet: §6].

**Other non-pricing consumers that are real:**

| Consumer | What It Consumes | Why It Is Real (and Not Pricing) |
|---|---|---|
| **Card-blocking / usability gate** | The UNCERTAIN value | The current choice already blocks a card when P(questionable) ≥ 0.40 OR (1 − P(no_change)) ≥ 0.35 [packet: §3, DEC-02]. The granular flag's UNCERTAIN value is the same consumer, with a narrower trigger. It blocks a card from being shown as available; it does not change a price. |
| **Human review queue (triage)** | The SIT-LIKELY value | A SIT-LIKELY flag routes the player-game to a human reviewer who checks the official report before the card is published. This is a workflow consumer, not a pricing consumer. |
| **Divergence-monitor audit log** | The full atom vector (all 9 atoms + the code facts) | The atoms are logged alongside the monitor's decision so that a later audit can see *which* fact drove the flag. This is the §1 monitorability benefit: decomposition makes behaviour easier to reason about and monitor [packet: §1]. |
| **Prose-archive quality metric** | The per-atom calibration scores (see Q4(b)) | The atoms' log-loss / Brier scores against realized outcomes are a quality metric for the RotoWire prose archive itself. If new_injury_reported is well-calibrated but mechanism_named is not, that says something about the prose, not just about the classifier. |

**Consumers that are NOT real (and must not be built):** Any consumer that wires the flag, or any atom probability, into pricing, staking, or quote construction. That is closed by the §5 fence [packet: §5]. The soft-α design that would have wired a prose probability into pricing is closed as registered [packet: §5]. The flag is a corroborating / triage / blocking signal only.

## Q2(c) — The Honest Ceiling: Where Decomposition Stops Helping

**The ceiling is the timestamp, not the decomposition.** Lead time measured a median of 0 days, and 46.4% of true-positive sit calls flagged ≥ 1 day before the first official Out edition against a 50% bar [packet: §4 item 5]. The prose timestamps are day-granular only (100% are a midnight fallback) [packet: §6]. That means:

- **No atom can recover lead time that the timestamp does not contain.** If the prose was published at 11:00 AM but is timestamped at midnight, the classifier cannot know it was published at 11:00 AM. No combination of atoms — however granular — can recover intraday timing from a day-granular timestamp. The atoms can say *what* the prose reports, but they cannot say *when* within the day it was reported.
- **The atoms that cannot recover lead time, no matter how they are combined:** (1) new_injury_reported — it can say the injury is new, but it cannot say when within the day it was reported. (2) mechanism_named — a mechanism does not carry a timestamp. (3) recurrence_or_reinjury — a recurrence does not carry a timestamp. (4) uncertainty_language — uncertainty language does not carry a timestamp. (5) rest_or_load_management and b2b_or_fatigue — rest and fatigue are day-level facts, not intraday facts.
- **The atoms that can help at the day level (but not below it):** designation_worsened / designation_improved (code) — these compare *editions* of the official report, and editions are dated. If the report has multiple editions per day, the edition sequence can recover sub-day lead time at the edition level. That is a code fact, not a Jev fact, and it is the only place where lead time can be recovered below the day. If the official reports are also day-granular, then no lead time below the day is recoverable from any source in the packet.
- **The honest statement:** Decomposition improves *which* sit calls are made (precision at the top end is already 96.1% at P ≥ 0.50 and 97.3% at P ≥ 0.80 [packet: §4 item 5]) and *why* they are made (the atoms are diagnosable). It does not improve *when* they are made, because the "when" is in the timestamp, not in the prose. The 46.4% vs. 50% lead-time bar [packet: §4 item 5] cannot be closed by decomposition alone. It can only be closed by a data ask: intraday prose timestamps, or intraday official-report editions.

**Data ask (lead time):** Intraday timestamps for the RotoWire prose items, or intraday editions of the official injury reports. Without one of those, the lead-time bar is not closable. This is a data ask, separately from the design (§1, How to answer).

---

# Q3. The Backtest Loop, Operationalized

## Q3(a) — What Counts as a Miss, Per Build

A miss is defined at three levels. All three are recorded; they are not the same kind of miss and they do not enter the suite the same way (see Q3(d)).

| Miss Level | Definition | Applies To |
|---|---|---|
| **L1 — Wrong final disposition** | The route's final disposition (quarantine / block / suspend / clear / accept) differs from the fixture label. | All builds. This is the primary miss. |
| **L2 — Right disposition, wrong rule** | The final disposition matches the fixture label, but it was reached through a rule whose atomic answers were wrong (e.g., the disposition was correct because two wrong atoms cancelled out, or because a rule fired on a misread atom). | All builds. This is a latent miss — the disposition is right for the wrong reason, and the next fixture item with the same misread will be wrong. |
| **L3 — Threshold-margin miss** | A probability is on the wrong side of a rule threshold, regardless of whether the final disposition is wrong. A probability within a stated margin of the threshold is a *near miss* and is recorded separately. | All builds. The margin is **0.05** — a probability within 0.05 of a rule threshold is a near miss. [Argon estimate — basis: 0.05 is half the 0.10 gap between the 0.70 and 0.80 bars used in Q1; it is a design choice, not a packet number]. |

**Per-build L1 definitions:**

| Build | L1 Miss (wrong final disposition) |
|---|---|
| DEC-01 | Quarantine on a fixture item labelled "consistent," or "consistent" on a fixture item labelled "divergent." Fixture: the DEC-01 fixture eval (precision/recall 1.0, clean false-flag 0%) [packet: §3, DEC-01]. |
| DEC-02 Goalie | Confirmed on a fixture item where the goalie did not start, or not-confirmed where the goalie did start. |
| DEC-02 Status | SIT-LIKELY on a player-game where the player played, or AVAILABLE on a player-game where the player sat. UNCERTAIN is not a miss — it is a fail-closed disposition. |
| DEC-02 N2 | Witness OFF on a normal blurb (200 normal blurbs in the fixture) [packet: §6], or witness ON on a disruption item (50 disruption items) [packet: §6]. |
| DEC-02 N6 | Suspend on a pp_only_change item (the tested invariant: pp_only never suspends) [packet: §3, DEC-02, N6], or not-suspend on a line_shuffle or promotion_demotion item. |
| DEC-03 | Block on a clean claim (50 clean claims in the 100-claim fixture) [packet: §6], or clear on a contradicted / unsupported / stale / wrong_scope claim (22 + 10 + 9 + 9 = 50 non-clean claims) [packet: §6]. |
| DEC-04 Explanation | Reject on a clean explanation, or pass on an explanation that cites an unlisted factor. Fixture: the publication-gate eval (hallucination rejection 100%, clean false-rejection 0%) [packet: §3, DEC-04]. |
| DEC-04 Social | Reject on a compliant draft, or pass on a tout draft. |
| DEC-04 Weather | No flag on a shift item, or a flag in the wrong direction. Fixture: the 90-day backtest harness [packet: §3, DEC-04]. |
| DEC-05 | Accept-for-triage on a fixture item whose scope is genuinely unknown, or quarantine on a fixture item whose scope is determined and whose stat matches. Fixture: 660 labels [packet: §6]. |
| DEC-06 | Quarantine on a control item (false-quarantine), or no-quarantine on a correction item (25 items) [packet: §6]. |

## Q3(b) — Versioning and Re-Backtesting (The Regression Rule)

**Versioning scheme:**

- Every question set is versioned as `DEC-XX.vN` (e.g., `DEC-03.v1` is the current 5-atom set; `DEC-03.v2` is the 11-atom set in Q1). Every decision-logic version is versioned as `DEC-XX.logic.vN`. The two are versioned separately because a question-set change and a logic change are different changes with different backtest implications.
- A version is a triple: (question-set version, logic version, threshold table). The threshold table is a separate artifact — a change to a single threshold is a new logic version, not a new question-set version.
- Every fixture run records the triple that produced it. A run that does not record its triple is not a backtest; it is an anecdote.

**The regression rule (the adoption rule):**

A new logic version is adopted **only if all three conditions hold**:

1. **Total fixture error does not increase.** Total error = (L1 misses) + (0.5 × L3 near misses). [Argon estimate — basis: near misses are weighted at half a miss because they are not yet wrong dispositions but indicate threshold fragility]. If total error increases by any amount, the version is rejected.
2. **No previously passing class regresses past its bound.** For each fixture class (e.g., DEC-03's clean claims, DEC-06's controls, DEC-02 N2's normal blurbs), the class error rate must not increase by more than **2 percentage points** from the previous version's class error rate. [Argon estimate — basis: 2 points is the smallest change that is meaningful on a 50-item class (1 item = 2 points on 50 items); on a 9-item class, 1 item = 11 points, so the bound is not meaningful there — see Q3(c)]. If any class regresses by more than 2 points, the version is rejected, even if total error decreases.
3. **No previously passing item flips to failing for a reason unrelated to the fix.** This is the per-item regression check: the set of items that passed under the old version and fail under the new version must be empty, unless each such item is explained by the intended fix (i.e., the item was passing for the wrong reason — an L2 miss under the old version — and the new version correctly fails it). An unexplained flip is a rejection.

**How the loop runs (the §1 loop, operationalized):**

1. A miss (L1, L2, or L3) is handed over with its expected outcome (the fixture label) and its full atom vector (every atom's probability, not just the final disposition).
2. The miss is added to the test suite as a regression case. The suite is append-only: a case is never removed, even if a later version passes it. A case that passes under a new version stays in the suite as a regression guard.
3. The decision logic is adjusted (a threshold is moved, a rule is reordered, or an atom is re-worded — see Q4(b) for the re-wording path). The adjustment is recorded as a new logic version with a written reason: "fixes case X by [change], because [atom Y was misreading fact Z]."
4. The new logic is backtested on the *entire* fixture (not just the new case). The backtest reports total error, per-class error, and the per-item flip list.
5. The regression rule (above) decides adoption. If the version is rejected, the adjustment is reverted and a different adjustment is tried. If it is adopted, it becomes the new shadow version.

**What the §1 loop gets wrong if run naively:** The packet's §1 says "the LLM adds it to a test suite, adjusts the decision logic, and backtests the new logic on old cases" [packet: §1]. If the LLM adjusts the logic by fitting the new case alone (e.g., by moving a threshold to just above the new case's probability), it will overfit. The regression rule above is the guard against that: a fix that helps one case but breaks two old cases is rejected, even if the LLM proposes it.

## Q3(c) — Pass Bars for the Redesigned Question Sets

The bars below are set relative to the current sets' measured fixture results in §3–§4. A redesigned set must clear its bar on its fixture **before it replaces the current set in shadow**. "In shadow" means the new set runs alongside the old set and its dispositions are logged but not acted on; the old set remains the operative set until the new set clears its bar.

| Build | Current Measure Result [packet] | Pass Bar for Redesigned Set (must clear before replacing current set in shadow) |
|---|---|---|
| DEC-01 | Fixture eval PASS (precision/recall 1.0, clean false-flag 0%) [packet: §3, DEC-01] | **Preserve the PASS.** Precision 1.0, recall 1.0, clean false-flag 0%. The redesigned set must not regress the PASS. If it does, it is rejected. |
| DEC-02 Goalie | No fixture result stated in the packet [packet: §3, DEC-02] | **No bar.** The question is unchanged, so no new bar is needed. |
| DEC-02 Status | Sit calls at P ≥ 0.50 were 96.1% precise (1,071 calls); at P ≥ 0.80, 97.3% precise (931 calls); recall 0.418; log-loss 0.7640 vs climatology 0.6204; lead time 46.4% vs 50% bar, median 0 days [packet: §4 item 5] | **Precision:** SIT-LIKELY precision ≥ 96.1% (the current P ≥ 0.50 precision). **Recall:** SIT-LIKELY recall ≥ 0.418 (the current recall). **Calibration:** per-atom log-loss must beat the fact's base rate (see Q4(b)) — the aggregate log-loss bar is not set here because the flag is not a probability stream. **Lead time:** no bar (see Q2(c) — lead time is not closable by decomposition). |
| DEC-02 N2 | No fixture result stated in the packet for the current set [packet: §3, DEC-02, N2] | **Witness-off recall ≥ 90% on the 50 disruption items, and witness-off false-positive rate ≤ 5% on the 200 normal blurbs.** [Argon estimate — basis: 90% recall is the DEC-06 bar (23/25 = 92%) rounded down for a 50-item fixture; 5% false-positive is the DEC-03 clean false-block bar (≤ 5%)]. |
| DEC-02 N6 | No fixture result stated in the packet for the current set [packet: §3, DEC-02, N6] | **Suspend recall ≥ 90% on line_shuffle + promotion_demotion items (43 + 130 = 173 items), and suspend rate 0% on pp_only_change items (59 items, the tested invariant).** [Argon estimate — basis: 90% is the DEC-06 recall bar; 0% on pp_only is the stated invariant]. |
| DEC-03 | Clean false-block 44% at bulk batching (92% in an earlier bulk configuration) against a ≤ 5% bar; recall 100% [packet: §4 item 1] | **Clean false-block ≤ 5% (the existing bar) AND recall ≥ 95% on the 50 non-clean claims.** The recall bar is set at 95%, not 100%, because the current 100% recall was achieved at the cost of a 44% false-block rate — a redesigned set that trades 5 points of recall for 39 points of false-block improvement is a better classifier. [Argon estimate — basis: 95% is 100% minus the 5-point trade the false-block fix requires; it is a design choice, not a packet number]. |
| DEC-04 Explanation | Eval PASS (hallucination rejection 100%, clean false-rejection 0%) [packet: §3, DEC-04] | **Preserve the PASS.** Hallucination rejection 100%, clean false-rejection 0%. |
| DEC-04 Social | No fixture result stated in the packet [packet: §3, DEC-04] | **No bar can be set from the packet.** A fixture must be built before a bar is set. See "Fixtures too small" below. |
| DEC-04 Weather | Shift recall 18%, direction 50% [packet: §3, DEC-04] | **Shift recall ≥ 40% AND direction ≥ 70%.** [Argon estimate — basis: 40% is roughly double the current 18% recall; 70% direction is the minimum at which a direction flag is better than a coin flip by a margin that matters for a widen/pause gate]. If the redesigned set does not clear both, it stays in telemetry and the weather reader is not promoted to a gate. |
| DEC-05 | 0 accepted, quarantine reduction 0% against a 30% bar; stat agreement 99.24% [packet: §3, DEC-05] | **Quarantine reduction ≥ 30% (the existing bar) AND triage acceptance precision ≥ 95%.** The acceptance rate should recover toward the stat-agreement rate, but the bar is set on quarantine reduction (the stated metric), not on acceptance rate. |
| DEC-06 | Fixture recall 22/25 against a ≥ 23/25 bar (0.88 vs 0.90); control false-quarantine 0.0 [packet: §3, DEC-06] | **Recall ≥ 23/25 (the existing bar) AND control false-quarantine 0.0 (preserve).** The redesigned set must close the one-item gap without introducing a false quarantine. |

**Fixtures too small to carry a bar:**

| Fixture / Class | Size [packet] | What To Do Instead |
|---|---|---|
| DEC-03's 9-count classes (unsupported 10, stale 9, wrong_scope 9) | 9–10 items each [packet: §6] | **No per-class bar.** The per-class error bars on the 9-count classes are wide [packet: §6]. Report per-class results descriptively (e.g., "stale: 7/9 correct") but do not set a pass/fail bar on any 9-item class. The bar is set on the aggregate (clean false-block ≤ 5% and non-clean recall ≥ 95%) and on the 22-item contradicted class, which is large enough for a bar (contradicted recall ≥ 90%). |
| DEC-02 N2's completed_early class | 2 items [packet: §6] | **No bar.** 2 items cannot carry a bar. Report the 2 items descriptively. If both are missed, that is a signal to investigate, not a pass/fail. |
| DEC-02 N6's no_change class | 9 items [packet: §6] | **No per-class bar.** Report descriptively. The bar is set on the aggregate suspend recall and the pp_only invariant. |
| DEC-06's fixture | 25 items [packet: §6] | **The bar is set (23/25), but it is fragile.** One item is 4 percentage points on a 25-item fixture. A redesigned set that scores 22/25 is not "close" — it has failed the bar by the same margin as the current set. Do not round 22/25 up to a pass. The next evidence is the 500-item negative corpus / live shadow [packet: §3, DEC-06] and the 31 real corrections from the 5,353-record first-pass capture [packet: §6] — those are the populations that can carry a bar after the fixture. |

## Q3(d) — Combination-Wrong vs. Atom-Wrong Misses

**They do not enter the suite the same way.**

| Miss Type | How It Enters the Suite | What Changes |
|---|---|---|
| **Combination-wrong miss** (all atomic answers were "correct" but the combination was wrong) | Entered as a **logic case**. The case records the full atom vector and the fixture label, with a note: "atoms correct, logic wrong." The case is tagged `logic-only`. | Only the decision logic changes (a rule is reordered, a threshold is moved, or a rule is added). The question set does NOT change. A logic-only case must not trigger a re-wording of any atom. |
| **Atom-wrong miss** (one atom misread the text) | Entered as an **atom case**. The case records the full atom vector, the fixture label, and the specific atom that misread, with a note: "atom X misread fact Y as Z." The case is tagged `atom-X`. | The atom is re-worded and re-tested (see Q4(b)), OR the atom's threshold is moved, OR the atom is dropped. The logic does not change unless the atom change requires it. The re-worded atom is backtested on the entire fixture, not just the new case. |

**Why the distinction matters:** If a combination-wrong miss triggers an atom re-wording, the atom that was correct gets changed, and the next fixture item that relied on that atom's correct reading will now be misread. That is how a fix for one miss silently breaks previously passing cases. The tag (`logic-only` vs. `atom-X`) is the guard: a `logic-only` case may only change the logic; an `atom-X` case may only change atom X (and, if necessary, the logic that consumes X).

**The §1 loop, corrected:** The packet's §1 says "the LLM adds it to a test suite, adjusts the decision logic, and backtests the new logic on old cases" [packet: §1]. The correction is: the LLM must first *diagnose* whether the miss is logic-only or atom-wrong, tag it accordingly, and then adjust only the layer the tag permits. A miss that is not diagnosed is not added to the suite — it is added to a triage queue for human diagnosis.

---

# Q4. Calibration Handling

## Q4(a) — Where a Probability Is Consumed *As a Probability* vs. As a Coarse Rule Input

| Build | Consumed As a Probability (thresholded in a rule, compared across items, accumulated) | Consumed Only As a Coarse Rule Input (above/below a bar) |
|---|---|---|
| DEC-01 | **Neither.** The atoms are thresholded at 0.20 in R1 (above/below a bar). No probability is compared across items or accumulated. | **All 11 atoms.** Each atom is a coarse rule input: P ≥ 0.20 → quarantine, else not. |
| DEC-02 Goalie | **Neither.** The noul is thresholded at 0.90 in R1. | **goalie_starts.** Above/below 0.90. |
| DEC-02 Status | **Neither (in the flag).** The flag is a three-valued disposition, not a probability. The atoms are thresholded in R1–R5. | **All 9 atoms.** Each is a coarse rule input. The flag itself is not a probability and must not be treated as one. |
| DEC-02 N2 | **Neither.** The atoms are thresholded at 0.80 in R1–R5. | **All 6 atoms.** |
| DEC-02 N6 | **Neither.** The atoms are thresholded at 0.80 / 0.10 / 0.50 in R1–R5. | **All 7 atoms.** |
| DEC-03 Stage 1 | **Neither.** The atoms are thresholded in R1–R6. | **All 11 atoms.** |
| DEC-03 Stage 2 | **Neither.** The atoms are thresholded at 0.50 in R1. | **All 3 atoms.** |
| DEC-04 Explanation | **Neither.** The atoms are thresholded at 0.50 in R1. | **All 5 atoms.** |
| DEC-04 Social | **Neither.** The atoms are thresholded at 0.70 / 0.80 in R1–R2. | **All 10 atoms.** |
| DEC-04 Weather | **Telemetry only.** The atoms are thresholded in R1–R3 to produce a flag. The flag is not a probability. | **All 7 atoms.** |
| DEC-05 | **Neither.** The atoms are thresholded at 0.95 / 0.80 / 0.50 in R1–R3. | **All 8 atoms.** |
| DEC-06 | **Neither.** The atoms are thresholded at 0.80 / 0.70 / 0.60 in R1–R2. | **All 7 atoms.** |

**The principle:** Under the granular design, **no returned probability is consumed as a probability anywhere in the decision logic.** Every probability is consumed only as a coarse rule input (above or below a bar). This is deliberate. The one fully graded probability stream scored worse than climatology (log-loss 0.7640 vs 0.6204) [packet: §4 item 5]. A probability stream that is worse than climatology cannot be consumed as a probability — it can only be consumed as a coarse signal. The granular design makes that explicit: the atoms are rule inputs, not probability streams.

**The exception (telemetry):** The per-atom probabilities are *logged* as probabilities for the calibration check in Q4(b). Logging is not consumption. The calibration check compares the logged probabilities against realized outcomes; it does not feed a decision.

## Q4(b) — Per-Question Calibration Check (The Inclusion Gate)

**The check:** For each atomic question, compute its **log-loss** and its **Brier score** against its realized fact rate on the fixture, and compare both to the fact's **base rate** (the climatology baseline).

- **Log-loss:** −[y × log(p) + (1 − y) × log(1 − p)], averaged over the fixture items, where y is the realized fact (1 if the fact is true, 0 if false) and p is the atom's returned probability. The base-rate log-loss is the log-loss of a constant predictor that always predicts the fact's base rate.
- **Brier score:** (p − y)², averaged over the fixture items. The base-rate Brier score is the Brier score of a constant predictor that always predicts the fact's base rate.
- **The fact's base rate** is the fraction of fixture items where the fact is true. It is computed from the fixture labels, not from the classifier's output.

**The bar (the inclusion gate):** An atomic question is included in a set **only if both** conditions hold:

1. Its log-loss is **better than (lower than)** the base-rate log-loss by at least **0.05 nats**. [Argon estimate — basis: 0.05 nats is the smallest improvement that is meaningful on a 50–100 item fixture; it is a design choice, not a packet number].
2. Its Brier score is **better than (lower than)** the base-rate Brier score by at least **0.02**. [Argon estimate — basis: 0.02 is the smallest improvement that is meaningful on a 50–100 item fixture; it is a design choice, not a packet number].

**What happens to a question that fails:**

| Outcome | Action |
|---|---|
| Fails both log-loss and Brier | **Dropped.** The question is removed from the set. Its fact is either covered by another atom or left to the default (fail-closed) disposition. |
| Fails one of the two (e.g., passes log-loss but fails Brier) | **Re-worded and re-tested.** The question is re-worded once, with a written reason for the re-wording, and re-tested on the fixture. If it still fails after one re-wording, it is dropped. |
| Passes both but is close to the bar (within 0.02 nats of the log-loss bar, or within 0.01 of the Brier bar) | **Demoted to telemetry.** The question is asked and logged, but its probability does not feed any decision rule. It is monitored for calibration drift. If it improves, it can be promoted back. If it degrades, it is dropped. |
| Passes both comfortably | **Included.** The question feeds its decision rule(s). |

**Per-build application:**

- **DEC-03:** Every atom must pass the gate on the 100-claim fixture. The atoms that are most likely to fail are the scope atoms (6, 7, 8) and the stale atoms (9, 10), because scope and staleness are the hardest facts to read from an evidence chain. If a scope atom fails, it is dropped and the scope decision falls back to the deterministic pre-stage (which already handles literal numbers).
- **DEC-05:** The scope_unknown atom (atom 7) has already failed in practice — it returned > 0.10 on all 660 items [packet: §4 item 2]. Under the gate, it would be dropped as a decision input (which Q1 already does — it is demoted to a diagnostic). The six positive scope atoms must each pass the gate on the 660-label fixture.
- **DEC-06:** The correction_occurred atom must pass the gate on the 25-item fixture. The 25-item fixture is small; the gate is applied, but the bar is interpreted with the small-sample caveat in Q3(c). The 31 real corrections from the 5,353-record capture [packet: §6] are the larger population for the gate after the fixture.
- **DEC-02 Status:** Every Jev atom must pass the gate on the RES-13 grading population (7,905 player-games) [packet: §6]. This is the largest population in the packet and the most reliable gate. The code atoms (4, 5, 8) are not gated — they are deterministic computations, not probabilities.

## Q4(c) — Does Decomposition Change the Calibration Burden?

**Short answer: Yes, it makes the burden more forgiving per atom, but it creates a new burden at the chain level. The argument breaks where atoms' errors compound.**

**Why a thresholded atomic noul is more forgiving than a thresholded conclusion distribution:**

1. **A conclusion distribution must be calibrated across its entire range.** The DEC-02 Status `choice` returns a distribution over four options (confirmed / questionable / scratched_out / no_change) [packet: §3, DEC-02]. For that distribution to be usable as a probability stream, it must be calibrated at every probability level — a P(scratched_out) of 0.30 must mean a 30% sit rate, a P of 0.80 must mean an 80% sit rate, and so on. The graded stream scored worse than climatology (log-loss 0.7640 vs 0.6204) [packet: §4 item 5], which means it was not calibrated at any level.
2. **A thresholded atomic noul must be calibrated only at its threshold.** If an atom is thresholded at 0.80, the only calibration question that matters is: when the atom returns P ≥ 0.80, how often is the fact true? And when it returns P < 0.80, how often is the fact false? The atom's behaviour at P = 0.30 or P = 0.50 does not matter, because no rule fires there. This is a much weaker calibration requirement.
3. **A narrow fact is easier to calibrate than a broad conclusion.** "Did the venue's text state that overtime counts?" is a narrower fact than "Is this claim supported?" A narrower fact has a clearer ground truth, which makes both the atom's reading and the calibration check more reliable.

**Where the argument breaks — compounding:**

The per-atom forgiveness is real, but it is bought at the price of chain-level compounding. There are two compounding modes:

| Compounding Mode | How It Works | Numeric Illustration |
|---|---|---|
| **OR-chain (false-positive compounding)** | If a gate blocks/quarantines when *any* atom fires, the false-positive rate compounds across atoms. Each atom contributes its own false-positive rate, and the gate fires if any one of them is wrong. | If each atom has a per-atom false-positive rate of α, the combined false-positive rate is approximately K × α for K independent atoms (for small α). At α = 0.02 per atom, 1 atom yields 2% false blocks, whereas 11 independent atoms yield 19.9% [Argon estimate — basis: 1 − 0.98^11 = 0.1993]. This is the DEC-01 / DEC-03 / DEC-04 risk: 11 atoms at 2% each is a 20% false-block rate, which is worse than the 5% bar DEC-03 must clear. |
| **AND-chain (recall decay)** | If a rule requires *all* atoms to clear high thresholds simultaneously, the joint recall is the product of the individual recalls. Each atom that must fire is another chance to miss. | If each atom has 92% recall, three atoms in an AND-chain yield only 77.9% joint recall [Argon estimate — basis: 0.92^3 = 0.7787]. This is the DEC-06 R1 risk: R1 requires four atoms to fire (correction_occurred ≥ 0.80 AND player_specific ≥ 0.70 AND stat_specific ≥ 0.70 AND magnitude_material ≥ 0.60). If each has 92% recall, the joint recall is 71.6% [Argon estimate — basis: 0.92^4 = 0.7164]. |

**The compounding guard:** The OR-chain risk is mitigated by the per-atom calibration gate in Q4(b) — an atom with a 2% false-positive rate is not the same as an atom with a 10% false-positive rate, and the gate ensures each atom's false-positive rate is low. The AND-chain risk is mitigated by R2 fallbacks (e.g., DEC-06 R2 fires on a named kind even if correction_occurred is just below 0.80) and by keeping AND-chains short (no rule in Q1 requires more than four atoms, and most require two or three).

**The honest statement:** Decomposition does not eliminate the calibration burden. It *moves* it: from "calibrate one broad distribution across its entire range" to "calibrate many narrow atoms at their thresholds, and manage the compounding across the chain." The second burden is more tractable because each atom's calibration is checkable on a fixture (Q4(b)) and each chain's compounding is computable (the table above). But it is not zero. A design that splits into 74 atoms without the Q4(b) gate and without the compounding analysis would be worse than the current 25-question design, not better.

---

# Q5. Question Budget and Cost Shape

## Q5(a) — Per-Build Question Counts: Where Splitting Stops Paying

| Build | Current Count | New Count | Where Splitting Stops Paying |
|---|---|---|---|
| DEC-01 | 5 | 11 | **Monitorability.** 11 atoms is the right count because each atom is a distinct divergence dimension in the rule texts. Splitting further (e.g., splitting "postponement cutoff" into "cutoff in hours" vs. "cutoff in days") would add atoms that are not distinct facts in the texts. The stop point is: one atom per distinct fact the texts state. |
| DEC-02 Goalie | 1 | 1 | **Already atomic.** No split. |
| DEC-02 Status | 1 | 9 | **Accuracy.** 9 atoms is the right count because each atom is a distinct fact about the player-game. Splitting further (e.g., splitting "mechanism_named" into "mechanism is ankle" vs. "mechanism is knee") would add atoms that are not decision-relevant — the mechanism's *identity* does not change the flag, only whether a mechanism is named. |
| DEC-02 N2 | 2 | 6 | **Accuracy.** 6 atoms is 5 disruption classes + 1 speculation guard. Splitting further (e.g., splitting "postponed" into "postponed by weather" vs. "postponed by other cause") would add atoms that do not change the disposition — the witness is off either way. |
| DEC-02 N6 | 3 | 7 | **Compounding (Q4(c)).** 7 atoms is the right count. Adding more atoms to the AND-chain in R1–R2 would decay recall (see Q4(c)). The stop point is: the AND-chain must not exceed 4 atoms. |
| DEC-03 Stage 1 | 5 | 11 | **Monitorability.** 11 atoms is the right count because each atom is a distinct failure class. Splitting further (e.g., splitting "missing_named_fact" into one atom per fact in the claim) would make the question set depend on the claim's length, which breaks batching (see Q5(c)). |
| DEC-03 Stage 2 | 1 | 3 | **Accuracy.** 3 atoms is the right count: same span, no qualifier, load-bearing. A fourth atom (e.g., "is the slice the *only* evidence?") would not change the disposition. |
| DEC-04 Explanation | 1 | 5 | **Input size.** 5 atoms is the cap. More than 5 factors means the explanation is too complex to verify, and it is rejected deterministically (see Q1, DEC-04). |
| DEC-04 Social | 1 | 10 | **Monitorability.** 10 atoms is the right count because there are roughly ten banned framings [packet: §3, DEC-04]. Splitting further (e.g., splitting "guarantee" into "guaranteed" vs. "guarantee") would add atoms that are the same fact in different words. |
| DEC-04 Weather | 2 | 7 | **Accuracy.** 7 atoms is the right count. The weather reader's weakness (recall 18%) [packet: §3, DEC-04] is a signal problem, not a question-count problem. Adding more atoms beyond 7 would not fix a signal that is not in the cycles. |
| DEC-05 | 3 | 8 | **Accuracy.** 8 atoms is the right count: 6 positive scope facts + scope_unknown (diagnostic) + stat_matches_parser. Splitting further (e.g., splitting "scope_is_period" into "quarter" vs. "half" vs. "period") would add atoms that do not change the triage disposition. |
| DEC-06 | 3 | 7 | **Compounding (Q4(c)).** 7 atoms is the right count. The AND-chain in R1 has 4 atoms; that is the maximum. Adding an 8th atom to R1 would decay recall below the 23/25 bar. |
| **Total** | **25** | **74** | — |

**The general stop rule:** Splitting stops paying when (1) the next split does not change any disposition (the new atom's answer cannot flip a rule), (2) the next split adds an atom to an AND-chain that would push joint recall below its bar, or (3) the next split makes the question set depend on the input's length (which breaks batching). Rivet's classifiers run 2–13 questions each [packet: §1]. The redesigned sets run 1–11 questions per build (DEC-03 Stage 1 at 11 is the largest; DEC-04 Social at 10 is second). No build exceeds Rivet's 13-question maximum, which is a useful sanity check: if a build needed more than 13 atoms, that would be evidence that the build's input is too broad for a single classifier and should be split into two classifiers.

## Q5(b) — Is There Any Build Where the Honest Answer Is *Fewer* Questions Than Today?

**Yes. Two builds.**

| Build | Current Count | New Count | Why Fewer (or Why the Count Is Misleading) |
|---|---|---|---|
| **DEC-06** | 3 | 7 (but 1 deleted) | The *mirrored pair* is the case the packet names: does the second, complementary question earn its place, or is it one question asked twice? **Answer: it is one question asked twice, and it is deleted.** The no_correction atom is the complement of correction_occurred. P(no_correction) is 1 minus P(correction_occurred) in any well-calibrated model. The current rule quarantines iff P(correction) ≥ 0.80 OR P(no_correction) < 0.25 [packet: §3, DEC-06]. The second clause adds no information — it is the same fact thresholded from the other side. Deleting it reduces the *effective* question count by one, even though the total count rises from 3 to 7 because three kind atoms and three matching/materiality atoms are added. The honest statement is: DEC-06 goes from 2 effective questions (correction_occurred + correction_kind) to 7 atoms, but the mirrored pair is gone. |
| **DEC-02 N2** | 2 (1 choice + 1 noul) | 6 (but 1 deleted in effect) | The current set has a `choice` and a `noul` that overlap: the `choice` names a class, and the `noul` (material_change) bundles the same five classes into one probability [packet: §3, DEC-02, N2]. The `noul` is deleted and replaced by five separate atoms. The *effective* information does not increase by 4 — it increases by 1 (the speculation guard), because the five atoms are the decomposition of the two current questions, not five new facts. |

**The general principle:** A mirrored / complementary pair (X and not-X) is always one question asked twice. A `choice` plus a `noul` that bundles the choice's options is also overlapping. The honest count is the number of *independent* facts, not the number of questions. By that measure, DEC-06 goes from 2 independent facts to 7, and DEC-02 N2 goes from 2 independent facts (class + materiality) to 6 (5 classes + speculation guard). The increase is real, but it is smaller than the raw count suggests.

## Q5(c) — Batching: Does a Granular Design Change the Batching Shape?

**Short answer: No, the batching shape does not change. The per-item question sets get larger, but the call shape stays the same. The cost impact is in input tokens, not in question count.**

**Current batching shape:** Routes already batch many items into one call with per-item question sets [packet: Q5(c)]. One call scores up to 1,000 questions over a shared input at $0.10 per 1M input tokens [packet: §2]. Question count per item is nearly free at our volumes; input size and call count are the cost drivers [packet: §5].

**What changes under the granular design:**

| Aspect | Current | Granular | Cost Impact |
|---|---|---|---|
| Questions per item | 1–5 [packet: Q5(c)] | 1–11 (DEC-03 Stage 1 is the max at 11) | **Negligible.** Output is always zero tokens [packet: §2]. Questions are not billed per question. Going from 5 to 11 questions per item does not change the bill. |
| Questions per call | Up to 1,000 [packet: §2] | Up to 1,000 (unchanged cap) | **Fewer items per call.** If each item now has 11 questions instead of 5, a single call fits fewer items (1,000 / 11 ≈ 90 items per call, vs. 1,000 / 5 = 200 items per call). [Argon estimate — basis: 1,000-question cap per §2, divided by per-item question counts]. This means more calls for the same number of items — but only if the call was previously question-bound. Most calls are input-bound, not question-bound (see below). |
| Input tokens per call | Varies by build | Varies by build (unchanged per item) | **Unchanged per item.** The input is the shared input plus the per-item texts. Adding questions does not add input tokens — the questions are not part of the billed input in the same way the texts are. [Unverified — not in packet: the packet states the input is billed once and output is always zero tokens (§2), but does not state whether question text is billed as input tokens. If question text *is* billed, the cost impact is the question text length × number of questions, which is small relative to the evidence texts]. |
| Call count | Batched per run | Batched per run (unchanged) | **Unchanged, except DEC-03 Stage 2.** Stage 2 is already a two-pass shape [packet: §3, DEC-03]. It stays two-pass. No new two-pass shape is introduced. |

**The DEC-03 input-token problem (the one place where cost matters):**

DEC-03's evidence chains run to 40,000 chars per claim [packet: Q5(c)]. That is the largest shared input in the packet. The granular design does not change the evidence size — the claim plus its evidence chain is the input regardless of how many questions are asked about it. But it does change the *batching* calculus:

- **Current:** 5 questions per claim. A call with 100 claims × 5 questions = 500 questions (under the 1,000 cap). Input tokens: 100 claims × ~40,000 chars ≈ 4,000,000 chars ≈ 1,000,000 tokens. [Argon estimate — basis: 40,000 chars per claim per Q5(c); 4 chars ≈ 1 token is a standard approximation, not a packet number]. At $0.10 per 1M input tokens [packet: §2], that call costs ~$0.10.
- **Granular:** 11 questions per claim (Stage 1). A call with 100 claims × 11 questions = 1,100 questions — **over the 1,000 cap**. The batch must be split: 90 claims per call (90 × 11 = 990 questions). Input tokens per call: 90 × 40,000 chars ≈ 3,600,000 chars ≈ 900,000 tokens ≈ $0.09 per call. Two calls for 100 claims ≈ $0.18, vs. one call at $0.10. **The granular design increases DEC-03's cost by roughly 80% for the same 100 claims, because the question cap binds before the input cap.** [Argon estimate — basis: the arithmetic above; the 4-chars-per-token approximation is not in the packet].

**The fix for DEC-03 (and the general rule):** Batch by *questions*, not by *items*. The batching code should fill a call until it reaches min(1,000 questions, input-token budget), not until it reaches a fixed item count. For DEC-03, that means 90 claims per call instead of 100. For builds with small inputs (DEC-01, DEC-02, DEC-05, DEC-06), the question cap binds first and the batch size is 1,000 / (questions per item). For builds with large inputs (DEC-03), the input-token budget may bind first — but the packet does not state an input-token budget per call, only the 262,144-token context [packet: §2]. If the context is the binding constraint, DEC-03's 40,000-char evidence chains mean ~6 claims per call at 262,144 tokens (6 × 40,000 chars ≈ 240,000 chars ≈ 60,000 tokens — well under context, so context is not binding). [Argon estimate — basis: 262,144-token context per §2; 40,000 chars per claim per Q5(c)].

**Shared atoms across items:** The packet asks whether a granular design introduces shared atoms across items [packet: Q5(c)]. **Answer: No.** Every atom in Q1 is per-item — it asks about *this* claim, *this* player-game, *this* settled row. There is no atom that is shared across items, because there is no fact that is shared across items in the inputs §3 names. A shared atom would require a fact that is true of the batch as a whole (e.g., "is this batch from the same day?"), and no such fact is decision-relevant. The batching shape stays per-item atoms, batched into one call.

**Two-pass shapes:** DEC-03's Stage 1 / Stage 2 is the only two-pass shape in the packet [packet: §3, DEC-03]. It stays two-pass. No other build needs a two-pass shape, because no other build has a confirmation prong that depends on Stage 1's output. A two-pass shape is justified only when the second pass's *input* depends on the first pass's *output* (as in DEC-03, where Stage 2's slices depend on which span Stage 1 flagged). If the second pass's input does not depend on the first pass, it is not a two-pass shape — it is just a larger single pass.

---

## Consolidated Data Asks

| # | Data Ask | Which Build / Atom | Why It Is Needed |
|---|---|---|---|
| D1 | Intraday timestamps for RotoWire prose items | DEC-02 Status (lead time) | Prose timestamps are day-granular only (100% midnight fallback) [packet: §6]. Without intraday timestamps, lead time cannot be recovered (see Q2(c)). |
| D2 | Intraday editions of official injury reports (or confirmation that reports are day-granular) | DEC-02 Status (lead time) | If reports have multiple editions per day, the edition sequence can recover sub-day lead time at the edition level (see Q2(c)). |
| D3 | A fixture for the DEC-04 Social check (compliant vs. tout drafts) | DEC-04 Social (Q3(c) bar) | No fixture result is stated in the packet for the social check [packet: §3, DEC-04]. A bar cannot be set without a fixture. |
| D4 | Banked NHL morning-skate prose (for the N6 line verifier) | DEC-02 N6 | All 241 N6 items are seeded from verified line diffs; no banked NHL morning-skate prose exists [packet: §6]. The atoms in Q1 are written for prose, but the fixture is seeded from diffs. The backtest will measure the atoms against diff-seeded prose, not real prose. |

**No other data asks.** Every other atom in Q1 is grounded in the inputs §3 names.

---

### FOLLOW-UP ANSWER (plain-text restatement of the garbled Q4(c) cells, verbatim, clearly marked)

Q4(c), Item 1: OR-Chain False-Positive Compounding

Formula: When a gate blocks or quarantines if any of K independent atoms fires (such as DEC-01's 11 atoms, DEC-03's non-conflict prongs, or DEC-04's 4 to 5 atoms), and each atom has a per-atom false-positive rate of alpha, the combined false-positive rate is one minus the result of raising one minus alpha to the power of K, which is approximately K times alpha for small values of alpha.

Numeric example: At a per-atom false-positive rate of 0.02 (2 percent), 1 atom yields 2 percent false blocks, whereas 11 independent atoms yield 19.9 percent false blocks [Argon estimate -- basis: one minus 0.98 raised to the 11th power is 0.1993, or 19.9 percent].

Q4(c), Item 2: AND-Chain Recall Decay

Formula: When a rule requires all K independent atoms to clear high thresholds simultaneously (for example, atom A at least 0.80 AND atom B at least 0.80 AND atom C at least 0.80), the joint recall is the product of the individual atom recalls; when every atom has the same recall rate r, the joint recall is r raised to the power of K.

Numeric example: Three independent atoms each with 92 percent recall (0.92) yield only 77.9 percent joint recall [Argon estimate -- basis: 0.92 raised to the 3rd power is 0.7787, or 77.9 percent].

---

End of verbatim answer. No analysis of my own has been added to the answer above.
