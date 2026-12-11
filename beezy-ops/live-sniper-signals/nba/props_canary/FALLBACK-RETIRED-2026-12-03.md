# p_open fallback retired — Dec 3, 2026

Owner decision, Dec 3, 11:03 CT: "Retire the fallback as a bridge-era
artifact." Companion to WITNESS-DIAGNOSIS-2026-12-03.md (which
established the fallback can never engage in the live-model era: the
live generator emits `p_open` as a hardcoded null because the
BettingPros panel for a slate only exists the day after the slate)
and WITNESS-REPAIR-2026-12-03.md (the mapping repair; this change
rides with it on the same restart). Work item: OPS-42, same as the
diagnosis and repair.

## What changed

`props_taker_desk/desk.py`, in `evaluate()`: the fallback branch is
REMOVED, cleanly. Where the desk previously called
`W.bp_open_witness(prow, strike, PHI_TABLE)` whenever the BestBook
panel served nothing for a player-strike (and counted
`witness_bp_fallback` when it answered), it now counts
`witness_none` and evaluates the contract with no witness, which
refuses as FIRE_NO_WITNESS in desk_core. A comment at the site names
the Dec 3, 2026 retirement and the reason: the fallback's data source
does not exist at decision time. The desk now has exactly one
witness, the BestBook panel, which is what the doctrine already said.

`props_taker_desk/witness.py`: `bp_open_witness` itself is KEPT,
because it has one remaining legitimate caller — `replay.py`, whose
historical rows (validated and bridge) genuinely carry `p_open`, and
whose sizing anchor is that construction by design. Removing the
function would have broken replay to delete a branch the desk no
longer calls. Instead the module header's source hierarchy now
records NO LIVE FALLBACK (retired Dec 3, 2026, owner decision), the
panel loader's docstring no longer says the caller "falls back," and
the function's own docstring is marked REPLAY ONLY. No behavior in
witness.py changed; comments and docstrings only.

Nothing else referenced the fallback: the order path, desk_core, and
verification contain no fallback reference (grep-verified), and no
code anywhere reads the retired `witness_bp_fallback` count key.

## The generator's p_open field: left in place

`props_canary/pregame_generator.py` still emits `"p_open": None` on
every live row. Left alone deliberately. The field is part of the
probability-row schema shared across eras — validated and bridge rows
carry real values in the same field, and other consumers read it
(`probabilities.py` emits it, `validate_extraction.py` compares it).
Deleting it from the live generator alone would split the row schema
by era for zero benefit: with the desk branch gone, nothing in the
live path reads the field, and a null is inert.

## Regression evidence (Dec 3, 2026, scratch only; harness in
/tmp/fb_retire_scratch/regress.py, all desk writes redirected)

- Part A (equivalence proof): `bp_open_witness` — the only thing the
  removed branch ever did — returns (None, None) on all 520
  (row, strike) pairs spanning today's 13 live rows (their listed
  strikes plus a 0.5–20.0 ladder), because `p_open` is null on every
  row. On today's slate the old branch was a strict no-op, so old and
  new code produce identical decisions by construction, not by
  sampling.
- Part A2 (replay intact): on a row carrying a real `p_open` (the
  validated/bridge shape), the kept function still answers
  (p = 0.52 at the open line, source bp_panel_open).
- Part B (full dry cycle, new code): `Desk.evaluate()` over today's
  real live rows (loaded through the desk's own live-model loader)
  with synthetic touches at all 50 listed player-strikes, against the
  real BestBook tape: counts witness_none 50, witness_bestbook 0, NO
  witness_bp_fallback key; 45 recorded decisions, none carrying a
  fallback witness source; fire-class spots refuse FIRE_NO_WITNESS.
  The witness-side counts match the live desk's own logged Dec 3
  cycles exactly (50 evaluated strikes, 50 witness_none). The
  FIRE_NO_WITNESS total (42) is higher than the live log's 22 only
  because the synthetic touches price every strike at one flat
  0.30/0.32 quote, manufacturing more fire-class spots; that is a
  harness artifact, not a code effect.
- Part C (loud line): against a scratch tape in the exact Dec 3
  failure shape (fresh rows stamped `game: null`), the panel reads
  rows_used 0 and the repair's WITNESS PANEL EMPTY line fires exactly
  once into the log, with counts identical to Part B. The line also
  fired unprompted in Part B against the real tape, whose WAS-MIA
  rows are still null-stamped until the witness restart.
- Test suites (build1 venv): 85 passed, 2 failed. Both failures
  pre-date this change and belong to this morning's canary arming,
  not to the witness: test_frozen_bankroll_record expects the old
  frozen bankroll 302.47 where the armed record now holds 302.4684,
  and test_shipped_default_is_locked expects the LIVE.LOCK file that
  arming removed by design. Neither test touches the witness path.
  Flagged here so they are not later attributed to this retirement;
  updating those two expectations is an arming follow-up, not done
  here.

## Boundaries kept

No process restarted: the running desk still holds the old code in
memory, and this change takes effect on the same owner-approved desk
restart that picks up the mapping repair. No probability, blend
weight, wall, or cap changed.

## The road back, if it is ever wanted

The retirement is of THIS fallback, not of the idea. If a second
pregame panel is ever verified to exist at decision time (a real,
fresh, independent market source, not a day-late file), a fallback
could be rebuilt on that real data and judged on its own merits.
Until then, one witness, loud when absent, and no fire without it.
