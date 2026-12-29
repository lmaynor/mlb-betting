# SGPLab Free Sweep and Adoption Pass — Dec 29, 2026

**Outcome in plain words.** SGPLab's whole free surface was read: 1 research article and 12 free tools/pages, plus its pricing, connect, about, and terms pages. Nothing was bought, no account was created, and nobody was contacted. Five findings matter. The best one is a weather study with a specific, testable claim about alt-total pricing in rain games, and it is now written up as a ready-to-run study on our own banks. Everything adoptable was method, not numbers: **no SGPLab number enters any price, gate, or model input.** Their projections and fair prices are fitted to market ladders, and doctrine bars market-derived inputs. Research note: ~/workspace/research_notes/sgplab-sweep/REPORT.md and INVENTORY.md.

## The free surface

- **1 long-form research article** on the entire site: the weather study (Dec 4, 2026). A newsletter exists but sign-up was barred by the order.
- **12 free tools/pages, no sign-in:** Hit Rates, Combo Hit Rates, Prop Lab, Ladder, Volatility, Snap Counts, Red Zone, Game-Day Weather, Team Volatility, Uncertainty Index, SGP Calculator (partly account-gated), and per-game pages. Six sports: NFL, NBA, NHL, MLB, WNBA, CFB.
- **Free tier:** every research tool is free on the web. A free account would add the SGP Calculator, top-2 SGP Builds, limited remixes/builds, and one AI research question a day. None of it adopted; no account created.
- **Paid surface, inventoried only:** Pro at $300/yr, and an MCP connector whose own page lists 27 tools (directory listings said 22; the site itself is authoritative). Not adopted.

## The five findings that matter

1. **Books adjust for rain by shifting the total, not reshaping the ladder, and that leaves alt unders mispriced.** Over 5,500 outdoor NFL games (1999-2025), books drop the closing total only ~0.7 points for rain and leave the alt-ladder shape unchanged; alt unders 4.5 to 7.5 points below the total returned +24% over 301 rain-at-kickoff games, and main-total unders with real rain during the game made money in every era tested. This is the sweep's one directly actionable claim, and it lands exactly on the surface our anchored distribution prices.
2. **That same finding supports our S2 pricing construction.** The Dec 27 anchored ladder (hard anchor-shift at the main line, shape preserved) is how books themselves build ladders, per an independent 27-year sample. It validates the construction's shape assumption, not our distributions.
3. **Team-level volatility does not persist, with one exception.** SGPLab's own 2024-26 check: split-half and next-season correlations near zero in every sport and market, except NBA game totals, where a team's share of big overs carried over at ~+0.4. Any team-volatility feature of ours outside NBA totals now has a contradicting witness until it shows its own persistence.
4. **Combo leaderboards are small-sample traps, including theirs.** Across all eight boards sampled (five NBA families, three NFL QB families, main lines, last 50 games), the top is dominated by backups and partial-sample players; full-50-game regulars cluster far lower (NBA pair league averages 24-32%, NFL QB pairs 35-39%). Recorded as leads only. This argues for keeping the v1 block on combo ladders, not against it.
5. **Their pooled nulls agree with our doctrine.** NFL pass-yards overs pooled across all QBs: 800-777, -4.5% ROI at DraftKings closes. Deep team-total alt overs at median closing prices: -17.0% on 956 bets. Naive overs and deep rungs at median prices lose the vig, which is what our executable-line standard and tail guards already assume.

## Mapping to our lanes

- **MAK-02 combo pricing:** witness check W-C1 specified in the research note. Recompute the prop-pair overpayment (the retrospective's defect: about 2.2c per unit at the median, -13.87c per contract over 14 graded fills) using SGPLab's estimation convention for the missing "No" price on yes-only legs, over at least 100 post-fix shadow pairs; the OPS-134 fix is called closed only if the recomputed median overpayment is at or below 0.5c.
- **Contest SGP engine (OPS-229):** witness check W-C2 specified. Compare the engine's implied joint rates for the eight sampled families against SGPLab's graded joint rates and our own tape-graded rates; any family off by more than 5pp from both witnesses joins the open contest audit queue (with the D5 findings). SGPLab is the outside check, never the calibration source.
- **S2 anchored distributions (Rebounds, Assists, Made Threes):** weather finding 1 as shape-assumption witness; their Ladder grading standard (every rung at real closing prices) matches ours. No doctrine change.
- **Weather lane:** study spec WEATHER-ALT-01 written in full in the research note (definitions copied from the study, four grades, preregistered bars, sample floor, cost: free data and banked prices only). **Numbering flag: the sweep brief called this lane MOD-63, but MOD-63 in the registry is MLB home runs.** The registry's weather work is NFL-01, NFL-07, and DEC-04. The spec is filed lane-neutral and needs a real registry ID from the parent before it runs.
- **Volatility and usage:** three borrows specified with settling tests: B-V1 snap-share aggregation (totals over window, not averages of weekly percentages), B-V2 volatility normalization (own lean and volume removed, similar-line benchmark), B-V3 minutes-overlap formulation for the MOD-04 cluster (g) copula work.

## Contradictions

- **Ours, flagged not resolved:** the "MOD-63 weather lane" label conflicts with WORKSTREAMS.md (MOD-63 = mlb-home-runs-thick). See above.
- **Vendor listings:** directories said 22 MCP tools; SGPLab's own connect page lists 27. Directory listings of this vendor are stale; trust the site only.
- **None found** between SGPLab's graded numbers and any number in our registry or models.

## Adoption buckets

**1. Adopt now, recorded in the research note (~/workspace/research_notes/sgplab-sweep/):**
- WEATHER-ALT-01, the ready-to-run weather study spec (pending a real registry ID).
- Witness checks W-C1 (MAK-02 overpayment recompute) and W-C2 (contest SGP joint-rate check), specified against the named lanes.
- Borrows B-V1, B-V2, B-V3, each with its settling test; none is live until its test passes.
- The standing cautions: team-volatility non-persistence (NBA totals excepted) and the combo-leaderboard small-sample pattern, recorded as witnesses against future features and claims.

**2. Standing reference (consult on demand, free, no account):**
- Game-Day Weather (https://sgplab.com/weather/nfl) for pre-game weather flags keyed to measured rates, when a totals or alt decision is weather-sensitive.
- Combo Hit Rates pages for an outside joint-rate sanity check on a named pair family before any combo work is proposed.
- Prop Lab for pooled base rates (the null) on a named prop family before a subset claim is entertained.
- The weather study itself as the methods reference for WEATHER-ALT-01.
- Team Volatility and Uncertainty Index pages for the persistence and Market Miss witnesses when a team-level claim comes up.

**3. Not adopted, with reasons:**
- Their projections and fair prices as any price, gate, or model input: market-derived (fitted to alt-line ladders, consensus across books); doctrine bars it. No exception requested.
- Hit-rate and combo leaders as picks or evidence: leads only; the boards' own structure (small-sample tops) is the reason.
- The MCP connector: paid, and Luc's instruction was paying for nothing.
- Pro tier ($300/yr or $29.99/mo): same reason.
- Free-account features (SGP Calculator full access, SGP Builds, remixes, AI research questions): require an account Luc did not authorize creating.
- The newsletter: requires sign-up; barred by the same instruction.
- Their Ladder stake schedule (0.5/0.25/0.2/0.15/0.05): a staking choice for their flat-1u grading presentation, not a pricing input; our sizing is expected log growth.

## Method and limits

Comb discipline throughout: every claim above carries the evidence the page itself printed (sample sizes, eras, graded coverage). Eight combo boards were sampled where they touch our sanctioned families rather than enumerating the parameter space. SGPLab's own terms bound the whole sweep: every number describes the past, nothing is a pick or a prediction, and their data carries no accuracy warranty. Nothing on the site rate-limited or blocked the sweep.
