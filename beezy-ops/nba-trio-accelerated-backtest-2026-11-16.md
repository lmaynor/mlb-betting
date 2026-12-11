# NBA-05 — Accelerated promotion backtest: NBA Tier 1 trio (points, rebounds, threes)

**Date:** Nov 16, 2026 · **Work item:** NBA-05 (NBA program) · **Type:** analysis only — no production changes, no flag changes
**Question:** can the Dec 15 confluence judgment (NBA-04, n=75) be pulled forward for any of the PRD-04 Tier 1 trio?

## Verdict

**KEEP DEC 15 for all three markets. Nothing is promote-ready, and nothing is a clean NO.** The forward window does not fail on CLV or ROI — it fails on volume: the production gate fired 9 times in 22 game days across the whole trio (Form A). No market is within an order of magnitude of the n ≥ 75 the promotion bar requires. Two riders matter as much as the verdict:

1. **The Dec 15 judgment cannot execute as specified.** At the observed forward selection rates, Dec 15 arrives with roughly n ≈ 12 (points), n ≈ 9 (rebounds), n ≈ 0–2 (threes) under Form A — not 75. Reaching 75 per market at these rates takes ~330–410 game days for points/rebounds and is unbounded for threes (zero selections in the window). The binding constraint is the gate's throughput on the live book census, not the trio's pricing.
2. **Rebounds carries a historical contradiction flag.** Under the production gate's own selection rule, the historical walk-forward lost significantly at the median book under both forms (Form A −30.0% [−47.5, −16.5], n=106; Form B −32.8% [−59.9, −1.1], n=48). The blend's underlying edge is real (see below), but the gate selects a different, losing slice of it. Rebounds is the closest of the three to NO; it is held at KEEP only because the forward window is empty rather than failing.

### Verdict table — forward window first (banked Oct 21 – Nov 15, 2026; 22 game days; never fitted on)

Promotion bar (per market, at least one form): CLV ≥ +1.00% at t ≥ 1.65, softest-line ROI > 0, n ≥ 75 forward selections, historical walk-forward not contradicting.

| Market | Form | n priced | n selected (rate) | CLV % (t, n) | Softest-line ROI | Median-book ROI | Bar met? |
|---|---|---|---|---|---|---|---|
| Points | A production | 795 | 5 (0.63%) | +7.73 (t 3.92, n=5) | +23.8% | +11.2% | No — n=5 vs 75 |
| Points | B decay challenger | 795 | 3 (0.38%) | +7.20 (t 2.12, n=3) | +33.1% | +21.1% | No — n=3 vs 75 |
| Rebounds | A production | 753 | 4 (0.53%) | +12.79 (t 9.35, n=4) | +106.9% | +84.4% | No — n=4 vs 75 |
| Rebounds | B decay challenger | 753 | 2 (0.27%) | +12.63 (n=2, no t) | +99.7% | +80.0% | No — n=2 vs 75 |
| Threes | A production | 664 | 0 (0.00%) | — | — | — | No — n=0 |
| Threes | B decay challenger | 664 | 0 (0.00%) | — | — | — | No — n=0 |
| Pooled | A / B | 2,212 | 9 / 5 | +9.98 (t 14.4) / +9.37 (t 9.4) | +60.7% / +59.7% | +43.7% / +44.7% | — |

Forward CLV/ROI point estimates are positive everywhere they exist, but on n ≤ 5 per cell they are anecdote-grade, not decision-grade (the rebounds ROI is four winning bets at ~even money). They do not clear the bar and they do not trigger NO. CLV here is the production price-ratio form against the last pre-tip snapshot at the decision line; that snapshot is a median 5.5 hours before tip on this panel, so these are mid-afternoon CLVs, not true-close CLVs (see Caveats).

### Historical walk-forward (2022–2025, seasons as folds; the gate's record)

| Market | Form | n priced | n selected | Blend LL vs market LL (Δ, t) | ECE blend / market | Softest-line ROI [CI] | Median-book ROI [CI] |
|---|---|---|---|---|---|---|---|
| Points | A | 68,357 | 22 (0.03%) | 0.6921 vs 0.6922 (−0.0001, t −1.1) | 0.0099 / 0.0131 | −5.0% [−45.2, +30.1] | −15.2% [−50.9, +16.8] |
| Points | B | 68,357 | 18 (0.03%) | 0.6921 vs 0.6922 (−0.0001, t −0.7) | 0.0055 / 0.0131 | −7.6% [−45.3, +33.5] | −17.3% [−51.3, +20.0] |
| Rebounds | A | 68,806 | 106 (0.15%) | 0.6865 vs 0.6874 (−0.0008, t −5.9) | 0.0125 / 0.0193 | −21.3% [−40.9, −5.9] | −30.0% [−47.5, −16.5] |
| Rebounds | B | 68,806 | 48 (0.07%) | 0.6863 vs 0.6874 (−0.0010, t −4.6) | 0.0042 / 0.0193 | −24.4% [−55.3, +10.7] | −32.8% [−59.9, −1.1] |
| Threes | A | 61,561 | 46 (0.07%) | 0.6723 vs 0.6727 (−0.0005, t −9.2) | 0.0174 / 0.0196 | −3.7% [−33.4, +24.5] | −14.2% [−40.6, +10.9] |
| Threes | B | 61,561 | 27 (0.04%) | 0.6717 vs 0.6727 (−0.0011, t −4.2) | 0.0046 / 0.0196 | +16.8% [−19.0, +53.4] | +3.9% [−28.0, +36.7] |
| Pooled | A | 198,724 | 174 | 0.6840 vs 0.6845 | 0.0129 / 0.0172 | −14.6% [−31.4, +1.5] | −24.0% [−38.9, −9.8] |
| Pooled | B | 198,724 | 93 | 0.6838 vs 0.6845 | 0.0043 / 0.0172 | −9.2% [−30.6, +16.0] | −19.1% [−38.4, +3.1] |

### Forward calibration (priced universe, forward window)

| Market | Form | Blend LL vs consensus LL (Δ) | ECE blend / consensus |
|---|---|---|---|
| Points | A | 0.6920 vs 0.6909 (+0.0011, ns) | 0.0144 / 0.0335 |
| Points | B | 0.6903 vs 0.6909 (−0.0006, ns) | 0.0196 / 0.0335 |
| Rebounds | A | 0.6844 vs 0.6846 (−0.0003, ns) | 0.0362 / 0.0422 |
| Rebounds | B | 0.6829 vs 0.6846 (−0.0017, ns) | 0.0267 / 0.0422 |
| Threes | A | 0.6865 vs 0.6861 (+0.0004, ns) | 0.0239 / 0.0288 |
| Threes | B | 0.6891 vs 0.6861 (+0.0030, ns) | 0.0438 / 0.0288 |

On the forward priced universe the blends are statistically indistinguishable from the consensus on log loss, and every ECE is far above the historical window's (early-season panel, morning snapshots). Calibration neither promotes nor blocks anyone here; volume does.

## Method

- **Forms.** (A) Production form: board engine (`empirical_ewm_v2`, shipped constants, no absence information — the study's `ship_noabs` variant, the live pricer's closest analog) + live blend weights from `BLEND_C_BY_SPORT_STAT` (points 0.06, rebounds 0.14, threes 0.07; c-only logit form) + the PRD-04 Tier 1 gate applied through the repo's own `ev.prd04_officials.shadow_verdict`. (B) Decay challenger: (a, b, c) refit by logistic MLE with 180-day half-life decay weights, refit walk-forward (per scored season on earlier seasons only; for the forward window, one fit on all history ≤ 2025 weighted as of Oct 16, 2026).
- **Historical panel.** BettingPros consensus (≥3 two-sided real books, de-vigged median fair, modal line), 238,693 trio props; 226,547 joined to the box-score master under the study's fail-closed identity rules (9,595 void-DNP, 2,050 duplicates dropped); 198,724 priced in scored seasons 2022–2025 (2021 is fit-only). Prices: panel best price (softest) and cross-book median price, both stamped at the panel's last pre-tip snapshot. Historical CLV is not computable (one snapshot per day) and is not reported.
- **Historical gate deviation (stated, one direction only).** The BettingPros panel carries no Pinnacle/Novig prop reference, so the gate's sharp check cannot be expressed historically; it was stripped. Historical selections are therefore an upper bound — the check can only remove rows.
- **Forward panel.** OddsAccum intraday snapshots (DEC-08 accumulator), Oct 16 – Nov 16 banked; settled window = games Oct 21 – Nov 15, 2026 (master outcomes). Decision snapshot = first pre-tip snapshot where the prop is consensus-eligible (≥3 non-DFS books two-sided at the modal line); prices are decision-time prices under the production selection rule (best non-offshore price; DFS books excluded; consensus = de-vigged median). 2,837 consensus-eligible props → 2,232 identity-joined → 2,212 engine-priced. The full gate ran here, sharp check included (Novig/ProphetX/Pinnacle present; reference built by `prd04_consensus_fields`, bet book excluded). CLV = production price-ratio form, entry best price vs best price at the last pre-tip snapshot quoting the decision line.
- **Walk-forward discipline.** Nothing fitted on a window is judged on it: historical fits for season S use seasons < S only; the forward window was never fitted on (the Form B forward fit uses history through Apr 2026, weighted to Oct 16, 2026). Forward and historical results are reported separately throughout; nothing is pooled across them.
- **Validation.** The frame reproduces the Nov 1 study on its own selection rule (blend-vs-price edge ≥ 3%, walk-forward refit blend, median price): rebounds +5.0% [+0.9, +8.4] (n=2,604) vs the study's +5.0% [+1.7, +8.5]; threes +6.1% [+2.2, +10.4] (n=2,490) vs +6.3% [+2.8, +9.6]; market log losses match to ~0.001 per stat. The gated losses above are a property of the gate's selection, not of the frame.

## Per-market sections

### Points — KEEP DEC 15 (weakest case of the three)

- **No information content anywhere.** Walk-forward blend c by scored season: −0.03 / +0.01 / +0.03 / +0.01 (all t < 2); pooled c +0.01 (t 1.1). The decay fit as of Oct 16, 2026 is c +0.005 with b 1.33 — the fit leans on the market slope and gives the model ~no weight. Blend log loss equals market log loss (Δ −0.0001) under both forms.
- **Historical gate record:** 22 (A) / 18 (B) selections in four seasons, ROI negative at both price points, CIs spanning zero — inconclusive, not damning, because the gate almost never fired.
- **Forward:** 5 (A) / 3 (B) selections; CLV +7.7% / +7.2% and ROI positive on that n, but the consensus-fair CLV on the same bets is −0.55pp — the consensus did not move toward the model; the price-ratio CLV came from best-price dispersion narrowing. The Nov 2 forward audit (below) had points at −9.5% ROI on 229 tracked picks.
- **Read:** points is a market-echo stat for this engine. Its Dec 15 judgment should weigh the c ≈ 0 evidence, not the 5 forward bets.

### Rebounds — KEEP DEC 15, flagged (closest to NO)

- **The underlying edge is real and decaying.** Walk-forward c: +0.22 (2022) → +0.19 → +0.17 → +0.13 (2025), t 5.7–8.0 throughout — a ~40% decay across the window, replicating the Nov 1 finding. Decay-weighted refits fall faster (2025 fit c +0.07). Pooled decay fit for the forward window: c +0.117. Blend beats market on log loss (Δ −0.0008, t −5.9; Form B Δ −0.0010 and ECE 0.0042 vs market 0.0193 — the best-calibrated cell in the run).
- **But the production gate loses with it.** Gated selections: Form A 106 bets, −21.3% at the softest price [−40.9, −5.9], −30.0% at the median [−47.5, −16.5]; Form B the same shape. Losses concentrate in 2025 (91 of 106 Form A selections; median ROI −26.5%). This is not a stale-quote artifact: the selections' best-price quotes were the freshest in the panel (median quote age ≈ 0 min vs 11 min for all priced rows; only 6% older than an hour). The gate requires model edge ≥ 1.5pp AND market EV 3–10% at the best price AND blend EV 2.5–10% AND score ≥ 40 — a joint-disagreement tail that historically marks the rows where the apparent value is a book-specific outlier the rest of the market is right to ignore. The study-rule slice (blend vs price ≥ 3%, no market-EV band, no score floor) won +5.0% at the median on the same frame: the edge lives in blend-vs-price disagreement, not in the gate's joint tail.
- **Forward:** 4 (A) / 2 (B) selections, all winners at ~even money (ROI +106.9% / +99.7%, CLV +12.8% / +12.6%, consensus-fair CLV +1.9pp). Directionally encouraging, statistically empty.
- **Read:** do not promote rebounds on the current gate. If anything is redesigned before Dec 15, it is this market's gate slice — the promotion case rests on the study-rule selection, which is not what production runs.

### Threes — KEEP DEC 15 (forward-vacuous)

- **Historical edge real, decaying fastest.** Walk-forward c: +0.37 → +0.23 → +0.22 → +0.18 (−52% across the window), t 3.7–6.5. Pooled decay fit: c +0.198 — the largest model weight in the trio. Study-rule replication: +6.1% median-book ROI at ≥3% edge (n=2,490), matching the Nov 1 study.
- **Historical gate record:** Form A 46 selections, −3.7% softest / −14.2% median (CIs span zero); Form B 27 selections, +16.8% softest / +3.9% median (CIs span zero). Inconclusive both ways; the decay challenger is the better-behaved form here (best ECE of the trio, 0.0046).
- **Forward:** the gate never fired — 0 selections in 664 priced props under both forms. There is no forward evidence for threes at all, positive or negative.
- **Read:** threes has the strongest claim on the underlying edge and the emptiest forward record. Its Dec 15 judgment will be a historical-form judgment unless the gate's throughput changes.

## The forward audit on record (Nov 2, 2026)

`docs/analysis/props_forward_audit_2026-11-02.json` — 13 days, Oct 20 – Nov 1, 2026, tracked picks (not officials-gated): points ROI −9.5% [−23.0, +2.3] (n=229, hit 44.1%); rebounds −7.2% [−21.7, +6.9] (n=259, hit 44.8%); threes −3.5% [−22.5, +16.2] (n=225, hit 44.4%); all-NBA −8.6% [−17.3, −0.3] (n=1,197); by model-edge bin, every bin below +10% lost (−15.5% / −14.1% / −4.9%), the >10% bin was +1.1% [−11.9, +10.6]. This run corroborates it on an independent panel and selection: ungated model-side bets at the median book on the forward window lost −8.6% (points), −6.5% (rebounds), −9.5% (threes), pooled −8.2% [−13.0, −4.3] (n=2,212). At the best price the same bets show +14% to +31% — the line-shopping artifact the Nov 1 study also isolated (its no-model control beat the blend at best price); on this dispersed morning panel the best-vs-median gap is +22 to +37 points and is not edge.

## Why the gate fires so rarely (forward kill decomposition, Form A, 2,212 priced rows, 9 pass)

Rows failing each check (non-exclusive): market-EV band 2,097 (95%); blend-EV band 2,005 (91%); Beezy Score < 40: 1,947 (88%); fewer than 4 books 1,573 (71%); sharp check fail 996 (45%) + missing 68; model edge < 1.5pp: 314; price above +500: 21. Five near-independent filters each remove most of what the previous one left. The market-EV band is the largest single killer: at a morning decision snapshot, the best non-offshore price seldom sits 3–10% above the consensus fair on the model's side while also clearing the blend band, the score floor, a 4-book census, and the sharp check. Historically the same conjunction fired 174 times in 198,724 priced props (0.09%).

## Decay-fit disposition (NBA-01)

The NBA-01 decay-blend offline fit did not exist in the workspace — the registry carried it as scheduled/judged Nov 16 with no artifact. It was run inside this lane as Form B (180-day half-life, walk-forward; specification per Argon data-methods direction D3). Findings: decay-weighted c falls faster than the pooled fit for rebounds (2025: +0.07 decay vs +0.13 plain walk-forward) and threes (+0.12 vs +0.18); the challenger improves calibration (pooled ECE 0.0043 vs 0.0129 Form A; ΔLL −0.0010/−0.0011 for rebounds/threes) but does not change any verdict — it selects even fewer rows (93 vs 174 historical; 5 vs 9 forward) with the same gated-ROI shape. The pooled decay parameters as of Oct 16, 2026 (the forward Form B): points (a −0.045, b 1.325, c +0.005); rebounds (a −0.037, b 1.013, c +0.117); threes (a −0.060, b 1.012, c +0.198).

## Caveats and panel gaps

- **Forward close is not a close.** Snapshot cadence was ~2/day early in the window, rising to ~10/day after Oct 31; the last pre-tip snapshot is a median ~5.5 hours before tip for the selections. Forward CLV is therefore measured to a mid-afternoon line. The AUT-01 closing panel (the true-close source) has only Nov 14 banked for NBA and was not used.
- **Forward decision time is a morning snapshot.** First consensus-eligible snapshot ≈ 13:30 UTC on game day for most props. Production first-sights rows on its own feed through the day; the selection mix would differ at later decision times, in an unknown direction.
- **Book census binds.** The accumulator panel's non-DFS census at the modal line is thin early (Novig/Bovada/ProphetX/DraftKings dominate; FanDuel appears in only ~6k of 330k quote rows). 71% of priced forward rows fail the 4-book minimum alone. The gate's throughput problem is partly a feed-coverage fact, not only a gate-design fact.
- **Historical gate record is mostly a 2025 record.** 91 of 106 rebounds Form A selections (and the bulk of the trio's 174) fall in the 2025 season, when panel book coverage peaked. Treat the gated historical ROI as a recent-regime read, not a four-season average.
- **Historical prices are last-snapshot prices.** The BettingPros panel keeps one snapshot per day; its "best price" is the best quote still standing at that snapshot, and its quote-age field shows gate selections were fresh (median ≈ 0 min) — but intraday decision-time prices cannot be reconstructed from this panel, and historical CLV is not computable from it.
- **Engine variant.** Pricing used `ship_noabs` (no absence/injury information), the live pricer's closest variant. A variant with absence information would price some rows differently; that variant is not what production runs for these markets today.
- **Small-n honesty.** Every forward gated number rests on n ≤ 5 per market/form. They are reported because the brief requires the forward window's own n and numbers; none of them should be quoted without the n attached.
- **Bootstrap CIs** are date-clustered (600 resamples); CLV t-stats use date-clustered standard errors. ECE uses 10 equal-width bins on P(over).

## Reproducibility

Run artifacts (frames, fits, results JSONs, scripts) are in `~/workspace/beezy/nba05-work/` (`work_hist/hist_results.json`, `work_fwd/fwd_results.json`, `diag.json`; drivers `hist_stage1.py`, `hist_stage2.py`, `hist_analyze.py`, `fwd_panel.py`, `fwd_decide.py`, `fwd_price.py`, `fwd_analyze.py`, `common.py`, `diag.py`), executed Nov 16, 2026 against repo main `7a1ce1b4` (worktree `mlb-betting-nba05`). The gate was applied through the repo's own `shadow_verdict`; the blend through a vectorized replica of `blend_p_over` verified exact against the scalar production function (max diff 1e-16). A VM reboot mid-run destroyed the first attempt's /tmp scratch; all reported numbers come from the post-reboot rerun, whose stage counts reproduce the first run exactly (238,693 consensus rows; 2,212 forward priced).
