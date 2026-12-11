# Alt-line evaluation for the tweet drafter — Dec 2, 2026

Owner question (Dec 2, 12:18 CT): "What about alt lines and game
lines." The game-lines half is answered by the families' own state
(NHL game lines killed for Month 1 by the shard read; the NBA
game-line paper shadow runs Dec 5–9; neither produces a drafter
probability today). This lane built the alt-lines half: the drafter
now evaluates the full alt-line ladder, not just each player's main
line.

## What was built

- **rung_pricing.py** — the rung-pricing module. Given a player's
  sanctioned count distribution for a family, it produces the model
  probability for EVERY rung on the tape ladder, both sides, in the
  exact fields a drafter.Pick consumes. Distribution forms are the
  ones our fitted families use: a NegBin mixture over minutes nodes
  (the REB-v2 form: 54 nodes, Var = mu + alpha·mu²; the AST/3PM form
  is the same mixture with mu = rate36 · minutes/36 per node), a
  single NegBin, or an explicit pmf. Each family's sanctioned
  calibration map is applied per side probability: Platt-on-logit
  for REB-v2, the M5 hinge for AST/3PM, both cross-checked in tests
  against the families' own fit code. REB-v2's under convention
  (under = complement of the calibrated over, minus raw push mass)
  is carried as a bank flag, matching its grading code. No
  constructor takes a line, a price, or a panel probability as a
  distribution input: a rung is never priced off the book's ladder
  or a market-implied distribution.
- **Distribution bank** — distributions reach the runner through
  distribution_bank/<slate>.json (schema in rung_pricing's
  docstring), written by whichever lane owns a family's per-slate
  scoring. No bank entry means no sanctioned distribution and the
  rung stops at the eligibility gate.
- **run_daily.py ladder pass** — a generic _rung_pass evaluates
  every non-main rung of an evaluated player's ladder, both sides,
  under the SAME gates as the main line: thesis evaluation per rung
  (tallied separately so the headline thesis section stays the
  main-line read), eligibility, full build_draft, self-check. For
  blend families the claimed probability is the stated blend of the
  model's rung probability and the tape panel AT THAT RUNG; a rung
  with no two-sided panel cannot form the blend and stops at
  blend_gate rather than inventing a consensus. Points/PRA stay
  banned at every rung (coverage-counted only).
- **Volume cap (the stated cap)** — per player + market + side: at
  most 2 posted rung drafts, and the second only when it also
  completed AND its price differs materially from the best rung's
  (implied probability at least 3 points apart, rung_pricing.
  MATERIAL_IMPLIED_GAP). Kept rung drafts are ranked by edge
  against each rung's own price and post after the main-line drafts.
  The samples file renders them under "Alt-line drafts kept after
  the cap, ranked by edge", each draft's header stating its rung
  and its live tape price (the drafter's anatomy already prints
  both; the self-check re-derives them).

## Coordination with the AST/3PM feed lane

That lane was editing run_daily.py concurrently. This lane did the
standalone work first and integrated only after the file was stable
(mtime 17:32 UTC across three checks). The feed lane then landed on
top at 19:02 UTC and the merge is coherent, verified below: their
in-process scorer (ast3pm_scorer) banks assists/threes distributions
into this lane's bank schema at run start, before the bank is read;
their main-line AST/3PM loop and this lane's rung pass consume the
same distributions; and they repointed the rung pass's blend weight
to their band-capped _blend_weight (threes consumes at 0.25, the
sanctioned band edge, until a gate decision widens the band — the
0.26 earned c* is recorded, not consumed). Net effect: assists and
threes rungs flow through the same path as rebounds TODAY, not at
some future landing. One consequence to know: the feed lane's
scorer banks distributions for 282 players per family, so on a
normal run the AST/3PM rung pass adds real evaluation load on top
of an already slow runner (see timing note).

## Verification

- **Unit tests**: test_rung_pricing.py, 17 tests, all passing,
  including cross-checks of the mixture survival function against
  REB-v2's raw_probs formula on a synthetic 54-node tensor, the
  Platt map against fit_grade.apply_platt (using REB-v2's actual
  fitted alpha/Platt from its fit record), the hinge map against
  build_refits' M5 form (MOD-AST-v2's fitted params), blend
  arithmetic against drafter.blend_probability, and the volume
  cap's keep/drop rules. test_post_queue.py still passes 5/5
  (22/22 combined) on the merged run_daily.py, which compiles
  clean; run_samples.py's demo self-checks still pass (both real
  drafts PASS, the Hield points demo still killed by the ban).
- **Dry run on today's slate** (this lane's integrated runner,
  --dry-run, no post): main lines 190 candidate sides evaluated, 0
  drafts, all stopped at no_sanctioned_probability. **Alt rungs:
  1,253 rebounds rung sides evaluated, all 1,253 stopped at
  rebounds:no_sanctioned_probability, 0 completed** — the expected
  result, since no rebounds distribution is banked for tonight
  (the REB-v2 per-slate row-builder is still owed by race prep).
  The scan now covers the ladder, proven by the counts and by 146
  thesis fires on rungs (absence_opportunity 38,
  reputation_vs_production 68, outlier_overreaction 22,
  rate_vs_role_mismatch 9, soft_book_outlier 6,
  stale_price_lineup_change 3). Ladder coverage on tonight's tape:
  rebounds 1,582 player-lines across 143 players (1,439 alt rungs),
  assists 1,030 (899), threes 769 (643), points 3,427 (3,284,
  banned). Evaluated rung sides (1,253) are fewer than alt rungs ×
  2 because 30 players are unevaluable (name-form mismatches /
  fewer than 8 banked games — their rungs are skipped with the
  player, exactly like their main lines) and some rungs carry a
  snapshot for only one side. The samples file's new "Alt-line
  ladder" section and the run_log line carry all of these numbers.
- **Merged-file targeted proofs** (real bank, real tape, real
  _rung_pass from the merged runner): the feed's banked assists
  distribution for Brandon Ingram loads through rung_pricing and
  prices his 9-rung ladder with sane monotone probabilities (over:
  0.672 / 0.538 / 0.463 / 0.415 at 1.5 / 2.5 / 3.5 / 4.5). For Andrew
  Nembhard (15 banked games, 19-rung assists ladder): 24 rung sides
  evaluated, 12 stopped at blend_gate (no two-sided panel at the
  rung, so no sanctioned blend exists there) and 12 at
  no_measured_thesis (priced, eligible, no thesis fired) — the
  pipeline's own verdicts, reached through the rung path with a
  live distribution. No rung draft completed in either proof
  because no thesis fired on a priced rung; that is gate behavior,
  not a wiring gap, and the feed lane's full run is the read on
  whether any AST/3PM draft completes tonight.

## Timing note

The dry run took ~48 minutes of wall time vs the wiring lane's ~11
for the main-line-only runner. Almost all of that is the
pre-existing machinery (per-candidate full-tape streams and box
scans in build_draft / load_game_log_full) running at ~18% CPU
share while wave-4 builds and the pregrade re-run saturated the
box; the rung pass itself adds only per-rung evidence assembly (no
full scans, and build_draft is attempted on a rung only when a
distribution is banked and a thesis fired). With AST/3PM
distributions now banked nightly, expect the 11:00 CT run to get
longer, not shorter; the runner's timeout budget should be watched
when the first combined live run lands.

## Files

- New: rung_pricing.py, test_rung_pricing.py, this report.
- Changed: run_daily.py (merged alt-line + AST/3PM-feed version,
  md5 b738bce8cfd9e4f664c9a3ae2979ba41 at staging time; it also
  depends on the feed lane's ast3pm_scorer.py and
  validate_ast3pm_scorer.py, which that lane stages).
- Staged for the parent to push at
  ~/workspace/beezy-dec2-wiring-stage/beezy-ops/tweet-drafter/:
  rung_pricing.py, test_rung_pricing.py, run_daily.py,
  ALT-LINE-REPORT.md. Runtime outputs (samples-2026-12-02.md,
  run_log.jsonl) are not staged; they regenerate per run.
- Registry: OPS-37 row updated with an alt-line note.
