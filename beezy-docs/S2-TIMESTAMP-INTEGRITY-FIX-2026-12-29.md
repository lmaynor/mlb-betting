# S2 timestamp-integrity fix (Astra D4/D5) — Dec 29, 2026

Outcome: the S2 staleness guards, including the 500 s send-freshness guard, now evaluate each leg's true underlying observation time instead of its assembly time. The fix Astra's Dec 29 ruling required (D4 UNSOUND; D5 condition on ParlayAPI stamps) is built, traced, tested, committed, and deployed. One honest caveat at the end: the runner's re-arm is held by a separate pre-existing recovery state owned by the balance-reconciliation lane, so live journaling of the new fields is verified when that clears.

## What was wrong

The FV-first re-aim (deployed Dec 29) stamped approximated legs with the moment they were assembled: last-known anchor legs got `source_ts = now`, ParlayAPI legs got our cache fetch time, and model-implied legs got `now`. The true anchor age was journaled, but every guard decision (the 600 s decision-time staleness prong and the 500 s send-freshness guard) read the fabricated fresh stamp. Astra's ruling: a newly assembled leg is not newly observed market evidence; journaling the true age does not repair a guard decision made on a fabricated timestamp; a build-time cap does not establish send-time safety.

## The fix, as built (code 42fe125, branch beezy-ops/ops-223-mak02-nearfair-participation)

Field separation end to end on `S2LegInput`:

- `source_ts` is redefined as the leg's TRUE underlying observation time (`float | None`). Tape and constructed legs keep their true stamps (constructed legs already carried the oldest constituent's stamp). Last-known anchor legs, prop and game, now carry the anchor's conservative stamp. ParlayAPI legs carry the provider's `books_last_update_max`; our cache fetch time is preserved separately as the new `provider_fetch_ts` field and is never substituted (Astra D5). If a provider payload carries no update stamp, the leg's stamp is None rather than a fabricated fetch time.
- `assembled_ts` (new field) records the runner build time on every leg, kept distinct from the observation time.
- Model-implied legs carry no observation time at all (`source_ts = None`) under the named rule **`model_implied_no_observation`** (constant `FRESHNESS_RULE_MODEL_IMPLIED` in s2_decide.py, set explicitly by the runner on model-FV legs; the complementary rule name is `observed`). Guard treatment: in `decide_s2`, a model-implied leg is excluded from the market-staleness prong by name, never counted as fresh; a missing stamp on any other leg fails closed as `S2_STALE_INPUT`. At the send boundary, the snapshot data age is computed over observed legs only; an all-model basket has no observable snapshot age and aborts unsent as `snapshot_data_age_unknown` (fail closed, the same posture the guard already took for unknown age). Both send-freshness journal events now carry `freshness_observed_legs`, `freshness_model_implied_legs`, and `freshness_model_implied_rule`, so the treatment is visible in every record. A model leg's journaled decision record shows `source_ts: null`, never a fabricated stamp.

Nothing else changed: no bound moved (600 s per-leg, 500 s snapshot), no cap, pricing, floor, or eligibility change; gates 32/43, the Astra 2-book tightening, approximation classes and their journaling all as deployed. Whether approximated legs may quote live at all remains Luc's pending decision; this fix does not pre-empt it in either direction. The OPS-223 frozen files were not edited and the frozen manifest still verifies.

## Traced cases (all proven before deploy; tests/test_s2_timestamp_integrity.py, 11 tests)

- (a1) A last-known anchor aged 900 s at decision abstains end to end; the transport is never called. (a2) A last-known leg aged 599 s at decision with the clock advancing 2 s before the send re-read aborts at the send boundary (S2_SEND_FRESHNESS_ABORTED, quote UNSENT). (a3) Two observed legs whose newest true stamp is 550 s old at send abort on snapshot data age, with the journaled age matching the true age.
- (b) Exact fresh anchors pass the same path; the send-freshness ok event carries the true snapshot age.
- (c1) A mixed basket (exact-fresh plus model-implied) sends; the model leg's journaled record has `source_ts` null and the ok event names the rule and counts 1 model-implied leg. (c2) An all-model basket aborts `snapshot_data_age_unknown`. (c3) A market-basis leg with a missing stamp fails closed at decide. (c4) At runner level, the empty-tape model-FV harness produces a model leg with `source_ts` None, `anchor_ts` None, `assembled_ts` set, and the named rule.
- (d1) A ParlayAPI anchor whose provider update time is 700 s old (fetch at decision time) abstains on staleness: the guard used provider time, not fetch time. (d2) A provider update 60 s old with a cached fetch 550 s old is not staleness-blocked. (d3) A provider payload with no update stamp never substitutes fetch time.
- (e) Full suite: 510 passed (499 before, plus the 11 new). One existing assertion was updated: the fv_first empty-tape all-model traced case previously asserted a send that only occurred under the fabricated stamp; it now asserts the send-boundary abort, with a comment at the site naming this fix.
- (f) OPS-223 frozen manifest verifies; no frozen file was touched.

## Replay: what the correction costs, on evidence

The 14 QUOTE decisions journaled since the re-aim (19:35Z to 19:57Z, Dec 29) were replayed offline against the corrected guard (true per-leg ages at decision time; decision time is the generous bound, since send happens later). **12 of 14 would have been blocked**, every one because a last-known anchor leg's true age at decision exceeded the 600 s per-leg bound (blocking ages 611 s to 1,758 s). That includes the one quote actually transmitted to Kalshi (the insufficient_balance rejection): its two last-known legs were truly 406 s and 1,175 s old at decision. The 2 decisions that pass had last-known anchors at most 577 s old. In plain terms: nearly all of the volume the re-aim produced in its first window was priced off anchors older than the staleness bound the guards were supposed to enforce; the guards could not see it because the stamp they read was the assembly time. Replay script: ~/workspace/beezy/s2-tsfix-lane/replay_true_age.py (read-only on the live journal).

## Deploy state

The runner was restarted onto the fixed code Dec 29, 2026 at 20:04Z (old process stopped cleanly; lifetime counters at stop: 614,545 decisions, 1 quote sent). The new process ran the fixed code through startup and **blocked arming at the pre-existing unresolved-recovery gate**: 13 intent quotes plus 1 send_uncertain (the transmitted quote), $136.52 unresolved exposure, left by the Dec 29 insufficient_balance send. That state belongs to the balance-reconciliation lane the parent dispatched in parallel (active at 20:04Z in ~/workspace/beezy/s2-balance-fixes/); this lane did not touch those quote states. The service guard restores the runner once recovery clears, at which point it arms on the fixed code and live journaling of the separated fields (`assembled_ts`, `provider_fetch_ts`, `freshness_rule`, true `source_ts`) can be verified on live decisions. Until then the runner is down by design of its own arm gate, not by a defect in this fix.

## Git

Code commit 42fe125 on beezy-ops/ops-223-mak02-nearfair-participation (local; the branch's known GitHub divergence from the Dec 28-29 lanes stands, nothing forced). This report and the OPS-226 registry step note are pushed to beezy-ops/reference-docs-2026-12-27 with the push hash recorded in the lane's final report.
