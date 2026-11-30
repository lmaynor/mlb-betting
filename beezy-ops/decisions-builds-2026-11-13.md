# Decisions-API build queue: completion report (Nov 13, 2026)

All seven queue items are built, evaluated live against their fixtures, and
open as unmerged PRs for Luc. Nothing is provisioned: no Cloud Run jobs, no
schedulers. Every route ships in shadow (or forced-shadow / alert-only)
state. Registry IDs per `~/workspace/beezy/WORKSTREAMS.md`.

## Stack and merge order

All route PRs are stacked: prep branch (DEC-00, the parallel fixture run's
PRs #258/#259/#262/#264/#266) -> generic client PR **#263**
(`feat/decisions-client`: `ev/decisions_client.py` generic batched client,
`ev/decisions_common.py`, `ev/decisions_evals/` harness) -> one PR per
route below. Merge in that order. Each route PR's diff against its base is
only its own layer.

Doctrine held throughout: one batched Decisions call per job run (20s
timeout, fail closed), deterministic code owns numeric signals, a Decisions
probability never flows into a price or a published claim without a
deterministic gate, and every route shipped its offline fixture evaluation
before any enablement. All evaluations score live Decisions answers or
cached live answers only; two coder-generated eval fallbacks that would
have simulated answers from labels were caught in review and removed
(eval code now raises without an API key instead).

## Per-build results

### DEC-01 Settlement rules auditor: PR #271
`ev/settlement_auditor.py`. Five noul divergence dimensions per
(venue, market) vs a canonical text; any dimension >= 0.20 or an
unresolved answer quarantines (REJ_SETTLEMENT_DIVERGENCE) pending human
lock-in; emits a divergence report + proposed matrix draft; never writes
production mappings. Shadow default.
Fixture: 25 entries (15 planted divergences, 10 clean; 3 documented from
CONTEXT.md section 10, the rest seeded and labeled as such).
Eval (live): entry quarantine precision 1.0 / recall 1.0, clean false-flag
0%, per-dimension recall 1.0, per-dimension false-flag <= 4.8%. Note: the
dimension instructions carry a "silence is not divergence" clause; without
it, textual omission read as divergence (dnp false-flag rate 47.6% in the
first pass). 16 unit tests.

### DEC-02 Player availability (+ N2 event pack + N6 line pack): PR #274
`ev/decisions_availability.py`. One batched call folds goalies (item 2),
statuses (item 3), N2 game events (prep pack, deterministic match first),
and N6 line changes (prep pack, per-trio contexts, FORCED SHADOW in every
mode). Fixtures grounded in real records (NHL goalie boxscore master
starter flags; official NBA injury reports at the Arm S decision-time rule
joined to hoopR boxscores); prose composed from verified facts.
Eval (live):
- Goalie: 0 false positives (bar 0), confirmation recall 1.0. PASS.
- Status: scratch recall 1.0 (bar >= 0.98), false-scratch 0.0 (bar <=
  0.02). PASS. Note: all 100 played items land in status_uncertain (the
  model hedges P(questionable) even on resolved prose), so the
  OFFICIAL_CARD block stays conservative in shadow.
- N2: postponement/suspension recall 1.0 (40/40). The false-material-
  change rate is NOT EVALUABLE on the prep fixture: its 200 normals are
  NBC player prose with no team pair, so the deterministic matcher
  excludes them fail-closed; the eval reports null, not a vacuous 0.0.
- N6 (shadow): promotion/shuffle recall 1.0, false-suspension 0.0% (bar
  <= 5%), pp_only leakage 3/59 (bar 0, MISSED by 3). All leaks come
  through the trio-intact noul prong on trios overlapping the changed PP
  unit; the class prong reads pp_only correctly (0.83-0.99). Per-trio
  contexts cut leakage 14 -> 3 and false suspensions 44% -> 0% vs a
  combined context. 10 unit tests.

### DEC-03 Claims auditor: PR #278
`ev/decisions_claim_auditor.py`, standalone CLI. Deterministic
literal-number checks first (manifest mismatches blocked and excluded
from the batch); prep gate blocks at supported < 0.90,
P(contradicted) > 0.05, P(wrong_scope) + P(stale) >= 0.25. Verdicts only,
never auto-repairs. Shadow default.
Eval (live, 100 claims): contradicted recall 100% (bar 100%) PASS;
planted-flaw recall 100% (bar >= 90%) PASS; clean false-block 44% (bar
<= 5%) FAIL. Batch size is a first-order variable here: false-block
measured 92% at bulk chunking (~12 claims/call), 54% at ~2/call, 44% at
the packet scale of 1 claim/call the eval now uses (the route's designed
operating point). The residual is the model's strictness on the prep
pack's "fully supports exactly as stated" question for summary claims
whose settling evidence spans several artifacts beyond the cited report.
Failure direction is safe (an internal gate over-blocks), but the kill
criterion is not met; this needs a threshold or evidence-packaging
decision from Luc/Argon. 14 unit tests.

### DEC-04 Publication compliance gate: PR #272
`mlb_core/alerts/compliance_gate.py`. Deterministic number verification
first (every draft number must trace to the attached row); then one
batched call: factor-entailment noul for explanations (reject at
P(unsupported_claim) > 0.15) and a compliance choice for social drafts.
Rejected drafts fall back to the deterministic template; the gate never
edits text. Shadow default.
Eval (live): hallucination rejection 100% (bar 100%), entailment-only
also 100%, number layer independently caught 18/50, clean false-rejection
0%. Social: tout rejection 100%, clean false-rejection 15% (3/20, no
ruling bar; conservative classifier, noted for shadow). 29 unit tests.

### DEC-04 Weather classifier (item 4): PR #279
`ev/decisions_weather.py`. Guidance-shift classifier + confidence score
drive only a deterministic widen/pull gate; no price output anywhere;
applied=False always (alert/telemetry only). Ships the 90-day backtest
instrument (IEM fetch/parsers/pair builder) as code.
Eval (live, 122 real IEM cycle pairs, Sep 15-Nov 13 2026): shift recall
18.2%, direction accuracy 50%, steady false-alarm 23%. The signal is
weak: AFD prose mostly does not telegraph the ZFP revision, and
one-bucket ZFP moves are partly verbal rounding. Stays alert-only; the
90-day backtest on a longer archive is the deciding instrument. 16 unit
tests.

### DEC-05 Ladder identity adjudicator: PR #277
`ev/decisions_ladder_adjudicator.py`. Deterministic rung parse first;
Decisions only on the ambiguity set; prep acceptance gate. Live
canonicalization OFF (applied=False always), per the ruling.
Eval (live, 660 labels): stat identification agrees with the label on
657/660 (99.5%), but the acceptance gate does NOT pass: 0 accepted,
quarantine reduction 0% vs the 30% bar. Binding constraints are the scope
prongs (P(scope_unknown) median ~0.42-0.52 vs the <= 0.10 bar; scope
confidence ~0.73 median vs the >= 0.95 requirement). The fixture's scope
labels rest on temporal evidence (one-sided in all 24 snapshots) that a
single static payload cannot contain. False-canonicalization and
scope-disagreement rates are vacuous at zero acceptances and are labeled
as such. Canonicalization stays OFF; delivered value is the quarantine
list + stat diagnostics. Two route bugs found and fixed on the way: a
single-option choice question (API 400) for unmapped keys, and the batch
input now carries a deterministic cross-book structure block. 19 unit
tests.

### DEC-06 Settlement sentinel: PR #275
`ev/decisions_correction_sentinel.py`, shadow-only. Deterministic pairing
first (unmatched pairs excluded, never flagged); prep gate quarantines at
P(correction) >= 0.80 or P(no_correction) < 0.25; 48h auto-reinstate
fields; never recomputes or republishes graded outcomes.
Eval (live, 25 documented corrections + 12 controls): correction recall
0.88 (22/25) vs the 90% bar, MISSED by one item (MLB 1.0, NBA 1.0, NHL
0.89, NFL 0.78); control false-quarantine 0.0. Misses sit just under the
0.80 prong (noul 0.73-0.79). Announcement composition is a real lever
(fuller official-correction framing moved recall 0.76 -> 0.88). 15 unit
tests.

## Queue status at stop

The full queue is built: DEC-01 through DEC-06 (with DEC-04's two halves)
plus the generic client. Nothing remains unbuilt from the assigned queue.
Not done, by design or by ruling: no provisioning or schedulers (separate
authorization); DEC-07 stays deferred (its reopening preconditions are
unmet); live enablement switches are all OFF (DEC-05 canonicalization
stays off because its fixture gate failed; N6 stays forced-shadow;
weather stays alert-only).

## Decisions needed from Luc / Argon

1. DEC-03 thresholds vs evidence packaging: at the ruling's bars the
   claims gate over-blocks clean claims (44%). Options: revisit the
   supported/contradicted bars for this internal route, or fund the
   evidence-chain packaging (pull the artifacts the pointer names).
2. DEC-06 recall gap (0.88 vs 0.90): accept as shadow calibration data,
   or revisit the 0.80 prong.
3. DEC-02 N6 pp_only leakage (3/59): the leak is the trio-noul prong on
   PP-overlapping trios; a candidate refinement is exempting trios whose
   members are exactly the changed PP unit's forwards from the noul
   prong. Needs a ruling, not a local tweak.
4. DEC-05: scope labels need temporal (multi-snapshot) evidence; either
   the route's input grows a snapshot-history block or the acceptance
   gate stays closed. Stat identification (99.5%) is production-grade
   on its own if a stat-only use is ever wanted.
5. Merge order and merge calls on PRs #258/#259/#262/#264/#266 (DEC-00),
   #263, #271, #272, #274, #275, #277, #278 (DEC-03), #279 (DEC-04
   weather).
