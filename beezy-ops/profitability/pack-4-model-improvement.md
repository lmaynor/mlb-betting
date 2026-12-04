# Pack 4 — Model Improvement: making the models actually better (Argon direction consult)

Session-local header: This pack follows the props direction session (six directions issued) and the NFL hierarchical vs-market audit that landed after it. Luc's directive for this session, verbatim in substance: "Argon needs to make better models then if we're not profitable." The kills and gates from the earlier sessions stand. This session is about the other half: what to BUILD so the probabilities themselves improve. You are the architect. Specify experiments and model changes Muse can implement, each with a pre-registered success metric. Budget rules are unchanged: reallocate current spend freely (verified paid spend is ParlayAPI $5/mo only), NO new paid data sources without Luc's explicit say, free sources first. Heavy compute gets flagged for Luc's Mac, never silently pushed to GCP. Beezy does not need a playable line for everything: the goal is an occasional real edge in soft markets, and a zero-play day is the system working.

## Where the models actually stand (measured, Nov 10, 2026)

The consistent pattern across every sport: our models beat naive baselines and our own legacy engines, carry real but modest probability signal, and lose to the de-vigged market almost everywhere. Calibration and information content, not plumbing, are the bottleneck.

- NHL trained props (the best surface): saves blend c +0.75 (t 7.3), log loss 0.6879 vs market 0.6920, n=7,350; live paper week model 0.5587 vs market 0.5553 overall with saves ahead. But pooled ROI5 +7.2% splits +12.2% (2024) / −1.5% (2025), and 91% of disagreement plays are Unders: the intercept drifts with league scoring environment. You already directed 28-day log-odds centering, a regime gate, and a consensus price gate.
- NHL trained skaters: goals log loss 0.4094 vs 0.4107 (ahead), blend c +0.34..+0.39 across goals/assists/points, yet pooled ROI5 −0.2% / −0.3% / −1.2% over 3,533 bets. Real signal, unmonetizable at sharp prices. You moved them to display-only plus a soft-book/exchange shadow cohort.
- NFL hierarchical (audit completed after your props session): loses to the de-vigged median market on every stat. rec_yds LL gain −0.0447 (z −5.68), c +0.001, median-book ROI5 −7.7% (n=1,740); receptions −0.0407 (z −4.94); pass_yds −0.0131 (ns, n=194); pass_tds −0.0066 (ns) with c +0.350 (t 1.13); rush_yds (currently live) −0.0308 (z −2.26), c +0.240. The same engine beats the legacy engine clearly (rec_yds +0.0316 vs base, z 3.70). All four audited stats fail your Nov 13 kill rule; the scored holdout is effectively 2024 only (2025 banked partitions are polluted with post-kickoff quotes).
- NBA props: rebounds/threes showed median-price ROI +5.0% / +6.3% at ≥3% edge in 2022–2025 backtests, but the blend weight decays ~40% across the window and the Oct–Nov 2026 forward audit loses at nearly every bin (rebounds −7.2%, n=259). Assists decayed to noise (c +0.01 in 2025); you removed it.
- NBA game lines: gated evaluation verdict NO with power (0 of 15 cells positive). NHL game lines: negative on all 3 markets in all 21 season cells, c ≈ 0. NFL game lines: inconclusive, and the engine's expected total is a structural constant 47.00 (margin-only Kalman loads symmetrically), a +2.45 pooled totals bias that is arithmetic, not signal.
- Soccer Dixon-Coles: log loss 0.9915 vs Pinnacle close 0.9670 (n=1,269), mean price CLV −4.1%. Killed per your direction; the vertical's future is consensus-dislocation only.
- MLB: the "validated" label has no supporting settled measurement anywhere; nine systems, zero settled bet rows. Quarantined per your direction, re-admission judged Feb 1, 2027 on closing-line evidence.

## What Luc is asking you to decide

Design the model-improvement program. For each candidate improvement: what changes in the model (features, target, calibration layer, pooling structure, retraining cadence), which surface it targets, what it costs (data, compute, build effort), and the pre-registered metric that proves it worked (paired log-loss gain vs the de-vigged market, blend c with t-stat, median-book ROI5, forward CLV), with the sample size and decision date. Rank by expected value. Be explicit about what NOT to build.

Candidate families to judge, extend, or replace with your own (these are Muse's list, not Luc's decisions):

1. Calibration as a first-class layer: per-stat, per-season recalibration (isotonic or Platt on walk-forward residuals), rolling intercept centering generalized from the saves fix, and shrinkage of model probabilities toward the market prior with the shrinkage weight itself estimated per stat.
2. Market-as-feature ensembling: where rules allow a stat to be served at all, train the model to predict the RESIDUAL of the market (closing-line error) rather than the outcome, so model capacity spends only on what the market misses.
3. Information the market prices slowly: confirmed goalie starters and workload/rest patterns (NHL), minutes and rotation changes (NBA), snap/target share shifts and weather (NFL), lineup and rest news. All from free sources in the existing inventory.
4. Hierarchical pooling upgrades: partial pooling across players/teams with workload-compound structure (the saves pattern: opportunity × rate), applied to the D5 discovery stats (blocked shots, rushing attempts, pitcher outs) and revisited for skaters.
5. Training targets: train and select on closing-line-relative objectives (beat the close, CLV-weighted loss) instead of raw outcome likelihood where the two diverge.
6. Retraining cadence and regime adaptation: how often each model refits, how fast intercept/regime terms adapt, and what drift alarms pause serving.
7. NFL engine structure: the totals constant-47 defect and the symmetric Kalman load are architecture problems, not tuning problems. Is the game-lines engine worth a rebuild, or does the props evidence say to abandon NFL game lines entirely and spend the effort on props?
8. NBA decay: the blend weight fell ~40% over three seasons. Is that market efficiency catching up (structural, accept and narrow to soft-book outliers per your D3) or model staleness (fixable with faster refits and fresher features)?

## Output format

Ranked directions, each with: target surface, the model change specified tightly enough to implement, data and compute cost, pre-registered success metric with threshold and decision date, and the kill condition. Then: the single highest-EV first build, and the list of things explicitly not worth building. Flag any direction that needs data we do not have and cannot get free.
