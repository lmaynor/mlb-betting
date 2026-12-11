# Argon consult packet, round 2: PRD-04 officials scope — Luc's doctrine, fuller evidence, and corrections to round 1 (Nov 15, 2026)

You ruled on PRD-04 earlier today (RUL-20261115-prd04-officials-scope: allowlist out, score floor 45, assists in with guardrails, no longshot lane, mandatory shadow week with a CLV pass bar). Luc has pushed back with a doctrine of his own and asked for more evidence on the table before he decides. This packet gives you (1) Luc's position, stated as propositions for you to judge, (2) corrections to facts in the round-1 packet and in your ruling, both found by reading the gate code and the study files directly, (3) the per-market evidence annex in condensed form, and (4) the questions. Rule again, question by question, with numbers that bind.

## 1. Luc's position (his words, lightly arranged)

- "Feed him more evidence for all of the markets and let him decide. I just feel like we have more to give, maybe by different confidence level thresholds."
- "Our models don't predict everything, but we have a price and we can stick to it, and if the price is better than the market, then we should bet it. There's always going to be anomalies with the models, and we need to attack them."
- "It doesn't need to be CLV. If we have information or a model that says to bet, then we do it. If a line is soft at open, we hit it. We probably will get CLV anyways because we attacked a bad line that they ran."
- "Books shouldn't be assumed to be the sharpest. We have our reference books for the actual sharps, like Pinnacle and the prediction markets. Do not assume that DraftKings and FanDuel are inherently sharp. They aren't."
- "Lines are softest at open and then they react. I want to start checking them around 11pm or 12am at night and attack."

## 2. Corrections to round 1 (verified in code and study files today)

a) **There are two blend tables and the live board does not use the one cited in round 1.** The study table (calibration.py BLEND_C, from the Oct 15 BettingPros walk-forward) says threes .28, assists .18, rebounds .19. The live board's p_blend/blend_ev uses ev/daily_projections.py's walk-forward table (replaced Nov 10 under your own D3 direction): threes .07, assists .03, rebounds .14, points .06, pra .06. Any weight cited for a live decision must say which table. The officials' blend_ev today is computed with the small table.

b) **The 10% blended-EV cap does not exist in code.** blend_ev has a floor (≥ 0.025) and no upper bound in ev/model_picks.py or ev/daily_card.py. The caps that exist: Tier-1 market_ev band [3%, 10%]; confluence dies if model_edge or market_ev exceeds 15% (EDGE_CAP). Your ruling's "keep MAX_BLEND_EV = 0.10 absolute" describes a constant the code does not enforce. The round-1 packet's Q4 text made the same error; the calibration record has been corrected in the registry.

c) **The sharp check is narrower and weaker than "sharp-agreement" sounds.** SHARP_BOOKS = {pinnacle, novig, prophetx}. DraftKings and FanDuel are not in it (Luc's premise is already half-built). But: the check is fail-open (no sharp quote → agrees), the tolerance is 1 point, and the code comment labels it "UNVALIDATED as a filter". The consensus fair itself is the UNWEIGHTED MEDIAN of every non-DFS book's de-vigged fair, retail books included at full weight; Pinnacle enters as a reference price whenever ParlayAPI carries it (payload-dependent; it never quoted props in the BettingPros study feed, so every fitted weight was fit against a Pinnacle-free consensus). Kalshi never enters the props consensus at all (separate modules). Novig and ProphetX enter the median as ordinary books.

d) **Assists, with the real numbers.** Your -18.8% ROI figure was ours after all: props_forward_audit_2026-11-02.json, n=133, CI [-36.6, -3.0]. The assists fit in the study is n=42,723 (your 210,886 was the pooled all-stats n). The 2025 walk-forward for the board engine puts assists at c +0.01, "now noise", and the live board weight is .03. Novig two-sided coverage of NBA assists is 0.0% across 24,967 prop-days.

e) **Saves.** Your c = +0.75 (t 7.3) is the trained model's fit. The board serves the empirical engine (the trained props flag is unset in production); its saves fit is +0.48 pooled but regime-dependent by season (-0.23 / +0.84 / +0.19), and the live board weight is a 0.15 prior. SOG has the mirror-image problem: its +0.30/+0.34 fits belong to the trained research model and the study; the board engine serving SOG rows has never had its own blend fit ("NOT measured at all: NHL sog on the board engine" — ev/model_picks.py).

f) **Timing.** The gate makes no opener-vs-later distinction. The picks job runs hourly at :40 UTC, logs the first qualifying sighting at that sighting's price, never re-prices; board payloads older than 45 minutes log nothing. In practice first sightings are often early/intraday prices, but nothing targets the opener window Luc names (roughly 11pm–12am CT the night before).

## 3. Per-market evidence (condensed; full annex with sources available)

Fitted support (study table c, t, n) / live board weight / forward audit ROI (Nov 2, 13 days) / Novig two-sided coverage / replay officials per week at Score 40/45/50 with the list removed:

NBA points: +.07 (t 3.0, 43.5k) / .06 / -9.5% (n 229) / 46.7% / 1/1/1
NBA rebounds: +.19 (t 7.7, 44.3k) / .14 / -7.2% (n 259) / 59.3% / 5/2/0
NBA assists: +.18 (t 7.7, 42.7k) / .03 / -18.8% (n 133, CI excludes 0) / 0.0% / 7/5/3
NBA threes: +.28 (t 8.3, 40.6k) / .07 / -3.5% (n 225) / 67.1% / 1/1/0
NBA pra: +.05 (t 2.5, 39.7k) / .06 / -26.5% (n 107, CI excludes 0) / 0.9% / 3/0/0
NBA pr/pa/ra/steals/blocks: never fitted (no BettingPros lines); live weights are priors .05-.11; forward audit n 22-79, all CIs span 0; replay 1/0/0 combined at 40, zero above.
NHL sog: +.30 study (t 4.9) and +.34 grace rerun (t 8.2) for the trained model; board engine never fitted; live weight .30 as a prior from the trained model / forward +1.7% (n 447) / 80.0% / 15/5/2. Trained model beat Pinnacle close on log-loss (0.6806 vs 0.6823, n 16,267); soft-layer blend ROI +5.1% [+0.2, +10.0] at a 3-12pp disagreement gate, n 1,653.
NHL saves: board engine +.48 pooled, regime-dependent; trained +.75 / live prior .15 / forward +1.0% (n 43) / 63.1% / 0/0/0 (fails earlier checks all week).
NHL goals/assists/points: board engine fits +.03/+.06/+.03 (t 1.0/2.7/0.9); trained fits +.37/+.34/+.175 but trained rows are not served (flag off) and their ROI5 cells are -0.2%/-0.3%/-1.5%; forward audit -7.7%/+2.7%/+4.4% (n ~300 each) / replay at 40: goals 0, assists 3, points 4; zero at 45+.
NFL: production c = 0 for every stat. Fitted but not adopted on the BettingPros feed: pass_yds +.43 (t 2.0, n 594, dismissed on multiplicity), receptions +.10 (t 1.2), rec_yds +.02, rush_yds +.03. A different engine (hierarchical) shows holdout-confirmed log-score gains at real book lines (rush_yds c +.25 t 2.9; rec_yds and pass_tds allowlist gains), but that engine's rows are gated OUT of the served board today. Pooled NFL residual study: no out-of-sample gain (9 markets, 33,434 props). anytime_td is one-sided: no two-sided consensus exists to fit or to gate against. Forward audit NFL cells are n ≤ 79, mostly no information.

Confidence-threshold evidence Luc asked us to surface: the Nov 5 confidence-gated evals (NBA and NFL game lines; gating on the engines' own confidence that components agree) found the profit-by-confidence story uniformly negative — higher-confidence bins did not produce better ROI; ROI at the close was negative or indistinguishable from a no-model both-sides control in every cell, and best-price ROI was matched by the control, i.e. mostly line shopping. Caveat for your judgment: those were game-line engines graded against closing lines, not prop dislocations against soft books at open. The one positive band result in the records is the SOG soft-layer gate above (a disagreement band of 3-12pp against consensus, not a confidence bin).

## 4. Questions

1. Tiered floors: given the annex, does a tiered design (score floor set per market by confidence tier) beat your single floor of 45 with the c=0 fallback guardrail? If tiered, name the tiers, which markets sit in each on this evidence, and each tier's floor. If not, say what the annex changes, if anything, in the round-1 configuration.
2. Stick to our price: Luc's rule is "if our price beats the market's, bet it," with anomalies attacked rather than filtered. The forward audit is negative in most fitted NBA cells. Reconcile: is the forward audit measuring the wrong thing for an opener-attack strategy (it graded the board's served prices, hourly first sightings, not openers), or is it evidence the rule loses? State what measurement would settle it.
3. CLV: Luc holds CLV is an outcome that follows from attacking bad openers, not a bar. Does the shadow week's Bar 3 (mean CLV ≥ +1.0%) survive as a pass bar, become a reported metric only, or get replaced, and by what?
4. Sharp reference: the consensus is an unweighted median of all books and the sharp check is fail-open and self-described as unvalidated. Should the build (a) rebuild the consensus around a sharp reference set (Pinnacle plus prediction markets where they exist), (b) keep the median consensus but make the sharp check fail-closed and validated, or (c) leave both and change nothing? Name the choice and its binding parameters. Note Kalshi does not currently reach the props consensus at all; say whether it should.
5. Opener attack: Luc wants checks in the opener window (about 11pm-12am CT) hitting soft opening lines. Design it: which checks run then, what minimum book count and dispersion apply when books are still posting, how first-sighting locking changes, and how the shadow week measures an opener cohort separately. If the opener window is wrong for these leagues' actual posting times, say what the right window is.
6. Given correction (b), should the build add a real blended-EV cap, and at what value? Given correction (a), should the two blend tables be unified before any of this ships, and onto which table?

Answer each with a ruling and the numbers that bind it. Where you change a round-1 ruling, say so explicitly.
