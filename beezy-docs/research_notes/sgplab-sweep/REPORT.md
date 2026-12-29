# SGPLab Free-Surface Sweep — Research Note (Dec 29, 2026)

Ordered by Luc, Dec 29, 2026, 12:06 AM CT: "Do a full sweep of it for research then. Then adopt what we can." Constraints honored throughout: public pages and free resources only; no account, no sign-up, no OAuth, no payment; SGPLab and every other owner uncontacted; ordinary research pace; nothing was rate-limited or blocked.

## What SGPLab is

SGPLab (RWP Partners LLC, New Jersey) is a same-game parlay research operation. Its public site carries free research tools and one long-form study, all graded against real closing lines. It sells no picks and takes no wagers (its own About page). A paid MCP connector exists; it is not adopted (paid, and Luc's instruction). A Pro tier exists ($300/yr; $29.99/mo shown on the sign-in page); not adopted.

Standing verdict, unchanged by the sweep: SGPLab is a **research witness only**. Its `projections` are distributions fitted to alt-line ladders and taken as consensus across books, which makes them market-derived. By doctrine, nothing market-derived from SGPLab enters any price, gate, or model input. What is adoptable is method: how they grade, what they measure, and the structural facts their large graded banks establish.

## Free surface (complete enumeration)

Sports covered across the tools: NFL, NBA, NHL, MLB, WNBA, CFB.

- **7 homepage tools:** Hit Rates, Combo Hit Rates, Prop Lab, Ladder, Volatility, Snap Counts, Red Zone.
- **Per-league pages beyond the homepage:** Game-Day Weather (NFL/CFB), Team Volatility (per league, spread and total markets), Uncertainty Index (team-pred, per league).
- **Per-game pages** for upcoming slates.
- **SGP Calculator** (https://sgplab.com/sgp-calculator): builds an SGP (or reads an uploaded slip), shows the real Novig price free, FanDuel/bet365/BetMGM/Caesars prices with Pro, next to SGPLab's own fair price. Account-gated in part; not adopted as an input (see buckets).
- **SGP Builds:** account allowance only; not adopted.
- **Research articles: exactly 1 long-form article found** on the site: "How Weather Impacts NFL Betting" (published Dec 4, 2026). A research newsletter exists (Kit/ConvertKit); sign-up was barred by the order, so its contents are unexamined and unadopted.
- **Connect page** (the MCP catalog): lists **27 tools** (third-party directory listings said 22; the page itself is authoritative). Full list in INVENTORY.md. The connector is paid and not adopted; the catalog is still useful as a map of what they measure, because most tools mirror a free web page.

## Free tier terms (from the pricing and sign-in pages, fetched Dec 29, 2026)

- Every research tool is free on the web with no account.
- A free account adds: today's top 2 SGP Builds, the SGP Calculator, 3 slip remixes/day, 1 parlay build/day, 1 deep research question/day inside Claude or ChatGPT (one question = one burst of tool calls). Allowances reset at midnight ET.
- **We adopt none of the account features.** No account was created.

## Method notes, tool by tool (claim, evidence the page itself offers, reproducibility)

### Hit Rates
Per-player over/under hit rates at a selectable book (default DraftKings), graded at each game's closing line and closing price, reported as a flat-1u record with units and ROI. Example printed on the page: NFL pass yards this season, league average 53% over, 35 players listed. Reproducible from our banks: yes, for families where we bank closing lines (BestBook tape for NBA; BettingPros historical for NFL), with the caveat that our closing-line coverage is thinner than theirs.

### Combo Hit Rates
Any leg set, per-leg direction (over/under), player stats mixable with team spread, moneyline, and game/team totals. Graded against **consensus closing lines** over the player's last 50 games. Because no "No" price exists for yes-only legs, the page's "vs prices" column **estimates** the vig on those legs rather than reading a real two-way price; pages print the league average, the player count, and the percentage of games graded. This is the honest way to present combo hit rates and the page says so on its face. Sampled boards are recorded in the mapping section below; all are leads, never picks.

### Prop Lab (web face of their prop_backtest)
Filter pooled player-prop results by player, opponent, spread, total, home/away, weather, season, book, line, and price; the pooled record is graded at the book's real closing line, pushes excluded. The page prints a multiplicity warning on its face. Example printed result: NFL pass yards overs pooled across all QBs in their bank at DraftKings: 800-777, -70.2u, -4.5% ROI. That is the correct null for "QBs go over": the pooled base rate loses the vig, so any subset claim has to beat that, with a multiplicity charge.

### Ladder
Main line plus every alt rung above, staked 0.5 / 0.25 / 0.2 / 0.15 / 0.05 units by distance from the main line (1.15 units per ladder on the web page), graded at the selected book's closing prices. The stake schedule is a staking choice, not a pricing claim; the useful part for us is that the full ladder is graded at real closing prices rung by rung, which is the same standard our alt-rung doctrine requires.

### Volatility
Each player's game is measured against that game's closing line; the player's usual over/under lean per team-season is removed first, and the player is compared against players carrying similar lines so volume does not masquerade as volatility. VOL 1.0 = a typical player at that stat. Only games with a posted line count; lines start 2023; games under 15 offensive snaps are excluded. **The page prints its own persistence verdict: rushing and pass attempts are the most consistent, receiving slightly, and passing yards not at all. "A description, not a forecast."** That self-limiting statement is the standard we should hold our own volatility features to.

### Snap Counts
Offensive snaps from Pro Football Reference; targets and carries from play-by-play. Carries include QB scrambles and exclude kneels; two-point tries count toward neither. **Every share is a total over the window, not an average of weekly percentages.** That aggregation choice is the correct one (it weights by opportunity) and is worth checking against our own usage features.

### Red Zone
Targets and carries inside the 20, 10, and 5, as shares over games the player actually played. Red-zone snap counts are not published in-season, and the page says so rather than estimating them.

### Team Volatility
Index 100 = a typical team's share of games decided by T+ against the close, split into big covers and big misses; result-versus-number uses the consensus closing total. **Their persistence check across 2024-26: split-half and next-season correlations near zero in every sport and market (MLB spreads at most ~+0.1, inside noise), with one exception: NBA game totals, where a team's share of big overs carried over half-to-half and into the next season at ~+0.4.** The ±15 alt columns are real flat-1u bets at the median closing price across books: league-wide -17.0% on 956 over bets at a typical +326. Both halves matter: team-level volatility is mostly noise (do not build features on it), and deep alt overs at median prices are a vig trap (consistent with our tail guards).

### Uncertainty Index (team-pred)
Two metrics. Market Miss: how far a team's players' prop results land from the closing line, 100 = a typical game, with the ± column carrying the noise band. Market Shift: how far tonight's lines sit from each player's recent base rate. This season's NFL Market Miss leader at fetch time: Tampa Bay 111 ± 8.9. Market Miss is a witness formulation (which teams' props the market prices worst), not an input.

### Game-Day Weather
Per upcoming NFL/CFB game: Open-Meteo forecast refreshed hourly, up to 16 days out; rain over the game window and rain in the 2 hours before kickoff reported separately; wind average and gust; temperature; the game total; flags keyed to the weather study's measured rates. Games within 3 hours of kickoff also show the nearest NWS airport station's latest reading, marked LIVE. The page notes that college totals already priced the rain effect in.

## The weather study (read in full)

"How Weather Impacts NFL Betting," SGPLab research, published Dec 4, 2026. https://sgplab.com/research/how-weather-impacts-nfl-betting

**Method.** Open-Meteo hourly archive matched to 5,500+ outdoor NFL games, 1999-2025, plus 4,300+ CFB games, 2023-25. The NFL set was also matched to Iowa State ASOS airport observations as a ground-truth check. Forecast skill was validated separately on 503 outdoor NFL games since 2024 using the Open-Meteo forecast archive at 1-day and 3-day leads.

**Findings, with the study's own numbers.**

1. Books drop the closing total only ~0.7 points for rain, and **leave the alt-ladder shape unchanged**. The adjustment is a level shift, not a reshaping.
2. Rain at kickoff (at least 0.04" in the 2 hours before) → totals went under ~61% of the time vs ~50% dry.
3. Alt unders 4.5 to 7.5 points below the total returned **+24% over 301 rain-at-kickoff games**.
4. With at least 0.1" of rain during the game, main-total unders made money in every era tested (1999-2008, 2009-16, 2017-22, 2023-25). The effect is not a recent artifact.
5. Dry-game alt unders lose the vig at the main line (-5%) and more deeper (-19% at 11.5-14 below). The rain alt-under result is not "alt unders are good"; it is specific to rain.
6. QB passing yards with at least 0.1" rain during the game: under 66%, median QB 34 yards under his line, 44% missed by 50+ (vs 23% dry). Rain at kickoff alone barely moves QB props (49% under). Receiving and rushing props barely move in any cut.
7. Snow (at least 0.25" during the game): volatility both ways, 33% finish 10+ under and 33% finish 10+ over, on 49 games. The study calls this "a lead, not a rule."
8. Wind alone (15+ mph, dry): totals lean under slightly; props do not miss deeper. Cold (dry, down to 20°F): overs 53%, priced in. Fog: 19 games in 27 seasons, leaned over.
9. Forecast validation: a dry forecast is reliable (only 2% of 443 dry-forecast games got at least 0.1"); a wet forecast is a lean (62% saw rain, 38% got at least 0.1"; 3-day lead: 54% / 27%); wind forecasts land within ~2 mph. Day-before rain-at-kickoff forecast subset: 23 games, unders 61%, alt unders 4.5-7.5 below +39% (small sample, flagged as such by the study's own framing).
10. Alt prices exist only from 2023; the study maps today's alt pricing back onto 1999-2022 closes and shows it reproduces 2023-26 prices within ~0.5 probability point. That mapping is the study's one modeling assumption and it is stated on the page.
11. Their stated caveat: many weather cuts were tested; treat small buckets as leads, not rules.

**Why this matters to us.** Finding 1 is independent, large-sample evidence for the exact construction our S2 pricing package adopted on Dec 27 (Neon ruling, anchored ladder): books themselves shift the level and preserve the ladder shape. Our hard anchor-shift at the main line, shape preserved, is how the market actually builds ladders. Finding 3 is the actionable edge claim, and it is a claim about **alt rungs in a specific weather state**, which is precisely the surface our anchored distribution prices. It is testable on our own banks (spec below).

## Combo samples (leads only, never picks)

All boards: last 50 games, main lines, graded vs consensus closes. Recorded Dec 29, 2026. The pattern across all eight boards is the finding: **the top of every board is dominated by small-sample and backup/role players; full-sample regulars cluster far lower.** Any process that reads these boards top-down without a sample-size floor will chase noise. That is a witness against naive hit-rate leaderboards generally, including any we might build.

NBA (league average / players / % of games graded; leader with GP):
- PTS over + REB over: 27% / 347 / 96%. Leader Bassey 52% (23 of 27 graded), Brazile 50% (12 GP), Lopez 44% (50 GP).
- REB over + AST over: 25% / 341 / 88%. Leader Cain 50% (10 of 24), Wiseman 42%; a 40% cluster at full 50 GP (Martin, Flagg, Green).
- 3PM over + PRA over: 32% / 317 / 91%. Leaders Diawara 63% (16 of 19), Brown Jr. 59% (27), Small 58% (12 of 25); established 50-GP names at 40-47%.
- AST under + team covers spread: 24% / 343 / 88%. Leaders Peavy 54% (13 of 22), Small 45% (11 of 25), Risacher 45% (40 of 50).
- R+A over + game total over: 24% / 341 / 88%. Leaders Maluach 45% (20 of 38), Nurkic 44% (50), Jordan 42% (24 of 28).

NFL (league average / players / % graded; leader with GP):
- ATT over + CMP over: 39% / 45 / 98%. Leaders Watson 61% (23 GP), Huntley 60% (10 of 11), Rudolph 57% (14); Burrow 50% at 50 GP with fair +156 printed.
- PASS YD over + ATT over: 35% / 45 / 98%. Leaders Rudolph 57% (14), Shough 55% (20), Rattler 53% (17).
- PASS YD over + CMP over: 39% / 45 / 98%. Leaders Shough 60% (20), Huntley 60% (10 of 11), Rudolph 57% (14); Allen 52% (48 of 50); Burrow 38% at 50 GP.

The fair prices printed on these boards are SGPLab's own (fitted to alt ladders, consensus). They are recorded here as their claims, not as numbers we use.

## Mapping to our lanes

### MAK-02 combo pricing (Kalshi RFQ)
Our losing retrospective: -13.87c per contract over 14 graded fills, no arm passing; the defect was overpaying prop pairs by about 2.2c per unit at the median (~/memory/topics/beezy-maker-lanes.md). The OPS-134 fix is merged (PRs #441, #478) and on in shadow only.
- **Witness check W-C1 (specified, not run):** for every prop pair MAK-02 priced in shadow since the OPS-134 fix, compute the pair's realized joint hit rate against the pair of closing lines and compare the implied fair (with the vig estimated SGPLab's way, since yes-only legs have no "No" price) against the price we quoted. Bar: the median overpayment per unit, recomputed this way, must be at or below 0.5c on at least 100 shadow pairs before the fix is called closed. SGPLab's contribution is the estimation convention for the missing "No" price, which is the piece our retrospective had to assume.
- SGPLab's league-wide combo base rates (NBA pairs 24-32%, NFL QB pairs 35-39% at main lines, last 50) are the null any combo-pricing claim must beat after correlation is priced in. Our v1 ruling already blocks combo ladders (MOD-02 holds combo weights at 0; combos UNPRICED in the Dec 27 ruling). Nothing in the sweep argues against that block; the small-sample leaderboard pattern argues for keeping it.

### Contest SGP engine (OPS-229, live Dec 26, PR #511)
- **Witness check W-C2 (specified, not run):** take the contest engine's correlation assumptions for the five sampled NBA pair families and the three NFL QB pair families; compare the engine's implied joint rates against SGPLab's graded joint rates at main lines (league averages above) and against our own tape-graded joint rates. Any family where the engine's implied joint rate differs from both witnesses by more than 5pp gets flagged in the contest audit queue alongside the open D5 findings (minute pass overwriting BestBook with ESPN, the seed spend gate, the matcher missing game 44). SGPLab's numbers are a witness here, never a calibration input: the engine must be calibrated on our own graded record, with SGPLab as the outside check.
- Their `league_correlations` tool (realized phi of common SGP combos, league-wide) and `player_correlation` / `team_correlation` tools describe exactly the quantities W-C2 needs; the free Combo Hit Rates pages supply the joint rates without the connector.

### S2 pricing package: anchored distributions (Rebounds, Assists, Made Threes)
The Dec 27 Neon ruling: hard anchor-shift at the de-vigged multi-book main line, shape preserved from the sanctioned distribution (MOD-REB-v2 Beta-calibrated, MOD-AST-v2, MOD-3PM-v2), tail guard band [0.08, 0.92] plus strike-distance caps (Rebounds/Assists ±3.0, Made Threes ±2.0), lone exchange rung as veto-only witness at 0.04.
- The weather study's finding 1 (books shift the total ~0.7 pts for rain and do not reshape the ladder) is direct external support for shape-preserved anchor shifting as a description of how ladders are actually built. It does not validate our distributions; it validates the construction's shape assumption.
- Their Ladder grading (every rung at the selected book's real closing prices) matches our executable-line standard for alt rungs. No change to doctrine; a confirming witness.
- Their ±15 team-total alt result (-17.0% on 956 flat-1u over bets at median closing prices) is consistent with the tail guard's reason for existing: deep rungs at median prices are where the vig lives. Witness only.

### Weather lane (study spec below)
**Numbering flag:** the sweep brief named this lane "MOD-63." In WORKSTREAMS.md, **MOD-63 is mlb-home-runs-thick** (light phase done Dec 15, 2026). The registry's weather work sits at NFL-01 (Kalman totals with vs without weather, judged Nov 17, 2026), NFL-07 (weather totals adjustment, live keep), and DEC-04 (publication weather, alert-only, measured weak: shift recall 18%, direction 50%). The study spec below is therefore written lane-neutral as WEATHER-ALT-01 and needs a real registry ID assigned by the parent before it runs. Do not file it under MOD-63.

### Volatility and usage formulations
- **Borrow B-V1 (Snap Counts aggregation):** shares computed as totals over the window, not averages of weekly percentages. Settling test: recompute our NFL usage features both ways on one banked season; if any player's share moves by more than 1pp, adopt totals-over-window everywhere and note the change in the feature store.
- **Borrow B-V2 (Volatility normalization):** residual swing after removing (a) the player's own usual lean vs the line and (b) the volume expected at that line level, benchmarked against players carrying similar lines. Settling test: split-half persistence of our current volatility feature vs the SGPLab formulation on the same bank; adopt the formulation only if its split-half correlation is higher and clears 0.2. Their own printed verdict (passing-yards volatility does not persist at all) is the prior: expect most stat volatilities to fail, and treat a pass as the surprise that needs the second half to confirm.
- **Borrow B-V3 (minutes_overlap, from the connect catalog):** teammate floor-sharing measured against a minutes-alone prediction, 1.0 = independent. This is a cleaner formulation of teammate-minutes dependence than raw co-minutes for the MOD-04 cluster (g) combos work (latent-minutes + Gaussian copula). Settling test: on one banked NBA season, compare copula calibration (PIT) with and without the overlap adjustment on the families cluster (g) already grades; adopt only if PIT improves on the same rows.
- **Team Volatility persistence result as a standing caution:** team-level big-cover/big-miss shares do not persist (2024-26, all sports, ~0), except NBA totals big-over share at ~+0.4. Any of our features built on team volatility outside NBA totals carries this as a contradicting witness until it shows its own persistence. The NBA totals exception is a witness for T1 totals work, not an input.

### Contradictions and flags (flagged, not resolved)
1. **Lane numbering (ours, not theirs):** the brief's "MOD-63 weather lane" conflicts with the registry, where MOD-63 is MLB home runs. Flagged above; the parent assigns the weather study its own ID.
2. **Connector tool count:** third-party directory listings said 22 MCP tools; SGPLab's own connect page lists 27. Minor, but it means directory listings of this vendor are stale; trust only the site itself. (We adopt neither count; the connector is not adopted.)
3. **No contradiction found** between SGPLab's graded numbers and any number in our registry or models. Their pooled nulls (pass-yards overs -4.5% ROI at DraftKings closes; deep alt overs -17.0% at median prices) point the same direction as our own executable-line doctrine and tail guards. Their passing-yards volatility non-persistence is consistent with, and slightly stronger than, the caution in our NFL prop work; it is recorded as a witness, not a contradiction.

## Standards worth naming (their About page, verified on the page)

Sample size travels with the number; results indistinguishable from chance are reported as such; they have published negative checks on their own ideas. Terms (Nov 25, 2026): every number describes the past; nothing is a pick or a prediction; data is collected from third parties automatically with no accuracy warranty. Those terms bound everything in this note: SGPLab numbers are graded history from a careful source, and they are still history.

## Adoption summary

Full buckets are in the summary report (~/workspace/beezy/SGPLAB-FREE-SWEEP-2026-12-29.md). In brief: adopt now = the methods and witness checks recorded in this note (W-C1, W-C2, B-V1, B-V2, B-V3, and the WEATHER-ALT-01 study spec). Standing reference = the named pages for named questions (in the report). Not adopted = their projections and fair prices as any price/gate/model input (doctrine), hit-rate leaders as evidence (leads only), the MCP connector and Pro tier and all account features (Luc: paying for nothing, no account).

## Appendix: WEATHER-ALT-01 — ready-to-run study spec (weather borrow)

**Question.** On our own banks, in outdoor NFL games with rain at kickoff, are alt-total unders priced 4.5 to 7.5 points below the main total mispriced the way SGPLab's study found (+24% over 301 games), and does our anchored-distribution construction reproduce the effect or price it away?

**Why it is worth running.** SGPLab's mechanism is specific and falsifiable: books shift the closing total for rain (~0.7 pts) but do not reshape the alt ladder. If that holds in our price record, then a shape-preserving anchored distribution anchored on the rain-adjusted main line will systematically overprice alt unders in rain games, and the size of the error is measurable rung by rung. The study either (a) finds a real, weather-conditioned alt-rung defect we can price correctly, or (b) shows our construction already handles it. Both outcomes settle something.

**Data required (all already banked or free).**
1. NFL game totals: main line and full alt ladder with timestamps, from our price banks (BettingPros historical panel for closes; BestBook tape for the forward window). Alt prices exist in SGPLab's record only from 2023; expect the same limit in ours and state the graded window honestly.
2. Game outcomes (final totals): banked.
3. Weather: Open-Meteo hourly **archive** (observed) for the historical grade, matched to stadium coordinates and kickoff time; Open-Meteo **forecast archive** (1-day lead) for the tradable version. Free, no key. This mirrors SGPLab's two-tier design: observed weather grades the mechanism, forecast weather grades what we could actually have known.
4. Stadium outdoor/indoor classification: fixed list, built once, committed with the study.

**Definitions (frozen before any run, copied from the study so results are comparable).**
- Rain at kickoff: at least 0.04" precipitation in the 2 hours before kickoff (observed for the mechanism grade; 1-day forecast for the tradable grade).
- Rain during game: at least 0.1" over the game window.
- Alt unders graded at 4.5, 5.5, 6.5, 7.5 points below the closing main total, at the best genuinely takeable price in our record at the last pre-kickoff snapshot (executable-line standard; closing-price grading reported alongside as the comparability witness).
- Eras reported separately: pre-2023 (main totals only, no alt prices) and 2023+ (alt graded). No back-mapping of today's alt prices onto old closes in our version; that was SGPLab's stated assumption and we do not need it, because our claim only needs the alt era.

**Grades.**
- G1 (mechanism): main-total under rate in rain-at-kickoff games vs dry games, observed weather, all eras. Expect ~61% vs ~50% if the effect is in our record at all. If G1 fails, stop: the effect is not in our banks and the lane closes with that finding.
- G2 (the money question): alt-under ROI at each of the four rungs in rain-at-kickoff games, 2023+, graded at takeable prices, with game-clustered intervals. SGPLab's number to beat or match: +24% pooled over the band on 301 games at their prices.
- G3 (construction check): reprice the same games with our anchored distribution (anchor = closing main total, shape from our totals distribution) and compare anchored fair vs realized at each rung in rain vs dry games. This settles whether the anchor-shift construction inherits the market's un-reshaped ladder or corrects it.
- G4 (tradable version): G2 repeated with 1-day forecast rain-at-kickoff (23-game subset in SGPLab's record at +39%; ours will be similarly small and is reported as a lead unless n clears 60).

**Bars (preregistered here, before any run).**
- The borrow is ADOPTED as a priced adjustment only if G2's pooled interval (game-clustered) sits entirely above 0 at takeable prices AND G3 shows the anchored construction mispricing the same rungs in the same direction by at least half the G2 edge. One without the other is a research finding, not a pricing change.
- Multiplicity: the four rungs are one family (Holm). Weather cuts beyond rain-at-kickoff (snow, wind, cold, fog) are exploratory only and cannot promote anything; SGPLab's own caveat applies.
- Sample floor: if our 2023+ rain-at-kickoff alt-graded n is under 100 games, the study reports G1/G3 only and G2 is labeled UNDERPOWERED rather than estimated.

**What it settles.** Whether weather belongs in the totals/alt pricing path as a ladder-shape adjustment (not a level adjustment, which the market already makes), and whether NFL-07's standing weather totals adjustment should extend from the main total to the alt rungs. It does not touch QB or receiver props: the study's prop findings are either null (receiving, rushing) or forecast-untradable at our sample sizes (passing yards needs during-game rain, unknowable pre-kickoff beyond the forecast lean).

**Cost.** No new infrastructure. Open-Meteo archive pulls are free HTTP; the grade runs on banked data. One lane, one run, one report.
