# Fill test root cause: why zero acceptances (Nov 27, 2026)

## The root cause, plainly

The quoter wedged itself in its first hour and then could not legally quote for the rest of the day. Of the 17 quotes it landed, 15 were never released from its own exposure book: their requesters' RFQs died, the venue cancelled and purged the quotes, and every release path we built either never fired or fails closed forever on a dead quote. The book sat at $99.96 committed against the $100 aggregate cap from about 17:38Z onward, so for roughly 4.2 of the 5.2 live hours the quoter evaluated 25,000 more RFQs and was barred by its own bookkeeping from quoting any of them. Underneath the wedge sit two structural problems that would have kept acceptances near zero even in the first hour: our 60-second quote TTL covers only about 28% of the venue's executions (the median execution happens 131 seconds after the RFQ is created), and our caps confine us to the smallest-ticket slice of the flow (landed tickets were $1.25 to $5; the median venue execution is 222 contracts at a NO price of 99c or higher).

Nothing about the venue, our prices' fairness, or requester demand is the primary explanation. The settlement grading said the prices were right. The machine stopped quoting.

## 1. Today's decomposition, stage by stage (host decision log, 17:23Z session start to 22:31Z)

30,530 evaluations total.

Died in the pricer: 28,061 (91.9%).

- REJ_COMBO_LEG_LIVE 11,801 (38.7% of all evals): a leg's game already in play (ESPN gate).
- REJ_COMBO_LEG_UNCOVERED 6,427 (21.1%): legs our pricer cannot cover.
- REJ_COMBO_LEG_COUNT 3,894 (12.8%): over the unpriced-leg cap.
- REJ_COMBO_LEG_UNVALIDATED 2,934 (9.6%).
- REJ_COMBO_NOT_LONGSHOT 1,072; REJ_SGP_SAME_PLAYER 755; REJ_RFQ_STALE_QUEUE 603; REJ_SINGLE_LEG_OFF 317; REJ_COMBO_LEG_MISSING_BOOK 140; REJ_SGP_COLLINEAR 114; FLAG_UNREADABLE 4.

Reached the fire gate: 2,469 (8.1%).

- NOT_DENOMINATOR 1,117.
- Denominator fires: 1,352, split Tier A 659 / Tier B 693.
- PER_QUOTE_CAP 1,006 (median collateral needed $150.84).
- AGGREGATE_CAP 305.
- GATE_UNKNOWN_GAME 12; NON_SPORTS 4.
- Attempts: 25. Of those, 8 died at submit with venue 409 rfq_closed (the RFQ was already gone 2.5 to 7.8 seconds after creation). Landed: 17 (Tier A 8, Tier B 9; collateral $0.65 to $23.14; NO prices 63c to 90c; requester tickets $1.25 to $5).
- Accepted: 0. The string "accept" appears nowhere in 30,560 log records; the 3-second confirm path has never been exercised in production.

The time dimension is the tell. All 17 quotes landed in the first 59 minutes. Committed exposure by 15-minute bucket: max committed_after hits 99.82 in the first bucket and sits at 99.96 for every bucket from 17:53Z to the end of the log. Landed collateral sums to $114.63; the only two releases all day were the two TTL cancels ($9.75 and $4.92); $114.63 minus $14.67 is exactly the pinned $99.96.

## 2. The wedge mechanism, proven end to end

- The host ledger (fill_test_ledger.sqlite, pulled today) shows the 17 quotes' final states: 15 still "open", 2 "cancelled". No quote ever transitioned to "expired".
- A read-only venue check with the production client today: GET /communications/quotes with user_filter=self returns 0 open quotes. A by-id read of a stuck quote (9406cb25) returns HTTP 404 not_found. The venue holds nothing of ours; Kalshi purged the dead quotes, the same purge behavior found this morning for closed quotes generally.
- Release path 1, rfq_deleted: FillTestQuoter.on_rfq_deleted releases exposure only when RFQMaker.on_rfq_deleted returns "EXPIRED", which requires the ledger quote to be "open" at that moment and sets it "expired". Ledger states prove this branch never ran for any of the 15. Either the rfq_deleted websocket events for our quoted RFQs never arrived, or they arrived before the quote landed and were ignored. (REJ_RFQ_DELETED fired 0 times all day, so deletion receipts were not reaching the evaluation path either.)
- Release path 2, the TTL sweep: cancel_expired_quotes (rfq_fill_test.py, line 1940) iterates ledger quotes in state "open", calls client.delete_quote, and releases the hold ONLY on venue success; any exception is swallowed per quote (continue) with no decision-log record. A DELETE against a purged quote returns 404, raises KalshiAPIError, and is swallowed. The sweep therefore retries the same 15 dead quotes every 60 seconds, fails silently every time, and keeps their $99.96 of collateral committed forever. The two quotes that did cancel (17:25Z, 17:35Z) were the ones whose RFQs were still alive at the venue when the DELETE landed.
- The design intent was fail-closed (never release a hold on an unconfirmed cancel). The hole: a venue 404 not_found IS a confirmation, of the strongest kind, that the quote does not exist. The code treats it as no information.
- Why Nov 26 looked different: the old runner restarted repeatedly (8 sessions). The exposure book is in-memory per session, so every restart silently cleared the wedge. Nov 26's 3 landed quotes across a day of restarts are consistent with the same leak being reset over and over. (Consistent-with, not independently proven for Nov 26.)

## 3. Verdicts per hypothesis

### H1 Phantom flow: partly true, not the root cause

From the tape's healthy segment (Nov 27, 14:00 to 14:13Z, pre-restart recorder): 906 followups, 62 with executions, a venue-wide conversion of about 6.8% of RFQs. In the sparser evening segment the followup conversion was 12.3% (140 of 1,138). The $10.00-exact preview class is 38% of classified flow (345 of 909) and 46.2% of cash-denominated RFQs in our own log are exactly $10.00, but the preview class still executes 6.0% of the time (20 of 335 joined). So the flow is mostly non-executing, but a real executing minority of roughly 1 in 10 RFQs exists. Phantom flow caps our expectation; it does not explain zero.

### H2 Wrong slice: confirmed, major contributor

- Landed quotes: requester tickets $1.25 to $5, collateral $0.65 to $23.14, 1 to 26 contracts. Venue executions in the same day's tape: median 222 contracts, p90 about 2,272.
- 75.3% of executed trades print at NO 99c or higher; 85% at 90c or higher. Our 17 landed quotes were priced 63c to 90c NO, almost entirely below the band where executions actually happen. The executing population is extreme-longshot combos (YES fair around 1c), leg-heavy (of 53 joined executions, the modal leg counts were 10 and 8), where our unpriced-leg cap and longshot definition only partly reach.
- Our own admitted population is mostly too big for our caps (see H6) while the population we can afford is the least serious tail. We are standing in front of the small, cheap, low-intent sliver at both ends.

### H3 TTL kill: confirmed, major contributor

Tape, 53 executions joined to their RFQ creation times: time-to-trade p10 27.8s, median 130.9s, p90 618.5s, max 1,372s. Only 28.3% of executions occur within 60 seconds of RFQ creation; only 3.8% within 10 seconds. Our quotes land at RFQ age 1 to 8 seconds and self-cancel at 60 seconds, so we are present for barely the first quarter of the execution window even when everything else works. Retail acceptance on Kalshi is not the synchronous snap the 60s TTL assumed; requesters come back minutes later.

### H4 Competition: not observable

Kalshi RFQ quotes are private to the requester. Neither the tape nor the API exposes other makers' quotes on an RFQ, so there is no direct evidence that we were outpriced, and none that we were alone. Indirect evidence only: executions happen (so someone is being accepted), at prices concentrated at NO 99c and above. Any claim about our price rank would be invention; the memo does not make one. (The post-restart tape is also too sparse to link our own 17 RFQs to later executions: none of the 17 RFQ ids appears anywhere in the 15:00 to 23:59Z tape, which captured only about 4% of the flow our quoter saw. Whether any of our 17 RFQs later executed with another quoter is unknowable from the tape.)

### H5 Latency: minor

Submit age (RFQ creation to our POST) across the 25 attempts: p50 4.0s, p90 7.8s; queue wait p50 2.2s. The 8 rfq_closed submit failures (32% of attempts, at ages 2.5 to 7.8s) reflect RFQ churn, chiefly preview RFQs being replaced as users edit parlays, more than our speed; even a zero-latency quoter loses those. Latency is not the binding constraint next to a 131-second median execution time and a wedged book. Deprioritize.

### H6 Sizing wall: confirmed, in a new form

SIZE_UNKNOWN is gone: caps mode sizes cash-denominated RFQs (76% of all evals are cash-only; 2,290 of the 2,469 fire-stage records). The wall moved to the caps themselves. Fire-stage collateral: median $53.95 overall, p90 $518. Tier A fires: median $117.81 needed, only 32.8% fit the $40 cap. Tier B fires: median $56.44, only 18.3% fit the $10 cap. PER_QUOTE_CAP killed 1,006 fires (41% of the fire stage) and AGGREGATE_CAP 305, the latter being the wedge's direct fingerprint after the first hour.

## 4. The expected-value sanity check

Even with no wedge and a long TTL, today's first hour suggests the base rate is unforgiving: 17 rested quotes against a class conversion of roughly 7 to 12% over an RFQ's whole life, with only about 28% of executions inside a 60-second presence, gives an expectation of roughly half an acceptance for that hour. Zero acceptances in the first hour is unremarkable luck. Zero quotes for the following 4.2 hours is the bug. Both things are true, and the fix list addresses them in that order: first make the quoter able to quote all day, then widen the presence window and the slice, then re-measure acceptance on a full Sunday slate before concluding anything about demand for our prices.

## 5. Fix list, ranked by expected effect

1. CODE: release dead quotes on venue truth. In FillTestQuoter.cancel_expired_quotes (mlb/execution/kalshi/rfq_fill_test.py), treat a DELETE failure with the venue's not_found code as venue-confirmed-gone: set the ledger state to expired, release the exposure, and write a decision record. Add the same not-found handling anywhere delete_quote is called for cleanup. Also log every delete failure to the decision log (today it is invisible). Risk: a transient or misclassified 404 releasing a genuinely live quote would free collateral that is actually committed, letting the book overspend the aggregate cap by that quote's collateral. Bounded by matching only the venue's not_found error code, and by fix 2's reconcile confirming absence at the venue before release for any quote not already past TTL.
2. CODE: venue reconciliation sweep for open quotes. On the runner's existing 60-second sweep cadence, list our open quotes at the venue (get_quotes with user_filter=self, the read proven live today) and release any ledger-open quote absent from the venue list on two consecutive checks (the reconcile_min_checks pattern already exists for ambiguous submits). This makes the book self-healing against every leak path of this class, not just the TTL one, including the rfq_deleted race where a deletion lands during our POST. Risk: the venue list read is eventually consistent; the two-check rule and a minimum quote age (for example 120 seconds) before reconcile-release bound the false-release risk to quotes the venue has twice said do not exist.
3. CONFIG: raise the quote TTL from 60 seconds to 300 seconds (FillTestConfig.quote_ttl_sec; the runner takes the config default). Coverage of the execution window rises from about 28% to roughly two-thirds (median execution 131s). Risk: a resting quote can go stale for up to 5 minutes, including a leg starting while the quote rests. Bounded by size (our tickets are small) and, if wanted, by a CODE add-on: the sweep cancels open quotes whose legs have gone live per the ESPN gate. Recommend shipping the TTL raise together with fixes 1 and 2 so a longer-lived book cannot wedge harder.
4. POLICY (Luc's call): caps versus the actual flow. The median Tier A fire needs $118 of collateral against a $40 cap; the median venue execution is about $220. Any cap set Luc chooses will still exclude most of the flow; the question is how much of the tail to buy. Options with numbers: Tier A cap $40 admits 33% of Tier A fires; $125 admits about half; the aggregate cap must rise in step or the per-quote raise is cosmetic (at $100 aggregate, three $40 quotes wedge the book even when every release path works). This is a bankroll decision, not an engineering one.
5. POLICY (Luc's call): the $10.00-exact preview exclusion. The class is 38% of flow and executes 6.0% of the time, the highest-volume executing class we currently refuse by construction. The exclusion exists for denominator discipline in the evidence program; quoting it live is a separate question from grading it. If Luc wants maximum fill probability, this class is the largest single pool. Risk: it is also the most abandon-heavy class, so most quotes rest and die; with fixes 1 to 3 that costs nothing but sweep traffic.
6. CODE (pricer coverage, slower burn): UNCOVERED plus UNVALIDATED plus LEG_COUNT rejections are 43.5% of all evaluations. The executed population skews to 8 to 10 legs, which our unpriced-leg cap (a ratified filter parameter, so raising it is POLICY) mostly refuses. Coverage work on uncovered leg families is ordinary pricer engineering and raises the admitted pool without touching risk parameters.

Explicitly not recommended: latency work (H5 is minor), and any conclusion that requesters do not want our prices. That question is still unmeasured; it becomes measurable only after fixes 1 to 3 run a full slate.

## 6. Evidence and limits

- Host decision log: /var/log/kalshi-quoter/fill_test_decisions.jsonl on kalshi-quoter-1, 30,560 records, pulled in full today.
- Host ledger: /var/lib/kalshi-quoter/fill_test_ledger.sqlite, pulled today; 17 quote rows, states as reported.
- Venue reads today (read-only, production client): open quotes 0; stuck quote by-id read 404 not_found.
- Tape: gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production/2026-11-27/ — healthy segment sampled 14:00 to 14:13Z (50 chunks, 909 RFQ records, 906 followups); post-restart segment sampled in full 15:00 to 23:59Z (131 chunks) and used only for conversion share and the (negative) search for our own RFQ ids. Scratch copies in ~/workspace/fillrc-scratch/.
- Code: ~/workspace/mlb-betting-combined (feat/mak-02-combined-deploy, ce51c7d), mlb/execution/kalshi/rfq_fill_test.py and rfq_maker.py, scripts/kalshi_rfq_fill_test.py.
- The Nov 26 comparison rests on the prior funnel memo and session history; Nov 26's exposure book state was not re-pulled for this memo.
