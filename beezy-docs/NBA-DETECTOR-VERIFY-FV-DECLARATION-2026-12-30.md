# NBA Detector Verification and Fair-Value Scoring Declaration

Date: December 30, 2026. Lane: NBA overreaction confirmation (MOD-58),
separately declared run Dec 30, 2026 to Jan 21, 2027 00:00Z.
Luc's decision (Dec 30, 2026, 12:37 PM CT): "Verify the detector and declare
the fair-value scoring alongside the preregistered one."

## Part 1 — What the frozen detector actually computes

Read from the code and data, not from summaries. Sources:
`~/workspace/beezy/nba-overreaction-confirm/detect_events.py`,
`~/workspace/beezy/nba-overreaction-confirm/freeze_manifest.json`,
`~/workspace/beezy/mod58-replacement-fit-output/results.json`,
`~/workspace/beezy/nba-overreaction-scratch/study.py` (the Dec 21 study),
`~/workspace/beezy/astra-rulings/NBA-OVERREACTION-ASTRA-2026-12-21.md`.

### (a) Signal definition

- Price series: the Kalshi HOME ticker's mid only. In `detect_events.py`,
  `p0`/`p1` come from `_home_mid_from_row` on the HOME selection's book rows
  (`yes_mid`, else the yes bid/ask midpoint). The BestBook panel is loaded
  (`panel_rows`) and counted in the summary but never enters the signal.
- State series: the frozen GAM's calibrated home probability `z` at the same
  two endpoints, from causal Fox states (`predict_home_prob`).
- Grid and window: 1-second receipt-time grid; endpoints `t` and `t - 20 s`.
- Fire conditions (manifest `parameters`, enforced in the main loop):
  `|p1 - p0| >= 0.060`; `|z1 - z0| <= 0.015`;
  `sign(p1-p0) * [(p1-p0) - (z1-z0)] >= 0.045`. Mid must lie in [0.05, 0.95].
- Presence and exclusions: two-sided book no older than 2 s at every grid
  point in [t-20, t] (both moneyline tickers where both exist); no book gap
  or halt over 10 s inside the window; same period at both endpoints,
  regulation only; first 120 s of game time excluded; states with under
  300 s remaining excluded. First qualifying second per continuous episode;
  one open episode per game; 200 s cooldown.
- So the detector is a residual detector, not a pure lurch detector: it fires
  when the Kalshi mid moves at least 6 cents in 20 seconds while the frozen
  state model moves at most 1.5 cents, leaving a signed residual of at least
  4.5 cents. These thresholds are byte-identical to the Dec 21 study's
  (`study.py`: `MOVE_W = 20.0`, `MOVE_MIN = 0.06`, `STATE_MAX = 0.015`,
  `RESID_MIN = 0.045`).

### (b) The fold-2 results.json and how the detector uses it

- `results.json` (sha256
  `0767e3be9f3cb55842374783f39820134972078744e85eab45aeacc3859fecd7`) is the
  MOD-58 replacement GAM fit output: mode `real`, 296 development games,
  dev max date 2026-11-29, 139,638 decision events, three outer folds.
  Fold 2 (the final fold): trained on 222 games (train max date 2026-11-18),
  tested on 74, chosen penalty 0.001, 37 coefficients on the original scale,
  intercept -0.29756693503706877, Platt calibration
  (-0.031173486131300915, 1.116719997910729). Whole-fit OOF calibrated log
  loss 0.46640.
- `FrozenGAM.load` tries the ruling's `bundle.pkl` first (absent on this VM
  and in GCS, as the manifest records), then falls back to this file and
  takes `folds[-1]`, i.e. fold 2. It rebuilds the frozen 37-feature vector
  from each Fox state (score margin over a piecewise-linear time basis,
  possession, free-throw state, bonus, timeouts, shot clock, overtime) and
  returns the calibrated home probability. Nothing is retrained.
- Two implementation facts the summaries did not state: (1) priors default
  to the league-average fallback baked into the code (pace 100.0, PPP
  1.13/1.13, FT% 0.78), so the prior-advantage feature is zero in this run;
  (2) missing GAM inputs are imputed, not failed: possession missing becomes
  neutral 0, timeouts missing become a 0 differential, bonus is inferred
  from team fouls, and the missing fields are only recorded
  (`missing_state_inputs`, `state_inputs_complete`). Ruling section 3
  requires every GAM input to actually exist and a missing input to fail
  eligibility. This is a third deviation from the ruling, previously
  unflagged; it joins the reconciliation debt the scoring lane already owes.

### (c) Exit, grading, costs, unit

- Fade: buy the side opposite the move (home up, buy AWAY; home down, buy
  HOME) at the signal second's ask, 25 contracts of $1 face.
- Shadow fills: depth at or better than the limit continuously from
  detection through simulated arrival, plus an authoritative confirmation
  within 250 ms after arrival; 1 s base latency and 2 s stress latency, both
  reported. Entry requires at least 25 contracts and at least $100 displayed
  cash at the ask, at the signal and across the prior 20 s window.
- Exits at +60 s, +120 s (primary), and close, sold at the horizon bid under
  the same fill model; the +120 s exit additionally requires $100 displayed
  bid cash somewhere in [t+110, t+130]. An unproved exit gets zero proceeds
  (full loss of entry price plus entry fee). Net per $1 face, in cents:
  `100 * (exit_bid - entry_ask - (F_entry + F_exit)/25)`.
- Fees: exact Kalshi taker fee, `ceil to centicent of 0.07 * 1.0 * C * p *
  (1-p)`, the KXNBAGAME series fee confirmed live on Dec 30 (multiplier 1.0)
  and frozen in the manifest.
- Inference frozen in the manifest: game-clustered bootstrap, 10,000 draws,
  seed 20261221; advancement bars per ruling section 7 (at least 200 filled
  entries, 50 games, 10 dates; Net_120 LB95 above +1.00c, and above 0 after
  the extra 1.00c charge; survival at least 90% at both latencies; missing
  exits at most 5%; concentration caps). Note the detector emits +60/+120/
  close horizons only; the ruling's section 6/7 also name +30 s and +180 s
  exits (mean Net_180 above 0 is an advancement bar). The +180 s horizon is
  not produced by the frozen detector and is part of the same reconciliation
  debt; the bars cannot be fully evaluated until the scoring lane resolves
  it on banked data.

### (d) The gap, against both references

Against the Astra ruling's section 3 construction: the ruling builds p0/p1
as the median of at least three venues' devigged fairs from a fixed venue
set, requires complete GAM inputs, and excludes fourth-quarter states at
180 s or less remaining. The detector uses the Kalshi mid alone, imputes
missing GAM inputs, and enforces a stricter 300 s remaining cutoff (per the
build brief, recorded in the manifest). Execution, fees, size, latency, and
grading otherwise match the ruling.

Against Luc's design (own live fair value, assess dramatic odds changes
against it, hit the gap sized by Kelly): the detector does contain a fair
value, the frozen GAM, but uses it only as a movement filter (the state may
move at most 1.5 cents) rather than as the anchor the gap is measured
against; there is no standing price-versus-fair-value gap condition, and
sizing is a flat 25 contracts with no Kelly anywhere in the lane. The gap
between the running detector and Luc's design is therefore real but narrow:
same model, same windows, different question.

## Part 2 — The fair-value scoring declaration

Filed at `~/workspace/beezy/nba-overreaction-confirm/FV-SCORING-DECLARATION-2026-12-30.md`
and frozen today, before any confirmation-window scoring output exists. In
brief, it declares a co-primary scoring at the same Jan 21 window close:

- Fair value: the identical frozen GAM fold 2, parameters and fitting data
  named in the declaration; nothing tuned on the window.
- Event: over the same 20 s window, a Kalshi mid move of at least 6.0 cents,
  a signed residual against fair value of at least 4.5 cents, and a standing
  gap of at least 5.0 cents between the post-move price and fair value. The
  detector's 1.5-cent state-move cap is dropped, by design, and the
  difference is stated in the declaration.
- Grading: the detector's fade, fill model, horizons, zero-proceeds rule,
  and exact fees, unchanged. Reported two ways: flat Net_120 with the frozen
  game-clustered bootstrap, and Kelly-weighted with a frozen 0.75 market /
  0.25 fair-value probability blend, quarter-Kelly stakes, and a 10 percent
  bankroll cap per event.
- Advancement: the same numeric bars on its own cohort; a pass earns shadow
  consideration only, never live money; neither scoring rescues the other.
- The unsettled Neon timeActual amendment applies to both scorings equally
  and remains Luc's call before scoring; the declaration says so.
- A pointer to the declaration was added to the nightly cron
  `nba-overreaction-confirm-nightly` next to the existing reconciliation
  note. The capture, the detector, and the preregistered scoring were not
  changed.
