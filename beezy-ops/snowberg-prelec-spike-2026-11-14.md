# RES-06 Snowberg & Wolfers Prelec de-vig spike (v0), Nov 14, 2026

## Verdict per pre-registered bar

The transform works on ladders and fails the calibration bar. The strict leave-one-out evaluation the ruling describes cannot be judged on the banked data: multi-book skewed panels are structurally rare (37 units total), so the powered evidence comes from a quote-level paired evaluation on identical quotes and outcomes. Argon should rule on whether that evidence is admissible before any production change.

| Bar | Verdict | Numbers |
|---|---|---|
| 1. Paired log-loss improvement on skewed markets, p < 0.05 | **PASS at quote level; NOT EVALUABLE at LOO level** | Quote level, pooled: mean log-loss 0.3957 (proportional) vs 0.3915 (Prelec), per-unit diff −0.0045, paired t-test p = 7.4e-08, Wilcoxon p = 4.0e-56. Ladders alone: diff −0.0046, p = 6.7e-08. LOO level: 13 eval units, p = 0.34. Main-line family: no effect (diff 0.0000, p = 0.99, 28 units) |
| 2. Calibration: overall ECE ≤ 0.015 AND tail-decile ECE ≤ 0.015 | **FAIL** | Quote level, pooled: overall ECE 0.0476 (prop) → 0.0417 (Prelec); tail decile 0.0305 → 0.0174. Ladders: overall 0.0467, tail 0.0160. Prelec improves both and still misses both thresholds |
| 3. No degradation of soft-layer ROI at the 3–12pp gate vs proportional | **NOT EVALUABLE** | The LOO eval triggered 2 bets for proportional (ROI −0.25) and 4 bets for Prelec (ROI +0.90). Sample sizes this small carry no information either way |

Family that could not be evaluated at all: **first-scorer**. The DEC-08 bankers have produced zero banked price payloads (the FirstScorer GCS folders for NFL and NBA contain only latest.json status files reporting 0 games priced). Outcome parquets exist (first TD 2018–2026, first basket 2019–2027) but there are no prices to de-vig, so no paired evaluation is possible. This is a banking gap, not a modeling result.

One finding Argon should weigh: the existing parameter-free power devig (the "log" method already in the shared module) beat the fitted Prelec on quote-level log-loss, 0.3858 vs 0.3915 (proportional 0.3957). The Prelec improvement over proportional is real but the power form improved more on this eval window.

## What was built

Branch `feat/res-06-prelec-devig` in worktree `~/workspace/mlb-betting-prelec`, off main 682e5315, commit f1bf4a7. Unmerged, no PR, per instructions.

- Calculator located: the shared de-vig module is `mlb_core/odds/utils.py` (`devig_two_way`, `devig_three_way`); the leave-one-out consensus calculator is `ev/props.py` `build_consensus`, whose per-book fairs (`book_fair`) are what LAD-02's board consumes. No parallel module was written.
- Transform as implemented: quoted probs are treated as Prelec-weighted, w(p) = exp(−(−ln p)^α). De-vigging applies the inverse, r_i = exp(−(−ln q_i)^(1/α)), then normalizes, fair_i = r_i / Σr. At α = 1 the inverse is the identity, so Prelec reduces exactly to proportional de-vig (covered by tests). Smaller α deflates longshots relative to proportional, the favorite-longshot direction. Books summing to ≤ 1.0 are only normalized, matching the existing shin/log house convention.
- Plumbing: `devig_two_way` and `devig_three_way` accept `method="prelec"` plus `alpha` (default 1.0); `build_consensus` and `book_points` accept `devig_alpha`. Every default is unchanged, so no production path behaves differently.
- Leg-product baseline (the ruling's companion piece): `mlb_core/odds/leg_product.py`, a standalone diagnostic that records each leg's fair prob, the unreduced product, and the reduced prob with its reduction ratio when one exists, appended as JSONL. It is not wired into any pricing path. Demonstration output: `~/workspace/beezy/prelec-spike-data/leg_product_baseline_demo.jsonl` (4 records; only 4 same-game skewed pairs exist among the 13 LOO eval units, which itself shows how thin the multi-book skewed bank is).
- Tests: `tests/test_devig_prelec.py` (known-value anchors computed independently, α = 1 equivalence 2-way and n-way, monotonicity of the longshot share in α, bounds, error cases, consensus plumbing, leg product). Full relevant suite: 154 tests passing (test_devig, test_devig_prelec, test_ev_props, test_odds_board, test_prop_ladder, test_alt_ladder_sink, test_odds_math). No existing test was modified.

## Evaluation method

- Eval script: `scripts/res06_prelec_spike.py` in the worktree (stages fetch / panels / outcomes / run; all numbers in this record were produced by running it, and the design was fixed in its header before any eval output existed).
- Panels: closing panels reconstructed from banked raw ParlayAPI payloads (`EVSweep/nfl_props/raw`, already banked; zero new spend, reads only). For each event, the last pre-kickoff snapshot was parsed with the production parser `parse_event_props`, the same inputs `build_consensus` consumes: 487 payloads cached, 42,193 two-sided non-DFS quote rows over 86 games.
- Unit: (game, player, stat, point). Family: ladder if the point is not the modal point for that player-stat in the game or any quote came from an alternate market; main otherwise. Skewed: fair P(over) ≤ 0.35 or ≥ 0.65 (panel consensus at LOO level, the quoting book's own fair at quote level).
- Windows: fit on game dates Oct 4–25, 2026; eval on Oct 26–Nov 12, 2026. Alpha never saw eval outcomes.
- Alpha fit: grid α ∈ [0.50, 1.30] step 0.005 minimizing fit-window mean log-loss. Quote level: **α = 0.92** pooled (920 fit quotes), ladder-only 0.95. The main-family fit hit the grid floor (0.50) on a very small fit set and should not be read as an estimate. The LOO fit hit the grid ceiling (1.30) on 24 fit units; that is noise and was not used for any conclusion.
- Outcomes: player-game stats derived from banked play-by-play (`pbp_2026.parquet`) using official conventions (no sack deduction from individual passing yards, QB kneels count as rushing yards, lateral yardage split at the lateral point). Validated against nflverse `player_stats_2026.parquet` on 2,477 player-games: exact match 100% for pass_yds, rec_yds, receptions, pass_tds; 99.56% for rush_yds. Units whose player has no derived outcome row are dropped (a DNP cannot be distinguished from a played zero), never filled with fabricated zeros.
- Metrics: log-loss per (unit, quote) or (unit, held-out book); paired tests on per-unit mean log-loss differences (paired t-test primary, Wilcoxon signed-rank as robustness). ECE with equal-frequency decile bins over eval rows; tail decile = lowest-probability bin. ROI: bet the held-out book's side when the LOO fair beats that book's implied prob by 3–12pp, flat 1-unit stakes at the book's decimal odds.

## Per-family results

| Family | Level | Units | Rows/quotes | LL prop | LL Prelec | LL power ref | Diff | p (paired t) | ECE Prelec | Tail Prelec |
|---|---|---|---|---|---|---|---|---|---|---|
| Ladders | quote | 1,323 | 1,328 | 0.3812 | 0.3766 | 0.3703 | −0.0046 | 6.7e-08 | 0.0467 | 0.0160 |
| Ladders | LOO | 7 | 16 | 0.6683 | 0.6616 | 0.6544 | +0.0020 | 0.92 | 0.2825 | 0.3151 |
| Main (lopsided) | quote | 28 | 52 | 0.7661 | 0.7727 | 0.7829 | 0.0000 | 0.99 | 0.2994 | 0.2234 |
| Main (lopsided) | LOO | 6 | 34 | 0.9577 | 0.9107 | 0.9928 | −0.0338 | 0.18 | 0.4678 | 0.6464 |
| Pooled | quote | 1,351 | 1,380 | 0.3957 | 0.3915 | 0.3858 | −0.0045 | 7.4e-08 | 0.0417 | 0.0174 |
| Pooled | LOO | 13 | 50 | 0.8651 | 0.8310 | 0.8845 | −0.0145 | 0.34 | 0.3551 | 0.0642 |
| First-scorer | none | 0 | 0 | not evaluable: no banked prices exist | | | | | | |

Diagnostics Argon should see:

- The quote-level effect is concentrated in Novig ladder quotes: 1,267 of 1,380 eval quotes, mean diff −0.0047. The other books' 113 skewed quotes (mostly 0.5-line props at Bovada, FanDuel, bet365 and others) net to roughly zero, slightly negative.
- By stat (eval quotes): pass_yds −0.0074 (n=135), receptions −0.0060 (n=347), rec_yds −0.0041 (n=558), rush_yds −0.0024 (n=302), pass_tds +0.0103 (n=38; Prelec slightly worse).
- Main-family ECE (~0.30) is a tiny-sample artifact of binary-style 0.5-line props (a 0.65 fair that misses moves a decile bin by a lot at n=52), not a separate calibration finding.
- Why the LOO sample is so small: at a closing snapshot, only 292 of 7,350 exact-rung groups on Nov 8 had ≥ 2 books (Novig posts the full ladder; other books post a few rungs near the main line, which are rarely skewed). Deep rungs are single-book almost by construction in this market.

## Datasets actually used

| Dataset | Use | Count |
|---|---|---|
| Banked raw ParlayAPI payloads, `EVSweep/nfl_props/raw` | closing panels | 487 payloads → 42,193 quote rows, 86 games |
| Alt-ladder sink, `EVSweep/nfl_props/alt_ladder` | structure cross-check only | 213,843 rows over 30 day files |
| `pbp_2026.parquet` | outcomes | 2,477 player-games over 137 games |
| `player_stats_2026.parquet` | outcome validation only | 2,477 overlapping player-games |
| FirstScorer price captures | none usable | 0 price files banked (latest.json only, 0 games priced) |
| BettingPros archive | rejected (see notes) | modal-line fairs sit at ~0.5 by construction, not skewed; also one-sided for TD markets |

## Approach notes for Argon review

1. Functional form: one-parameter Prelec with the second parameter fixed at 1, applied as inverse-then-normalize. Confirm this matches the ruling's intent, including the parameterization (our α is the exponent in w; fitted 0.92 sits in the Snowberg & Wolfers ballpark).
2. Admissibility of quote-level evidence: the powered result is quote-level (a book's own de-vigged fair vs outcome), not the leave-one-out consensus the ruling names, because the bank holds only 37 skewed multi-book units. Rule on whether the adopt decision can rest on quote-level evidence, or whether the spike waits until the multi-book bank grows.
3. Skew band [0.35, 0.65] applied to the quoting book's own fair at quote level and to panel consensus at LOO level. The band was fixed before fitting and was not adjusted.
4. Family split by modal point. Anytime TD excluded entirely: its outcomes are not mutually exclusive, books quote it one-sided, and no overround identity exists to de-vig. Attempts stats excluded: rush_attempts outcomes could not be validated to the exact count (kneel, lateral, and two-point conventions), and pass_attempts/pass_completions are not carried in the eval stat set.
5. Tail-decile bar: measured tail gaps (0.0160 ladder, 0.0174 pooled) sit within sampling noise of the 0.015 threshold (tail n ≈ 133–138). They are reported as FAIL exactly as measured; no redefinition was applied. If Argon wants a confidence-interval formulation of this bar, that is a ruling change, not a spike change.
6. ROI bar construction: LOO fair vs the held-out book's own implied prob, 3–12pp band, flat stakes. With 2 vs 4 triggered bets the bank cannot judge this bar. Judging it needs either a much larger multi-book skewed bank or a different soft-layer construction; Argon's call.
7. Alpha fitting objective: fit-window mean log-loss over skewed quotes (quote level) and over unit consensus fairs (LOO level). Per-family alphas were computed as diagnostics only; the eval used the single pooled α = 0.92.
8. Power devig outperformed fitted Prelec on log-loss with no fitted parameter. Consider whether the adopt should be Prelec, power, or a two-candidate bake-off on a larger bank before anything touches the production calculator.
9. Closing panel definition: last pre-kickoff payload per event, production parser, DFS books excluded per production convention, first quote kept when a book posts duplicates at a unit.
10. Outcome derivation: play-by-play derivation validated at 100% exact match on four of five stats (rush_yds 99.56%; residual diffs are fumble-advance and two-point edge cases that flip a label only if they straddle the quoted half-point). The DNP drop rule is conservative by design and shrinks n rather than inventing zeros.
