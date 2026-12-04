# RFQ recorder 24-hour clean-banking clock — verdict (2026-11-26 run)

**Verdict: FAIL.**

Window judged: 2026-11-26T03:58:51.643Z to 2026-11-27T03:58:51Z, from banked tape only
(gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production/2026-11-26 and 2026-11-27).
Analysis scripts and outputs: this folder (analyze2.py, analysis2.txt).

## What broke

Segment 1 (run header 2026-11-26T03:58:51.643Z, git 7a00c81) has two banking silences
longer than the spec's 60-second break limit, neither of them the directed deploy gap:

1. **257.3 seconds** — last banked record 2026-11-26T08:26:26Z (chunk 00987), next at
   08:30:43Z (chunk 00988). 2:26–2:30 AM CT.
2. **1,229.1 seconds (20 min 29 s)** — last banked record 2026-11-26T08:55:10Z
   (chunk 01079), next at 09:15:39Z (chunk 01080). 2:55–3:15 AM CT.

Why these count as breaks under RUL-20261125 Half 1 Step 5:
- No chunk is missing in sequence (Segment 1 runs 00001–02216 complete), so this is not
  lost uploads; the recorder simply banked nothing in those windows.
- The first chunk after each gap contains only RFQs created after the gap ended
  (e.g. chunk 01080's RFQs were created 09:15:38Z onward). Nothing created during the
  gaps was banked later — the data in those windows is absent, not delayed.
- The exchange was active: RFQ flow is continuous right up to each gap and resumes the
  second banking resumes. There is no `exchange_inactive` or maintenance record anywhere
  in the tape, so the scheduled-maintenance exemption does not apply.

## What was clean

- **Exactly two run headers**, matching the directed deploy exactly: Segment 1 header
  2026-11-26T03:58:51.643Z (git 7a00c81) and Segment 2 header 2026-11-26T14:50:52.230Z
  (git dc41919). No third header, no unplanned restart.
- **Directed deploy gap**: Segment 1 closes 14:15:43Z, Segment 2 opens 14:50:52Z —
  35 min 9 s, the known MAK-02 deploy break (PR #388). Reported as known, not counted.
- **Sequence continuity**: Segment 1 chunks 00001–02216, no missing numbers. Segment 2
  chunks 00001–02931 within the window (continuing past it), no missing numbers.
- **Segment 2 internal cleanliness**: zero gaps over 60 seconds in its entire window
  portion (14:50:52Z Nov 26 → 03:58:51Z Nov 27). No NaN/Infinity values, no auth-failure
  markers, no schema parse errors (0 parse errors across all 191,268 window records) in
  either segment.
- Minor anomaly, not a break: on 2026-11-27, 220 duplicate chunk copies (seq 02557–02776)
  were also banked under 11 nested prefixes named after later chunks. Top-level sequence
  is unaffected and complete; the duplicates change no totals below (counted once, from
  the top-level chunks).

## Totals for the 24 hours (banked records with ts in window)

- Chunks: 5,147 (Segment 1: 2,216; Segment 2: 2,931)
- Records: 191,268 total — run 2, rfq 95,667, followup 95,599. No heartbeat kind exists
  in this tape; chunks bank roughly every 15 seconds and are the activity evidence.

Denominator reconciliation (observed = in-denominator + not-in-denominator):

- Segment 1: 39,633 RFQs = 24,439 in + 15,194 out. Out: preview_10 14,140;
  excluded series only 1,054 (KXNCAAFGAME 1,031, KXNBA1Q 22, both 1); spam-flagged 0
  (creator_flagged false on all 39,633).
- Segment 2: 56,034 RFQs = 36,840 in + 19,194 out. By primary_class: DENOMINATOR 36,840,
  EX_PREVIEW_10 16,264, EX_EXCLUDED_SERIES 2,930 (sums exactly to the out count).
  By raw flags: preview_10 flag set on 17,281 (1,017 of those were classed excluded-series
  first, which is why the class count is lower); spam-flagged 0 (creator_flagged false on
  all 56,034; no SPAM flag name appears).
- Segment 2 new fields confirmed: `primary_class` and `leg_quotes` present on all 56,034
  RFQ records in the window. Dispositions: ADMITTED_FIRE 2,905, FIRE_BOUNDED_OVER_CAP
  1,276, DENOM_NOT_FIRED 32,659, EX_PREVIEW_10 16,264, EX_EXCLUDED_SERIES 2,930.

## Settlement capture

Not verifiable from the banked tape: the tape's followup records carry only
rfq_id / market_ticker / trades, and no settlement fields or settlement records are
banked anywhere in the production tape for this window. Followups attached for 95,599 of
95,667 RFQs (the 68 unattached are window-edge records). Count matched: 0 verifiable,
mismatches found: 0 — this is an evidence absence, not a pass.

## Consequence

Per the spec, a break resets the 24-hour clock to zero. Segment 2 has banked cleanly
from 14:50:52Z Nov 26 through the end of this window and beyond; if it stays clean, its
own 24 hours complete at 2026-11-27T14:50:52Z. The 72-hour production-tape read is a
PASS-only next step and was not started by this job.
