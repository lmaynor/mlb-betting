# Consult pack — How are we so far behind, and what would you change?

**For:** Neon (Gemini web app), review and improvement pass over the consolidated Beezy record.
**Date:** Nov 25, 2026.
**The question from Luc:** Given everything the record now shows, how are we so far behind the mission hurdle, and what improvements would you make?

Everything below is the honest record, in plain language, with the numbers quoted from our own memos. Where a number is a paper, demo, or replay figure rather than real money, it is labeled as such. We are not asking you to validate our framing; we are asking where the framing itself is wrong.

---

## 1. The mission, the hurdle, and the calendar arithmetic

**Mission (set by Luc, Nov 16, 2026; `~/workspace/beezy/MISSION.md`):** Build a full-stack betting engine that makes Luc money, by whatever method works, led by automated prediction-market execution and an owner-grade research and execution front end, and sell subscriptions to fund faster data that sharpens the engine. Job one is making Luc money. Subscriptions are only a funding loop: their revenue pays for faster data, and faster data sharpens the engine. The site has three jobs: bring in the waitlist, serve as Luc's own front end for betting at recreational books, and give subscribers the same research surface Luc uses himself.

**Binding hurdle:** within 90 days of Nov 16, 2026, combined net profit of at least **$500/month**, from automated Kalshi betting, Luc's logged recreational book bets, and paid subscriptions together, **sustained for two consecutive months**. The business covers its own data bill before any data upgrade is unlocked. The roughly $500/month fast feed stays unbought until the business covers it.

**The calendar arithmetic, stated bluntly:**

- The 90 days run out on **Feb 14, 2027**.
- A two-consecutive-month pair that completes by Feb 14 has to be **December 2026 + January 2027** (verdict readable Feb 1), or at the latest January plus the first half of February read as a rolling window. There is no version of the arithmetic where money starting in February counts.
- That means real dollars have to flow **starting in December 2026**, which is days away, at a run rate of $500/month, and then do it again in January.
- Current standing infrastructure cost is roughly **$111–135/month** for the cloud fleet, before any fast feed. Net profit is net: the lanes below have to clear the running costs too, or at minimum the hurdle is read against them in Luc's accounting.

---

## 2. Demonstrated money to date

**Live money earned by the engine to date: $0.**

Every positive number in our record is paper, study-scale, or demo-account:

- **Novig maker study (NOV-03):** 31 of 31 fills settled, 18 won / 13 lost, realized paper profit **+$4.73 on $5.60 deployed**. This is real settlement of real fills, but at study scale (average fill a few dollars of cost; two fills contribute +$4.16, or 88% of the total). The honest per-contract edge estimate is the closing markout, not the +$4.73.
- **Kalshi RFQ record:** demo-account tape only (Oct 16 – Nov 1, 2026), replay-harness fills at quoted prices, not executed trades. All 533 fires: **+23.88¢ per contract** (95% CI [+21.26, +26.51]), **+39.70% ROI on collateral**, NO side won 84.1% against a mean break-even cost of 60.2¢. The Window-1 admitted subset (188 fires): **+12.67¢ per contract** (CI [+7.35, +18.00]), **+23.09% ROI on collateral**. Concentration caveat: one day, Oct 23, contributes 195 of 533 fires (37%), every one a NO win; NFL legs carry the record (+32.15¢/contract, n=374) while NBA (+6.41¢, n=107) and NHL (+2.09¢, n=63) confidence intervals cross zero.
- **Paid subscriptions sold: zero.** The site has a waitlist and pricing ($19/mo single-sport, $39/mo all-access, $299/yr; $0 Explorer tier), but no paying subscriber revenue exists.
- **Luc's logged recreational P&L** exists as a pick ledger (11,613 settled winter-prop picks, Nov 2–25, flat-stake ROI **+1.07%** pooled across all books, CI [−1.30, +3.44] — statistically indistinguishable from zero), but this is a tracked paper/shadow population used for research, not a banked profit figure.

---

## 3. What the evidence says about each lane

### 3a. The prop models (the probability engine)

This is the lane most of the year's effort went into. The evidence is now unusually complete, and it is mostly negative.

**Probability quality audit (Nov 24; 40,532 priced board rows, Nov 2–24, every row graded, not just selected picks):**

- "On all priced rows, the raw model probability the board serves beats the market's probability in **no family**, ties it in four, and loses to it in most."
- "The served *blend* scores the same as the market almost everywhere (NBA pooled log-loss: blend 0.6846, market 0.6846) — because the blend weights are small, the blend is mostly the market wearing our label."
- "**No family has earned probability-only gating at full weight on this evidence.**"
- AS GOOD (tied with market): NBA steals (slope 1.07 ± 0.12), NHL goals (slope 0.83), NHL blocked shots (thin, n=242), NFL receiving yards (thin, slope 0.18 ± 0.22 — variation mostly noise).
- WORSE, with slopes: NBA points **−0.07 ± 0.07** (log-loss 0.744 vs market 0.692, z +5.0 — "its average level is right; its shape is noise"), NBA rebounds 0.31, assists 0.45, threes 0.50, NBA combos worst of all (pr slope −0.12, ECE 0.103), NHL shots on goal 0.55 (real signal, overconfident).

**MOD-04 backtests (Nov 25; point-in-time, leak-proof feature store, graded against the pre-registered bars).** Luc directed these specifically so we would not spend 28+ forward days per family learning what the archive already knew. Verdicts:

- **NBA assists: dead.** Slope 0.093 pooled, ECE 0.114, paired log-loss vs market +0.0799 (z +5.46), vs the serving blend +0.0401 (z +4.56). The unified ablation fails identically — the defect is the probability tail, not the design.
- **NBA combos (PR/PA/PRA/RA): dead as built.** Slopes 0.03 / −0.04 / 0.07 / 0.16; ECE 0.063–0.093 vs a bar of <0.03; the copula beats independence by only +0.002 to +0.012 log-loss. The marginals are the binding failure — the second joint construction to fail identically. The forward window cannot even start: the G1 gate excludes 1,149 of 1,149 scored player-games because every marginal cell fails ECE.
- **NHL goals: dead.** Slope 1.82, ECE 0.068, paired log-loss vs market +0.0200 (z +34.4) on 43,303 rows, and it loses to the trained model already serving.
- **NHL covariate dispersion α(x): killed by its own pre-registered clause.** Worse than fixed dispersion in both families; reverted to fixed.
- **NBA threes: fails on the graded span** (slope 0.654, paired log-loss vs market +0.0065, z +4.37, n=14,301).
- **NBA points: backtest support nil** (slope 0.014, ECE 0.160, paired log-loss +0.0883, z +31.5, n=23,794). Its formal proving shot is forward-only by registration, so this neither passes nor kills it — but there is no evidence behind it.
- **NHL assists split: the one clear adoption.** Split beats unified by −0.00165 log-loss (z −3.15, n=13,572 out-of-fold). Architecture decided; the family itself is still calibrated-but-behind (pooled slope 1.111, ECE 0.016 pass; paired scores trail the market +0.0047, z +3.30, and the blend +0.0078, z +4.13).
- **The summary line of the whole program:** across every family graded, **no family produced a significant paired win over the serving blend on any population**. Steals, NHL blocked shots, NHL assists, NHL points are calibrated and competitive; none is winning.
- The program stop rule (k) is registered on forward evidence and is therefore not formally triggered by backtests. The backtest memo flags this for awareness: the pattern the rule exists to catch is the pattern the backtests show.

**NHL saves, the flagship trained model (Dec 21 promotion judgment pending):**

- Forward store, 305 rows (Nov 2–23): slope +0.90 ± 0.43, log-loss 0.6955 vs market 0.6922 (paired Δ +0.0033, z +0.37, not significant) — AS GOOD, not better. Bias **−7.1pp** (priced overs at 44.7% where overs hit 51.8%). Blend weight c measures +0.91 ± 0.59 but t 1.55, short of the gate's t ≥ 2.5.
- The Dec 21 promotion bar is log-loss gain ≥ +0.0020 and ROI > 0 at n=400. The sample currently stands at a log-loss *gain* of **−0.0033** — **the LL prong would fail as it stands today**, and unless the level bias corrects, the read is at risk. (MOD-01 also found and fixed a serving defect here: the board was silently replacing the trained saves probability with a hardening transform ~+0.06–0.07 off the graded track; live parity verified 14 of 14 exact after the fix.)

### 3b. The taker doctrine (betting other people's prices with our probability as the trigger)

Fitted on Nov 2–15, tested untouched Nov 16–25 (11,613 picks):

- **The refusals are firm; the positive class is provisional.** The +EV class is a conjunction: model EV ≥ ~4% AND price beats consensus by ≥1pp AND the sharp witness is not against AND main line or easier rung AND the venue×family cell is not cursed. That class returned **+8.80% ROI out of sample (n=1,416) but only +1.55% in the fit era** — positive in both eras, thin in one, and the memo itself warns the test era was friendlier to gap-carrying picks generally.
- **Novig × NHL shots on goal is cursed under every selector:** −12.29% test era (n=252), −8.48% fit era (n=426); selected by our own probability it is worse (−15.79% test). Corroboration does not rescue it, a bigger consensus gap does not rescue it, our probability does not rescue it. Refused outright.
- **Harder-than-main alternate rungs are junk:** −5.17% test / −13.06% fit. Easier-than-main rungs convert fine (+10.37% / +7.30%). Main line or easier only.
- **Neither ingredient separates alone:** model-edge magnitude is flat to inverted (the largest model claims are the worst cells); the sharp witness alone is flat; consensus gap alone flips sign by cell. Only the conjunction separates.
- **The model's stated probability is overconfident in the population a taker would bet:** top quintile states 65.8% and hits 57.6% (−8.2pp). This is why every family's fitted blend weight is a fraction (c from 0.00 to ~0.35 on the live board) and **no family has earned c = 1**.

**Venue cuts (same ledger):**

- Novig-priced picks: **−1.40% ROI (n=4,951)** vs **+2.90%** for all other books pooled. NHL at Novig: −3.63% vs +6.61% rest. Novig posts the best price on 38.8% of board slots and on **56.2%** of pick-eligible rows (NHL SOG 63.9%) — our edge test is computed off the best price, so the worst price in the NHL is mechanically the one that creates most of our NHL exposure. Winner's curse, book-specific.
- ProphetX prices convert: **+2.09% (n=1,296)**; NBA at ProphetX **+4.49% (n=880)**, every NBA family positive; NHL SOG at ProphetX +2.64% (n=97, thin). One cursed-shaped cell: NFL receptions at ProphetX −29.29% (n=49).
- Kalshi has **zero rows** in the graded singles ledger — it has never been a price source for the singles engine. The only Kalshi record is the RFQ maker record in §2.

### 3c. The maker lane (Novig now; Kalshi and ProphetX per your Nov 24 ruling)

- NOV-03 study final state: 336 quotes, **31 fills (9.2% fill rate)**, pickoff drift −0.19pp, closing markout +4.93¢, **5 of 6 promotion bars passed — volume was the miss**. Settlement backfill (§2) confirms the fills were genuinely well-bought (Z_cal +1.26, n=30 — reassurance, not proof).
- **The volume math is the whole problem.** At the $25 average fill size and 0.50% net capture the program targets, $500/month needs roughly **133 fills/day**. The study produced **~2.8 fills/day**. That is a ~47× gap, and it is a flow/presence problem, not a price problem: the quoting-targets analysis found most Novig SOG markets have no opposing side at all (only 41% of pregame SOG markets are two-sided; median two-sided spread 59¢ — placeholder books), books are pulled when games start, and a fill required a taker to cross to our price inside a ~15-minute quote lifetime.
- Your Nov 24 maker ruling is being executed as written: Novig offset ladder (rungs 1¢/2¢/3¢/Control) is ratified and **starts Nov 29, 2026**; the study window closes Nov 28 untouched; no new quoting window opens anywhere until settlement capture is built and verified (it now is — the settlement module reproduced the manual backfill exactly and is merged).
- **Where quotable edge measurably exists** (quoting-targets memo, Nov 24): Kalshi NBA prop families in wide-spread moments — KXNBAREB +0.89¢ median net per contract, **+5.74¢ in spread ≥5¢ moments (46% of samples)**; KXNBA3PT +0.41¢ median, **+6.12¢ in wide moments (41%)**; KXNBAPTS wide-moments only (+4.74¢ conditional; −0.29¢ unconditional). Kalshi game lines are structurally unquotable from inside (KXNBAGAME −0.86¢ median, negative in 100% of samples, 1¢ spreads). Novig game lines are real books: NBA moneylines +2.0¢ gross at a 6¢ median spread with zero maker fee; game lines generally +0.25 to +1.0¢. Kalshi two-sided presence decays from 73.5% at T−4h to 10.7% near tip — presence timing is a real variable.

### 3d. The RFQ lane (Kalshi combo NO-side quoting — on paper, our best record)

- The demo record (§2) is the strongest maker evidence we have, and it is **not running**. The production recorder (tape v2, PR #368) is built, provisioned, and blocked on a single corrupt credential: the stored `kalshi-prod-api-key-id` secret holds a **one-byte payload (0x16)** instead of the 36-character key ID. Verified three ways, including an API-level read. The private key is intact.
- The earlier conclusion that Kalshi rejects GCP egress was **wrong and has been corrected**: unsigned requests from this VM reach Kalshi's application layer fine (status 200, RFQs 401 = auth demanded), and Luc's PC run with the correct key ID pasted by hand returned 200 on both hosts. The corrupt credential alone explains every 400.
- **State:** Luc must re-store the key ID (one command, in the egress memo); then a five-minute authenticated retest settles placement (VM $0 preferred, Cloud Run $0, PC $0 but fragile, VPS ~$4–6/mo). Until then: **Window 1 has not started, the 24-hour clean-banking clock has not started, PR #368 stays unmerged**, and the entire RFQ lane — the lane with +12.67¢/contract on its admitted demo subset — is producing nothing.
- The six Window-2 decisions are ratified (preview-$10 exclusion, denominator exclusions, settled-fire calibration counts, rotten-leg v2 shadow-only, spam flag at 60/10min sustained, both branches pushed). AUT-01's Dec 1 scoring of the earlier shadow window is armed (fires Dec 1, 08:00 CT); disabling the daily shadow scheduler afterward is Luc's review action.

### 3e. The site and subscriptions

- The site (beezy.fyi) does its three jobs on paper: waitlist/conversion surface, Luc's execution front end, subscriber research surface. AEO/SEO work is done and live-verified; the public ledger figures are unified (37,330 graded MLB paper plays, +6.68% ROI — note: that headline ROI is the **MLB paper ledger, May 12–Oct 28**, not the winter product and not real money).
- **Paying subscribers: zero.** No subscription revenue exists to feed the funding loop. The loop has not started turning.
- A cost cliff is dated: the site is over its hosting free-tier limits and is held up by a temporary 3× allowance that **expires Dec 8, 2026**; the $20/mo Pro upgrade that removes the cliff is undecided.

---

## 4. Operational drag (why throughput is lower than the plan assumed)

- **The VM reboots without warning, repeatedly.** On Nov 25 alone it rebooted at least four times (~14:29, ~16:26, ~18:31, ~20:23 UTC). Background processes do not survive reboots. Consequences this week: the defensive cluster's trainings were killed twice before ever banking a row; the football walk-forward died silently three times before being rebuilt in checkpointed chunks; a threes banking run was OOM-killed (exit 137) under multi-lane contention. The machine keeps no persistent logs across boots, so one death's cause is formally unprovable (OOM likely). Standing rule now: banking is verified by banked rows, never by process existence; long runs are chunked with incremental writes.
- **Environment-pin traps have bitten three times in two days.** The repo pins library versions; lanes kept validating under newer unpinned ones. (1) XGBoost: unpinned 3.4.1 estimates the Poisson starting point from labels; pinned 2.1.4 uses a fixed default that starts the fit predicting ~1,694 for players averaging ~16 points — the merged model predicted ~495 out-of-fold and failed CI while passing 21/21 on the branch. (2) pandas: the injury-status fix was validated under pandas 3.1.1, where a missing status survives as float NaN; under pinned pandas 2.2.3 it stringifies to the literal word 'None' and leaks past the guard — the last red test, fixed and shipped Nov 25 (full suite 5,557 passed, 0 failed, in the pinned environment). (3) The MOD-04 (d) slate: playing time stored as 'MM:SS' text coerced to NaN across all 322,963 history rows, so the first banked points slate was one league-average distribution priced at 109 lines — caught by an integrity check, re-banked, and a constant-parameter guard added. All three were found by tests and audits, not by users — but each cost a lane-day.
- **Throughput is one person plus agents.** Luc is on parental leave with a newborn; every merge, secret, and live-money gate routes through him or through an agent lane he supervises. The connector-based shipping flow mints its own commit SHAs and cannot push workflow files, which adds a reconciliation step to every merge. Several lanes this week died on quota (agy 429), transport errors, or the reboots above, and each death costs a relaunch-and-verify cycle.
- **The gates themselves consume calendar.** Every family gate is ≥28 days AND n≥500 forward rows, slope in [0.75, 1.33], ECE ≤ 0.030–0.035, paired wins over the serving blend. Run honestly from a standing start, the earliest any MOD-04 family can graduate is late December — after the December money month the hurdle arithmetic needs. The backtest program (§3a) was Luc's correction to exactly this, and it killed or cleared more in one day than the forward windows would have in a month.

---

## 5. Your prior ruling still on the table

Your Nov 24 non-main-lines ruling (RUL-20261124) approved two shadow-first changes — **P1**, probability-space re-geometry for market-confirmed heavy favorites down to −600, and **P2**, a strictly two-way alternate-line lane — rejected unanimous-market model-only plays for live (shadow-only at most, P3), and left the +500/+250/+300 ceilings unchanged. **None of P1/P2 is built yet, and the decisions are still open with Luc:** open P1/P2 in shadow? Run the 14-day gate-by-gate waterfall first? P3 later or dropped? Note the tension with §3b: our own take-distinction analysis found harder-than-main alt rungs lose in both eras (−5.17% / −13.06%) while easier rungs convert — P2 as you specified it is two-way and Power-de-vigged, which is a different construction from the one-sided alt pricing that failed, but the overlap deserves your read.

---

## 6. Questions for Neon

Q1. Given this evidence, where is effort misallocated, and what should stop?

Q2. Which single lane has the shortest honest path to real dollars in December, and what does it need?

Q3. Are the pre-registered gates protecting us or starving us? Name any gate you would change and the risk it trades.

Q4. What improvements to the models or their use does the failure pattern actually suggest (not generic advice)?

Q5. Is the Feb 14 hurdle reachable at all on the current lanes? If not, say what a reachable version looks like and what new lane, if any, changes the math.

---

## Answer format

Answer in plain language first, numbers after. Be blunt — we would rather hear that a lane is dead or the hurdle is unreachable than get a diplomatic version of either. Do not propose new standing infrastructure without a cost case. Do not propose live money steps beyond Luc's explicit gates: read-only posture stands until Luc gives an explicit go for a named lane, and any live window runs under the sizing and stop rules already ratified for it.
