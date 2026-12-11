<!-- RUL-20261125-behind — Neon High consult, Gemini web app, Nov 25, 2026 (run 6:37–6:41 PM CT). Chat: https://gemini.google.com/app/f5d814c692db152d. Pack: ~/workspace/beezy/aistudio/packs/pack-2026-11-25-behind.md. Response below is verbatim. -->

You are behind because you spent a year trying to solve the hardest problem in sports betting—beating sharp market probabilities on liquid player props from the bottom up—while leaving your two cleanest structural edges sitting at zero production. Worse, you built an institutional research lab and three simultaneous businesses (a fundamental quant fund, a market-making desk, and a B2C subscription site) on one person's parental-leave bandwidth. The framing error at the root of everything is treating proprietary probability modeling as the engine of Beezy when the record now proves your edge is market microstructure and cross-venue price dislocation, and your models are actively burning calendar, compute, and focus.

Here is the blunt accounting of why you are at $0 live six days before December:

Capital and engineering inversion: Roughly 80% of the year's effort went into prop probability models that beat the market in 0 families and cost $111–$135/month in cloud fleet overhead to run. Meanwhile, your single strongest structural edge (Kalshi combo RFQs) has 0 production rows because of a 1-byte corrupt secret (0x16) that takes one command to fix.

Three businesses competing for one bottleneck: Every merge, secret, and live-money gate routes through Luc on parental leave with a newborn. Splitting that narrow pipe across fundamental modeling, exchange market-making, non-main-line R&D, and a zero-revenue SaaS site guarantees none of them finishes inside 90 days.

Measuring before monetizing: You have 5,557 passing tests, 40,532 graded board rows, and 11,613 shadow picks, but $0 in banked live profit and $0 in subscription revenue.

Q1. Where is effort misallocated, and what should stop?

Stop trying to out-predict the market on liquid player props, freeze every unbuilt non-main-line project, and turn off the cloud jobs feeding dead models. You do not have a model-tuning problem; you have a dead thesis consuming your time and money.

Stop immediately:

All fundamental prop model R&D and MOD-04 forward proving windows. The archive already gave you the verdict—there is no alpha here to rescue. Across 40,532 board rows, the raw model beats the market in 0 families, and the serving blend is just the market wearing Beezy's logo (NBA pooled log-loss 0.6846 vs. 0.6846). MOD-04 backtests killed NBA assists (slope 0.093, ECE 0.114, +0.0799 LL vs. market), NBA combos (ECE 0.063–0.093, 1,149/1,149 rows excluded by G1), NHL goals (slope 1.82, +0.0200 LL, z +34.4), NHL covariate dispersion, and NBA threes (+0.0065 LL, z +4.37). NBA points has zero support (slope 0.014, ECE 0.160, +0.0883 LL, z +31.5). Even your one architectural win (NHL assists split) still trails both the market (+0.0047, z +3.30) and the blend (+0.0078, z +4.13). Let NHL saves passively tick to its Dec 21 check only if it costs zero engineering hours; it is currently losing on log-loss (−0.0033 gain vs. +0.0020 bar, −7.1pp bias, n=305) and should be killed on Dec 21 if it misses.

P1, P2, and P3 from the Nov 24 non-main-lines ruling (RUL-20261124). Drop P3 permanently. Freeze P1 and P2 until after February. None of them are built, and even though P2's two-way Power-de-vigged construction is cleaner than the one-sided alt pricing that failed (−5.17% test / −13.06% fit on harder rungs), building it plus running a 14-day waterfall and shadow window pushes any possible dollar past January.

Treating Novig SOG making as a revenue plan. Let the ratified Nov 29 offset ladder run hands-off since it is already built, but write zero new Novig SOG code. At 2.8 fills/day versus the 133 fills/day needed for $500/month (a 47× volume gap), with only 41% of pregame SOG markets two-sided and a 59¢ median spread, you cannot engineer your way out of an empty orderbook.

Dead-model cloud spend and premature site upgrades. Shut down every cron, Cloud Run job, and training pipeline serving dead prop families to slash the $111–$135/month standing cloud bill. Every $80/month cut from dead compute is $80/month of guaranteed net profit. On the Dec 8 hosting cliff ($20/month Pro upgrade): do not pay it unless you actively run a paid waitlist offer in December; otherwise throttle heavy board rendering/crawlers back under the free tier.

Running long jobs on the unstable VM and unpinned environments. Four unscheduled VM reboots on Nov 25 alone plus three library-pin traps in two days cost lane-days. Freezing model training eliminates most of the long-run exposure; enforce a strict pre-flight pinned-env check so agents never validate on unpinned packages again.

Q2. Which single lane has the shortest honest path to real dollars in December, and what does it need?

Kalshi combo RFQ NO-side quoting is the single best lane for scalable, automated real dollars in December—because it has the largest unit edge, requires no manual daily betting from a new parent, faces no sportsbook limiting, and is sitting behind a 60-second credential fix right at peak NFL volume.

The blunt caveat: Because RFQ still must clear production tape verification before Luc grants an explicit live-go, Luc's own betting via the already-validated Conjunction Taker filter on ProphetX and non-Novig rec books is the only lane that can technically produce real dollars on December 1 (if Luc chooses to deploy real capital under his own sizing rules). Between the two, RFQ is the primary automated engine; Conjunction Taker is the only realistic December cash bridge while RFQ clears its gate.

Why RFQ cannot wait another day (the numbers):

Peak seasonality is expiring now: On the demo record (533 fires, +23.88¢/contract, +39.70% ROI; Window-1 admitted 188 fires, +12.67¢/contract, CI [+7.35, +18.00], +23.09% ROI), NFL carries the entire edge at +32.15¢/contract (n=374), while NBA (+6.41¢, n=107) and NHL (+2.09¢, n=63) have confidence intervals crossing zero. Every Sunday left unfixed burns the final 6 weeks of regular-season NFL volume.

Live reality discount: Demo replay fills at quoted prices are not live fills, and one day (Oct 23) was 37% of demo fires (195/533). Even discounting the Window-1 demo edge by two-thirds to ~+4¢/contract still beats every other automated lane you own.

Exactly what RFQ needs (respecting read-only posture until Luc's explicit go):

Today: Luc runs the one-command fix to replace the corrupt 1-byte kalshi-prod-api-key-id (0x16) with the 36-character key ID and runs the 5-minute authenticated egress test.

Host placement (cost-justified): Do not run the production recorder or future quoter on the VM that rebooted 4 times on Nov 25—a 24-hour clean-banking clock will break on it. Test Cloud Run ($0) first. Only if Cloud Run fails persistent connection/egress requirements, spin up a single $4–$6/month VPS with systemd auto-restart (cost case: $5/month protects your highest-edge automated lane and is funded 15× over by cutting dead MOD-04 cloud jobs).

Merge PR #368 immediately after the 5-minute auth test passes and start the 24-hour clean-banking clock.

Run a compressed Window-1 production-tape read (read-only) to verify live RFQ flow, quote competitiveness, and clean settlement logging, then put a binary go/no-go decision in front of Luc to authorize live quoting under the already-ratified Window-1/Window-2 sizing and stop rules.

Q3. Are the pre-registered gates protecting us or starving us?

Both. Your model-quality gates saved you from losing real money on broken prop models, and you should not weaken them. Your calendar and microstructure gates are starving you by applying slow, academic proof standards to operational questions that only small live exposure or archive data can answer.

Four specific gate changes and the exact risk each trades:

Gate to Change | New Rule | Risk Traded
1. 28-day / n≥500 forward-only proving for prop models (including NBA points' forward-only carve-out) | Make point-in-time backtesting a binding kill gate. If a family fails calibration/LL in backtest (like NBA points' 0.014 slope and 0.160 ECE on n=23,794), kill it immediately. Use a 7-day forward window solely for serving-parity verification (like the check that caught the NHL saves hardening bug). | Slight risk of subtle backtest lookahead or regime drift slipping past a 7-day check; mitigated by tight initial sizing.
2. Multi-week shadow/demo validation on microstructure lanes (Kalshi RFQ, Kalshi wide-spread props, Novig maker) | Require only 3–7 days of clean production tape + verified settlement + operational stability before Luc's micro-live gate (e.g., $1–$5/contract with a hard daily/total stop-loss under ratified rules) to measure actual fill rate and live pickoff. | You risk losing a small, strictly capped real-money tuition ($50–$100) if live adverse selection is far worse than demo replay. That tuition is far cheaper than burning 3 weeks of December calendar and $125/mo of cloud burn learning nothing about real fills.
3. Requiring raw model log-loss > market before using a model in maker/taker lanes | Split the gate by use case. Keep the log-loss > market bar only for standalone directional betting (c=1). For market making in wide spreads (e.g., Kalshi ≥5¢ NBA props) and conjunction filtering, require only calibrated market parity (AS GOOD, c≈0) plus positive closing markout / CLV. | If your market-anchored fair value lags sharp moves, you get picked off even without directional bias; mitigated by existing pickoff-drift and closing-markout stop rules.
4. Requiring "paired win over serving blend" for minor fixes | Retire dead families to pure market consensus (c=0) immediately rather than keeping broken models in shadow waiting to beat a blend that already equals the market (0.6846 vs. 0.6846). | Explicitly concedes you have no bottom-up fundamental alpha in those families—which the evidence already confirms.

Q4. What improvements to the models or their use does the failure pattern actually suggest?

The failure pattern is unusually specific, and it points to one core mechanical defect: your models are mistaking noise around the market line for sharp probability signal because their variance/tail models are too narrow, while ignoring the real information hidden in venue microstructure.

Stop treating big model-vs.-market gaps as high-EV bets; invert them into rejection filters. Look at the fingerprints together: NBA points has the right average level, slope −0.07 (backtest 0.014), and ECE 0.160; NBA assists has slope 0.093 and ECE 0.114 regardless of architecture; the taker top quintile claims 65.8% and hits 57.6% (−8.2pp); and model-edge magnitude is flat to inverted (the largest model claims are the worst cells). That happens when a model converts small mean disagreements into confident tail probabilities without modeling real-world game-script variance (minutes swings, foul trouble, blowouts) that the market already prices in. When your model strongly disagrees with consensus without a corroborating sharp book, the market almost certainly knows something you do not. Action: Hard-cap model divergence (reject any directional play where model edge exceeds ~6–8pp without sharp-book corroboration) and drop raw model weights to c = 0 in every failed family.

Use post-hoc calibration on the only two families with real shape instead of rebuilding features. The diagnostics show two completely different calibration errors that do not require new models:

NHL shots on goal (slope 0.55): Real directional signal, systematically overconfident. Apply temperature/Platt shrinkage toward 0.50 rather than retraining.

NHL saves (slope +0.90 ± 0.43, bias −7.1pp): Your model ranks matchups well; it just sits 7.1pp too low on overs (priced 44.7%, hit 51.8%). Check whether that bias is a flat intercept shift across dates/lines. Do not touch the live Dec 21 audit mid-flight, but test a 1-parameter rolling intercept recalibration in shadow as the post-Dec-21 fix.

NHL goals (slope 1.82): Opposite error (compressed probabilities), and dead anyway—do not spend time fixing it.

Repurpose the probability engine into a Market-Anchored Fair-Value & Correlation Engine. Your NBA combo failure proves you cannot put a copula on top of broken marginals (1,149/1,149 excluded by G1; copula added only +0.002 to +0.012 LL). Flip the architecture: use Power/Shin de-vigged sharp market consensus as your marginals, and only model the correlation adjustment (same-game player/team covariance) on top of market-implied marginals. That immediately stops wasting cycles on NBA combo props and directly strengthens your Kalshi combo RFQ pricer.

Make venue adverse-selection scoring a first-class model feature, not a post-hoc exclusion. Novig posts the "best price" on 56.2% of pick-eligible rows (63.9% on NHL SOG) and loses −1.40% overall (−12.29% test / −8.48% fit / −15.79% model-selected on NHL SOG), while non-Novig books return +2.90% overall and +6.61% on NHL. Your edge calculator is mechanically chasing winner's curse traps because it treats every book's best price as equally naive. Build a venue×sport adverse-selection penalty directly into the edge formula (and permanently keep Novig NHL SOG and ProphetX NFL receptions at −29.29% blacklisted).

Q5. Is the Feb 14 hurdle reachable at all on the current lanes?

No—not on the current posture, and even with an aggressive pivot this week, hitting $500/month net in both December and January consecutively is a long shot (roughly 15–25% odds).

December starts in six days. Clearing $500/month net requires ~$611–$635/month gross against your current $111–$135/month cloud bill—starting from $0 live today—and then repeating it in January without a single down variance month.

Lane | Honest December Gross Potential | Why
Prop Models (MOD-04 / Saves) | $0 (net negative after cloud burn) | Zero families passed; Saves read is Dec 21.
Novig SOG Maker | $0 – $30 | 47× volume deficit (2.8 vs. 133 fills/day) cannot close in 30 days.
Subscriptions (beezy.fyi) | $0 – $100 | Zero paying subs, winter season, headline proof is an MLB paper ledger, zero bandwidth for a marketing push.
Kalshi Combo RFQ | $0 – $350 (high uncertainty) | Still blocked on secret fix + PR #368 + prod tape check; earliest live start is ~Dec 5–7 (3–4 NFL Sundays left), and live fill rates on a small bankroll will likely trail demo replay.
Conjunction Taker (ProphetX + non-Novig rec books) | $150 – $400 EV (high variance) | Only lane ready Dec 1 if Luc authorizes live bankroll. At a realistic 3%–4% ROI (between +1.55% fit and +8.80% OOS), $350 EV requires $9,000–$12,000/month in real handle (~$300–$400/day)—and a normal 1-sigma bad month wipes out December.

What actually changes the math (zero new paid data feeds):

Slash cloud burn from $111–$135/month to <$40/month this week. Shut down dead prop pipelines. Cutting ~$85/month of burn immediately drops the gross profit needed for $500 net from ~$625 to ~$540.

Stand up Kalshi Wide-Spread NBA Prop Making (the biggest unbuilt lane already proven in your own memo). Your Nov 24 quoting-targets analysis already found real, repeatable, every-night maker edge that does not disappear when NFL ends in January:

KXNBAREB: +5.74¢ net per contract in spread ≥5¢ moments (46% of samples).

KXNBA3PT: +6.12¢ in wide moments (41% of samples).

KXNBAPTS: +4.74¢ in wide moments only (unconditional −0.29¢—quote only on wide spreads).

Quote strictly in the T−4h to T−1h window where two-sided presence is 73.5% (do not quote near tip where it collapses to 10.7%), anchored to de-vigged market consensus—not your broken prop models. It reuses the exact Kalshi API pipe you are unblocking for RFQs ($0 incremental infra).

Add Kalshi singles prices to your top-down discrepancy scanner. Kalshi currently has 0 rows in your graded singles ledger. Comparing Kalshi + ProphetX + rec books against de-vigged sharp consensus expands your non-limiting taker surface at zero data cost.

Do one minimal "Founding Member" test to the existing waitlist (one email, no new site features: e.g., $19/mo or $99/yr capped at 25 spots) only after you have a clean top-down EV board live. Even 3–5 buyers neutralizes the $20/month Dec 8 hosting cliff without turning into a SaaS distraction.

What a reachable, honest revised hurdle looks like:

Keep the $500/month net sustained for two consecutive months hurdle intact—do not lower the dollar bar—but shift the two-month clock by 15–30 days to match reality:

December 2026 (Live Ignition Milestone): Cut standing cloud cost below $50/month, clear the Kalshi RFQ prod-tape gate into Luc's live-go decision under ratified stop rules, deploy the ProphetX/non-Novig Conjunction Taker lane if Luc approves live capital, build Kalshi wide-spread NBA prop quoting in shadow, and finish December net break-even or better ($0+ net, $100–300+ gross)—breaking the $0 live barrier across at least two real-money lanes.

January + February 2027 (Sustained Hurdle, verdict March 1, 2027): $500/month net sustained across both January (NFL RFQs + Kalshi NBA wide-spread making + ProphetX/rec-book Conjunction Taker) and February (Kalshi NBA wide-spread making carrying the baton after NFL ends + Taker + modest Founding Member subs).

If Luc wants to hold Feb 14 as a hard, non-negotiable kill switch anyway, the only honest path with even a fighting chance is fixing the Kalshi key tonight, cutting dead cloud spend by Friday, authorizing real-money Conjunction Taker volume on ProphetX and non-Novig books on December 1, and accepting that one month of normal sports variance can still fail a sound plan.

Which move do you want to lock first—the cloud-cost/lane freeze list to slash the $111–$135/mo burn, or the exact spec for getting Kalshi RFQ and wide-spread NBA prop quoting through their read-only checks?
