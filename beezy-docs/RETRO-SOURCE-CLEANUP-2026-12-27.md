# Retro source cleanup: replacement text for the three-times-daily retrospective job bodies

Dec 27, 2026. Text only. No job body, cron, or WRONG-LIST.md line was edited. The job bodies live on the VM (`~/workspace/goals/beezy-three-times-daily-retrospective/crons/`) and are edited through the cron tools, never the files; the jobs are paused at Luc's order, so these edits land before any resume.
Sources: beezy-docs/retro/WRONG-LIST.md, beezy-docs/OPS-226-S2-PREREG-2026-12-25.md, beezy-docs/WORKSTREAMS.md (MAK-01 row), beezy-docs/S2-NO-QUOTE-TRACE-2026-12-27.md, beezy-docs/TWEET-DRAFTER-SELFCHECK-FIX-2026-12-27.md.

## 1. Plain language first

The retro keeps re-raising three things that are settled or stale. Here is what I could verify and what I could not.

1. **The MAK-01 figures are stale twice over, not once.** The retro cites 303 settled / +$115.49. That figure was already superseded on Dec 18 (midday) by 313 settled / +$164.33, and that was superseded on Dec 19 by **375 settled of 383 filled (188W / 187L), +$187.47 paper**. Verified in the MAK-01 row of WORKSTREAMS.md (repair re-run banked 2026-12-19T04:24:55Z). Block A below.
2. **The S2 bound-basis question is decided and implemented.** Luc, Dec 26, 19:04 CT: "Adopt the venue-derived count as the bound basis." It is Amendment 1 of the OPS-226 preregistration (code commit f449d947) and the gate audit proved it by trace and replay. The retro still lists "venue-derived count vs $25 planning bound" as the binding blocker awaiting Neon (WRONG-LIST lines 7, 16, 27). It is not. Separately, the Dec 27 no-quote trace found a different reason S2 has never quoted (the 250 ms send-boundary freshness guard). Block B below.
3. **The tweet-volume decision is NOT on git. Needs your confirmation.** The item and the shopping list say Luc decided on Dec 27 to queue main-line tweet drafts only, with rungs held. I searched every document on this branch for it and found nothing. The latest documents (the self-check fix report, and the 19:00 CT evening retro) both call draft volume "Luc's product call" and still open. The decision may have been made in chat after those. Block C is written from the item text and is labeled UNVERIFIED FROM GIT. Do not paste it until you confirm the wording and the time of the decision.

**Decision for Luc:** confirm Block C's wording and time. Everything else is ready to paste.

## 2. Block A: MAK-01 figures (replace every citation of 303 / +$115.49, 313 / +$164.33 or 68 / +$25.32 as a current figure)

Goes into: the money-state or MAK-01 section of each retro job body that reports Novig paper results. If a job body reports the Novig count at all, it should read this and nothing older.

```
MAK-01 Novig paper cohort (archived pre-integrity cohort): 383 fills, 375 settled
(188W / 187L), net realized +$187.47 PAPER. 8 unreconciled (7 NBA DNP, 1 NHL
DNP-class). Bank-verified by the repair re-run banked 2026-12-19T04:24:55Z. This
supersedes 303 settled / +$115.49 (Dec 18 morning) and 313 settled / +$164.33
(Dec 18 midday); do not cite those or the earlier 68 / +$25.32 as current. This is
paper only; nothing is live. The archived cohort is excluded from the restarted
Lane 3 clock; the Jan 1, 2027 MAK-01 gate reads the paper cohort plus the restarted
Lane 3 clock (Astra ruling MAK-03-NOVIG-ASTRA-2026-12-24): a mandatory
measurement, conditional decisions, no automatic promotion. For the restarted
clock's own counts, read lane3_clock.json at run time; do not copy a number from
this text.
```

What I checked: the 375, 383, 188W/187L, +$187.47, 8 unreconciled and the banked timestamp against the MAK-01 row of WORKSTREAMS.md; the Dec 18 supersession chain against WRONG-LIST.md lines 270, 271, 528, 529. What I did not check: the underlying ledger or lane3_clock.json (VM only), and I did not find a per-rung (1c / 2c / 3c) split for the 375 in the row text I read; the last recorded split (112 / 146 / 55 against the 160 bar) is for the 313 figure and should not be reused. Registry says only that the archived 2c rung necessarily cleared 160 (162 to 170 possible).

Where the old figures legitimately remain: WRONG-LIST.md lines 270, 271, 528, 529 are dated history entries already marked SUPERSEDED. They do not need editing. The fix is in the job bodies.

## 3. Block B: the S2 bound basis (replace the "binding blocker awaiting Neon" wording)

Goes into: the OPS-226 (S2) status section of each retro job body, wherever it says the venue-derived count versus the $25 planning bound is the binding blocker, or that its Neon pack is queued. It also stops the retro asking Luc again.

```
OPS-226 (S2) bound basis: DECIDED and implemented. Luc, Dec 26 2026, 19:04 CT:
"Adopt the venue-derived count as the bound basis." Recorded as Amendment 1 to the
OPS-226 preregistration (planning count C_plan = trunc2(T / (p + fee_term)), fee_term
= max(0.07*p*(1-p), $0.01); the $25 per-quote cap and every other frozen term
unchanged). Code: commit f449d947. Proven by trace and replay in the Dec 26 gate-
integrity audit; no live decision had yet reached the cap gate at that audit, so it
is not live-exercised. Do not list this as an open question or as the binding
blocker, and do not ask Luc about it again. No Neon ruling is owed on it. If a Neon
pack for it is still sitting in the queue, it is moot; withdrawing it is Luc's call.

S2's zero quotes (0 quotes, 0 executions, $0 moved) are a separate matter. Per
S2-NO-QUOTE-TRACE-2026-12-27.md (reported, not re-verified by the retro): S2 decided
to quote 15 times and all 15 died at the runner's send-boundary freshness guard (250 ms
snapshot-to-transmission bound, a code constant inherited from the frozen control
config, not a term Luc froze), because the runner's own decision-to-send path takes
289 ms to 2.2 s. Whether and how to change that bound is a decision on the table for
Luc; report it as such until a decision is recorded.
```

What I checked: the Dec 26 19:04 CT decision, the formula and the cap-unchanged statement against OPS-226-S2-PREREG-2026-12-25.md (Amendment 1); the gate-audit statement "proven by trace and replay, not yet exercised by a live decision reaching the cap gate" against S2-GATE-INTEGRITY-AUDIT-2026-12-26.md; the 15-decisions and 250 ms finding against the first paragraph of S2-NO-QUOTE-TRACE-2026-12-27.md; the commit id against the git log of the live code branch (f449d947 is "OPS-226 Amendment 1: venue-derived count as the per-quote bound basis"). What I did not check: whether the trace's finding has since been acted on, whether any Neon pack for the bound is actually queued (the only two packs in beezy-docs/retro/neon-queue on this branch are exact-strike and first-basket), or the trace's numbers.

## 4. Block C: tweet drafts, main-line only with rungs held (UNVERIFIED FROM GIT; confirm before pasting)

Goes into: the OPS-37 (tweet drafter) section of each retro job body, where it says draft volume is "Luc's product call" or still open (WRONG-LIST.md lines 13 and 19 carry that wording).

```
OPS-37 tweet drafts, queue policy: DECIDED by Luc, Dec 27 2026 [time: Luc to
confirm]: queue main-line drafts only; rung (alt-line) drafts are built but HELD, not
queued to #tweet-queue. This closes the draft-volume question (about 80 a day at the
dry-run rate: 54 main-line plus 28 rung in the Dec 27 dry pass). Do not list volume
as open and do not ask Luc about it again. The two Dec 27 defect fixes stand: the
self-check token fix (49 of 49 captured failures pass post-fix) and the Discord
webhook User-Agent fix (a declared Beezy User-Agent; the default Python one was
rejected with HTTP 403, Cloudflare 1010).
```

What I verified: the dry-pass volumes (54 main-line, 28 rung), the 49 of 49, and the 403 / error 1010 diagnosis, against TWEET-DRAFTER-SELFCHECK-FIX-2026-12-27.md and DISCORD-DIAGNOSIS-2026-12-27.md. What I could not verify: the decision itself, its time, and its wording ("rungs held" versus "rungs dropped"). The documents on this branch say volume is open. If the decision was in chat after the 19:00 CT retro, it needs to be recorded in the registry (OPS-37 row) so the retro reads it from a file instead of a job body; I have not edited that row.

## 5. Where to apply, and what not to do

- Apply Blocks A, B, C in the VM job bodies through the cron tools. One job body per cron (morning, midday, evening); the same three blocks in each that mentions the topic.
- After applying, the retro's WRONG-LIST entries for these three topics can be closed on the next run (the S2 bound question at lines 7, 16, 27 and 39; the OPS-37 volume question at lines 13 and 19). I did not close them: they are the retro's own ledger.
- Do not copy any figure into a job body except from a block above; for live counts (decisions, RFQs seen, disk, Lane 3 clock) the job should read them at run time.
