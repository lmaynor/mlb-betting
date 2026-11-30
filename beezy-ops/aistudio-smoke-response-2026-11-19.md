# AI Studio smoke consult — Nov 19, 2026 (Iggy grading header)

Lane test, not a ruling. Run in Google AI Studio (aistudio.google.com), signed in as lmaynor21@gmail.com (PRO / Google AI subscription). Model selected and verified in the URL: **Gemini 4 Neon (gemini-4-neon)**, released Nov 18, 2026. Attachments registered: MISSION.md (510 tokens) + aistudio-smoke-pack-2026-11-19.md (722 tokens); prompt 1,382 tokens total; response finished in ~67s; 10,123 tokens total; no rate-limit or quota error. Chat was Temporary (Drive save off) — verbatim captured here instead. Grounding with Google Search was ON by default (note for future consults: turn it off for packet discipline).

Grading by Iggy:
- Check question: BOTH EXACT (BNK-13 ceiling ~7,200 requests/day; RES-17 cohort starts Nov 24, 2026).
- Grounding: "not in pack" used correctly and repeatedly (Window 1 registry ID, promotion criteria, scoring procedure, subscription funnel facts). Registry IDs cited correctly where the pack gave them (AUT-01, RES-17, BNK-13). RUL-20261116-mission-refined cited from MISSION.md.
- Judgment: ranking is sound against the Dec 15 cutoff (AUT-01 Dec 1 gate #1, Window 1 clock-start #2, RES-17 Dec 9 early read #3); correctly excluded NHL saves (Dec 21) and PRD-04's second read (Dec 16) as past the cutoff; honestly declined to rank subscriptions without funnel facts.
- Model list intel: AI Studio also offers Gemini 4 Hydrogen (Nov 12) and Gemini 4 Argon in chat; Carbon/Genie 4/Antigravity Agent Preview are Paid-tier. Hydrogen exists here even though `agy models` still lists no Hydrogen id.
- Verdict: lane WORKS. "Almost unlimited" (the X post's claim) remains unverified at scale — one 10k-token consult proves only that no limit was hit once.

## Verbatim response (Gemini 4 Neon, AI Studio, Nov 19, 2026)

To meet the self-funding hurdle (RUL-20261116-mission-refined)—combined net profit of at least $500/month sustained for two consecutive months by Feb 14, 2027—live profit or revenue sources need to be active by mid-December 2026.

Top 3 Moves Before Dec 15, 2026

1. Score and decide promotion for AUT-01

Registry ID: AUT-01

Why it ranks #1: AUT-01 is already running (Nov 16–30, 2026) and is scored on Dec 1, 2026—the earliest full validation gate of any betting test in the pack. A Dec 1 score gives the longest runway before Dec 15 to promote a validated edge into live betting (specific market/strategy details and promotion thresholds: not in pack).

First concrete step: Keep the Nov 16–30 shadow test running cleanly through completion and score the results on Dec 1, 2026 to make a promote/kill decision (exact scoring procedure: not in pack).

2. Unblock Window 1 (Kalshi production measurement)

Registry ID: not in pack (downstream of AUT-12, which runs on simulated demo prices and proves execution mechanics only)

Why it ranks #2: Automated prediction-market execution is the lead pillar of the mission, and automated Kalshi betting is one of the three profit legs counted toward the hurdle (RUL-20261116-mission-refined). All Window 1 code is merged and the read-only recorder is verified ready; the sole blocker is owner action. Although Window 1 places no orders and only watches the real quote stream, starting the 14-day measurement clock immediately (Nov 19) finishes measurement on Dec 3, 2026—leaving time before Dec 15 to validate real Kalshi pricing and move toward live execution (post-Window 1 promotion steps: not in pack). Every day of delay pushes completion closer to or past Dec 15.

First concrete step: Luc creates the read-only Kalshi production API keys so the verified recorder can start the 14-day measurement clock immediately.

3. Run and judge the early read on RES-17

Registry ID: RES-17

Why it ranks #3: RES-17 is already deployed as a shadow test of BetMGM unders (NBA assists, NHL assists/points), directly feeding the recreational-book leg of the hurdle ("Luc's logged recreational book bets"). Its first cohort starts Nov 24, 2026, with an early read judged on Dec 9, 2026—giving an actionable validation gate before Dec 15 (ahead of RES-11 on Dec 13, PRD-04's second read on Dec 16, and the NHL saves promotion decision on Dec 21).

First concrete step: Confirm the first cohort starts cleanly on Nov 24, 2026, and evaluate the early read on Dec 9, 2026 for promotion (specific promotion criteria: not in pack).

Notes on Other Items in the Pack

Paid subscriptions (19/39 per month; registry ID: not in pack): Subscriptions count directly toward the $500/month hurdle and are the only item that could produce cash revenue immediately without waiting for a shadow-test sample, with revenue currently at $0 and no paid subscribers yet. However, waitlist size, funnel status, and concrete conversion/launch tasks are not in pack, so an actionable move cannot be ranked above the dated gates above.

RES-11 and PRD-04: RES-11 is judged Dec 13, 2026 (only two days before Dec 15; strategy details not in pack). PRD-04 has a Nov 24 read, but its second read is Dec 16, 2026, after the cutoff (scope of the model change: not in pack).

NHL saves (registry ID: not in pack): Already the one proven edge so far, but its promotion decision is due Dec 21, 2026 at n=400 (after Dec 15).

AUT-12, BNK-13, and ProphetX (registry ID: not in pack): AUT-12 uses simulated demo prices and fired 0 quotes on 554 requests due to freshness gates; BNK-13 is a slow odds-library backfill whose priority tiers land in ~10–14 days rather than a direct edge/revenue gate; ProphetX needs Luc at his machine to load saved keys into the runtime, but whether a validated strategy is ready to run on ProphetX is not in pack.

Check Question

Backfill (BNK-13) daily request ceiling: about 7,200 requests/day.

RES-17 cohort start date: Nov 24, 2026.
