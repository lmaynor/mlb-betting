
## §3. PROPS — NFL: hierarchical engine vs legacy engine

### 3a. Hierarchical engine — pricing skill, no settled record

Source: `~/workspace/beezy/nhl-nfl-allowlist-measurement-2026-11-09.md`, citing
the repo's own evidence gate (`nfl/props/hierarchical_allowlist.json`: pooled
paired log-score z >= 2.81 AND Brier z >= 1.65 at real BettingPros book lines,
plus out-of-sample holdout confirmation). The comparison is hierarchical vs
the baseline (legacy) engine — skill at pricing relative to another model,
scored at real lines. It is NOT a settled betting record and NOT a vs-market
log-loss win.

| Stat | d_logscore vs baseline (se) | Brier z | n (real-line rows) | Holdout d_logscore (n) | Funnel candidates Oct 27–Nov 9 | Settled | Status |
|---|---|---|---|---|---|---|---|
| rec_yds | +0.1766 (0.0129) | 2.31 | 3,329 | +0.1709 (658) | 2 | 0 | admitted Nov 9 (PR #210, provisional) |
| pass_tds | +0.0237 (0.0067) | 2.73 | 1,075 | +0.026 (208) | 1 | 0 | admitted Nov 9 (PR #210, provisional) |
| rush_yds | (admitted earlier on blend c +0.25, t 2.9) | — | — | — | 0 | 0 | already eligible; zero funnel candidates in window |

Standing removal triggers (armed Nov 10, 2026): audit if NFL officials exceed
3 on one board day or average >1.5/NFL board day across 4 board days (baseline
expectation ~0.5); at n=20 settled officials for a stat (or n=30 settled
kelly-triggered), remove the stat if flat-1u ROI < −5.0% AND mean CLV <= 0.0%.

### 3b. Legacy engine (`empirical_ewm_v2`) — no measured signal

Source A: `docs/analysis/bettingpros_model_vs_market_2026-10-15.md` — the
legacy model vs the BettingPros market directly (walk-forward 2022–2025,
pooled test seasons). Note the study's own coverage warning: only 6–20% of
consensus rows scored in 2022–24 and ~0 in 2025 (cause undiagnosed), so these
rows are thin by construction.

| Stat | n | Brier model / market | Blend c (t) |
|---|---|---|---|
| pass_yds | 594 | 0.2508 / 0.2502 | +0.43 (+2.0) — one of ~10 comparisons; not significant after multiplicity |
| rush_yds | 1,493 | 0.2637 / 0.2500 | +0.03 (+0.3) |
| rec_yds | 3,688 | 0.2597 / 0.2499 | +0.02 (+0.2) |
| receptions | 3,878 | 0.2539 / 0.2459 | +0.10 (+1.2) |

Model Brier is worse than the market on all four; c is indistinguishable from
zero except the pass_yds cell flagged above.

Source B (forward, `props_forward_audit_2026-11-02.json`, Oct 18 – Nov 1, 2026,
6 settled days, legacy engine, all tracked picks): pooled n=151, ROI +16.1%
[+7.2, +34.3]. By stat: receptions +19.6% [+7.5, +45.5] (n=79), rush_yds
+49.8% (n=11), rec_yds +10.2% (n=24, CI [−27, +106]), pass_tds −4.3% (n=16),
rush_attempts −51.9% (n=9). By edge bin: <3% +14.6% (n=38), 3–6% −13.4%
(n=30), 6–10% +27.5% (n=49), >10% +27.3% (n=34). Flag: 151 picks over 6 days
with non-monotone edge bins is a small-sample shape, not a record; the same
audit's NBA sample (n=1,197) lost at nearly every bin. Zero NFL officials
existed in this window (the score gate blocked everything). Legacy-engine
interceptions and receptions are EXCLUDED from the signal allowlist
(unmeasured); the allowlist admits hierarchical rows only.

## §4. PROPS + SYSTEMS — MLB (historical; season ended Oct 28, 2026)

**There is no settled performance table for MLB anywhere in the repo's
analysis record.** What exists is a gate definition in code
(`ev/daily_card.py`, main @ 3429be50):

- `VALIDATED_MLB_SYSTEMS = {HR, NRFI, K, F5, GAME, BATTER_HITS, BATTER_TB, SB, OUTS}`.
- `is_mlb_validated_play`: row is MLB (or its system is in the set), `validated`
  is not False (and if `validated` is None the system must be in the set),
  edge within 3%–10%, and `beezy_score >= 68` — the MLB path deliberately keeps
  the 68 cut that the confluence path lowered to 40, because its rows are a
  different (historically validated) population.

The word "validated" in the code is a label inherited from the 2026 MLB season's
internal process; this audit found NO document in `docs/analysis/` reporting
sample size, ROI, CLV, or log loss for any of the nine systems, and no MLB
market_eval harness output. Any claim about MLB profitability is currently
unverifiable from the written record. Before MLB returns in spring 2027, the
systems need the same treatment the other surfaces got: a closing-line
evaluation with n, ROI, and bin breakdown per system, or the label should be
treated as unproven.
