# The distinction: real edge vs manufactured edge in our takes — 2026-11-24

Read-only analysis of the settled winter-prop pick ledger (11,613 picks, Nov 2–25, 2026) joined to the EVSweep board archives. Companion to `novig-picks-record-2026-11-24.md` and `kalshi-prophetx-picks-record-2026-11-24.md`. Thresholds and class definitions were fit on Nov 2–15 picks and evaluated untouched on Nov 16–25 (fit n=7,187 board-joined; test n=4,424). ROI is flat-stake, recomputed from logged odds and results.

## The distinction, as a decision rule

**A take is +EV-class when three things are true at once:** (1) our probability beats the best available price (the model says the price is wrong in our favor, model EV ≥ ~4% on the raw probability); (2) the price is also better than the market's own consensus by at least ~1 point (the offering book is giving more than the pack's fair — the edge is in the price, not only in our model); and (3) the sharp witness is not against it (the board's sharp reference — Pinnacle/Novig/ProphetX leave-one-out — does not price our side meaningfully below the pack). **And the rung is the main line or an easier one, and the venue×family cell is not on the cursed list.**

**A take is −EV-class when any of these holds:** it is priced at **Novig in NHL shots on goal** (cursed under every selector, both eras, both sides — see Finding 1); it is an **alternate rung harder than the main line** priced off consensus (Finding 4); or the taken price sits at or inside consensus with no corroboration (the no-gap class ran −2.2% out of sample, −11.6% in NHL SOG).

**Out-of-sample (Nov 16–25) ROI of the classes:**

| Class | n (test) | ROI (test) | ROI (fit, for honesty) |
|---|---:|---:|---:|
| Gate class: model EV ≥4% AND price ≥1pp better than consensus AND sharp not against | 1,416 | **+8.80%** [+1.9, +15.7] | +1.55% |
| — same, at Novig (ex-SOG cells) | 573 | +4.56% | — |
| — same, NHL SOG at other books | 226 | +5.34% | — |
| — same, Novig NHL SOG | 66 | −7.98% | −9.94% (n=150) |
| Everything else (board-joined test rows) | 3,008 | −1.20% | — |
| Price at/inside consensus (gap <1pp), any model view | 2,683 | −2.22% | +0.19% |
| Novig NHL SOG, all selectors | 252 | **−12.29%** | −8.48% (n=426) |
| Harder-than-main alt rungs, all books | 318 | −5.17% | −13.06% (CI excl. 0) |
| Easier-than-main alt rungs, all books | 204 | +10.37% | +7.30% |

The gate class is positive in both eras, but its fit-era margin is thin (+1.55%) and the test era was friendlier to gap-carrying picks generally. The robust results in this analysis are the negative ones: they hold in both eras, at size, under every selector we tried.

## Finding 1 — The curse is a venue×family cell, not a selector and not a gap size

Novig-priced NHL SOG lost under **every** way of choosing the picks:

| Novig NHL SOG slice | Fit (Nov 2–15) | Test (Nov 16–25) |
|---|---:|---:|
| All picks | −8.48% (426) | −12.29% (252) |
| Selected by our probability (model EV ≥4%) | −7.43% (359) | **−15.79%** (204) [−30.0, −1.6] |
| Price ≥1pp better than consensus | −3.31% (195) | −2.52% (86) |
| Price at/inside consensus | −12.85% (231) | −17.36% (166) |
| Corroborated (gap ≥1pp, sharp not against) | −8.10% (161) | −3.51% (74) |
| Overs / Unders (test) | −14.40% (197) | −4.75% (55) |

Luc's population point is correct in general — this ledger *is* the probability-selected population (every logged pick has our probability above the price's implied probability; there are zero picks with model edge < 0) — and that population converts fine pooled (+1.07%) and at ProphetX. But the Novig SOG slice of it does not. Corroboration does not rescue it, a bigger consensus gap does not rescue it, and our own probability does not rescue it. Whatever Novig's SOG price knows, neither our lambda nor the consensus has it. **The discriminator for the curse is the cell (Novig × NHL SOG), not the venue alone and not the family alone:** Novig's non-SOG test-era picks with an off-consensus price converted at +5.01% (gap 1–3pp, n=484) and +3.77% (gap ≥3pp, n=245), and SOG at other books is a normal family (rest +3.92% full-period).

## Finding 2 — Claimed edge size does not separate, in either currency

- **Consensus gap:** pooled across books, bigger gaps converted *better* (test era: gap ≥3pp +14.73%, n=623; full period rising monotonically to +7.23% at ≥5pp). The Novig memo's "same claimed size, worse conversion" is a cell effect, not a gap effect.
- **Our model edge:** flat to inverted. Model-EV buckets run +0.73% / +2.29% / +2.63% / −0.09% from smallest to largest claimed EV. The largest model-vs-consensus disagreements are the worst cells (NHL SOG, model ≥9pp above consensus: −9.12%; NBA model gap 6–9pp: −8.29%, CI excl. 0). A bigger model claim is partly a bigger model error — which is exactly what the blend's shrinkage weight exists for.
- **The sharp witness alone does not separate:** sharp-lean buckets are flat (every bucket within ±5% ROI, no ordering), and the board's `sharp_agrees` flag is true on 91% of rows. It earns its place only as the third leg of the conjunction, not as a filter by itself. (Caveat: the sharp reference set is Pinnacle + Novig + ProphetX leave-one-out, so for exchange-priced picks the witness is partly the other exchange — not fully independent.)
- **Dispersion, book count, side, and time-to-tip:** no usable separation anywhere (dispersion ≥2pp −4.13% vs rest +2.47% OOS is the only flicker, and it does not survive the fit era).

What separates is the **conjunction**: model likes it AND the price beats consensus AND sharp not against (+8.80% test / +1.55% fit) versus model likes it but the price is at consensus (−2.51% test for model EV ≥4% with gap <1pp). Neither ingredient alone is a gate.

## Finding 3 — Raw model probability is overconfident in the served population; probability-only gating is earned by no family at full weight

Conditioning on being a logged pick (our probability above the price), realized hit rates run below the stated probability almost everywhere — the selection itself imports the winner's curse into the model's own numbers:

| Model-prob quintile | Mean stated | Hit | Gap |
|---|---:|---:|---:|
| Q1 (4–42%) | 27.7% | 24.8% | −2.9pp |
| Q2 (42–51%) | 47.2% | 45.7% | −1.5pp |
| Q3 (51–55%) | 52.6% | 47.3% | −5.4pp |
| Q4 (55–60%) | 57.3% | 49.4% | −7.9pp |
| Q5 (60–94%) | 65.8% | 57.6% | −8.2pp |

This is calibration *of the selected population*, not of the model on all rows — but the selected population is the one a taker gate would bet, so it is the relevant number for gating. It is why our own fitted blends take only a fraction `c` of the model's deviation from the market. Per-family records (walk-forward blend weight `c` on logit(model) − logit(market), with t-stats; live board table from `ev/daily_projections.py` BLEND_C_BY_SPORT_STAT, 2026-11-10 walk-forward; trained-model table from the 2026-11-01 serving study; RES-15 dispositions from the Nov 18 breadth exam), against this ledger's realized gap:

| Family | Calibration record | Verdict for gating |
|---|---|---|
| NHL saves | Trained c pooled **+0.75, t 7.3** (weakest season +0.35); board c 0.15 is a prior. Ledger slice n=121 too small to confirm (gap −7.4pp ±4.5) | **Closest to earned.** Blend-led gating justified; full probability-only (c=1) is not — even here the fitted weight is 0.75 pooled / 0.35 in the weakest season. Promotion read Dec 21 stands. |
| NHL SOG | Trained c **+0.30, t 4.9**; board 0.30 is that prior pending a board fit. Ledger realized gap −6.9pp (n=1,590, se 1.3) | Blend-led with corroboration. The probability carries real signal (c>0, t≈5) and still must not gate alone — and at Novig the cell rule overrides everything. RES-11's Dec 13 judgment should be cut by book (already recommended). |
| NBA threes | Study c +0.28 (t 8.3); live board fit c 0.07. Ledger gap −5.1pp | Measured but the two fits disagree by 4×; market-led blend, corroboration required. |
| NBA rebounds | Study c +0.19 (t 7.7); board c 0.14. Ledger gap −5.7pp | Same: blend-led, corroboration required. |
| NBA assists | Study c +0.18 (t 7.7); board c **0.00**. Ledger gap −6.5pp | Board fit zeroed it — treat as unproven on the serving engine until a refit says otherwise. (The RES-15 assists-*unders* candidate is a BetMGM-specific screen result, a different claim.) |
| NBA points | Study c +0.07 (t 3.0); board c 0.06. Ledger gap −7.7pp | Weak measured signal; corroboration required. |
| NBA pra / pr / pa / ra | pra study c +0.05 (t 2.5), board 0.06; pr fitted c −1.62 (RES-09); pa c +0.70 but t 1.1, ECE 0.116 (fails standard); ra never screened | **Unproven.** Corroboration required; pr's fitted weight is negative. |
| NBA steals / blocks | Live c = 0.00, never screened (full-surface map, Nov 24). Ledger gaps −7.2pp / −11.6pp | **Unproven.** No probability gating until a first screen exists. |
| NHL goals / assists / points | Trained c +0.37 (t 5.8) / +0.34 (t 6.9) / +0.175 (t 3.5), but best-price ROI5 −0.2% / −0.3% / −1.5% — "information, not money"; board c 0.03 / 0.06 / 0.03. Ledger gaps −1.6 / −2.4 / −3.0pp (the three best-calibrated families in this ledger) | Probability carries signal but has not converted to money at best price in the trained record; corroboration required. |
| NFL (all ledger families) | Hierarchical engine **failed** the vs-market benchmark (log-loss gain −0.0066..−0.0447) and was removed from live serving; ledger rows are legacy-engine (117 hierarchical rows aside). Receptions ledger gap −9.1pp | **Unproven.** No probability-only gating. (The NFL-02 yardage holdout is a separate program and does not cover this ledger's engine.) |

**Bottom line for the doctrine:** our probability vs the best price is the right *trigger* — it already is the trigger — but at the blend weight each family has earned, never at full weight, and with the price-vs-consensus gap and the sharp witness as required co-signers outside the proven cells. No family in our records has earned c = 1.

## Finding 4 — Alt-line junk is real, and the tell is rung hardness, not loneliness

Alternate rungs are 11.2% of board-joined picks (Novig 13.5% of its picks, ProphetX 18.4%). Split by whether the rung is harder or easier than the consensus main line for the side taken:

| Alt rung type | Fit ROI | Test ROI |
|---|---:|---:|
| Harder than main (e.g. over 3.5 when main is 2.5) | **−13.06%** (470) [−22.8, −3.3] | −5.17% (318) |
| Easier than main | +7.30% (314) | +10.37% (204) |
| Main line | +1.18% (6,403) | +2.15% (3,902) |

The pattern holds inside the NBA (harder: −14.55% fit / −7.46% test) and at Novig (harder: −10.56% / −9.22%; easier: +7.70% / +21.20%). A harder rung's price is manufactured off the main line — the book interpolates the tail, our consensus reference is the main line's, and the apparent edge is the interpolation error wearing an edge's clothes. An easier rung is just a shorter-priced version of the main bet and converts like one. Luc's prime suspect cell — Novig × ALT × lone-outlier — contains **12 test-era picks (+59.67%, meaningless)**; the alt curse is not hiding there. And NHL SOG alts barely exist (58 picks all period): SOG's curse is on the main line. Our lambda does price every rung independently, which is the right antidote in principle — but Finding 3 says the lambda's tail probabilities are exactly where its selected-population overconfidence is worst (Q5 gap −8.2pp), so "the lambda confirms the rung" cannot be taken at face value for harder rungs until the tail calibration is shown, not asserted.

## Finding 5 — What did not work as a discriminator (so nobody re-tries them)

Claimed market-EV size (equal on cursed and converting rows, per the Novig memo); consensus-gap size alone (sign flips by cell); sharp lean alone; sharp-vs-consensus dispersion; book count; side; time-to-tip (flat across 0–60m through 12h+); model-EV magnitude (flat, tail inverted). The era split also matters: several separations are larger in the test era than the fit era (the gate class +1.55% → +8.80%), so any single-era read of this population overstates whatever it finds — including, possibly, parts of this memo's positive class. The negative classes (Novig SOG, harder alts) are the ones that replicate across both eras.

## Method and gaps

- **Population:** the same kelly-triggered ledger as the venue memos (`beezy.fyi/api/picks`, pulled Nov 24–25), settled win/loss rows only, game dates Nov 2–25, 2026: 11,613 picks. Every row carries the serving engine's raw side probability (`model_prob`, empirical_ewm_v2 on 11,496 rows; hierarchical_v1 on 117 NFL rows), the taken odds, the book, and a stored consensus fair (`p_fair`). Board join matched 11,611 of 11,613 picks to their day's final pre-game board row by row_key. Note the ledger book equals the board's recorded best book on the taken side in only 42% of joined rows — the logger acts on intraday first sightings while the archive is the final pre-game state, so board features are end-state approximations of decision-time features, not exact reconstructions.
- **Features:** price-vs-consensus gap (taken price's implied probability vs board consensus side probability, and vs ledger `p_fair` — the two agree in behavior); sharp lean and dispersion from the board's sharp fields; alt distance = pick's line minus the board's consensus line for that player/stat/day (the board stores exactly one line per player/stat — `line == consensus_line` on all 37,749 priced rows checked — so "alt" is measured against the consensus main line; no venue records a line-type flag, and no book's own main line is retained).
- **What cannot be reconstructed:** the per-book quote vector. Snapshots store only the best book per side, so "how many books priced within X pp of the best" — the literal corroboration count — does not exist in our data. Corroboration here is proxied by (a) the price's gap to the leave-best-out-style consensus and (b) the board's sharp fields. Storing the full quote vector (already recommended in the Novig memo) would make the literal test possible. Closing-line value was not used as a feature (it is post-decision).
- **Officials:** 61 settled official-tier rows exist; no class cut of them means anything (±50pp intervals). All results are for the tracked population the officials are drawn from.
- Analysis scripts and full bucket tables: `/tmp/novigcut/distinction.py`, `/tmp/novigcut/distinction2.py`, output `/tmp/novigcut/distinction_out.txt`.

## Proposed gate change

At decision time, using only fields the board already computes (best price and its book, consensus side probability, the sharp flag, our raw and blend probabilities, the pick's line vs the consensus line): a take fires only when **(a)** the blend probability beats the best price by the family's existing gate margin, **(b)** the best price also beats the consensus side probability by ≥1pp, **(c)** the sharp flag is not against the side, **(d)** the line is the consensus main line or an easier rung — harder-than-main alt rungs are refused unless the family's tail calibration has been separately shown (none has), and **(e)** the venue×family cell is not on the cursed list, which today contains exactly one entry — Novig × NHL shots on goal, refused at any price until RES-11's Dec 13 book cut or a fresh cohort says otherwise. Probability-only gating (dropping b and c) applies only where a family's walk-forward blend weight is measured at c ≥ 0.25 with t ≥ 2.5 on the serving engine — today that is no family on the live board table (NHL SOG's 0.30 and saves' weights are trained-model priors pending a board fit), so corroboration stays mandatory everywhere until a board fit earns an exception by name.
