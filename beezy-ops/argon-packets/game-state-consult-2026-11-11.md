# Argon consult packet: game-state structure and within-game correlation in prop models

Assembled 2026-11-11. Self-contained: every number Argon needs is inline. Argon has no repo access. This packet is ASSEMBLED ONLY; it is sent in a future batched session, not with this file's creation.

---

## 1. Origin and the question

Luc, Nov 11, 2026, verbatim: "Should our models be more advanced to account for game states and correlations within? Like a QB rush yards relating to kneels?" Followed by: "Has argon considered all that" (answer given: the broad classes yes, the micro mechanics no) and "Are there multiple examples of this to consult with argon on" (yes; this packet is the slate), and his instruction for this packet: "Be detailed and let argon nitpick."

The class under review: prop distributions are mixtures over game states (score, clock, foul state, goalie state, script). Books price a player baseline plus a coarse script through spread and total. The residual, if any, lives in exactly two places: (i) team/player-specific state propensities (this QB's team kneels more, this coach pulls the goalie earlier, this team's starters sit faster in blowouts), or (ii) a state distribution that differs from the one the price implies. Everything below is graded against that burden. Section 5 argues against the whole slate before you rule on it.

**Measurement note, binding on every number in Section 3:** the magnitudes are DESCRIPTIVE EFFECT SIZES computed from banked outcome data for this packet. None of them is a market grade. No odds were joined, no ROI or CLV is claimed anywhere in this packet. Sources, seasons, and n are printed with each number. Where a magnitude was not cheap to compute honestly, it says UNMEASURED rather than estimating from intuition.

## 2. Standing rulings this touches (do not relitigate; rule on interactions only)

- Market-anchored residual doctrine: models learn where the de-vigged consensus is wrong; the consensus is the offset, never the opponent to out-model standalone.
- NFL props: hierarchical engine removed from live serving; rebuild judged on a holdout Nov 24, 2026; failure mothballs NFL props for 2026-27. NFL totals: the 2D Kalman offense/defense split is judged Nov 17, 2026 on 2024-2025 held-out n=541.
- NHL saves (D1): the flagship; promotion judged on live log-loss gain and ROI at n=400 or Dec 21, 2026. Saves officials already carry a regime gate and a 28-day centering.
- NBA minutes program (built and merged Nov 11, 2026): realized minutes predicted from injury designation plus RotoWire prose (structured Arm S, text Arm T), feeding counting-stat unders. Its current features are designation, games missed, baseline minutes; projected game margin is NOT among them.
- SGP: the proxy hierarchy (Workstream G design, Nov 11) has L3 = environment-stratified archetype priors (implied total x win prob), on the finding that unstratified, environment masquerades as correlation. Question (d) below asks where game-state structure belongs relative to L3.
- Alt-line doctrine after the Nov 11 ladder audit: see Section 5, which is the counter-evidence to this packet's own cross-cutting claim.

## 3. The slate, per sport, with measured magnitudes

### NFL — source for all NFL numbers: nflverse play-by-play, banked at NFL/nflverse/pbp/, 2023 + 2024 regular seasons, 544 games, 94,673 plays.

**N1. QB kneel-downs (Luc's example).**
Mechanism: a winning QB kneels to run the clock; each kneel is scored as a QB rush attempt for about minus one yard. Pregame, the count is a function of the win-probability distribution the game is played under, so it belongs to the rushing-yards and rushing-attempts marginals of QBs on likely winners, concentrated in the left tail of low rushing lines.
Surfaces: QB rush yards, QB rush attempts. NFL props rebuild (offline, Nov 24 gate).
Market's generic treatment: spread and win prob are in the price, so a generic kneel expectation is too. The residual is team/QB-specific kneel propensity and any mismatch between the book's script and ours.
Measured: 834 kneel plays across the 544 games; 412 games (76%) contain at least one; in games with kneels, mean 2.02 kneels. Mean yards per kneel minus 1.12. 77.1% occur in Q4, 22.6% in Q2 (end-of-half kneels, which hit first-half and full-game lines differently and are NOT win-state plays). 66.1% of kneels occur at pre-snap win prob at least 0.95, 44.8% at least 0.99. Restricting to line-relevant QB games (players who attempted a pass that season, at least 3 rush attempts, at least 10 rush yards): 893 QB-games, of which 238 (26.7%) include at least one kneel by that QB; the kneel loss in those games averages 1.91 yards, is at least 2 yards in 40.8% and at least 3 in 19.7%, and the median kneel loss is 5.0% of the QB's total rushing yards for the game.
Grade-first test: in the NFL rebuild holdout, add an expected-kneel term (pre-snap win-prob distribution x team kneel rate) to QB rush yards/attempts and grade the per-prop log-loss gain against the de-vigged consensus residual on the same games. It lives or dies inside the Nov 24 holdout, not as a separate build.
Interaction: none with serving (NFL props are gated off); it is a feature candidate for the rebuild only.

**N2. Clock-killing spikes.**
Mechanism: a spike is a charged QB incompletion that stops the clock; it inflates pass attempts and depresses completion rate in late-and-close states without any yardage intent.
Surfaces: QB pass attempts, completions (marginal); any attempts-based SGP leg.
Measured: 143 spike plays in 544 games, 0.26 per game; 51.7% in Q4. Honest read: an order of magnitude smaller than kneels; included so you can kill it on size rather than have it resurface.
Grade-first test: none proposed standalone; fold into N1's state-feature block if you keep the block.

**N3. Blowout script: run/pass mix by projected and realized margin.**
Mechanism: leading teams run, trailing teams pass; the mix shift moves RB carries, QB attempts, and receiver volume in opposite directions inside the same game, and it is driven by the margin distribution, which spread only summarizes at the mean.
Surfaces: RB rush attempts/yards, QB pass attempts/yards, WR/TE receptions. NFL props rebuild; also an L3 input (Section 4, question d).
Market's generic treatment: spread and total encode the mean script. The residual is the variance and skew of the margin distribution (a 7-point favorite with a volatile QB has a different script mixture than a 7-point favorite with a game-manager) plus team-specific pass-rate-over-expectation by score state.
Measured (realized states, Q4, pass rate on pass/run plays by posteam score differential): down 17+ 74.9% (n=2,662 plays), down 10-16 81.0% (n=2,799), down 4-9 68.7% (n=3,273), within 3 57.2% (n=4,086), up 4-9 41.5% (n=2,337), up 10-16 37.0% (n=1,670), up 17+ 28.2% (n=1,510). Second half overall: down 17+ 70.4% vs up 17+ 36.0%. Note for your nitpick: down 10-16 passes MORE than down 17+, consistent with prevent defenses conceding cheap completions at 17+; the relationship is not monotone, which is precisely why a linear script feature would be wrong.
Grade-first test: script-mixture marginals (integrate per-state prop rates over a margin distribution) vs single-regime marginals, same Nov 24 holdout grading; report per-stat log-loss deltas separately for favorites and underdogs, since the mixture's value should concentrate in high-spread games.

**N4. Garbage-time passing inflation vs prevent.**
Mechanism: trailing teams accumulate cheap passing volume against soft coverage late; QB passing yards and WR receptions in losses carry a component that is a function of the loss path, not of neutral-script ability.
Surfaces: QB pass yards, WR receptions/yards in games their team trails big; interacts with N3 (same data, different claim: N3 is mix, N4 is efficiency/yield within the passing mix).
Measured: identified only through the N3 mix numbers above; passing YIELD by score state (yards per attempt by differential bucket) is UNMEASURED in this packet. The claim as stated cannot be graded until that is computed; it is cheap (same PBP) and we flag it as the first follow-up measurement if you keep N4 alive.
Grade-first test: none until the yield-by-state table exists.

**N5. Goal-line vulture correlation (QB sneak vs RB plunge).**
Mechanism: inside the 2, the TD carry goes to the QB sneak or the RB plunge by team tendency; the two players' rushing-TD probabilities are negatively correlated within the team in a way season-total pair tables cannot see, and each player's TD marginal depends on the split.
Surfaces: anytime-TD and rushing-TD props (single marginals via the split), and same-team TD SGP legs.
Measured (proxy: rusher identified as a QB if he attempted a pass that season; trick-play passers contaminate slightly): 783 rush plays from the 2 or closer with goal-to-go; QBs took 36.7% of the attempts and scored 41.7% of the 415 rushing TDs on those plays. Team-level split variance is the actual claim and is UNMEASURED here beyond the league aggregate.
Grade-first test: for TD props only, replace the pooled goal-line share with team-specific sneak shares (shrunk) and grade on the NFL holdout's TD cells; for SGP, this is an L3-style archetype input (QB x RB1 same-team TD pair), question (d).

**N6. Shared weather environment.**
Mechanism: wind/rain/cold moves every passing and kicking prop in a game together; it is a shared latent factor across players and across the total, so it correlates residuals game-wide.
Surfaces: NFL totals (Kalman judgment Nov 17), all passing props.
Measured: UNMEASURED in this packet (no weather join was computed; a Weather/ prefix exists in our storage but was not joined to PBP here). Argon has already ruled on the adjacent question once: Pack 3 D6 / the game-lines directions put weather in the offline Kalman test, and the Decisions-API consult killed a prose-based weather severity score while leaving structured numeric weather intact. We ask only whether the Kalman totals design should carry a game-level weather factor whose residuals are shared with the props, or whether weather stays totals-only.

**N7. Overtime probability adding plays.**
Mechanism: close-game expectation carries an OT branch worth roughly 14 extra scrimmage plays; every counting prop in a projected-close game is a mixture with an OT state.
Surfaces: all NFL counting props, small uniform effect; totals.
Measured: 29 of 544 games (5.3%) reached OT; OT games averaged 137.2 scrimmage plays vs 123.2 for non-OT games (+11.4%). Per-game effect on a single player's line is small (his share of ~14 plays), but it is systematic, sign-known, and already implied by any honest win-prob distribution; the question is whether book lines in pick'em games carry it.
Grade-first test: fold into N3's mixture test as a state, not a standalone item.

### NBA — source for all NBA numbers: hoopR player box scores, banked at NBA/hoopr/player_boxscores/player_box_2025.parquet, 2024-25 season file, 1,324 games.

**B1. Blowout minutes truncation (extends the minutes program).**
Mechanism: starters sit when the margin is decided; their minutes distribution is truncated by the margin path, and bench minutes absorb the difference, so within a game, starter and bench counting stats are negatively correlated by construction.
Surfaces: every counting-stat prop via minutes; this is the NBA minutes program's home turf (its Arm S has designation and absence features but NO projected-margin feature today). Also same-game starter/bench SGP legs.
Market's generic treatment: books price minutes off rotation reporting and season patterns; spread is in the building but the mapping from projected margin to a minutes haircut is generic. The residual is coach-specific pull speed and team-specific blowout frequency.
Measured: starters in games decided by 5 or fewer averaged 32.5 minutes (median 34.0, n=3,320 starter-games); starters in games decided by 20+ averaged 27.7 (median 28.0, n=2,790): a 4.8-minute mean haircut. Bench share of total team minutes: 33.3% in close games vs 42.4% in 20+ blowouts.
Grade-first test: add projected margin (closing spread) and its interaction with starter status to Arm S's realized-minutes model and grade against Arm S's own pre-registered bar (it must improve band-mapped MAE on the 2024-25/2025-26 test seasons, same split as the shipped harness). This is a change to a program whose kill bar is already registered, question (d).

**B2. Endgame intentional fouling.**
Mechanism: trailing teams foul to stop the clock in the final minute; the leading team's ball-handlers gain free-throw attempts and the game gains possessions, inflating points/FT props for specific players in close-game states.
Surfaces: points and free-throw props for primary ball-handlers; game totals at the margin.
Measured: UNMEASURED. Box scores cannot see it; it needs play-by-play event timing, and the ESPN PBP mirror is defined in our code but was never banked (established Nov 11 in the first-basket spike). Any test waits on that mirror or on a PBP source decision.

**B3. Overtime expectation.**
Mechanism: as N7, an OT branch adds about five minutes played almost entirely by starters, a correlated bump across all starters in projected-close games.
Measured: UNMEASURED from box scores (final scores do not reveal whether OT occurred); computable from the hoopR schedules mirror or PBP, not computed here.

**B4. Foul-trouble minutes truncation.**
Mechanism: two early fouls bench a starter regardless of the injury report; the truncation is driven by foul TIMING, not totals.
Measured, with the trap stated plainly: in box-score totals, starters who finished with 5-6 fouls averaged MORE minutes (31.3, n=935) than starters with at most 2 fouls (30.0, n=7,977), because minutes cause fouls as much as fouls cut minutes. The totals association is uninformative and we refuse to present it as an effect size. Foul timing is UNMEASURED in banked data (same PBP gap as B2). If you keep B4, its first test is a measurement build (foul timestamps joined to minutes), not a model feature.

**B5. Shared pace factor.**
Mechanism: game pace is a single latent multiplier on every counting stat in the game; it is the largest single source of within-game positive correlation among teammates and opponents alike.
Surfaces: all counting props' marginals (via total possessions) and every same-game SGP (pace is the environment in L3's NBA analogue).
Measured: games split by a possessions proxy (FGA + 0.44 FTA - ORB + TOV, summed over both teams): starters in the fastest quartile averaged 16.2 points vs 15.1 in the slowest quartile (+7%), at essentially equal minutes (30.5 vs 31.0). The pace signal reaches points through rate, not playing time.
Grade-first test: none new; pace is already a standard input. We list it because any latent-script architecture (question a) that omits pace is misspecified, and because L3's environment stratification uses implied total, which is pace's market shadow.

### NHL — source for all NHL numbers: banked shot-event file NHL/shots/shots_2024.csv (MoneyPuck-format), 2024-25 all game types, 1,503 games, 177,961 events; score state reconstructed from GOAL events in the same file.

**H1. Goalie pull (touches the saves/SOG flagship directly).**
Mechanism: a team trailing late pulls its goalie; the trailing team shoots 6-on-5 at a set goalie (more save chances for the LEADING goalie, at higher danger), while the leading team's shots go at an empty net (goals that produce no saves and end the state). Both goalies' saves distributions and every skater's SOG/points distribution gain a late state that season-average rates do not carry.
Surfaces: goalie saves (flagship), skater SOG and points, team totals. Saves officials already carry a regime gate; whether pull-state belongs in the saves distribution is a D1-adjacent question, not a new surface.
Measured: in period 3's final 5 minutes of one-goal games, 33.4% of the LEADING team's shots on goal were at an empty net (n=800 SOG events); leading by 2+, 23.9% (n=1,316). 535 of 1,503 games (36%) contain at least one empty-net SOG event in that window. The trailing team's corresponding late shots come against a dressed goalie with an extra attacker; their rate effect per 60 is UNMEASURED from this file (see H2's duration caveat).
Grade-first test: for saves, compare the shipped saves model's residuals in pull-window games vs others on the D1 live cohort; a pull-state term earns a build only if residuals concentrate there. Do NOT let it touch officials before the Dec 21 / n=400 D1 judgment.

**H2. Score effects on shot rates.**
Mechanism: trailing teams outshoot leading teams per unit time (score effects are among the most replicated findings in hockey analytics); SOG and saves distributions shift with the projected margin path.
Surfaces: SOG props (our screened-positive soft surface), saves, skater points.
Measured, with the caveat up front: the shots file carries events, not clock exposure by state, so what we can compute is ACCUMULATION per team-game, which conflates rate and time-in-state. Mean team shot attempts accumulated per game by own score state: down 1: 17.3 (n=2,007 team-games), tied: 21.0 (n=2,948), up 1: 14.8 (n=1,978), down 2+: 23.9 (n=1,239), up 2+: 19.5 (n=1,154). SOG shows the same shape (down 1: 8.2 vs up 1: 7.4 per team-game). The per-60 rate ratio (the actual score-effect size) is UNMEASURED from this file; durations by state live in the raw PBP at NHL/raw/pbp/ and computing them is a defined, unglamorous measurement job.
Grade-first test: measurement first (state durations from raw PBP, one season), then the SOG screen's existing gate: does a score-state rate term move the soft-layer screen's log-loss on the Nov 24 discovery cohort?

**H3. Power-play distribution by discipline matchup.**
Mechanism: penalty rates are partly a matchup property (team discipline x opponent drawn-penalty rate); PP time concentrates skater points and goalie saves into a state whose frequency varies by pairing, not just by player.
Surfaces: skater points/goals, saves (PP shots are higher-danger).
Measured: 18.2% of all shot attempts in the file occur at uneven strength (skaters_for != skaters_against). The matchup-specific claim (variance across team pairings beyond team rates) is UNMEASURED here.
Grade-first test: none proposed beyond including strength state in H2's measurement job, where it is free.

### MLB — no magnitudes computed; both items are small or already owned.

**M1. Pitcher hook state.** Already inside your Pack 4 D6 (pitcher outs + NRFI audit, Feb 1, 2027). Hook timing by score state, pitch count, and times-through-the-order is the D6 design's core. The only question we put to you: does anything in this packet's framing (marginals as state mixtures) change D6's design, or is D6 already the correct container? No new measurement offered.
**M2. Position-player pitching in blowouts.** Real, and it inflates late batting lines in extreme blowouts, but rare, and identifying it needs a roster-position join against Statcast pitcher IDs that we did not compute: UNMEASURED, proposed KILL-by-size unless you disagree.

## 4. The cross-cutting claim, stated as a claim

If marginals are mixtures over a latent script distribution, their tails are fatter than the single-regime distributions books effectively post, even when the means agree. If true, the value of this whole slate concentrates in (i) alt lines and ladders, (ii) SGP joints, where the mixture IS the correlation, and (iii) low-line props whose thresholds sit inside one state's reach (the kneel case: a 1.91-yard mean loss against lines posted in half-yard steps). Question (a) asks for the architecture: explicit state features per prop, a latent script-mixture the marginals integrate over, or both, per sport. Section 5 is why we are not sure the tails part survives contact with our own data.

## 5. Counter-evidence (argue against us before you rule)

1. **Our own ladder audit cuts against the fat-tail claim.** Nov 11, 2026 (full file: alt-ladder-audit): on 1,732 Novig NBA ladders, median rung overround RISES with distance from the main line, about 2.0pp at the main to 8-9pp at alt rungs, while median |deviation| from a consensus curve FALLS with distance (4.42pp at the main to 1.72pp at 11+ rungs out). The big apparent tail deviations in the settled archive were staleness artifacts: 83-94% of flagged off-main quotes were books sitting on stale openers. Fading the deviations on the one joinable market (NHL SOG) returned minus 6.9% ROI, 95% CI [-16.1%, +2.3%], n=532, and did not beat a coin flip in the control arms. So the one place we measured tails directly, tails were MORE expensive and LESS deviant than the main line. The mixture hypothesis predicts exploitable fat tails; our measurement found the opposite sign. If the tails claim survives at all, it survives as "our own distribution must beat the consensus curve in the tails" (the SOG/saves workload program), not as a property of posted ladders.
2. **Spread and total already encode a script distribution.** The market's coarse script is not a point estimate we can outsmart with a mean shift; the burden on every example above is team-specific propensity or distributional shape, and several examples (N2, N7, B3) may be fully inside the price already. We have deliberately not claimed any example clears that burden; the measured magnitudes are outcome-side only.
3. **Complexity has a track record here.** The NFL hierarchical engine was the most advanced model in the building and lost to the de-vigged median market on every audited stat. "More advanced" is the hypothesis that has already failed once at scale; each survivor needs its grade-first test to be cheap, pre-registered, and inside an existing judgment (Nov 24 holdout, D1 cohort, Arm S split), not a new program.

## 6. Questions for Argon (rule on each)

(a) **Architecture, per sport:** explicit state features added to the existing residual models, OR a latent script-mixture layer that marginals integrate over, OR both, OR neither (the state structure stays inside spread/total and the residual features we already fit)? Where the answer differs by sport, say why.
(b) **Per-example verdicts** for N1-N7, B1-B5, H1-H3, M1-M2, in this format: KEEP as a build / MEASUREMENT-ONLY with the named test / KILL, each with the deciding statistic and the threshold at which it promotes or dies, where you set one.
(c) **Sequencing:** against Nov 17, 2026 (Kalman totals), Nov 24, 2026 (NFL holdout + discovery screen), Dec 21/28, 2026 (saves and skater judgments), and the minutes program's registered split, what if anything from this slate jumps the queue, and what explicitly waits?
(d) **Scope collisions:** does any survivor change (i) the SGP proxy hierarchy's L3 (environment-stratified priors), (ii) the NBA minutes program's feature scope (B1's projected-margin term), or (iii) the saves D1 gate design (H1)? Rule on marginals-first vs L3-first if both claim the same structure.
(e) **Evidence demands:** for each survivor, what exactly must we bring to the next consult to promote it, and what result kills it without a further hearing?

Requested response format: per-example verdict lines FIRST (one line per example: ID, verdict, deciding statistic/threshold), then architecture, then sequencing, then evidence demands. Numbers, not adjectives. Nitpick the measurements: if a magnitude above is computed in a way that cannot support the claim attached to it, say which and why.

---

## SEND TEXT (paste as the chat message in a new chat inside the "Beezy fyi" notebook, with this file attached)

Argon, a design consult from Luc's desk. Luc's question: should our prop models be more advanced, accounting for game states and within-game correlations (his example: QB rush yards and kneel-downs)? The attached packet is the full slate across NFL, NBA, NHL, and MLB, and Luc's instruction was "be detailed and let argon nitpick," so every example carries its mechanism, the surfaces it touches, the market's presumed generic treatment, a descriptive magnitude from our banked data with source/seasons/n (or an explicit UNMEASURED), and a proposed grade-first test. These magnitudes are effect sizes, NOT market grades; no odds were joined and no ROI is claimed. Section 5 argues against the slate, including our own ladder audit, which found tails more expensive and less deviant than main lines, the opposite sign from the packet's cross-cutting fat-tail claim.

Rule on the five questions in Section 6: (a) architecture per sport, explicit state features vs a latent script-mixture vs both; (b) a verdict for every example (N1-N7, B1-B5, H1-H3, M1-M2): KEEP as a build, MEASUREMENT-ONLY with a named test, or KILL, each with its deciding statistic and threshold where you set one; (c) sequencing against the Nov 17 Kalman judgment, the Nov 24 NFL holdout and discovery screen, and the December saves/skater judgments; (d) whether any survivor changes the SGP hierarchy's L3, the NBA minutes program's scope, or the saves D1 gates; (e) the evidence you will demand at the next consult to promote each survivor, and what kills it without a further hearing.

Response format: per-example verdict lines first (ID, verdict, deciding statistic/threshold, one line each), then architecture, then sequencing, then evidence demands. Nitpick the measurements where the computation cannot support the claim; we would rather lose an example in this session than build on a number you would have cut.

## Assembly note (not sent)

Measurements computed for this packet, all read-only, all Nov 11, 2026:
- NFL N1/N2/N3/N5/N7: nflverse PBP 2023+2024 regular seasons (gs://concrete-crow-445205-m4-mlb-data/NFL/nflverse/pbp/pbp_2023.parquet, pbp_2024.parquet; 544 games). Kneel/spike flags are native nflverse columns; goal-line QB identification is a proxy (rusher attempted a pass that season). An early flip-share computation (share of kneel games crossing a half-point line) was discarded as mechanically near-tautological given half-yard line spacing and is NOT in the packet; the packet carries the loss distribution instead.
- NBA B1/B4/B5: hoopR player_box_2025.parquet (2024-25, 1,324 games). B4's totals association is reported only to be disowned (timing is the claim; totals cannot carry it).
- NHL H1/H2/H3: NHL/shots/shots_2024.csv (2024-25 all game types, 1,503 games, 177,961 events), score state reconstructed from GOAL events. H2 is accumulation, not per-60 rate; the duration join against NHL/raw/pbp/ was scoped but not run.
- Left UNMEASURED, as labeled in the body: N4 yield-by-state (cheap, same PBP, first follow-up), N6 weather join, B2 endgame fouling and B3 OT (ESPN PBP mirror not banked), B4 foul timing, H2 per-60 rates and H3 matchup variance, M2 position-player pitching.
- No repo code was changed and no Argon session was run in assembling this packet.
