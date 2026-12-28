# RES-52 model-identity check — which model generates the underdog pocket?

Date: Dec 28, 2026. Run under the MOD-06 Neon ruling (Dec 28, 2026, Q6),
which makes this check a binding prerequisite before any MOD-06
projection refresh for RES-52 / the Dec 19 CBB underdogs confirmation.

## Verdict: (b) — the Dec 19 preregistration locks MOD-06 v1 as the pocket generator

Plainly: the pocket was *discovered* on MOD-27 (Rank-1 CBB-GL)
projections, but MOD-27 was killed on Dec 2, 2026 and produces no
forward projection. Both governing documents designate the MOD-06
walk-forward (the possession-layer fundamental model,
`cbb/model/cbb_model.py`) as the forward projection of record, and the
Dec 19 confirmation preregistration freezes MOD-06 v1 explicitly as
its model of record. The registry's "MOD-06 projections" wording is
correct, not a mislabel. Under the ruling, refreshing and banking
frozen MOD-06 v1 projections for the zero-stakes capture is permitted
under the research-instrumentation guardrails (zero capital, zero
sizing, zero promotion credit, tagged research_input_only).

## The decisive lines

**Dec 19 confirmation prereg** (`~/workspace/beezy/CBB-UNDERDOGS-CONFIRM-PREREG-2026-12-19.md`),
section 3, "The model whose projections define edge (frozen)":

> - **Model of record:** MOD-06, the CBB fundamental model v1
>   (`cbb/model/cbb_model.py`): iterative opponent-adjusted
>   efficiency/tempo ratings built from the possession layer only
>   (60-day recency half-life; prior-season prior regressed x0.65 for
>   off/def, x0.75 for tempo, at 5 games of prior weight; 40
>   adjustment sweeps; conditional walk-forward SDs). No market data
>   is read anywhere in the model.

And its model-vintage disclosure, which answers the MOD-27 question
head-on:

> - **Disclosure (model vintage):** the in-sample pocket was measured on
>   MOD-27 Rank-1 projections. MOD-27 was killed on Dec 2, 2026 under
>   RUL-20261202-H and produces no forward projection; none exists to
>   grade. RES-52's forward frame already designates the MOD-06
>   walk-forward as the forward projection of record for this candidate,
>   and this confirmation uses the same projection of record so the two
>   reads stay comparable. A failure of this confirmation therefore
>   reads on the pocket under MOD-06's projections, not on the Rank-1
>   vintage; that limitation is accepted and stated, not hidden.

**Dec 7 RES-52 forward prereg** (`~/workspace/beezy/RES-52-MODERATE-DOG-FORWARD-PREREG-2026-12-07.md`).
The pocket's origin, stated as MOD-27:

> The search graded the banked MOD-27 (CBB-GL v3) Rank-1 projections
> for the 2024-25 and 2025-26 seasons against single-book opening
> lines and found one cell that earned in-sample...

Its forward projection bullet borrows the MOD-27 *frame construction*,
not the dead model:

> - **Projection:** the CBB-GL projection banked in the forward open
>   frame for that game, produced before tip with features cut off at
>   the open print's date, the same frame construction as the MOD-27
>   Rank-1 open frames the pocket search graded...

And its data-dependency section names the actual projection to bank:

> (2) The projection join is a frame build, not a new model: a
> current-season CBB-GL projection already exists (MOD-06 v1 graded
> 1,580 games of 2026-27 on accuracy); it must be banked per game with
> its pre-tip stamp so the join is auditable.

**The frame builder** (`~/workspace/beezy/cbb/benchmark/build_forward_open_frame.py`),
docstring and `load_preds()`:

>   Projection join: MOD-06 walk-forward predictions
>   (cbb/model/predictions/preds_<season>.parquet) by ESPN game_id.

**The capture code** (`~/workspace/beezy/cbb/model/bank_forward_projections.py`,
built for the Dec 19 prereg, section 3):

> The projection is the MOD-06 walk-forward (cbb_model.py) run on the
> refreshed forward data layer (cbb/data_forward/): ratings for a game
> are fit only on games with game_date strictly before the game's date,
> with the chained prior-season prior and the running conditional-SD
> state reconstructed exactly as cbb_model.main builds them...

Each banked row self-identifies: `"model": "MOD-06 cbb_model.py
walk-forward v1"`, with the model code sha256 recorded per row. The
model code is the frozen v1; what refreshes daily is the *data* layer
(`cbb/build_scripts/refresh_forward_data.py`), never the model. The
snapshot extractor (`cbb/benchmark/extract_executable_snapshots.py`)
grades against the bank this script writes
(`cbb/model/predictions/forward_projections_2027.jsonl`).

**Registry cross-check:** the MOD-66 row's Dec 19 step note describes
the confirmation as running on "existing MOD-06 projections, existing
BestBook tape capture, no stakes, no lane built" — consistent with
both preregs. No registry correction is owed on model identity.

## Consequences

**For the Apr 15, 2027 confirmation read:** it grades the pocket
under MOD-06 v1 projections, by design and disclosed in advance. A
failure reads on the pocket under MOD-06, not on the MOD-27 Rank-1
vintage that produced the in-sample +23.0%. No identity ambiguity
stands between here and the read.

**For the paused capture, and the Nov 28 stop — two different feeds,
do not conflate them:**

- The file that ends Nov 28, 2026 is the *static*
  `cbb/model/predictions/preds_2027.parquet` (the Nov 30, 2026 data
  vintage). The Dec 19 confirmation capture does **not** feed on it:
  it re-runs the frozen MOD-06 walk-forward daily on the refreshed
  data layer and banks `forward_projections_2027.jsonl`, using
  preds_2027 only as a parity-check reference. That bank is current —
  last written Dec 27, 2026, with rows banked for games through
  Dec 28, 2026. Pausing the capture cron pauses this banking; nothing
  about the Nov 28 file blocks it.
- The Nov 28 stop **does** bind RES-52's own forward open frame: the
  frame builder joins the static preds_2027 file, and its docstring
  states the consequence plainly: "As of Dec 7, 2026 the banked
  2026-27 projections end Nov 28, 2026, so forward rows carry no
  projection until the data layer is refreshed and the walk-forward
  is run forward." RES-52's separate Apr 15, 2027 read (open-print
  basis) therefore still has a projection gap for post-Nov-28 games.
  Closing it means pointing the frame at refreshed MOD-06 v1 output —
  the same frozen model the ruling's guardrails cover — but that is a
  frame change under the Dec 7 prereg's amendment rule and is **not**
  done here; it is flagged for the parent/Luc, not executed.

## Scope of this check

Read-only. No registry edits, no code changes, no projection refresh,
no cron changes were made. Documents read: both preregistrations in
full; `build_forward_open_frame.py`, `bank_forward_projections.py`,
and `refresh_forward_data.py` in full; the snapshot extractor's bank
reference and the MOD-66 registry row by grep.
