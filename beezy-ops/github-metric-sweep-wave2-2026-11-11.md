# GitHub Metric Sweep — Wave 2 — 2026-11-11

Luc's reaction to wave 1: a yield of 1 feels low. Wave 2 attacks wave 1's known coverage gaps (the unrun commit surface, the wrong soccer vocabulary, off-GitHub primary sources) and, per Luc's Nov 11 ~01:27 CT amendment, applies a DUAL BENCHMARK: a candidate qualifies against the sharp close (wave-1 rule) OR against soft/retail lines (named soft books, median/multi-book consensus, a rule-based best-price screen, or exchange prices). The monetization target is the soft layer; a model that tracks the close and harvests soft outliers is a valid edge. After-the-fact best-price line shopping with no stated rule (the SilverCrocus pattern) remains UNVERIFIABLE. Candidates are reported in two classes, never blended.

Wave 1 deliverable: `github-metric-sweep-2026-11-11.md`. Wave 1 queries were not re-run.

## Incremental yield table (wave 2 only)

| Gap / surface | Query families run | Yield | Noise | Genuine candidates |
|---|---|---|---|---|
| GAP 1 — GitHub commit search (direct web, `type=commits`) | 4 ("log loss"+"closing"+betting; "closing line value"+ROI; "beat the close"; "ranked probability score"+market; plus "log loss"+"Pinnacle") | ~10 rendered results per query (unauthenticated rendering caps pagination) | Most hits are feature/chore commits mentioning the terms, not results | 1 artifact dug (PredictionMatrix market-lab, below); several commit snippets self-report negatives ("Model does not beat closing lines"; "no standalone edge vs Pinnacle" on an OOS LL 0.660 NHL fit) |
| GAP 1 — GitHub code search (direct web) | 1 attempt (RPS + Pinnacle) | **Blocked**: unauthenticated code search returns a sign-in wall | n/a | 0. Wave 1's connector code search remains the only code surface run. Gap partially open (see coverage statement) |
| GAP 2 — RPS vocabulary | RPS + football/Pinnacle/market (web + GitHub + commits) | Pitcan 2026 (arXiv), Mundialytics, 2023 Soccer Prediction Challenge, Hubáček 2017/2019 | RPS library code, glossary/CRPS finance hits | 2 dug, both DOES NOT BEAT (Pitcan, Mundialytics) |
| GAP 2 — CLV + ROI/yield | "closing line value" + CLV/ROI/yield; "yield"+"closing odds"; "beat(s) the closing"; "flat staking"+ROI+closing | SportsLabs SLR-2026-01, OddsHub tracked record, Kaunitz 2017 (via SLR + secondary), Buchdahl CLV-yield relation, footiqo favourites study | CLV explainer pages, simulated-bettor tutorials (datafield case study is simulated data), tipster marketing | 3 soft candidates (SportsLabs, OddsHub, Kaunitz); the rest negative or noise |
| GAP 2 — xG / Poisson / Dixon-Coles + Pinnacle | 3 families | Pitcan, Boui repo, xline8 QUANT report, footymodel RESULTS, johngavin footbet, Oddvise | Model-vs-model comparisons with no market benchmark | 0 new candidates; 4 additional disciplined negatives |
| GAP 2 — Calibration / ECE | ECE/calibration + betting + market; Walsh & Joshi primary + 2 independent reviews | Walsh & Joshi 2024 (peer-reviewed), Arbitrage-Engine research review of it | ECE library code, calibration explainers | 1 soft claim, UNVERIFIABLE as stated (below) |
| GAP 2 — Exchange vocabulary (amendment) | Novig/ProphetX/Kalshi + edge/ROI; Moshrefi Kalshi paper | Moshrefi 2026 (arXiv, 23M Kalshi trades), +EV Sharps blend records (vendor review), PlusEV book-sharpness thread | Exchange marketing, pick pages | 1 structural lead (Moshrefi, missing ROI element); vendor blend records unverifiable |
| GAP 2 — Soft-book vocabulary (amendment) | DraftKings/FanDuel/Bovada + ROI/edge + props; "soft book" + model; consensus/median + props + ROI | PriorLine (NFL props, DK/FD/BetMGM), PredictionMatrix line-shop, EdgeFinderCFB, Edgehalla (median-consensus props), DivotLab golf study | Book-comparison affiliate pages, prop pick pages with no record | 2 soft candidates (PriorLine; PredictionMatrix props CLV); 1 near-miss (EdgeFinderCFB); 1 strong soft negative (Edgehalla) |
| GAP 3 — Kaggle | NFL/NBA competition + closing line/log loss families | Datasets only (closing-odds data products, samples for sale) | Dataset listings, no notebooks reporting vs-market scores surfaced | 0. Kaggle prediction competitions benchmark against leaderboards/outcomes, not closing lines, in everything surfaced |
| GAP 3 — arXiv / JQAS-style | Soccer challenge RPS, calibration, Kalshi bias, Bundesliga meta-review (kontainer-sh repo, itself a 16-source adversarially verified survey) | Pitcan, Walsh & Joshi, Moshrefi, Wilkens 2026 (J. Sports Analytics), Egidi 2018, AFT 2026, Hubáček 2019, Kaunitz 2017 | Papers that never test against odds (HIGFormer graph transformer: accuracy only) | 2 soft candidates (Wilkens flagged; Kaunitz counted above); 2 unverifiable (Egidi, AFT); negatives (Pitcan) |
| GAP 3 — Blogs / Substacks / research sites | TipsAudit (wave 1), SportsLabs, OddsHub blog, Proba.bet, OddAlerts Alpha, Betstamp | OddsHub (counted above), SportsLabs (counted above) | Commercial self-reports with no auditable artifact (Proba.bet: 2,820 bets, ROI 5.2%, beat-close 67% — marketing page, no methodology; OddAlerts Alpha: forward record, current version n=475 at +7.0% — self-reported; Betstamp pricing feed: +8.56% Kelly ROI vendor claim) | 0 additional verified candidates |

Net wave-2 increment: **0 new sharp-benchmark beats. 5 soft-benchmark candidates** (2 strong, 3 flagged), 2 near-misses missing one element, ~10 additional disciplined negatives at large n, and 1 structural exchange lead.

## SHARP-BENCHMARK candidates

**None new.** Wave 2's RPS vocabulary — the metric wave 1 missed for soccer — produced the strongest negative in either wave:

- **Pitcan 2026, Serie A Dixon-Coles (arXiv 2608.11505)** — DOES NOT BEAT. Time-fitted DC vs Pinnacle closing, n=2,660 test matches (7,220 over 19 seasons): RPS **0.1972 vs 0.1905**, log loss **0.9858 vs 0.9620**, Brier 0.5862 vs 0.5717; paired RPS diff +0.0067, 95% CI [0.0046, 0.0088]. The fitted logarithmic-pooling (encompassing) weight on the model is **exactly 0.000** on both validation and test — the same test that gave the wave-1 SOG model 0.651. A shots-on-target variant also earns 0.000 against the market. This is the cleanest "the close has already absorbed it" result in the public record.
- **Mundialytics (GitHub, beansent48)** — DOES NOT BEAT. Walk-forward engine vs Bet365 closing, n=10,080 Big-5 matches: RPS **0.1999 vs 0.1946**; the gap holds in every season and league, by the author's own headline.
- **Boui football-prediction-ml (GitHub)** — DOES NOT BEAT. RF/XGBoost/SVM at Bet365 prices vs Pinnacle close, 6,080 PL + La Liga matches with xG: CLV negative for every model.
- **xline8/footballprediction QUANT report** — DOES NOT BEAT. 70k matches, best meta-model LL 1.0013; "no betting rule produces a statistically significant positive ROI"; a Shin de-vig inversion bug that manufactured a phantom +3.23% is documented and retracted in the report itself.
- **tanamsethi31/footymodel RESULTS.md** — DOES NOT BEAT. Goals and xG models vs average closing: pooled yield **−11.7%** (n=8,972), CLV **−0.63%**, beat-close rate 45.4%.
- **sportsdataverse win-expectancy bake-off (GitHub)** — DOES NOT BEAT. Identical-games comparison: CFB champion Brier **0.1701 vs market 0.1639** (n=9,456); NFL **0.2200 vs 0.2128**.
- **shawn14/nfl-betting-system market lab (PredictionMatrix)** — DOES NOT BEAT (game lines). **0 of 71** feature×market beat-the-close tests pass across NBA/NHL/CBB/WNBA/NFL on 26,524 ESPN-priced games. Public features predict the open→close move (NBA spread Elo z≈15) but the move is smaller than the vig: bet-at-open CLV −1% to −4%. One watch item: NHL totals by pace at the open, CLV +1.7% ± 0.3% on 280 held-out bets, but it is one book/season cell (DraftKings 2025-26 +2.2%; other cells ≤ +0.1%) — the author calls it a soft opener, not a rule.
- **jbdrak/ssb-for-agents NCAAF verdict** — DOES NOT BEAT. Pythagorean model on 3,025 games: a real de-vigged edge (+1.89 pts, z=2.55) that is **smaller than the vig** — ROI −0.67% to −2.20% at every threshold, CLV negative, 0.0% of 2,000 bootstrap resamples profitable. The sub-vig-edge pattern, documented cleanly.

Wave 1's sharp candidate (NHL SOG, LL 0.6806 vs Pinnacle close 0.6823, n=16,267, encompassing 0.651) remains the **only** sharp-benchmark beat found in either wave.

## SOFT-BENCHMARK candidates

### S1. SportsLabs SLR-2026-01 consensus mispricing (football 1X2) — BEATS AS STATED (pooled), robustness flag

- Rule (stated ex ante, pre-registered hypotheses): bet the **best market price** when it exceeds the de-vigged **Pinnacle pre-closing** fair price by ≥ 2%.
- Result: **11,937 bets, ROI +4.7% (95% cluster-bootstrap CI [1.6, 8.0]), mean CLV vs the close +3.4%**, on 30,632 matches, 2012/13–2024/25. CLV stays positive (+2.6 to +3.3%) in every sub-period. The same rule anchored on the market *average* instead of Pinnacle **loses −2.7%** — the anchor choice is the finding.
- The flags, in the paper's own text: no configuration survives a Holm correction across 75 tests (min adjusted p=0.15); realized ROI decays after 2018 and is **not significant in walk-forward out-of-sample tests**. Pooled ROI and the CLV series say edge; the multiple-testing and OOS cuts say unproven. Missing element: out-of-sample significance.
- Whose prices: best available across the football-data panel (EU books); anchor is Pinnacle. ParlayAPI does not carry EU football books; the method transfers to any sharp anchor + soft panel. Adaptability **class 1** (football-data closes/pre-closes are a downloadable archive; features are odds only).

### S2. PriorLine — NFL player props unders (seidcubro, GitHub `docs/MODEL.md`) — BEATS AS STATED (soft), single-season-odds flag

- Thesis, in the author's words: "the edge is structural, not predictive. The sportsbook's line predicts player outcomes slightly better than my model does." Books shade star overs up; yardage is right-skewed; disciplined unders on inflated lines at **DraftKings / FanDuel / BetMGM** prices (bought near kickoff via The Odds API) harvest the shading. This is Luc's doctrine stated independently: track the line, monetize the soft layer.
- Evidence (walk-forward, models refit on earlier data only): EV-selected elite+strong **unders: n=2,931, hit 53.8%, ROI +3.6%** (+104.5u) on identical rows vs the gap-selected variant; a walk-forward tier table on 7,835 priced props shows elite at **n=298, 60.7% vs 53.9% break-even, ROI +13.3%**; the median/window variant n=1,558 at **+11.0%**. The over side across 3,643 picks returns **−5.3%, CI [−9.6, −0.9]** — the asymmetry is the signal, and it is the only interval on his board that clears zero in either direction.
- Flags, all the author's own: the odds history is overwhelmingly one season (7,299 of 7,726 priced props are 2025); tier cut points were read off the tables they are judged on (kept at round numbers; the 2024 holdout is 94 picks); 2026-to-date is negative on a small sample; CLV "read zero for months" because 90.6% of props had a single captured price, so there is no usable CLV series.
- Whose prices: DK/FD/BetMGM — **all carried by ParlayAPI**. Data inputs: nflverse (features, class 1) + near-kickoff prop prices (odds history not backfillable except at archive rates ~6× live capture — **class 3 for the odds leg**, forward-capture from go-live).

### S3. Kaunitz, Zhong & Kreiner 2017 (arXiv 1710.02824) — BEATS (historical soft benchmark), decay caveat

- The original consensus-outlier result, re-surfaced by wave 2's vocabulary: consensus of 32 books as the fair estimate, bet rule-stated outliers at soft books. Historical simulation on closing odds: **ROI +3.5% over 56,435 bets** (479,440 matches, 2005–2015); live real-money run: **+8.5% over ~256 bets in 5 months**, after which books limited the accounts to as little as $1.25.
- Caveats: the simulation prices bets at closing odds (timing generosity the live run only partly answers, at small n); and SportsLabs' 2026 replication (S1) found the average-consensus version of this rule **loses** — only the sharp-anchored version is positive. Treat Kaunitz as proof the soft layer existed at scale in 2005–2015, not as evidence it survives at those numbers now.
- Adaptability **class 1** (multi-book odds at decision time; EU books in the original, method transfers to the US retail panel ParlayAPI carries).

### S4. OddsHub tracked value-bet record (vendor blog, Oct–Nov 2026) — BEATS AS REPORTED, short-window + self-selection flags

- Soft prices vs Pinnacle no-vig fair/close, users tracking bets from a value screen: **25,954 settled bets, ROI +2.8% flat-staked, 74.7% beat the closing line, mean CLV +4.9%**, Oct 7–Nov 3, 2026 (4 weeks); 64.3% of users with 50+ bets in profit. Bet365 alone ~1/3 of bets at +6.3% CLV.
- Flags: vendor self-report (OddsHub sells the screen); only *tracked* bets are in the sample (self-selection); 4 weeks is a short window even at this n; exchange/Polymarket rows are pre-commission (excluding them ROI rises to +3.7%). This is the soft doctrine operating commercially, at scale, right now — and it is also marketing. Both things are printed here.
- Adaptability **class 1** for beezy: this is a screen on live multi-book prices vs a sharp fair — the exact machinery beezy already runs, on books ParlayAPI carries.

### S5. PredictionMatrix props line-shop (shawn14/nfl-betting-system) — BEATS on CLV (small), magnitude flag

- Rule: flag a US book's prop price at EV ≥ 1.5% vs a consensus fair (Pinnacle de-vigged where posted, else leave-one-out median of ≥4 books). On 47 NFL games: **863 flags graded at the last pre-kickoff snapshot, CLV +0.60% ± 0.05%, 68% positive**. Game lines by contrast produced almost nothing (15 flags, CLV +0.13% ± 0.69%, n=11).
- Flag, the author's own: the EV claimed at flag time (2.9%) overstates realized CLV ~5× — prices partly converge before kickoff. The edge is real by his grading and roughly 0.6%, not 2.9%.
- Whose prices: 10 named US books incl. Pinnacle, DK, FD, BetMGM, Caesars, Bovada — the ParlayAPI panel. Adaptability **class 3** (needs own pre-kickoff snapshots; his backfill cost 3,390 Odds API credits for one NFL season) / class 1 forward.

### Flagged soft claims — UNVERIFIABLE as stated

- **Walsh & Joshi 2024** (Machine Learning with Applications; arXiv 2303.06021): calibration-selected NBA models average **ROI +34.69%** (best +36.93%) vs accuracy-selected −35.17%, betting ~88–90% of games in the single 2018/19 test season at Westgate closes (~1,000 bets). No market-relative probability score, no interval, and an independent 2026 research review of the paper concludes the magnitude is "outside what efficiency allows… one favourable underdog season; vig not removed." The *direction* (select on calibration, not accuracy) is already beezy practice (ECE ≤ 0.015 gates). The number is not usable. Missing elements: interval + replication. Class 2 (Westgate closes are not a standard archive).
- **Wilkens 2026** (J. Sports Analytics, Bundesliga xG): ROI **9.5% at average odds, 14.9% at best-available, 567 bets** against a ~15-book **average** closing line — but the paper labels the returns "an upper bound… indicative of latent signal quality rather than readily realisable profits," and on proper scores the model **loses Brier to even that average market (0.63 vs 0.59)**. A profit claim against a soft-average benchmark whose own author disclaims realizability. Class 1 data (football-data average closes + xG).
- **Egidi, Pauli & Torelli 2018** (arXiv 1802.08848): claims profit against **every one of seven soft books** while its Bayesian model **loses to odds-implied probabilities on forecast score in every league**, with the sure-loss comparison "not explicitly shown" (per the Bundesliga survey's adversarial read). Internal contradiction; unverifiable.
- **AFT 2026 in-play** (arXiv 2605.16066): ROI 4.5%, Sharpe 5.94 over 17,458 bets against Betfair **in-play** prices — on a 140-match sample with non-executable last-traded prices and accuracy *below* the market (70.2% vs 70.6%). Executability missing. Class 3.

### Near-misses (missing exactly one element)

- **Moshrefi 2026, Kalshi (arXiv 2607.14430)** — missing: any ROI/traded result. What exists is the strongest structural exchange finding in either wave: on ~23M Kalshi moneyline trades (NBA/NHL/MLB, Mar–May 2026), calibration is perfect mid-contract but breaks in the **final 10 minutes** (prices compressed toward 0.5, trailing side overpriced), and **cross-game parlays are overpriced vs the product of their leg prices, growing in leg count** (2-leg ≈ 0.99×, 10-leg ≈ 1.22×) even when legs are drawn from the calibrated regime — a market-level markup at the parlay-pricing stage. That is a *maker-side* fact about a venue beezy already tapes: it says the parlay product Kalshi sells is priced above fair by construction, which is the resting/posting seat's side of the market, not the responder's. An independent repo review adds the caution that trades are not quotes, so the taker edge after the ~7%·p(1−p) fee is smaller than the calibration gap. Adaptability **class 3** (exchange flow; forward-only, but beezy's recorder pattern is the instrument).
- **EdgeFinderCFB (GitHub, Rehhx)** — missing: n and ROI (units/season only). Walk-forward CFB system with blind/market-only/median-price controls — the right design, and three of six candidate edges died at the control step in the author's own testing. Survivors: Props PRIME (EV 5–8%, weeks 5+) **+36.6 u/season, positive in both out-of-sample seasons, all controls passed**; Props STANDARD +12.0; 1H big-dog +14.6. If the repo's HANDOFF.md yields bet counts, this becomes a genuine soft candidate (CFB props at retail books). Not dug to that depth in this pass; flagged honestly.
- **PredictionMatrix NFL totals signal** — missing: the totals subset n. Pre-declared gate (train z ≥ 1.5 AND lower held-out log loss): NFL totals pass with z 2.4 train / z 2.9 on live-predicted games only, held-out log loss 0.692 → 0.662 (60/40 chronological). But the same repo's later audit found actual-outcome leakage in its backfilled rows (recorded totals flip 42–21 → 21–42 on earlier-game-only averages over 63 frozen games) and its market lab found 0/71 beat-the-close tests passing. The totals gate result and the leakage audit cannot both be taken at face value; the author himself superseded the stamped record "for evidentiary purposes." UNVERIFIABLE pending the immutable-capture forward record the repo is now building.

### Soft-benchmark negative worth recording

- **Edgehalla (web)**: an NFL props model graded against **closing consensus lines (median across US books, ~1h pre-kickoff)** — exactly the soft benchmark. When the model disagreed with the market by 5+ points of probability: 10,780–9,975 (**51.9%, ROI −2.7%**), 2023–2025 rolling origin. Nothing cleared its featured bar. The soft benchmark is beatable in the S1–S5 shape (price screens and structural shading), not, on this evidence, by a standalone projection model disagreeing with the consensus.

## Retro-check of wave 1 under the dual benchmark

| Wave-1 item | Wave-1 verdict | Under dual benchmark |
|---|---|---|
| NHL SOG (qtc pipeline) | Sharp BEAT (forecast score); bet economics unproven | **Unchanged as the sharp candidate.** Its soft-book bet test (pure model: ROI +3.1%, CI [−0.7, +7.0], n=2,493; blended: +3.0%, CI [−6.3, +11.4], n=495) is positive-point-estimate but interval-spanning at soft prices — a soft *near-miss*, not a soft beat. Both halves now printed. |
| WNBA in-play (Xilithh) | BEAT as stated, n=83 | **Reclassified as primarily SOFT/exchange-class**: the benchmark was a live market midpoint (normalized two-token quote), not a sharp close. Still a beat as stated; still n=83. |
| NHL game blend (qtc) | Positive but in-sample | Unchanged — in-sample blend weights disqualify it at either benchmark. |
| Ninety / 90Machine soccer | Single-season beat, multi-season does not beat | Unchanged — its benchmark was the Pinnacle close; no soft-benchmark results reported. |
| AZMango NHL ML | Tie (0.6572 vs 0.6574, n=8,224) | Unchanged — a tie at the close; no soft results reported. |
| SilverCrocus NBA PRA | UNVERIFIABLE | **Unchanged by explicit rule**: after-the-fact best-price shopping with no stated rule stays unverifiable under the amendment. (Its +62% ROI claim would otherwise be the largest soft number in either wave, which is precisely why the exclusion matters.) |
| The 16 wave-1 negatives (pythia-PL, kmwenda1, Vasilispapg, Michdriod, yangitangi, ejuntan, mopsha, sellwock, tennis ×2, footymodel-class items, etc.) | DOES NOT BEAT | **Unchanged.** None reported a positive soft-benchmark result alongside its close deficit; their reported ROI/CLV figures were negative at the prices they used (e.g. qtc's older methods: ROI +2.5% on one variant but CLV −1.61pp vs Pinnacle and −4.9%/−2.17pp on the other — no named soft book, no rule-stated screen, so no reclassification). |

Net retro-check effect: one reclassification (WNBA → soft class), one soft near-miss annotation (SOG bet test), zero verdict reversals.

## Coverage statement

**Now closed:**
- Commit search: RUN (4–5 query families via direct web). It is a real surface — it surfaced the PredictionMatrix corpus and several self-reported negatives — but its unauthenticated rendering caps at ~10 results per query with no sorting control, so it is sampled, not exhausted.
- RPS vocabulary: RUN across web, GitHub, and commits. Soccer coverage is no longer vocabulary-limited; the RPS literature's answer (Pitcan, Mundialytics, the 2023 Challenge, Hubáček's own bookmaker comparison: "the bookmaker completely dominates") is uniformly negative at the sharp benchmark.
- CLV/yield/beat-the-close/flat-staking vocabularies: RUN. They surfaced the soft layer (S1, S4) that wave 1's Brier/log-loss phrasing structurally could not.
- Calibration/ECE vocabulary: RUN. One famous claim (Walsh & Joshi), unverifiable as stated; the doctrine is already ours.
- Soft/exchange vocabularies: RUN (post-amendment). Surfaced S2, S5, Moshrefi, and the vendor stratum.
- arXiv/JQAS channel: RUN via search + the Bundesliga survey's 16-source adversarially verified bibliography, which independently covers the 2024–2026 literature.
- Blogs/Substacks: RUN. Yield is vendor self-reports; the one fully-artifacted blog (TipsAudit) was already in wave 1.

**Still open, and why:**
- **GitHub code search via direct web is auth-walled.** Wave 2 could not paginate code results beyond wave 1's connector pass. The code surface is therefore still a wave-1 sample of ~17,600 loose hits, of which 22+ artifacts were dug. A logged-in code-search pass with sort controls is the single remaining mechanical gap.
- **Commit search pagination** is capped in the unauthenticated rendering; deep pages were not reachable.
- **Kaggle** was searched at the web level only; no Kaggle-native notebook search was run. What surfaced suggests competitions there do not benchmark against closing lines, but this is the least-exhausted channel.
- Non-English and private/paid research (Buchdahl's paid corpus, syndicate blogs behind paywalls) out of scope by construction.

## Combined verdict across both waves

Two instruments have now been run: wave 1 (Brier/log-loss vocabulary, connector code/PR surfaces, repo browsing) and wave 2 (RPS/CLV/yield/calibration/soft vocabularies, the commit surface, arXiv, blogs, Kaggle-web). Different vocabularies, different surfaces, different channels. They converge:

1. **At the sharp benchmark, the combined public record contains exactly one beat**: NHL shots-on-goal (log loss 0.6806 vs 0.6823, n=16,267, encompassing weight 0.651), found in wave 1 and unchallenged by anything wave 2 surfaced. Against it stand wave 2's Pitcan result — an encompassing weight of exactly 0.000 for the best-studied structural model in soccer — and roughly two dozen disciplined negatives at n from 544 to 30,632, several of them (Mundialytics n=10,080; SDV n=9,456; PredictionMatrix 0-of-71 on 26,524 games) larger than most of wave 1's sample. A third independent survey (the Bundesliga repo's 2026 evidence update, 16 sources, adversarially verified) reached the identical conclusion for football before we did.

2. **At the soft benchmark, beats exist and they are all the same shape.** Every credible soft result in either wave is one of two mechanisms: (a) a rule-stated screen that anchors on a sharp/consensus fair and takes soft outliers (Kaunitz 2017; SportsLabs 2026 pooled +4.7% on 11,937 bets; OddsHub's live screen +2.8% on 25,954 tracked bets; PredictionMatrix props CLV +0.60% on 863 flags), or (b) a documented structural shading bias at retail books (PriorLine's NFL prop unders: +3.6% on 2,931 walk-forward picks at DK/FD/BetMGM, with the over side at −5.3% on 3,643). No standalone projection model beat even a median-consensus benchmark in anything found (Edgehalla: −2.7% ROI when disagreeing with the consensus by 5+ points, n≈20,755 graded disagreements). The soft layer pays for *price selection and known biases*, not for out-forecasting the market — which is the doctrine Luc stated in the amendment, now with a public evidence base behind it.

3. **What the convergence buys**: the null at the sharp benchmark is no longer a single-instrument result. It has been produced by Brier/log-loss phrasing and by RPS phrasing, on GitHub and on arXiv, by our sweep and by an independent German hobby project's adversarial survey, over samples up to 479,440 matches. If a public, replicated, out-of-sample beat of a sharp close existed in a findable place, two sweeps plus one independent survey should have tripped over at least a second instance. They tripped over one (SOG, a prop market — thin, workload-driven, exactly where Argon's program already points). The remaining probability mass is where it was after wave 1, only heavier: private edges, which are not published, and the soft layer, which is published, replicated, and already the shape of beezy's operating doctrine.

4. **The actionable increment from wave 2 is not a model; it is three confirmations and one lead.** Confirmations: the anchor must be the sharp book (average-consensus anchoring loses, twice, independently); claimed EV overstates realized CLV by roughly 5× in the one study that measured both (calibrate screens on CLV, not flagged EV); CLV detects an edge with ~300× fewer bets than ROI (SportsLabs H4) — the CLV banker is the right instrument and its priority is validated by outside work. Lead: Moshrefi's Kalshi parlay markup (10-leg ≈ 1.22× leg-product fair) is a maker-side structural fact on a venue beezy already instruments, and it belongs in the resting-seat file next to the +9.0c lay-at-resting result.

Read-only throughout; no authors contacted.
