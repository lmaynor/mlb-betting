# Selective Cron Resume, Dec 30, 2026

Luc's decision (Dec 30, 2026, 11:14 AM CT, card tap): "Resume only the dated-gate captures and the three daily retros." Everything else stays paused. Executed the same morning.

## Method

Enumerated all schedules with cron.list (include_disabled): 104 non-system jobs, of which 97 were disabled (the Dec 27 pause batch was 61 of them; the rest were already disabled earlier). Each disabled job was classified by one test for Class A: its collected data feeds a named gate, read, or decision with a date still in the future, and its collection window is open now. Candidate bodies were read with cron.view before classifying; titles alone were not trusted (two lapsed windows were caught this way, below). Class B is exactly the three beezy retros. Resumed jobs were enabled with cron.update (enabled only; no body, schedule, or instruction edits) and each verified enabled with cron.status afterward.

## Resumed: Class A, dated-gate captures (7)

| Job | Gate / decision it feeds | Date |
|---|---|---|
| cbb-maker-fade-capture-daily | MAK-07 CBB maker-fade read: at least 100 filled candidate events and the 95% CI on mean Net_120 entirely above zero. Capture self-disables Jan 4, 2027; interim count Dec 31, 2026. | Window closes Jan 4, 2027 |
| cbb-underdogs-confirm-daily | CBB moderate-underdogs decision (preregistration CBB-UNDERDOGS-CONFIRM-PREREG-2026-12-19); counts check Feb 15, 2027. | Decision Apr 15, 2027 |
| cbb-bestbook-closes-daily | Permanent CBB closes bank feeding grading and the executable-line benchmark for the CBB lanes. Daily extraction; a missed day is a hole in the bank. | Rolling, feeds the Apr 15, 2027 read and CBB grading |
| nhl14-confirmation-poller-15m | NHL-14 decision (frozen Dec 28 bars); collection window Dec 23, 2026 to Feb 7, 2027; check Jan 10, 2027. Self-gating: polls only on NHL game days inside the pre-game window. | Decision Feb 8, 2027 |
| rebounds-shadow-arms-daily | NBA rebounds widened arms (OPS-202) forward shadow; arms window is slates through Jan 11, 2027, graded by the Jan 12 run. Catch-up mode backfills unprocessed slates from Dec 12. | Window ends Jan 11, 2027 slates |
| nhl-sog-refinement-shadow-daily | MOD-35 SOG refinement decisions under the Dec 28 bars; Jan 18, 2027 look is futility-only. The job self-reports its binding constraint (masters end 2026-11-14, BettingPros library ends 2026-11-26) and banks nothing when no complete slate exists. | Decisions Feb 28, 2027 |
| settlement-capture-nightly | OPS-59 settlement outcomes: the settled-input bank for the Jan 20, 2027 OPS-223/225/226 reads and all lane grading. Unresolved rows retry only inside a 7-day window, so every paused day permanently loses the oldest slates. | Jan 20, 2027 reads |

One immediate manual run was queued for cbb-maker-fade-capture-daily (run 0a8ffa26, Dec 30, 11:15 AM CT) because its daily 10:30 AM launch had already passed when the job was re-enabled, and its window is the shortest one left. All other resumed jobs fire on their normal cadence today or tomorrow morning.

## Resumed: Class B, the three daily retros (3)

| Job | Cadence |
|---|---|
| beezy-retro-morning | Daily about 7:50 AM CT |
| beezy-retro-midday | Daily about 1:15 PM CT |
| beezy-retro-evening | Daily 7:00 PM CT |

## Borderline: plausibly Class A, NOT resumed (with reasons)

- **mak07-cbb-live-capture-nightly**: the other MAK-07 capture, but its own body ends the measurement phase at 10 banked slates or Dec 22, 2026, whichever came first. The cutoff has passed; the window has lapsed. The live MAK-07 capture is the Kalshi depth job resumed above.
- **kalshi-staleness-paper-grader**: the Lane 1B paper desk grader. The lane's Dec 26 freeze-replay read was ruled invalid (0 episodes captured) and the lane awaits its capture-repair read and the final re-read on Jan 5, 2027. Lane state unresolved; not resumed.
- **rebounds-shadow-daily**: the STACK+E control run. Its own body ends the run on Dec 12, 2026 with the decision read on Dec 13; the window has lapsed and STACK+E is a retire candidate. The still-open rebounds window is the widened arms job, resumed above.
- **nhl-goals-shadow-daily**: its qualification clock pointed at the Dec 15, 2026 read (RUL-20261201), which has passed. No future dated gate is named in the job.
- **sog-book-card-daily**: a daily serving card for Luc's manual $5 pilot, not a dated-gate capture. The pilot's loss-cap state governs it, not this resume.
- **goalie-logger-1230**: banks goalie confirmations for the paused book card and an undated forward goalie study; the goalie variant was ruled defective. NHL-14's own confirmation poller is resumed separately.
- **nfl-wind-forward-capture**: RES-40 forward forecast capture; its regular-season window runs to Jan 5, 2027, but no dated decision for the study is named in the job or the registry context checked. Forecast snapshots cannot be recovered later, so this is the one borderline job worth a second look if the wind study gets a dated read.
- **first-basket-model-nightly** and **first-basket-model-weekly-train**: DEC-09 First Basket banking. The lane's next step is the owed Neon consult on grading treatment, then Luc's decision; no dated gate.
- **nba-masters-sync-daily** and **nhl-masters-sync-daily**: input syncs, not captures, so outside the two named classes. Flagged as dependencies: the resumed SOG refinement job names stale masters as its binding constraint and will bank nothing until masters advance. If Luc wants the Feb 28 SOG decisions fed, these syncs are the unblock and need their own word.
- **novig-ladder-watchdog**: MAK-01's Jan 1, 2027 gate is a read, not a capture; its inputs were already reported ready and the gate verdict was shown invariant under the Dec 29 FVS correction. Not resumed, per the read-versus-capture rule.
- **prophetx-paper-clock-daily**: MAK-04 ProphetX is parked (Dec 22, feed staleness). Parked lane; not resumed.
- **espn-access-probe**: an access health probe, not a dated-gate capture. The ESPN gate's reliability problem is a named open item, but this probe's resumption was not in either named class.

Two captures named in the planning context have no matching job in the list at all: the NBA overreaction confirmation (window to Jan 21, 2027) and the SGPLab W-C1 witness (review Jan 19, 2027). No disabled job carries either purpose, so there was nothing to resume for them; if they were meant to run as crons, they were never created or were deleted.

## Health flags on resumed jobs (pre-pause history, from cron.status)

- cbb-underdogs-confirm-daily: 6 consecutive failures before the pause; last success Dec 21, 2026. Its Dec 31, 6:40 AM run is the first live test.
- cbb-bestbook-closes-daily: its last pre-pause run (Dec 27) failed. First live test Dec 31, 6:10 AM.
- All other resumed jobs last ran successfully on Dec 27 before the pause.

Known gap: the closes extractor banks only yesterday's date per run, so the Dec 27 to 29 closes missed during the pause are not recovered by resuming; settlement capture's 7-day retry does cover the paused days for settlements.

## Left paused

87 non-system jobs remain disabled, including all live-service runner health checks and guards (which run through the Ops health checks side chat and the s2-event-watch hook, not these crons), the tweet drafter, all shadow schedulers outside the classes above, the iMessage agent health check (the reply pump stays deleted), and every household, travel, and watch job. Nothing else was changed.
