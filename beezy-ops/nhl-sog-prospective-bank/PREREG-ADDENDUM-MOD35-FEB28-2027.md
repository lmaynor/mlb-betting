# MOD-35 (p_ref) Feb 28, 2027 promotion bar: PREREG addendum

Status: DRAFT FOR PARENT/LUC REVIEW. Written Dec 28, 2026 by fleet worker C1 from
the Dec 28, 2026 Neon ruling on MOD-35 (Q1-Q6), file
beezy-docs/argon-rulings/2026-12-28-mod35-nhl-sog-v2-refinement-2-NEON-RULING.md.
Part A restates the ruling's bar. Part B is implementation notes and open
questions written by the worker; Part B is NOT ruling text and binds nothing
until the parent or Luc accepts it.

This addendum adds 0 arms and changes no model. Nothing here alters the frozen
Variant B artifact (params payload SHA-256
d10e1e33ea63c754e9449139c96336cb91f69be310a220b65f48020d494877be), the served v2,
the board-only blend weight w = 0.20, or any serving path. SOG stays board-only and
places no orders. Everything below is UNVALIDATED until the forward read.

## Part A. The bar (from the ruling)

### A1. Role and fixed weight (Q1)

MOD-35 (p_ref) is judged as a direct replacement basis for v2 (p_v2) in the board
blend at the incumbent weight w = 0.20. It is NOT judged as a blend-weight grid
search. If the bar below is not fully met, v2 at w = 0.20 stands.

### A2. Population (Q4)

- Binding population: slates dated >= 2026-12-04 through 2027-02-28, strictly
  post-freeze.
- The 1,732 rows from 2026-11-14 to 2026-12-03 (the Dec 11 bank) are appendix-only,
  reported in a separate descriptive table, and may NEVER be pooled toward the
  3,000-row floor or the 30-date floor.
- Permanent holes 2026-11-18 and 2026-11-19 stay excluded from all tables
  (FENCED-DATES.md, off-git).
- Pre-freeze dates 2026-11-27 to 2026-12-01 are inadmissible for the binding
  population.
- Post-freeze dates (>= 2026-12-04) missed only because of master or library feed lag
  may be replay-backfilled only if all three hold: (a) replay uses the frozen
  d10e1e33... artifact with zero parameter or code edits; (b) strictly pre-game
  timestamped feature masters, and the mod34-comb Borrow 3 same-game leakage
  tripwire passes; (c) rows are tagged replay_post_freeze vs live_prospective, and
  the Feb 28 report prints pooled post-freeze and live_prospective-only rows side by
  side.

### A3. Floor (Q1)

>= 3,000 unique paired player-game observations AND >= 30 unique slate dates in the
binding population. If unmet on Feb 28, one pre-registered extension through
March 31, 2027 (matching MOD-24); an unmet floor after that keeps v2.

### A4. Four absolute guardrails on standalone p_ref (Q1, aligned with v5 Section 6.5)

a. Pooled |bias| <= 1.25pp.
b. Line-1.5 |bias| <= 1.25pp.
c. ECE < 0.030 under the locked v5 Section 6.4 definition, plus the relative
   non-regression guard in A5.
d. Logistic calibration slope in [0.85, 1.15].

### A5. ECE definition and forward guard (Q2)

- Locked definition (v5 Section 6.4): 10 equal-frequency (quantile) bins on p;
  ECE = sum over k=1..10 of (n_k / n) * |mean(y_k) - mean(p_k)|, count-weighted.
  p_v2, p_v5, and p_ref must run through the exact same function, audited against
  beezy-ops/mod48-ece-function-fix before the Jan 18 or Feb 28 reads.
- The forward ECE guard FAILS if ANY of the following holds at n >= 3,000:
  a. absolute ECE(p_ref) >= 0.030; OR
  b. paired delta_ECE = ECE(p_ref) - ECE(p_v2) has a game-clustered bootstrap 95%
     lower bound > 0; OR
  c. point delta_ECE > +0.003.
- A persistent ECE worsening of about +0.0044 versus v2 at n >= 3,000 outweighs the
  small log-loss and bias advantage and BLOCKS promotion.
- The n = 1,732 reversal (0.0291 vs 0.0247) is a yellow warning, not a discriminator.

### A6. Superiority bar over v2 at fixed w = 0.20 (Q1)

a. Mean paired log-loss improvement of blend(p_ref, 0.20) over blend(p_v2, 0.20)
   >= 0.00010 nats, with a simultaneous one-sided 95% game-clustered bootstrap lower
   bound > 0, adjusted across the family of comparisons run on Feb 28 (v2 vs v5 vs
   MOD-35, plus any v2 blend-weight challengers).
b. Standalone p_ref pooled log loss is point-better than, or strictly non-inferior
   to, p_v2, with no major slice regression past game-clustered noise on lines 1.5,
   2.5, 3.5+, and home/away.

### A7. Three-way adjudication (Q1)

Evaluate v5 against its own Section 6.5 plus kill-rule gate, and MOD-35 against the
bar above, on the overlapping prospective window. If only one challenger clears,
promote it at w = 0.20. If both clear, promote the arm with the better paired
blended log loss at w = 0.20 on the exact overlapping rows; if within noise, prefer
the arm with lower ECE and cleaner line-1.5 bias. Do NOT blend v5 and MOD-35 ad hoc
without a new preregistration.

### A8. Mandatory Feb 28 design-risk checks (Q6)

Frozen pooled isotonic map is evaluated as frozen: no refit, unfreeze, per-line map,
or clamp before the row is closed. Report, on the binding population:
- ECE, calibration slope, and bias stratified by line (1.5, 2.5, 3.5+), and verify
  main-line slope in [0.85, 1.15] (Risk 1).
- Monitor the ECE reversal as a possible step-function artifact (Risk 2).
- Flag 3.5+ ECE drift if present (Risk 3); if flagged, any successor needs a smooth
  parametric or line-aware recalibration, and clamp sensitivity (Borrow 3) becomes
  a diagnostic whose every magnitude counts in M.

### A9. Multiplicity and the spent outside set (Q3)

The 2025-26 outside set (n = 15,515) is permanently spent and selection-contaminated
and carries zero promotion weight; its gate pass stands only as retrospective
justification for the Dec 3 freeze. Only the untouched post-freeze forward bank
carries the promotion decision. Any new arm graded on the outside set faces
M_prior = 12, M_total = 12 + k. Comb Borrows 2, 3, 4 are deferred or
diagnostic-only after Feb 28 and add no arm now.

### A10. Every-priced-prop witness scorecard (Q1, Q3 Borrow 1)

On every row carrying all four values, report p_v2, p_v5, p_ref, and the de-vigged
consensus close, as paired witness columns; per refresh, report pooled log loss for
each arm and for the consensus on the identical rows. This is adopted now at 0 arms.
The scorecard is descriptive; promotion rests on A3-A7 only.

### A11. Peeks (Q4)

- Jan 18 look (OPS-71) is FUTILITY-ONLY, NO EARLY PROMOTION under any positive
  interim read. Early termination only if post-freeze n >= 1,500 AND a simultaneous
  99% game-clustered bound confirms clear inferiority: blended LL at w = 0.20 worse
  than v2 at the 99% lower bound, or catastrophic calibration breakdown, ECE >= 0.035
  or |bias| >= 2.5pp at the 99% bound.
- Scheduled interim reads between Dec 28, 2026 and Feb 28, 2027 are capped at one
  (Jan 18).
- Every interim read after Dec 11 is logged in PEEK-LOG.md (append-only) with date,
  row and slate counts, and purpose.

### A12. Compute (Q5)

Paid dedicated compute stays banned; Cloud Run nhl-sog-pricing stays paused. MOD-35
stays in the Feb 28 read only through passive consolidation inside this bank, with
p_ref appended beside p_v2 and both frozen v5 arms on the same prospective row. v5's
forward grade reads from this bank, not from MOD-35's shadow bank. After
consolidation, nhl-sog-refinement-shadow-daily MUST be disabled. Interim fallback
only if that cron runs at $0 on already-paid local hardware: hard sunset March 1,
2027 (April 1, 2027 if the extension triggers). If consolidation is infeasible AND
the cron would incur cloud charges, stop it and drop MOD-35 from the Feb 28 read.

## Part B. Implementation notes and open questions (worker text, not ruling)

B1. Unit of analysis. Bank schema v2 (code/prospective_bank.py, columns list in
capture_slate) puts p_over_v2_frozen and p_over_v5_frozen on is_main_line rows only,
one per (game_id, player_id). "Unique paired player-game rows" is therefore taken to
mean main-line rows carrying all arms, deduplicated on (game_id, player_id). To be
confirmed by the parent; if the ruling intended every priced rung, the v5 arms do not
exist for it.

B2. Column naming. Proposed: p_over_ref. The bank has p_over_served (card-served v2)
and p_over_v2_frozen (the v5-base v2 arm). Which of the two is "p_v2" in the A6 and
A5 comparisons is the open p_v2 provenance question (n = 141,855 vs n = 141,963
fits) the ruling assigns to a separate audit item (B4). This addendum does not
decide it; the Feb 28 report must name the column used.

B3. "De-vigged consensus close" (A10). Bank schema v2 carries consensus_p, built from
prices captured at prediction time (avail_prices_ts_utc), and no closing-price
column. A true close value is not available in the code as of the Dec 20 snapshot in
git. Until a close capture exists, the scorecard can only report prediction-time
consensus_p and must label it so. Whether to add a close capture is a parent/Luc
decision and is not done here.

B4. Blend form. The v4 build uses a linear blend, p_blend = w * p_model +
(1 - w) * cons_fair (beezy-ops/nhl-sog-v4/sog_v4_build.py line 356). The ruling does
not restate the form. Assumed to be the same for Feb 28; confirm.

B5. Family adjustment (A6a). The ruling requires a simultaneous one-sided 95% bound
adjusted across the Feb 28 family but does not name the method or the family size.
The method must be fixed before the read. Not chosen here.

B6. Bar internal checks. A4c and A5 together are stricter than the A4c line alone
(absolute < 0.030, plus relative non-regression); the three-clause A5 test is the
operative one. A6b "point-better or strictly non-inferior" has no stated margin for
non-inferiority; it is left as written.

B7. Off-git inputs. nhl-sog-v2-refinement-2/PREREG.md, model_params.json,
code/sog_refinement2_model.py, code/shadow_run.py, FENCED-DATES.md, and SCHEMA.md
(referenced by the bank docstring) are not in git. See
beezy-docs/fleet-2026-12-28/C1-MOD35-CONSOLIDATION-REPORT.md.
