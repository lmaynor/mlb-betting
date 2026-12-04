# Consult brief — thin coverage on non-main lines / the "+130 cluster" (2026-11-24)

## Luc's claim, verbatim (Nov 24, 2026)

> "Still seeing thin coverage around non-main lines throughout our app. If a -400 is a smash then so be it. Everything is always +130ish."

In substance: the plays the app surfaces (Daily Card / officials / top signals) cluster around +130; lines away from the main line — heavy favorites like −400, longshots, alternate lines — barely appear. If a −400 genuinely carries a big edge it should be surfaceable. Luc wants a design pass. CONSULT ONLY — no build is authorized by this brief.

## Step-1 evidence (measured Nov 24, 2026, by the coordinator; not impressions)

### A. The cluster is real, and it is created at the confluence step, not at ingestion

Archived projection boards, NBA+NHL, Nov 22–23, 2026 (n=1,064 priced rows; price = best book on the model's side, main line):

| Price band | ALL board rows | Confluence rows only |
|---|---|---|
| ≤ −300 | **10.9%** (116) | **0.4%** (1 of 252) |
| −299..−150 | 15.9% | 5.2% |
| −149..−101 | 35.2% | 20.6% |
| −100..+120 | 17.4% | 28.6% |
| +121..+160 | 10.7% | **20.2%** |
| +161..+300 | 5.9% | 11.5% |
| > +300 | 3.9% | 13.5% |
| median | **−109** | **+115** |

Public picks ledger (PROPS, kelly_triggered rows only — the public API exposes nothing else; 200-row/sport fetch cap limits the reachable window to Nov 22–24, n=495): **≤ −300 = 0.0%**, ≤ −150 = 5.5%, median +106, +121..+160 = 16.4%. Officials in the same window: n=2 (at +121..+160 and +161..+300) — too few to band, itself a datum.

### B. Filter inventory (file/line, exact bound, mechanical effect)

1. **`ev/daily_projections.py` `edge_fields()` (~L1320) + `pick_main_line()` (~L1264).** The board prices exactly ONE line per (player, stat): the consensus/modal line. Alternate-ladder quotes are explicitly ignored when any main-line quote exists. `confluence` requires `model_edge > 0 AND market_ev > 0 AND NOT edge_capped AND n_books ≥ 4`, where `market_ev = p_mkt(consensus de-vigged) × best-book decimal − 1` — i.e. confluence requires a book to be off-consensus, NOT the model to disagree with the market. A genuine model-driven −400 smash (model 88% vs market 80%, all books at −400) has market_ev ≈ 0 → no confluence → score basis "model" at 0.5×model_edge → never official. **This is the single largest mechanism.**
2. **`ev/daily_projections.py` EDGE_CAP = 0.15 (L342, applied ~L1320).** model_edge or market_ev > 15% → `edge_capped` → confluence killed and beezy_score forced to 0. Longshots, where best-book deviations routinely exceed 15%, are structurally capped out.
3. **`ev/daily_card.py` Tier-1 gate.** Confluence path: `0.030 ≤ market_ev ≤ 0.100`, `model_edge ≥ 0.015`, `n_books ≥ 4`, `beezy_score ≥ 40`. The 10% EV ceiling excludes exactly the large-deviation rows; the 3% floor at −400 (implied ~80%) demands the best book be ~2.4pp off fair. MLB validated path: edge ∈ [3%, 10%], score ≥ 68. Dislocation fallback: EV ∈ [4%, 9.5%], n_books ≥ 5, disp ≤ 0.035. Tier-2 outlier: EV ∈ [2.5%, 15%].
4. **Score: `score_inputs()` (~L1327) → `mlb_core/alerts/beezy_score.py` (L52).** Confluence score uses `min(model_edge, market_ev)`; edge points = min(edge_pct×4, cap); hit-probability term saturates at p ≥ 0.50, consensus term scales with the edge term. Mid-price rows maximize the min() of two percentages; at −400 the same probability gap yields a far smaller market_ev percentage, so the score mechanically favors the +100..+160 band.
5. **`ev/model_picks.py` `qualifies()` + officials stack.** Official additionally requires: stat on the measured-signal allowlist (today: NBA threes/rebounds, NHL saves only), `sharp_agrees` not False, and `blend_ev ≥ 0.025` where the blend shrinks the model toward the market with small measured weights (NBA rebounds .14 / threes .07 live table; saves higher). At −400 (decimal 1.25), blend_ev ≥ 2.5% needs p_blend ≥ 0.820 vs market 0.800 — with c = 0.14 that demands a raw model edge ≥ ~14pp. Kelly stake > 0 (the public record's inclusion rule) has the same shape.
6. **Site/API layer:** no explicit odds bound found in the picks proxy or card rendering (grep of beezy-vip lib/routes). The binding site-side fact is the 200-row ledger fetch (PRD-02, Nov 15) that can hide already-logged officials — display, not selection.
7. **Execution side (for completeness, not the app surface):** AUT-09 own-bettor `config.py` L43 `price_min = 0.25` — an explicit +300 odds ceiling ("never bet a longer price"), EV cap 10%, net EV floor 1.5%, limit-only. The PRD-04 shadow gate (adopted R2+R3, in shadow since Nov 16, day-8 read today Nov 24) carries MAX_BLEND_EV = 0.100, a +500 official odds ceiling, and a +250 NHL skater ceiling — i.e. a prior ruling already decided "longshots: no lane" (RUL-20261115 PRD-04 round 1) and Luc adopted the R2+R3 configuration. This consult reopens that question with his Nov 24 words above; the prior ruling and its adverse-selection rationale are part of the record, not a settled bar on re-asking.

### C. Ingestion verdict — the three hypotheses separated

- **Alternate lines: INGESTED but never priced.** `ev/odds_board.py` keeps main + alternate rungs (tagged `is_alt`, modal gap ≥ 1.0). But the projection board (`pick_main_line`) builds each row at the consensus line only, and game-line surfacing prices the main spread/total/ML. So non-main lines exist in the raw odds layer and are structurally absent from every surfaced surface.
- **Heavy favorites: INGESTED, then filtered by construction.** Board rows at ≤ −300 are 10.9% of supply; confluence collapses them to 0.4% (mechanisms 1, 4, 5 above). Not a feed gap.
- **Longshots: INGESTED, then capped.** EDGE_CAP 15% + Tier-1 EV ceiling 10% + (shadow) +500/+250 ceilings.

## Questions for Neon

(a) **Mechanism ranking.** Given the evidence above, which mechanism best explains the +130 cluster — the consensus-deviation definition of confluence/market_ev (B1), the percentage-based EV bands and min() score (B3/B4), the blend/Kelly arithmetic at extreme prices (B5), or the main-line-only pricing (B/C)? Rank them; say what additional measurement, if any, would change the ranking.

(b) **Admissibility design.** Should price-band admissibility change so that (i) a genuinely mispriced −400 (model far above market, books unanimous) and (ii) an alternate line with a real edge can surface as officials/top signals? If yes, design the replacement guards. Hard constraint: the current guards exist for measured reasons — winner's-curse/adverse-selection (the Nov 9 calibration: the full candidate pool ran −11.1% ROI; model-edge-only scoring was negative at every cut) and data quality (one-sided ladders cannot be de-vigged). A fix that simply deletes the EV ceiling, the edge cap, or the confluence requirement is NOT acceptable. Address specifically: probability-space (pp) bands instead of percentage-EV bands at extreme prices; a model-driven lane with its own evidence bar; how an alternate line gets a fair price and a consensus when fewer books quote it; what happens to the +500/+250 ceilings and the AUT-09 +300 ceiling.

(c) **Proof.** What measurement would prove the fix worked — pre-registerable, on the forward record: population definitions, price-band-stratified CLV/ROI reads, minimum samples per band, and the kill criteria if the new lane's extreme-price rows behave like the historical winner's-curse rows.

## Standing context

Master prompt + fresh context pack (pack-2026-11-24.md) attached. Prior relevant rulings in the record: Nov 9 Daily Play calibration (score 68→40, mechanism (a) over model-edge scoring); PRD-04 rounds 1–3 (RUL-20261115, adopted configuration now in its shadow week, day-8 read Nov 24, 2026). Anything not in this brief or the pack: answer "not in pack" rather than guessing.
