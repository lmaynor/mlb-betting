# Kalshi & ProphetX venue cuts — 2026-11-24

Extension of the Novig venue cut (`novig-picks-record-2026-11-24.md`), same ledger, same method, same discipline. Read-only; nothing was ordered or changed.

## Verdict — ProphetX

**Yes, ProphetX's price converts. There is no Novig-style winner's curse at this venue.** Across the winter-props ledger, ProphetX-priced picks returned **+2.09%** flat-stake ROI on 1,296 settled picks (95% CI [−3.88, +8.07]) vs +0.94% for all other books pooled — a +1.2-point gap that is not significant (z=+0.35), i.e. ProphetX performs like the pool, neither blessed nor cursed. The conversion diagnostics line up with that: claimed edge on ProphetX rows is the same as elsewhere (mean blend EV +3.57% vs +3.49%), closing-line value is the same (+2.48% vs +2.25%), and its hit rate (47.8%, the best of any major book) comes at *shorter* average odds (+76 vs +99 pooled) — the picks themselves perform, not just the prices.

- **NBA is the strength:** +4.49% (n=880) vs −1.59% for the rest in the NBA (gap +6.1 points, z=+1.55 — directionally strong, not yet significant). Every NBA family at ProphetX is positive: points +8.33%, assists +6.26%, threes +6.15%, combos/other +1.56%, rebounds +0.48%.
- **NHL is small and unreadable, but shows no curse:** −2.61% on only n=282 (CI ±14 points; the mix differs — ProphetX NHL rows average +95 odds vs +158 for the rest). In shots on goal specifically, the family that damned Novig, ProphetX is **+2.64%** (n=97) with a 50.5% hit rate vs 47.4% for the rest — the opposite signature from Novig's −9.90% / 44.0%, on a sample one-seventh the size. Directionally reassuring, statistically thin.
- **One genuine red flag: NFL receptions.** ProphetX −29.29% (n=49, CI [−55.8, −2.7] — significantly negative), gap vs the rest −31.4 points (z=−2.09), and the only ProphetX family with negative CLV (−0.73%). That is the winner's-curse shape in miniature. n=49 is small, but it is the one cell in this cut that says "do not trust this price here."
- **Selection is not the story at ProphetX — it is the anti-Novig.** ProphetX posts the best price on 13.5% of board slots (second only to Novig's ~39%), but it holds the best price on the model's side on only **11.7% of confluence (pick-eligible) rows vs 13.3% of all lined rows** — it is *under*-represented among the rows that create our picks, where Novig is grotesquely over-represented (56.2% of confluence vs 36.7% overall). Its ledger share (11.2%) matches its confluence share. And on the confluence rows it does win, the claimed market EV is slightly *lower* than other books' (+2.01% vs +2.50%) yet converts at the pooled rate. Nothing about ProphetX's presence in our picks is mechanically manufactured.
- **MLB (2026 season):** ProphetX +18.17% (n=262, CI [+0.4, +35.9]), essentially all from the EV system (255 of 262 rows) vs +5.16% for the rest. Positive and nominally significant, but the interval is wide and MLB CLV by book is unusable (only 11 ProphetX rows carry CLV), so treat it as encouraging, not proven.
- **Officials:** 11 settled ProphetX official-tier picks (+1.70%, CI ±70 points). Noise, like every book's officials slice.

## Verdict — Kalshi

**The graded pick ledger contains no Kalshi prices at all — zero rows, in winter props and in MLB.** Kalshi has never been a price source for the singles picks engine (the board snapshots cover sportsbooks and the two exchanges Novig/ProphetX only), so a taker-side Kalshi cut does not exist and cannot be manufactured. Anyone claiming a Kalshi singles record for our picks is inventing it.

**The Kalshi-priced record that does exist is the RFQ demo bank — and there we are the maker, not the taker.** In that operation we quote the NO side of combo (parlay) RFQs and creators take us. All 533 fires in the banked full-bank run are settled and graded (the Q5 audit in the Window 2 pre-registration §8 verified the recomputed fire PnL matches the banked PnL exactly). The record:

- **All fires: +23.88¢ per contract** (95% CI [+21.26, +26.51]), **+39.70% ROI on collateral** (collateral = Ask_NO + taker fee). Our NO side won **84.1%** of fires against a mean break-even cost of 60.2¢ — the combos creators asked us to insure failed far more often than the prices we quoted implied.
- **The Window-1 admitted subset** (188 fires admitted in time order under the admission guard — the population closest to what a live book would actually have sold): **+12.67¢ per contract** (CI [+7.35, +18.00]), **+23.09% ROI on collateral**, NO won 67.6% vs a 54.9¢ mean cost. Still strongly positive after the guard's first-come discipline cuts the raw figure nearly in half (the "first-come hurt" effect: cap-free +39.7% vs admitted +23.1%).
- **By family, NFL carries it:** fires containing an NFL leg +32.15¢/contract (n=374, NO won 93.0%); NBA +6.41¢ (n=107, CI crosses zero); NHL +2.09¢ (n=63, CI crosses zero). Pure-family cuts agree (NFL +32.41¢, NBA +5.14¢, NHL +2.84¢).
- **Concentration warning:** one day, Oct 23, 2026, contributes 195 of 533 fires (37%) and every one of them won on the NO side (+36.15¢/contract). The record is real but it leans on a slate where creators' parlays failed en masse; several smaller days are negative (Oct 24: −35.17¢ on n=5; Oct 21: −1.99¢ on n=25; Oct 31: −1.39¢ on n=31).

**What this is and is not:** these are replay-harness fills at the prices our scanner quoted, per contract, on demo tape from Oct 16 – Nov 1, 2026 — not executed trades, not dollars at Window 1 stakes, and not evidence about Kalshi singles. It answers "has Kalshi-priced flow made money" from the maker side only: the flow that asked us for combo insurance overpaid for it, heavily in the NFL. The other pending Kalshi record is AUT-01's shadow ledger, which scores Dec 1, 2026 — untouched here, as instructed.

## Tables — ProphetX

Flat-stake ROI recomputed from logged American odds and graded result; 95% CIs are normal approximations on per-bet returns. CLV is the ledger's recorded `clv_pct`. Claimed EV is the mean `blend_ev` in each row's notes.

### ProphetX vs rest — overall and by sport (winter props, settled, Nov 2–25, 2026)

| Population | n | Hit rate | ROI | 95% CI | Mean CLV (n) | Claimed EV |
|---|---:|---:|---:|---:|---:|---:|
| ProphetX, all | 1,296 | 47.8% | **+2.09%** | [−3.88, +8.07] | +2.48% (1,057) | +3.57% |
| Rest pooled | 10,317 | 44.6% | +0.94% | [−1.62, +3.50] | +2.25% (9,254) | +3.49% |
| Rest ex-Novig | 5,366 | 44.8% | +3.09% | [−0.60, +6.79] | +2.52% (4,969) | +3.62% |
| NBA ProphetX | 880 | 49.3% | **+4.49%** | [−2.57, +11.55] | +2.86% (679) | +3.36% |
| NBA rest | 4,592 | 47.8% | −1.59% | [−4.59, +1.42] | +2.74% (3,720) | +2.39% |
| NHL ProphetX | 282 | 43.3% | −2.61% | [−16.82, +11.60] | +2.10% (276) | +4.37% |
| NHL rest | 5,258 | 41.4% | +3.10% | [−1.09, +7.29] | +1.90% (5,179) | +4.52% |
| NFL ProphetX | 134 | 47.8% | −3.73% | [−20.94, +13.47] | +0.95% (102) | +3.31% |
| NFL rest | 467 | 49.5% | +1.46% | [−8.01, +10.94] | +2.30% (355) | +2.85% |

Gap tests (ProphetX minus rest): overall +1.15pp [−5.35, +7.65], z=+0.35 · NBA +6.07pp [−1.60, +13.75], z=+1.55 · NHL −5.71pp [−20.52, +9.10], z=−0.76 · NFL −5.19pp [−24.84, +14.45], z=−0.52. Stake-weighted actuals agree in direction: ProphetX +0.78% on 988 units staked; rest +1.71% on 6,604.

Era split: ProphetX +4.12% (n=687) Nov 2–13 → −0.19% (n=609) Nov 14–25, while the rest moved −0.39% → +2.24%. A fade within noise (both CIs span zero), noted for the next cut to check.

### ProphetX vs rest by family

| Family | PX n | PX ROI | PX CLV | Rest n | Rest ROI | Rest CLV | Gap (pp) |
|---|---:|---:|---:|---:|---:|---:|---:|
| NHL shots on goal | 97 | **+2.64%** | +1.69% | 1,493 | −2.27% | +3.04% | +4.92 (n.s.) |
| — SOG overs | 73 | +3.34% | +1.58% | 775 | −4.98% | +1.39% | — |
| — SOG unders | 24 | +0.52% | +2.00% | 718 | +0.65% | +4.77% | — |
| NHL saves | 25 | −11.47% | +1.13% | 96 | −1.91% | +2.80% | −9.56 (n.s.) |
| NHL points | 66 | −4.11% | +3.08% | 1,208 | +3.56% | +2.02% | −7.67 (n.s.) |
| NHL assists | 52 | +2.69% | +2.57% | 1,049 | +3.33% | +1.52% | −0.63 (n.s.) |
| NHL goals | 42 | −13.68% | +1.43% | 1,412 | +8.56% | +0.87% | −22.24 (n.s.) |
| NBA points | 176 | **+8.33%** | +3.83% | 839 | −3.91% | +2.14% | +12.23 (n.s.) |
| NBA rebounds | 140 | +0.48% | +1.65% | 905 | +1.44% | +2.76% | −0.96 (n.s.) |
| NBA assists | 241 | **+6.26%** | +2.27% | 584 | −2.55% | +2.44% | +8.81 (n.s.) |
| NBA threes | 88 | **+6.15%** | +1.85% | 841 | −0.38% | +2.68% | +6.53 (n.s.) |
| NBA combos/other | 235 | +1.56% | +4.19% | 1,423 | −2.47% | +3.23% | +4.03 (n.s.) |
| NFL receptions | 49 | **−29.29%** | **−0.73%** | 264 | +2.12% | +2.22% | **−31.40 (z=−2.09)** |
| NFL all other | 85 | +11.00% | +2.23% | 203 | +0.62% | +2.45% | +10.38 (n.s.) |

NHL SOG side detail, the direct Novig comparison: at Novig, SOG overs ran −9.6% and unders −11.1% with a 44.0% hit rate; at ProphetX, overs +3.34% (49.3% hit) and unders +0.52% (54.2% hit). No side of the ProphetX SOG book shows the curse — on n=97 total, so this clears ProphetX of the Novig pattern without yet proving a ProphetX SOG edge.

### Selection check — ProphetX best-price frequency (board archives, Nov 2–24)

| Population | ProphetX share of best price on model's side |
|---|---:|
| All lined rows (38,726) | 13.3% |
| Non-confluence rows (34,158) | 13.5% |
| **Confluence (pick-eligible) rows (4,568)** | **11.7%** |
| — NBA confluence | 16.5% |
| — NHL confluence | 6.9% |
| — NHL SOG confluence (693) | 8.4% |
| — NFL confluence | 25.4% |

Best-price slots (both sides, all lined rows): ProphetX 13.5% of 77,119 — second to Novig (~39%), ahead of Hard Rock (11.1%) and DraftKings (8.6%). Ledger share of settled picks: ProphetX 11.2% overall (NBA 16.1%, NHL 5.1%, NFL 22.3%). Mean market EV on ProphetX-best confluence rows +2.01% vs +2.50% on other-best rows. Contrast Novig: 56.2% of confluence rows vs 36.7% of all rows, claimed EV equal to other books' yet converting far worse in the NHL. ProphetX's profile is the reverse on every term.

## Tables — Kalshi RFQ demo bank (maker side: we sell NO on combo RFQs)

Grading per the harness definition: PnL per contract = (0 if YES won else 1) − Ask_NO − taker fee, fee = 0.07 · Ask_NO · (1 − Ask_NO). ROI on collateral divides by (Ask_NO + fee). All 533 fires carry a settlement and a PnL — settled share 100% of fires. Source run: `~/workspace/beezy/rfq-fullbank-run/evaluable_records.jsonl` (2,068 fully evaluated rows of 30,398 banked records; PnL is populated on fires).

| Population | n | PnL / contract | 95% CI | ROI on collateral | NO win rate | Mean cost (Ask + fee) |
|---|---:|---:|---:|---:|---:|---:|
| All fires | 533 | **+23.88¢** | [+21.26, +26.51] | **+39.70%** | 84.1% | 60.2¢ |
| Admitted (Window-1 guard) | 188 | **+12.67¢** | [+7.35, +18.00] | **+23.09%** | 67.6% | 54.9¢ |
| Fires, 2 legs | 122 | +25.37¢ | [+18.91, +31.83] | +50.70% | 75.4% | 50.0¢ |
| Fires, 3 legs | 202 | +24.99¢ | [+20.99, +29.00] | +41.55% | 85.1% | 60.2¢ |
| Fires, 4 legs | 209 | +21.95¢ | [+18.01, +25.88] | +33.20% | 88.0% | 66.1¢ |

### Fires by family content (combo contains ≥1 leg of the family)

| Family | n | PnL / contract | 95% CI | ROI on collateral | NO win rate |
|---|---:|---:|---:|---:|---:|
| NFL | 374 | **+32.15¢** | [+30.01, +34.29] | +52.80% | 93.0% |
| NBA | 107 | +6.41¢ | [−0.71, +13.54] | +12.01% | 59.8% |
| NHL | 63 | +2.09¢ | [−8.80, +12.98] | +3.08% | 69.8% |

Admitted subset by family: NFL +24.89¢ (n=69, ROI +47.95%) · NBA +8.00¢ (n=70, +16.29%) · NHL +3.59¢ (n=54, +5.37%). Fire PnL distribution: median +31.4¢, p10 −30.2¢, max +80.5¢; 84.1% of fires profitable per contract (identical to the NO win rate, since a fire profits exactly when NO wins after fee at these prices — the fee is inside the quoted cost).

Day concentration: Oct 23, 2026 alone holds 195 fires (36.6%), all NO wins, +36.15¢/contract — over half the bank's total +127.30 contract-units of PnL comes from that one day (+70.49). Excluding Oct 23, the remaining 338 fires still average +16.80¢/contract. Negative days exist (Oct 24 −35.17¢ n=5; Oct 29 −17.65¢ n=9; Nov 1 −28.70¢ n=2; Oct 21 −1.99¢ n=25; Oct 31 −1.39¢ n=31) but are small-n except the last two.

## Method, population, and limits

- **ProphetX cut:** identical population and machinery to the Novig cut — the production picks ledger as served by `beezy.fyi/api/picks` (kelly-triggered rows only), pulled Nov 24–25, 2026 and retained from that analysis (no re-pull): 11,613 settled winter-prop rows (Nov 2–25, 2026) and 13,880 MLB rows. ROI recomputed from logged odds and result; CLV is the ledger's `clv_pct`; claimed EV is the per-row `blend_ev` from the row notes (the board-archive `market_ev` is used only in the selection check, as in the Novig memo). Board archives: `EVSweep/{nba,nhl,nfl}_props/archive/2026-11-{02..24}.json` (local copies from the Novig analysis). Boards store only the best book per side, so ties for best are invisible — best-price shares are floors, for ProphetX as for Novig.
- **ProphetX NHL mix caveat:** ProphetX NHL rows are only 282 and skew to shorter prices (avg odds +95 vs +158 rest) — its NHL population is not the same shape as the pooled NHL population, so NHL comparisons carry mix risk on top of small n.
- **Kalshi ledger check:** book values enumerated across all settled rows of both ledgers — props: novig, prophetx, hardrock, draftkings, betmgm, espnbet, betrivers, fanduel, fanatics, bet365, caesars, parx, thescore_bet; MLB adds partycasino, thescore, underdog, fliff, sugarhouse, sleeper, and book=None rows. **Kalshi appears in neither, at any result status.** The singles engine's price sources never included Kalshi.
- **Kalshi RFQ record:** the banked full-bank run over the demo tape (tape: `gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/demo/2026-10-26/` and `2026-10-27/`; evaluated run files in `~/workspace/beezy/rfq-fullbank-run/`). Fires are the scanner's would-quote decisions in replay; PnL is the harness's graded per-contract figure, cross-verified by the Q5 audit (pre-registration §8: all 2,068 banked roi_no_taker values reproduce exactly; recomputed fire PnL matches banked PnL). Family assignment joins each fire's combo legs (`evaluable_combos.jsonl`) and classifies by leg series prefix. Caveats: replay fills, not executions; per-contract units, not Window 1 dollar stakes; a single October 2026 demo window, NFL-heavy (374 of 533 fires touch an NFL leg) and one-day concentrated. AUT-01's Dec 1 scoring of its shadow ledger is a separate, later Kalshi record and was not touched.

## Sources

- Ledger + board data: retained pulls from the Novig cut (Nov 24–25, 2026) — `/tmp/novigcut/props_{nba,nhl,nfl}.json`, `mlb_all.json`, `arch/` board archives; originals at `https://beezy.fyi/api/picks` and `gs://concrete-crow-445205-m4-mlb-data/EVSweep/`.
- Novig comparison figures: `~/workspace/beezy/novig-picks-record-2026-11-24.md`.
- Kalshi RFQ: `~/workspace/beezy/rfq-fullbank-run/evaluable_records.jsonl` + `evaluable_combos.jsonl`; audit basis `~/workspace/beezy/rfq-window2-preregistration-2026-11-19.md` §8; tape `gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/demo/`.
