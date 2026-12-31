# RES-55 grade table

The standing table for the RES-55 change-grading discipline (registered
Dec 24, 2026; see WORKSTREAMS.md RES-55 and
BAYESRATINGS-BORROWS-PLAN-2026-12-24.md): one variant at a time against
the shipped settings, paired Δ on identical games, day-clustered
bootstrap 95% CI with fixed seed, null results published in this same
table, kept settings locked by a settings-lock test, grade artifact
cited in the registry row before a change is reported kept.

| Date | Lane / change | Variant vs comparator | n | Paired result (95% CI) | Verdict |
|---|---|---|---|---|---|
| 2026-12-31 | MOD-68 v1 (BayesRatings Borrow 3): regulation pace x efficiency totals + Gaussian tie-mass OT lift; variants_tried = 1 | MOD-68 v1 vs ENGINE-01 T1 total_mean (banked MOD-39 frame, zero refit) | 3,686 | Pooled ΔMAE +0.1211 [+0.0590, +0.1842]; pooled ΔRMSE +0.1882 [+0.1241, +0.2501]; season ΔRMSE 2022-23 +0.2582 [+0.1451, +0.3630], 2023-24 +0.2457 [+0.1411, +0.3545], 2024-25 +0.0629 [-0.0382, +0.1622]; signed bias -0.9446 vs T1 -0.3332; P(OT) predicted 0.0280 vs realized 0.0532; ΔMSE split 89.0% error variance / 11.0% bias-squared. Corrected same-target reg-only core (vs causally de-lifted T1 on actual_reg_total): pooled ΔMAE +0.1088 [+0.0524, +0.1652], ΔRMSE +0.1649 [+0.1087, +0.2226]; mature ΔMAE +0.1189 [+0.0621, +0.1739]. Grade artifact's raw reg-only reads -0.3846 / -0.5423 are MIXED_TARGET_INVALID_FOR_COMPARISON (superseded by the same-target decomposition). | **NULL — NOT KEPT.** Frozen bar failed on both legs; kill screen fired on the corrected decomposition; Borrow 3 CLOSED, zero follow-up variants. ENGINE-01 T1 stands. Pilot template: RES-55-PILOT-TEMPLATE-MOD68-2026-12-31.md; decomposition: mod-68-nba-pace-efficiency-totals/outputs/reg_only_decomposition.json; rulings: argon-rulings/RUL-20261231-mod68-design-review.md (Part 1), argon-rulings/RUL-20261231-mod68-part2-disposition.md (Part 2). |
