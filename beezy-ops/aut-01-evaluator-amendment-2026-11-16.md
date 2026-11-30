# AUT-01 evaluator amendment (RUL-20261116-autopilot-clv-drift) — Nov 16, 2026

Built in worktree `~/workspace/mlb-betting-aut01-eval`, branch `feat/aut-01-evaluator-amendment`
off main 53e81264. Shipped as PR **#317** (open, unmerged, for Luc):
https://github.com/lmaynor/mlb-betting/pull/317 — snapshot commit 329f63f6 of local commit
e55d2b3; sync entry recorded in `~/workspace/mlb-betting-aut01-eval.muse-github-snapshot-sync.json`.
Tests: `tests/test_autopilot_shadow.py` 23/23 (5 new); full Python suite on the branch
**4,762 passed / 0 failed**. No scheduler change, no live-job change, no env change.
Real-money execution stays refused in code.

## 1. Capture check — verdict first

**The t0 half of ALL_GATE_PASS is fully banked; the close half is not in the ledger, and
does not need to be: it is recoverable at scoring time from the same banked snapshot series
the ledger derives from. No live-job change is required to score Bar 4.**

Evidence from the live ledger itself (first firing, execution `autopilot-shadow-x84mv`,
downloaded from `Autopilot/shadow_ledger/latest.jsonl.gz` on Nov 16, 2026):

- All 174 rows carry the complete `gates_snapshot`: `consensus_fair_prob` (the side-adjusted
  leave-Novig-out consensus at the sighting, i.e. P_cons at t0), `disp_mad`, `n_books`,
  `median_book_age_min`, `oldest_book_age_min`, `target_quote_age_min`, `mins_to_start` —
  zero nulls on any of these fields in this firing. Every evaluation writes a row, so the
  full funnel (not just fills) is in the ledger.
- Applying the ruling's Q4 operational definition to those fields reconstructs
  **ALL_GATE_PASS = 72 deduplicated first sightings** (66 REJ_EV_LOW + 6 ANNEX_THIN_ANCHOR)
  out of 174 rows / 174 distinct signal_ids. The amended evaluator's CLI run against this
  exact ledger reproduces the same 72.
- **What is missing:** `closing_fair_prob` / `consensus_drift_pp` are set on **0 of the 168
  non-FILLED rows**. `ev/autopilot/closes.py::attach_closes` attaches closes to FILLED rows
  only, by design. So from the banked ledger alone, Bar 4 (all-intent drift) is **not**
  computable — the gate-pass rows carry t0 but no close.
- **Why scoring still works:** the ledger is a derived artifact. Each shadow firing
  re-derives it in full from the OddsAccum bank, and the closing consensus for any sighting
  is a function of that same banked snapshot series (last pre-commence snapshot, same modal
  line — the definition `attach_closes` already uses). The amendment therefore adds an
  evaluator-side attachment, `closes.attach_consensus_closes`, which the Dec 1 scoring pass
  runs over the banked series (the evaluator CLI takes `--source`, mirroring the stream's).
  On the Nov 1–15 reproduction below it attached usable closes to 1,353 of 2,052 gate-pass
  sightings (66%; the rest are no-later-snapshot / line-moved / thin-close, reported as
  coverage, never imputed).
- **Minimal runner change, if the coordinator wants the ledger itself to carry gate-row
  closes (NOT required, NOT made):** in `shadow_job.py`, run the rows through
  `attach_consensus_closes` after `attach_closes` before banking. That is a code change to
  a live job's image in the middle of the Nov 16–30 window and is flagged here as a
  **separate decision for the coordinator** — this lane did not touch the job, its env,
  its image, or any scheduler.

Two definitional notes on the reconstruction, both following the ruling's literal Q4 text:

- The thin-anchor annex is **not** excluded from ALL_GATE_PASS: the ruling's operational
  definition names only dispersion, consensus-age, and freshness. All 6 annex rows in the
  first firing clear those three families and are counted. (Under the superseded CLV ruling
  the annex was excluded from every bar; if Argon intended that exclusion to carry over, it
  is a one-line change in `evaluate._clears_gate_pass` — surfaced here rather than assumed.)
- The ruling's dispersion tiers (≤ 0.045 at 4 books, ≤ 0.060 at ≥ 5) are **not** the coded
  funnel's flat 0.04: a 5-book sighting at MAD 0.055 is REJ_CONS_WIDE in the funnel yet is a
  member of ALL_GATE_PASS as the ruling defines it. On the first firing the distinction does
  not bind (all 72 also clear 0.04); on the Nov 1–15 cohort it does (2 REJ_CONS_WIDE rows
  exist). The ruling also names the **median** consensus-age tier only; the coded funnel's
  additional oldest-book cap is a stream gate and is not part of this population definition.
  Both points are unit-tested as written.

## 2. Implementation (what PR #317 changes)

- `ev/autopilot/config.py` — amended constants (volume span 7 days, slice admission 40,
  per-slice consensus CI floor 0.00, all-intent drift floor −0.50pp, filled drift floor
  −1.00pp, retention floor 0.50, Active-Exchange cutoff 0.80, hold cap 0.045 retained,
  gate-pass dispersion tiers 0.045 / 0.060). The superseded constants stay for the legacy
  evaluator; the module docstring records the amendment.
- `ev/autopilot/closes.py` — new `attach_consensus_closes` (above). `attach_closes` is
  byte-for-byte unchanged, so the live job's derivation is unchanged.
- `ev/autopilot/evaluate.py` — new `evaluate_phase0` / `render_phase0` / `gate_pass_population`
  and a `--amended` CLI flag (default remains the legacy form). Bars 1–6 exactly as ruled:
  Bar 1 volume/span pooled; Bar 2 mean ≥ +1.50% with lo CI > +0.50% pooled / > 0.00% per
  slice; Bar 3 mean ≥ +0.50% with lo CI ≥ 0.00%; Bar 4 all-intent drift ≥ −0.50pp; Bar 5
  filled drift ≥ −1.00pp; Bar 6 retention ≥ 0.50 (pooled). Per-slice bars 2–5 gate
  graduation: on a pooled pass, admitted slices (n ≥ 40) graduate or hold out per the
  ruling's slice rule; slices under 40 are NOT_ADMITTED. The fill-selection diagnostic
  (filled drift − all-intent drift) is computed on every group and printed in every render.
  Venue classification is reported under the amended ≥ 80% cutoff with hold unmeasured, so
  the Dual Bar governs every Phase 0 slice (ruling Q2). Fill-rate and slippage bars are
  emitted as explicitly non-gating Phase 1 deferrals. The legacy `evaluate_window` is
  retained untouched as the backtest-window form (its ≥ 0.00pp drift bar is the one the
  ruling superseded); the existing 18 tests still pass against it.

## 3. Reproduction check — Nov 1–15 coded cohort, re-derived from the bank

Method: mirrored `OddsAccum/{icehockey_nhl,basketball_nba}/raw/2026-11-01..15` from the
bucket and re-ran the stream derivation + `attach_closes` locally (dry-run), then scored
with the legacy evaluator (sanity) and the amended evaluator. **The re-derived cohort is
not byte-identical to the Nov 15 acceptance run, and the difference is data vintage, not
implementation:** the acceptance run executed on Nov 15 against a partially accrued
Nov 15 day folder; the bank has since completed that folder. Fingerprint: pre-regime fills
excluded are identical (100) in both runs, while post-regime fills are 291 vs 281
(FILLED 391 vs 381 all-regime; SOG 102 vs 98, threes 83 vs 82, rebounds 106 vs 101;
rebounds spans 4 ET game days vs 3 because early-UTC Nov 13 snapshots carry ET Nov 12
game days). Nothing was tuned; the amended numbers below are the re-derived ones.

**Pooled — every bar the ruling pronounced on reproduces:**

| check | ruling (Q3) | amended evaluator |
|---|---|---|
| Bar 2 consensus-confirm net | +2.88%, lo CI +0.93 | **+2.88%**, lo CI +1.02 — PASS |
| Bar 3 same-book net | +0.95%, lo CI +0.78 | +0.91%, lo CI +0.61 — PASS |
| Bar 5 filled drift | −0.89pp | **−0.89pp** — PASS (≥ −1.00) |
| Bar 6 retention | ~65% | **0.64** — PASS (gross +3.25% on +5.09% mean entry dislocation; the ruling's ~+5.0% entry figure reproduces) |
| Bar 4 all-intent drift | (no historical claim) | **−0.03pp**, n=1,353 of 2,052 gate-pass — PASS (≥ −0.50) |
| Bar 1 volume/span | (live-window bar) | n=291 ≥ 150, but 4 game days < 7 — FAIL on span only |

The Bar 4 result is the ruling's mechanism, measured: unconditioned on fills, the
consensus essentially does not drift (−0.03pp pooled; per slice −0.10 / −0.00 / −0.01),
while the filled subset drifts −0.89pp. The fill-selection diagnostic is **−0.86pp**
pooled — the negative drift lives in the fill conditioning, exactly as Q1 reasoned.

**Slices — the ruling's pattern reproduces in substance, with two CI divergences to report:**

- NBA_THREES: FAIL (Bar 3 CI −1.48; Bar 5 drift −1.12) — matches the ruling ("fail on
  G = 3 cluster CI and drift").
- NBA_REB: FAIL (Bar 5 drift −1.19) — drift matches the ruling. Divergence: the ruling's
  parenthetical also lists rebounds as failing on CI, and on the acceptance numbers it did
  (same-book lo CI −1.46); on the completed bank its same-book lo CI is +0.06 (mean +1.38
  vs +1.10, n=106 vs 101, one more cluster day), so Bar 3 passes here. The slice verdict is
  FAIL either way.
- NHL_SOG: FAIL in this re-derivation — divergence in the other direction. The ruling's
  graduation text treats SOG as the passing slice, and on the acceptance numbers it was
  (same-book +0.93%, lo CI +0.67). On the completed bank SOG same-book is +0.70% with
  lo CI −0.17, so its Bar 3 fails. Its drift bars pass (−0.46 filled, −0.10 all-intent).
  This is a ±4-fill vintage effect landing on a CI floor; it is reported, not smoothed —
  and it is precisely why the ruling judges slices on the live window's 12–14 cluster days
  rather than this 3–4-day cohort.

## 4. The two flagged gaps

1. **Criterion 7 (Moved-Quote Same-Book) has no pass bar.** As rendered, the ruling's Q4
   table gives criterion 7 a population (`FILLED`, ΔP_novig ≥ 0.5pp) and no bar value; the
   browser lane did not invent one and neither does this implementation. It is computed and
   reported as a diagnostic only (on the reproduction cohort: pooled n=135, mean +1.55%,
   which would clear the old diagnostic floor — reported for continuity, not judged).
   A clarification pass with Argon is the way to close this; until then no Phase 0 verdict
   turns on it.
2. **Window dates differ by one day.** The ruling's Q4 header says the live window is
   "Nov 16–29, 2026"; the armed shadow window runs **Nov 16–30** with the Dec 1, 2026
   firing as the final scoring pass (arming record, Nov 16). Per instructions the armed
   window is kept as-is and no scheduler was changed; the amended evaluator is
   window-agnostic (it scores whatever ledger it is handed), so the Dec 1 scoring pass
   applies the ruling's bars to the armed window's rows. Flagged here so the difference is
   a recorded choice, not a silent drift.
