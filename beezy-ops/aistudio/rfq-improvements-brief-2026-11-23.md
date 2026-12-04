# Consult brief — RFQ taker improvements: audit, order, and three open rulings

**For:** Neon (AI Studio, gemini-4-neon), under the master prompt in
`~/workspace/beezy/aistudio/MASTER-PROMPT.md` (paste it into the system
instructions field, unedited; grounding OFF).
**Attach with this brief:** `~/workspace/beezy/MISSION.md`, today's context
pack (`packs/pack-2026-11-24.md`), and the evidence dossier
`~/workspace/beezy/rfq-review-dossier-2026-11-23.md`. The dossier is the
evidence base for this consult; the pre-registration and grading numbers it
cites are inside it. Anything you need that is not in the dossier or the pack
is "not in pack" — say so and reason around the gap; do not invent numbers.

## Where things stand (plain language)

Beezy's Kalshi RFQ taker — the machine that lays NO against retail combo
(parlay) requests when our prices say the combo is overpriced — has never run
live. Window 1 (a frozen 14-day judgment window) has **not begun**: the
production recorder that would create its data does not exist yet, because
Luc's read-only production keys have not been provisioned. Before Window 1
starts, a Window 2 upgrade package (better admission ordering, caps,
calibration, family trust floors, a new rotten-leg flag) was designed by you
in RUL-20261119 and **locked** in a pre-registration dated Nov 19, 2026. The
governance deal: because the package was locked before Window 1 and will be
shadow-logged during it, it deploys after Window 1 **without consuming any of
the two allowed post-hoc parameter changes (the ADJUST budget)**. Any change
to the locked package made **after** Window 1 starts forfeits that exemption
for the changed parameter and consumes 1 ADJUST slot. That is why the
classification demanded at the end of this brief matters more than the
recommendations themselves.

A full-bank grading of the banked combo flow (Nov 18, 2026) found: 2,068
combos fully evaluated → 533 fires → 188 admitted under the frozen Window 1
caps; admitted set +12.7c/contract and +23.1% ROI on collateral; the cap-free
fire set did better (+39.7%) — first-come admission hurt. Only 1.9% of
traded combos could be fully priced at creation. The dossier (§§1–4) is a
read-only audit of the code, the data joins, the rationale behind every
design decision, and the known gaps, all verified against the repo on
Nov 23, 2026.

## What you are asked to rule on

### (a) Audit the dossier

Check the dossier's code inventory, joins map, and rationale ledger for
correctness. In particular: are the divergences it flags between the code
and the locked pre-registration (its items D-1 through D-9) real and
correctly characterized? Are there silent-failure modes it missed — places
where the stack can produce a wrong number, a wrong admission, or a crashed
run without any alarm? Name anything you find that the dossier got wrong,
and anything material it did not cover.

### (b) Rule on the improvement order

Under the mission test (does it move the engine toward making Luc money?),
rule on what should be improved, in what order. The dossier's gap list
(§4, G-1 through G-9) is the candidate set; you may reorder, merge, or
reject items, and you may add gaps it missed. For the ordering, respect the
one hard fact: **Window 1 has not begun.** Some work is only free now;
some work is worthless until the recorder exists; some work should wait for
Window 1's own evidence. Say which is which, and why.

### (c) Rule on the three open questions

1. **The KXNCAAFGAME denominator question.** Luc's Nov 18, 2026 doctrine
   says unpriced sports legs should be filled (cross-venue reference,
   conservative default, approval flow) rather than bricking combos. Your
   Nov 19 close-out ruling shelved the NCAAF opener-default wiring and
   substituted excluding KXNCAAFGAME (and KXNBA1Q) from the taker judgment
   denominator; the replay code already implements the exclusion, and the
   Window 1 burn-in plan assumes it — but Luc has never ratified the
   exclusion as the judgment rule, and the ruling itself flagged the
   conflict as his call. Rule: should the exclusion stand as the Window 1
   judgment rule, or should it be reversed before Window 1 starts? State
   what each choice does to the coverage gate and to N_eval accounting.
2. **The shelved cross-venue mapper** (ProphetX/Polymarket reference
   pricing; shelved in your Nov 19 close-out ruling with three reopen
   conditions: a live PASS bar on Kalshi RFQ Window 1 or Novig AUT-01,
   BNK-12 merged on main, and Luc holding live venue keys/certification).
   Rule: build now, revisit at a named trigger, or leave shelved with its
   reopen conditions — and if the conditions should change, say how.
3. **The shelved NCAAF opener defaults** (shelved with reopen conditions:
   August 2027 preseason, or earlier only if December bowl tape shows
   ≥ 20% KXNCAAFGAME share of Kalshi RFQ volume AND a ≥ 4-book consensus
   passes stale-opener validation). Same ruling requested: build now,
   revisit, or leave shelved — and judge the reopen conditions themselves,
   including whether the December-bowl tape condition can even be measured
   before the production recorder exists.

### (d) Rule on the roi_no_taker audit

Your Q5 in RUL-20261119 demanded a code audit of the roi_no_taker formula
before any calibration fit. The dossier (§1.4) reports: the audit **was**
run on Nov 19, 2026; it reproduced all 2,068 banked values exactly,
confirmed the fee model, and found one bug — ROI divided by Ask_NO alone
instead of by collateral (Ask_NO + taker fee), inflating claimed ROI by at
most 7% (admitted mean 8.4382 as-coded vs 7.8974 corrected; the 8.44 mean
itself is honest skew from tiny-Ask_NO rows, 21 of 188 contributing 96% of
it). The bug is fixed on current main with a regression test. One residual:
the banked fit population's claimed ROIs still carry the pre-fix
denominator, so a calibrator fit on banked rows would be fit to one
definition and applied to another (≤ 7% monotone difference; the corrected
values are recomputable from banked inputs). Rule: is the audit, as
documented, sufficient to close your Q5 demand? Is the residual
definition mismatch material to the first calibration fit, and if so, what
exactly must happen before the fit — recompute the banked claimed values,
refit on corrected values only, or something else?

## Required output shape

1. **Verdict first**, in plain language: the improvement order you are
   ruling, in one short list.
2. The audit findings on the dossier (what it got right, what it got
   wrong, what it missed), each tied to the dossier's own section/item IDs
   (D-1…D-9, J-1…J-9, T-1…T-5, R-1…R-15, G-1…G-9) so the record maps
   cleanly.
3. Your ruling on each of the three open questions in (c), with what would
   change your mind on each.
4. Your ruling on the roi_no_taker audit in (d).
5. **The classification table (mandatory).** Every change you recommend —
   including any you originate — listed one per row and classified as
   exactly one of:
   - **PRE-LOCK** — must (or should) be completed before Window 1 starts,
     while it is still free under the pre-registration's governance; or
   - **POST-START** — a change that, if made after Window 1 starts,
     consumes 1 ADJUST slot; say whether it is worth a slot or should
     simply wait for Window 2.
   If you judge a candidate change unnecessary, list it as REJECTED with a
   one-line reason rather than omitting it, so the record shows it was
   considered.
6. Anything you needed that was not in the dossier or the pack, stated as
   missing rather than assumed.

Cite work items by registry ID where the pack provides one (the taker stack
is RES-12's Module 5 lineage; PRs as #NNN; rulings as RUL-YYYYMMDD). Your
response is captured verbatim and filed as the record, so make it complete
and self-contained.
