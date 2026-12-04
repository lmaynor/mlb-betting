# WP Improvement Pass — All Four Candidates Rejected on the Inner Window; v1 Stands

Lane: NBA live port, WP improvement pass. Date: 2026-11-29 (run
completed 2026-11-30 02:05Z). **WP only — no market prices anywhere
in this lane.**

## Verdict

**Stand pat. No candidate beat the base configuration on the inner
development window, so no new configuration was refit and 2025-26
was not read again. `wp_model_artifact.joblib` (v1) stands as the
WP core for the Dec 2–4 engine build. There is no v2 artifact.**

This is the honest-protocol outcome working as designed: every
candidate was given a fair shot on data the published read never
touched for selection, and every one of them made the model worse —
most of them worse exactly on the slice they were built to fix.

## Protocol (fixed before any candidate was fit)

The published 2025-26 read is spent and was **not** used for
selection. Development used 2024-25 as the inner out-of-sample:

- Base configuration refit on 2022-23 + 2023-24 only (314,821 train
  states, early stop on the latest 12% of remaining games, isotonic
  calibration on 2023-24 games on/after 2024-01-01 — v1's split
  discipline, mirrored exactly, anchor refit on the same two
  seasons).
- Each candidate graded against that inner base on all 261,154
  states of 2024-25 (regular season + playoffs).
- Keep rules, stated in advance: lineup features kept only on an
  overall log-loss win with no band harm; foul features kept only
  on a close-and-late win with no overall harm; a home-bias fix
  kept only if it drove the 0.5–0.6 bin bias under ~2c with no
  overall or band harm; the endgame head kept only on an
  endgame-slice win of ≥0.002 with no overall harm.
- Only a winning combination would have been refit on the full
  2022-23 → 2024-25 window and read once on 2025-26. That step
  never ran (`"final": null` in the results JSON).

## Development table (inner window: fit 2022-23 + 2023-24, graded on 2024-25, n = 261,154)

| Config | Overall LL | Overall Brier | Band LL (common) | Q3+Q4 LL | Close-late LL | Close-late Brier | Endgame LL | Bias 0.5–0.6 | Bias 0.4–0.7 wtd | Jumps union LL |
|---|---|---|---|---|---|---|---|---|---|---|
| Stern (reference) | 0.5114 | — | 0.6632 | — | 0.6219 | 0.2088 | — | +2.83c | +1.94c | — |
| **Base (= v1 config)** | **0.4851** | **0.1640** | **0.6381** | **0.3709** | **0.5981** | **0.2074** | **0.3304** | **+2.13c** | **+2.34c** | **0.5786** |
| 1. Lineup strength | 0.4881 | 0.1651 | 0.6433 | 0.3753 | 0.6145 | 0.2144 | 0.3409 | +3.75c | +2.99c | 0.6001 |
| 2. Per-player fouls | 0.4858 | 0.1643 | 0.6400 | 0.3712 | 0.6011 | 0.2081 | 0.3318 | +3.45c | +3.46c | 0.5829 |
| 3a. Recency isotonic | 0.4851 | 0.1640 | 0.6382 | 0.3711 | 0.5984 | 0.2076 | 0.3305 | +2.80c | +2.26c | 0.5808 |
| 3b. Platt + home terms | 0.4863 | 0.1637 | 0.6374 | 0.3767 | 0.6049 | 0.2098 | 0.3407 | +3.25c | +2.45c | 0.6076 |
| 3c. Home interactions | 0.4905 | 0.1664 | 0.6456 | 0.3781 | 0.6130 | 0.2133 | 0.3454 | +3.91c | +2.93c | 0.5868 |
| 4. Endgame head | 0.4865 | 0.1641 | 0.6385 | 0.3733 | 0.6050 | 0.2083 | 0.3675 | +2.17c | +2.35c | 0.5761 |

Bias = realized − predicted in the model's own predicted-WP bins
(positive = under-rates the home team). Close-late = Q4,
|margin| ≤ 5 (n = 17,905). Endgame = final 3:00 of Q4/OT,
|margin| ≤ 10 (n = 9,344). Jumps = post-play log loss on the union
of Stern- and candidate-qualifying ≥5c Q3/Q4 events (n = 80,532).
Full per-bin bias tables and fit counts are in
WP-IMPROVEMENTS.json.

## Per-candidate verdicts

**1. On-floor lineup strength — REJECTED.** Eleven new features
(per-five RAPM means and sums, BPM / offensive / defensive RAPM
diffs, best- and worst-player diffs, offense-five vs defense-five
means, resolution flag) on top of v1's single `rapm_diff`. Worse on
every graded slice, and worst where it should have helped:
close-late log loss 0.6145 vs base 0.5981, jumps 0.6001 vs 0.5786.
Reading: at this training size, v1's `rapm_diff` already extracts
what the prior-season priors crossed with the verified lineups
carry; the richer decomposition adds variance, not signal. The
features are built and cached (`wp_states_ext.parquet`) if a
future, larger fit window wants to retry them.

**2. Per-player foul state — REJECTED (but the derivation is a
keeper).** Fourteen features from cumulative per-player personal
fouls as of each state (on-court max / 4+ / 5+ counts / sums per
side, and the foul state of each team's top-prior starter). The
slice they were built for moved the wrong way: close-late log loss
0.6011 vs 0.5981 and Brier 0.2081 vs 0.2074, with overall also
slightly worse (0.4858 vs 0.4851). Fails both prongs of its keep
rule. Two honest caveats: the effects foul trouble plausibly has
are partly already in the model through team foul counters, bonus
flags, and `starters_diff` (a star sitting changes the on-court
five, which `rapm_diff` sees); and the inner training window is
two seasons, so a small true effect could be under-powered here.
Neither caveat earns a keep against a pre-stated rule.
*Derivation note for the data owner:* a naive foul census over
`event_type = FOUL` produces impossible 7- and 8-foul player-games,
because `foul_kind = "other"` mixes genuine Transition Take fouls
with flopping / hanging / bench technicals that do not increment
the feed's own (Pn) counter. The corrected rule (clean personal
kinds + `other` restricted to the Transition Take subtype) yields
max 6 per player-game with 1,064 fouled-out player-games across
the four seasons, and clean-kind rows increment the (Pn) counter
99.97% of the time. Anyone deriving foul state downstream should
use this rule; it is implemented in `wp_improve.py`
(`PERSONAL_FOUL_KINDS` / `OTHER_PERSONAL_SUBTYPES`).

**3. Mid-band home-bias recalibration — REJECTED, all three
variants.** None got the 0.5–0.6 bias under 2c; all three made the
inner bias *worse* than the base's +2.13c (3a +2.80c, 3b +3.25c,
3c +3.91c). (a) Recency-weighted isotonic was a wash on accuracy
(overall identical at 0.4851) — v1's calibration slice is already
the most recent slice, so reweighting inside it buys nothing.
(b) Platt + home terms traded a trivially better band log loss
(0.6374 vs 0.6381) for worse overall, Q3+Q4, close-late, and much
worse jumps (0.6076): the parametric form loses to isotonic's
flexibility. (c) Interaction features were the worst config in the
whole pass — the trees already find these interactions, and
handing them over explicitly just adds split noise. **The bigger
finding:** the inner base's 0.5–0.6 bias is only +2.13c, against
+6.1c on 2025-26. The headline bias is mostly a 2025-26 phenomenon,
not a stable defect of the fit window, so there was never much for
a fit-window correction to correct — consistent with the v1 memo's
alternative hypothesis that 2025-26 home teams in that band
genuinely outperformed the fit window's pattern. The
price-matching lane should keep the v1 memo's caution (treat WP in
0.50–0.60 as possibly biased low) but should not expect a
recalibration fit on 2022-25 to remove it; a per-season
recalibration check on fresh data is the right instrument.

**4. Endgame head — REJECTED.** A separate booster trained on
regime states only (12,548 train / 5,732 calib states), blended
smoothly into the global model over clock 240→180s and
|margin| 14→10. It lost on its own slice, badly: endgame log loss
0.3675 vs the base model's 0.3304 on the identical states. The
global model, trained on ~25× more states including plenty of
late-game ones, is simply the better endgame model; the
regime-only head is data-starved and its separate isotonic is
coarse. Blending dragged overall (0.4865 vs 0.4851) and close-late
(0.6050 vs 0.5981) down with it. Its one bright mark — jumps union
0.5761 vs 0.5786 — was not its keep criterion and does not offset
failing its own regime.

## What this pass did and did not establish

- It did **not** re-read 2025-26. The published v1 numbers (overall
  0.4671, band 0.6258, Q3+Q4 0.3509, jumps 0.5791) remain the only
  outer read, and v1's artifact was not touched.
- The inner base (0.4851 on 2024-25, fit on two seasons) is a
  development comparator only; it is not comparable head-to-head
  with v1's 0.4671 (different test season, smaller fit window).
- The pattern across candidates 1, 2, and 3c is the same: at
  ~315k training states with v1's hyperparameters, added feature
  sets consistently cost more variance than they buy signal. If
  the Dec 2–4 engine build wants to revisit any of these, the
  honest next experiment is the same inner protocol with the
  full three-season fit window's worth of inner data (fit
  2022-23 + 2023-24 + first half of 2024-25, develop on the
  remainder) — not a direct appeal to the spent 2025-26 read.

## Deliverables and reuse

- `WP-IMPROVEMENTS.json` — the full development table (per-bin
  bias detail, fit counts, feature lists, selection record,
  verdict). `"final": null` records that the outer read never ran.
- `wp_improve.py` — the whole pass: extended state builder
  (lineup + foul features), parameterized v1-mirror fitting, the
  grading suite (overall / band-common / Q3+Q4 / close-late /
  endgame / mid-band bias / jumps), and the selection logic.
- `wp_model_v2.py` — calibrator classes (isotonic,
  recency-weighted isotonic, Platt + home terms), the endgame
  blend, and the `WPModelV2` predictor. Unused by any shipped
  artifact; retained as machinery for the engine build.
- `wp_states_ext.parquet` — cached states with all candidate
  features, so any rerun skips the ~2.5-minute feature build.
- No `wp_model_artifact_v2.joblib` exists, deliberately: **v1
  stands.**
