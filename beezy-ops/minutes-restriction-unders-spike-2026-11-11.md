# Minutes-restriction unders spike — Nov 11, 2026

**Question (Luc):** can a player's realized minutes tonight be predicted from the official injury designation plus coach/beat messaging well enough to find mispriced counting-stat unders at decision time?

**Verdict, up front.** The minutes effect is real, large, and dispersed — that part of the hypothesis survives measurement easily. But the naive version of the trade is dead: the books already price the average haircut, at the open and at the near-tip snapshot, at every major book tested. What survives is a narrower claim: in about a third of return cases a given book under-adjusts by a material amount while in others it over-adjusts, so the only live screen is case selection — predicting *which* returns get hard-capped — and that is exactly the claim the text layer has to prove, forward, against a structured-only model that needs no text at all. The structured arm is fully backtestable today. The text arm is forward-only, for a mundane reason: the prose exists at the source and is dropped by our own banking before it is stored.

All numbers below are computed in this spike from banked data (scratch in `/tmp/minspike/`), not quoted from docs. Analysis by Iggy.

---

## 1. Inventory — the five answers

**1. Realized minutes: BANKED, complete.** The hoopR mirror (`NBA/hoopr/player_boxscores/`) holds ESPN player box scores for seasons ending 2019 through 2026 (complete) plus 2026-27 in progress, ~29–35k rows per season. Every row carries `minutes`, `did_not_play`, and a `reason` string, so realized minutes and DNP labels need no reconstruction. This is the label source for everything below.

**2. Historical injury designations: NOT banked, but reconstructible back to 2021-22.** Two designation sources exist:
- *Official NBA injury report (PDF).* The league archive at ak-static.cms.nba.com is retained with hourly stamps back to at least 2021-10 and 15-minute stamps from about January 2026 (source facts verified 2026-10-16 and documented in the repo module `nba/data/nba_injury_report.py`, which contains a working pdftotext-geometry parser with fail-closed rules). The parsed output — per-player status (Out / Doubtful / Questionable / Probable / Available) plus reason, timestamped pre-game — is exactly Arm S's designation feature, constructible for 2021-22 through today. **It has never been run into the bucket: there is no `NBA/injuries/official/` prefix in GCS.** Blocker is trivial and already known: the parser needs poppler-utils, which exists on this VM (`/usr/bin/pdftotext`) but is NOT in the Docker image (Argon's Data D3 note already carries "add poppler-utils to the image"). A VM-side backfill can run today; nothing in this spike wrote to the bucket.
- *ESPN injury list.* Banked forward only: `NBA/injuries/espn/` holds change-only snapshots (~30-min cadence on game days) from **2026-10-20 to today** — three weeks, current season only. Rows carry status (Out / Day-To-Day, normalized), an anatomy detail ("Knee Left (return 2026-11-13)"), and timestamps. Useful as a forward feed; useless for history.

Case definitions are therefore constructible pre-game for 2021-22 onward via the official archive (designation as of a stated report time), and for the return population via box-score absence sequences alone (done in section 2 with no designations at all).

**3. Coach/beat text corpus: NOT archived. The prose exists at the source and our bank discards it.** There is no NBA RotoWire archive in the repo or the bucket (RotoWire is wired for NHL lineups only; NBA consumes the ESPN injuries feed live). The live ESPN payload carries RotoWire-style prose in `shortComment` / `longComment` — as of today's pull, 97 entries, genuine narrative ("downgraded to doubtful earlier in the day", "limited to individual court work", replacement-player notes). But the banked frame (`nba/data/espn_injuries.py` COLUMNS) keeps only status + a constructed anatomy detail; `longComment` is never stored, and `shortComment` survives only as a ≤160-character fallback when the anatomy text is empty. So the text layer is **forward-only**, and forward collection itself needs the comment fields added to the banked frame — a collector change, not a modeling problem. Coverage reality check on today's live feed: 30 of 97 entries mention minutes / restriction / limit at all, and most of those mentions are about *other* players' minutes or the player's season average. Explicit own-cap language ("on a minutes restriction of about 25") is a minority of entries; the classifier's real job is reading status trajectory and ramp-up language, not transcribing a stated number. Forward volume: ~20 Day-To-Day entries per day league-wide right now, plus the return population below.

**4. Decision-time prop lines: per-book rows exist for 2021-10 → 2026-10, but only as open + one near-tip snapshot.** BettingPros NBA partitions (`Odds/bettingpros_nba/{points,rebounds,assists,threes,points-assists-rebounds}/`, 1,380 daily files for points, 2021-10-01 → 2026-10-14) carry per-book rows — DraftKings, FanDuel, BetMGM, Caesars, BetRivers, theScore, plus Novig, ProphetX, and Kalshi rows in the same frame — with over AND under sides, an opener row (`is_open`), and one book row per player/book/side. Timing of the book rows (2025-01-15 file, 2,264 book rows): median `updated` is **0.58h before tip**, p25 0.16h, p75 2.9h. So the stored book line is a near-tip quote, and the true closing line is not separately stored: **historical CLV against the close is identically ~0 by construction** (the same limitation the NFL partitions have). Historical ROI grading at the stored line is possible; it grades "bet at ~T-35min", which already embeds the day's news adjustment and is therefore biased *against* the screen. The prop arm's honest grade is forward (section 4).

**5. Population and effect size: computed — see section 2.** Headline: ~1,300 rotation-player return cases per season; injury returns after 4+ missed games realize **85–87% of baseline minutes on average with very wide dispersion**, and the naive baseline predictor's MAE on that population is 6.0 minutes.

---

## 2. Population and effect size (the decisive numbers)

Method, reproducible from banked box scores alone: for each player-team stint, walk the team's game calendar; an absence spell is consecutive team games the player did not play, bounded by played games. Baseline = mean minutes over the last 8 played games before the spell (≥5 required). Haircut = minutes in the return game ÷ baseline. Rotation population = baseline ≥ 15 mpg. Absence reason class = modal DNP `reason` text during the spell (INJURY = injury-type text; spells where the player never appears in the box at all classify as UNLISTED, which is why the injury counts below are floors, especially in earlier seasons where ESPN's reason coverage is thinner).

Cases per season (rotation, all reasons): **1,301 / 1,302 / 1,077 / 1,424 / 1,494** for 2021-22 → 2025-26. Injury-classified rotation returns: 190 / 175 / 211 / 352 / 356 (the step-up is reason-text coverage, not more injuries).

**Minutes ratio in the return game, injury-classified returns:**

| Missed | n | Mean | Median | p25 | p75 | <0.9 | <0.8 | <0.7 | Game-2 ratio |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 679 | 0.993 | 0.995 | 0.852 | 1.132 | 33% | 19% | 9% | 0.993 |
| 2–3 | 294 | 0.938 | 0.958 | 0.776 | 1.104 | 40% | 27% | 17% | 0.996 |
| 4–9 | 212 | 0.873 | 0.864 | 0.737 | 1.009 | 61% | 40% | 19% | 0.952 |
| 10+ | 99 | 0.767 | 0.727 | 0.600 | 0.913 | 72% | 60% | 42% | 0.853 |

All-reason rotation returns show the same gradient (missed 1: 0.948; 2–3: 0.901; 4–9: 0.867; 10+: 0.787), with one trap flagged: the COACH_DECISION bucket at missed ≥2 (mean 0.762) is mostly players who *lost their rotation spot*, not injury returns — a role-loss population that must stay out of the injury case definition.

Read of the table:
- Single-game injury absences carry **no haircut** (0.993). The screen has nothing to price there.
- The effect lives at missed ≥4: mean haircut 13–23%, and it is **dispersed, not uniform** — at 10+ missed, 42% of returners play under 70% of baseline while ~28% play essentially full minutes. The outcome is close to bimodal (hard cap vs full go), which is the statistical shape where case-level information has value and population averages do not.
- Restrictions persist: game-2 ratio is 0.85 after 10+ missed (vs 0.95 after 4–9). A two-game window roughly doubles the bettable surface for the longest absences.
- Naive predictor (predict baseline) MAE on injury returns with missed ≥4: **6.0 minutes** (baseline mean 26.4, realized mean 22.1, n=311). Only 42% of these returners start the return game. There is real headroom for a predictor; the question is only whether anyone can identify the capped cases in advance.

---

## 3. Does the book already price it? (the reframing)

Test: for injury return cases (missed ≥4, baseline ≥18 mpg) in 2024-25 + 2025-26 (n=400; DraftKings matched 297 by name), compute the book's *implied minutes ratio* = main points line ÷ (baseline minutes × pre-absence points-per-minute), and compare to the realized minutes ratio. Control = the same players' last game *before* the absence, same formula.

| Book | Control implied | Return implied | Realized | Gap (implied − realized) |
|---|---|---|---|---|
| DraftKings | 1.052 | 0.875 | 0.857 | +0.018 |
| FanDuel | 1.046 | 0.865 | 0.861 | +0.004 |
| BetMGM | 1.049 | 0.868 | 0.852 | +0.017 |
| Caesars | 1.039 | 0.866 | 0.852 | +0.014 |
| BetRivers | 1.047 | 0.869 | 0.851 | +0.018 |
| **Opener (median)** | — | **0.881** | 0.847 | **+0.020** |

The control validates the instrument (books price ~1.04–1.05 against the naive expectation in normal games). On return games the books price ~0.87 against a realized ~0.85 — **the average haircut is already in the line, at the open, at every book, before any news race.** The premise "the line is still priced near his normal workload" is false on this population, at both snapshots the partitions can see.

What is not dead: the per-case dispersion around that average. At DraftKings, **33% of return cases have implied − realized ≥ +0.10** (the book materially under-adjusted that case) while 28% are priced at ≥0.95 implied even though 52% of cases realize under 0.85. The book prices the *average* restricted return. A screen that identifies the hard-capped third in advance — from a stated restriction, a ramp-up report, a "will come off the bench" note — is betting the residual, not the average. That is a thinner, harder claim than the original hypothesis, and it is the only version worth testing. Two honest corollaries: (a) the near-tip line already reflects public text, so any text edge must be interpretation (this cap is harder than the average cap) or soft-book/market lag (rebounds/assists adjust slower than points — asserted, not measured here; the design grades the markets separately), not speed on public news; (b) a good minutes model retains value for the general props engine even if the under screen dies — minutes are the dominant input to every counting-stat fair we publish.

---

## 4. Which arms are backtestable, and the pre-registered design

**Arm S (structured): BACKTESTABLE NOW.** Designations reconstructible 2021-22 → today from the official PDF archive (parser exists; one backfill run); labels from banked box scores; features = designation at decision time, games missed, injury class from the report's reason categories, baseline minutes, back-to-back flag (schedule is banked). Nothing about this arm waits on anything except the backfill run itself.

**Arm T (text): FORWARD-ONLY.** No historical comment corpus exists (section 1.3). The band→minutes calibration therefore cannot be fit on history; it is initialized from Arm S's dev-fit band base rates (injury, missed ≥4: full ≥0.9 ≈ 36%, light 0.7–0.9 ≈ 38%, heavy <0.7 ≈ 27%) and re-fit on forward labels. Mechanics are proven: one Decisions call covering six real current Day-To-Day cases (Traore, Miller, Diabate, Wilson, Powell, Collins) returned sensible band distributions (Diabate 0.999 out after his downgrade note; Wilson split out/full on a genuine game-time decision) for 1,589 input tokens, about $0.0002. That is a format check only — those cases were availability reads, the restriction bands sat near zero because none of the six was a returning player, and no accuracy is claimed.

**Arm S+T:** S's point prediction updated by T's band posterior (shrink toward the band's empirical mean ratio with weight set by T's shadow calibration error). Defined now, fit forward.

### Pre-registered test

*Population.* Rotation players (baseline ≥ 15 mpg) in either class: (i) return game after ≥2 missed games with an injury-classified absence; (ii) designation Questionable or Probable on the official report at decision time and the player dresses. Dev seasons 2021-22 → 2023-24; test seasons 2024-25, 2025-26, walk-forward (Arm S only).

*Decision time.* The last official injury report published at least 60 minutes before tip. All features frozen at that report. (The league's report cadence — hourly, 15-minute from Jan 2026 — makes this a real, timestamped information set, not a hindsight construct.)

*Minutes grading (primary, because minutes are the mechanism).*
- Naive bar: Arm S must reduce MAE vs the predict-baseline naive by **≥15%** on the missed ≥4 injury population (naive MAE 6.0 min, measured) and ≥10% on the full population, on test seasons. Calibration: mean predicted ratio within ±0.05 of realized within each missed band.
- **Text kill bar (Luc's rule):** on forward shadow cases, Arm T's band-mapped minutes MAE must beat Arm S-alone on the *same cases* by **≥10% relative and ≥0.4 minutes absolute at n ≥ 150 text cases**, and T's band log-loss must beat the empirical band base-rate distribution. Fail either and **the text layer dies; the structured screen ships as pure code.**

*Prop grading (forward only).* At the first intraday odds snapshot at/after decision time (OddsAccum/ParlayAPI archive), compute the book's implied ratio per market. Screen: bet the under at named soft books (BetRivers, Caesars, theScore, BetMGM; Novig/ProphetX where listed) when implied − predicted ratio ≥ 0.12. Points graded separately from rebounds/assists/PRA (points adjusts fastest; if an edge exists it should appear in the lazier markets first). Grade ROI at the taken price and CLV against the same book's last pre-tip snapshot from the same archive. **Promote at n ≥ 200 screened bets with ROI ≥ +3% (CI excluding 0) and mean CLV ≥ +1.5%. Kill at mean CLV ≤ 0 at n ≥ 150, or ROI CI including 0 at n = 300.** Historical BP partitions are used for the minutes work and the section-3 adjustment test only — never for prop ROI claims, because their stored line is a near-tip quote that already contains the adjustment.

### Argon's objection, head-on

Argon deferred return-*timeline* scoring today because coach-speak is adversarial and demanded shadow calibration first. Three structural differences here, and one agreement:
1. **The label arrives the same night.** A timeline claim ("back in two weeks") can stay unfalsifiable for a month; tonight's minutes are in the box score within hours. Every shadow case self-labels, so the calibration Argon demanded accrues at roughly 25–40 screen-relevant cases per week in season (rotation returns plus dressed Q/Probable players) — n=150 in about five weeks, not a season.
2. **The structured arm never touches coach-speak.** The designation is league-published under reporting rules with real penalties for misreporting, and missed-games/baseline are arithmetic on box scores. Coach honesty is a text-arm problem only, and the text arm is a band classifier whose output is never trusted as a number — it is shrunk through an empirical calibration fit on realized minutes. If coaches systematically overstate readiness, the calibration absorbs the average deception; what remains measurable is whether the *ranking* of cases by the text beats structured features, which is exactly the MAE bar. If it adds nothing, the pre-registered kill fires and the layer is gone.
3. **Adversarial drift is monitored, not assumed away:** rolling 4-week band calibration error is a standing output of the shadow run; a coach or team whose language decorrelates from outcomes shows up there before it costs anything, because the shadow gates all promotion.
Agreement: Argon's shadow-first demand is adopted wholesale — Arm T runs read-only until it clears the MAE bar, and nothing in this design lets a text probability move a price before then.

---

## 5. Siblings

**MLB — returning-starter pitch limits: the strongest structured arm of the three sports.** Managers state explicit caps in text ("he'll be around 75–80 pitches") — the one sport where the messaging is numeric rather than vibes — and the structured features are harder than NBA's: IL stint length, and the last rehab outing's actual pitch count, which tracks the big-league cap closely. Realized pitch counts are banked (Statcast pitch-level data is already consumed by the MLB pipeline, so a returning start's workload is a filter, not a feed). Lines at stake: pitcher outs, strikeouts, hits/runs allowed. Text corpus is forward-only, same as NBA. Caveat: books visibly adjust pitcher-outs lines for rehab returns, so the section-3 implied-ratio test should run first (cheap: Statcast + BettingPros MLB partitions both exist). Natural window: spring 2027, folded into the February MLB harness and the Pack 4 D6 pitcher-outs audit rather than as a standalone project.

**NHL — TOI restrictions: the weakest structured anchor; defer.** There is no official league injury report — teams disclose "upper body" / "lower body" and little else — so Arm S loses the designation feature that makes the NBA version work, and even the case definition depends on beat reporting (forward-only text). Realized TOI is banked (NHL box scores, plus the TOI splits in the new SOG backfill), and returning skaters do get sheltered usage, but with no designation feed the population cannot be constructed pre-game from structured data. Goalie starts are a different, binary problem and are already owned by the saves dual-confirm gate — not this screen. NHL waits behind NBA, and behind MLB in the spring.

---

## 6. What was not run, honestly

- The official-report PDF backfill was not executed (measurement-only scope; no bucket writes). Every designation claim above rests on the repo module's documented archive verification (2026-10-16) plus the parser's presence; step 0 of any build is a one-day parse to re-confirm end to end.
- Rebounds/assists line adjustment was not tested — section 3 is points only, the market most likely to be efficient. The design grades the others separately rather than assuming they behave the same.
- The text smoke test demonstrates call mechanics on six real current cases; it is not accuracy evidence, and the restriction bands can only be exercised on genuine return cases, which the forward shadow will collect.
- Reason-text classification of absences is imperfect (UNLISTED is the largest bucket; injury counts are floors). The designation backfill replaces this proxy with the league's own statuses for the structured arm.
