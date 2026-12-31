# MOD-52 step-1 read-only audits (Neon ruling RUL-20261231-mod52, order item 1)

Date: Dec 31, 2026. Scope: the three read-only items the Dec 31, 2026 Neon ruling for MOD-52 put first in the reordered sequence: comb Borrow 4 (two-sided quote gate), comb Borrow 3 (benchmark staleness tiers), and the Q4 RES-07 attrition/collision manifest. No model fit, no holdout touch, no desktop run. R1 and Borrow 1 Phase A were NOT run (Phase A is scored against R1's OOF baseline, which does not exist until w2-22r runs; the desktop pipeline stays paused at Luc's direction).

## Borrow 4 — one-sided share on the BestBook tape (player_assists)

Source: the live NBA tape window on disk at audit time (live file plus its newest roll, Dec 31, 2026; 525,881 player_assists quote records, today's slate).

- Record-level one-sided share: 22.57% (118,705 of 525,881 records carry the tape's own is_one_sided marker).
- By book: the exchange books are mostly two-sided (Kalshi 1.5% one-sided, Novig 3.2%, NovigP 2.3%, Polymarket 10.2%, ProphetX 24.0%, Fanatics 14.8%); many sportsbook feeds are one-sided at record level most of the time (Bally 100%, FanDuel book 89.4%, DraftKings book 86.7%, Onyx 85.2%, DraftKings pick6-style feed 83.9%, Hard Rock 82.3%, Stake 66.5%).
- 69.1% of (line, book) pairs showed only one side at some point in the window; the record-level marker above is the cleaner measure and is the one to cite.
- Panel side: the RES-07 panel is two-sided-complete by construction (best over and best under prices present on all 58,801 joined rows; the de-vigged consensus is built from 3 to 13 books per row), so a two-sided-only recompute of the panel's market log loss is identical to the graded read (holdout market LL 0.68631). The sign-flip risk Borrow 4 guards against is a tape phenomenon, and it is real there: any R4 forward grade computed off raw tape mids without the two-sided gate would price roughly a fifth to a quarter of its quote stream off one-sided markets. R4's two-sided gate is already mandated on the MOD-52 row by the ruling.

Settled-history caveat: the tape's older segments were deleted under the rolling retention policy, so no settled tape window survives on disk to recompute a tape-side market log loss from. The log-loss-by-tier computation below therefore runs on the RES-07 panel, which carries per-row snapshot timing; the tape contributes the one-sided share and the quote-freshness measurements.

## Borrow 3 — staleness tiers

Tape side (quote freshness): player_assists quotes arrive fresh at ingest (median quote age about 0 s; p99 about 9 min). Line persistence is the staleness channel: measured at the end of the audit window, the last quote per (line, book, side) was at most 15 minutes old for 38% of quoted lines, 15 to 60 minutes for 28%, and 1 to 6 hours for 34% (games tip in the evening; lines are quoted hours ahead and many sit un-updated). This is the pattern R4's tip-proximity staleness tiers exist to gate.

Panel side (RES-07 snapshot timing, the ruling's footnote test): staleness is tip time minus the panel's last consensus update (updated_max). The panel is tight: median 2.0 minutes before tip, p90 about 43 minutes, 78.4% of rows updated within 15 minutes of tip, 98.6% within 6 hours, 1.4% older than 6 hours.

Market log loss by staleness tier (all 58,801 panel rows, de-vigged consensus vs realized over):

| Tier | Rows | Share | Market LL |
|---|---|---|---|
| <=15 min | 46,085 | 78.4% | 0.68539 |
| 15-60 min | 8,069 | 13.7% | 0.67759 |
| 1-6 h | 3,839 | 6.5% | 0.67907 |
| >6 h | 808 | 1.4% | 0.68059 |

The market's log loss does not degrade with staleness; the spread across tiers is about 0.008 nats with the freshest tier marginally the worst, i.e. noise, not contamination. The model-vs-market paired gap by tier (MOD-52 graded rows): negative in the only tier with real mass (<=15 min: dev -0.00286 on 7,485 rows, holdout -0.00450 on 4,464 rows, matching the graded holdout read of -0.00436 overall); the remaining tiers hold at most 6 graded rows each and are not readable. The gap does not change sign in any readable tier.

Footnote determination: v1's grade does NOT need a staleness footnote. The panel's snapshot timing is tight and the benchmark shows no stale-line contamination; adding a footnote would misstate the evidence. (Per the ruling, staleness could not have rescued v1 in any case: stale lines make the market worse, not better.)

## Q4 — RES-07 attrition / collision manifest

Method (read-only): the candidate universe is the raw BettingPros assists library (bp_nba_props_assists.parquet) restricted to book rows on main lines, excluding preseason, inside the panel window 2022-10-18..2026-06-13: 90,288 unique (game_date, player, line) rows. The RES-07 panel keeps 58,801 of them; 31,487 (34.9%) were dropped. Each dropped row is classified against the priors/outcomes bank (surname-only names before 2026-27): the player did not play that date (DNP/void), two or more distinct players sharing the surname played that date (surname collision, the join fails closed), or the player played with a unique surname (other join cause).

| Class | Rows | Share of drops |
|---|---|---|
| Surname collision | 5,517 | 17.5% |
| Other active (played, unique surname) | 22,154 | 70.4% |
| DNP / void (did not play) | 3,816 | 12.1% |

Of the other-active drops, 45.6% are player-games the panel carries at a different (consensus) line, i.e. line-variant drops; the rest are player-games absent from the panel for other join reasons (team or outcome agreement). Top collision surnames: Williams 741, Smith 533, Jones 381, Green 342, Jackson 336, Porter 332, Johnson 234, Murray 190.

Headline test: the active-player base is 86,472 rows (58,801 panel + 27,671 active drops). Surname-collision attrition is 5,517 / 86,472 = 6.38%, above the ruling's 2.0% disclosure threshold. The dev-window slice (2025-10-21..2026-01-31) reads the same way: 1,086 collision drops on a 14,478-row active base = 7.50%.

High-assist starter check: for the collision drops, 4,690 candidate player-games (45.2% of the candidate pool) could be linked to a realized box score through panel games; they average 3.62 realized assists with a 78.1% starter share, against 3.40 assists and 69.1% starters on panel rows. The dropped pool does skew toward high-assist starters, so the selection bias is real and directional, not neutral.

Consequence, already applied: the permanent selection-bias footnote the ruling specifies is appended to the MOD-52 row in WORKSTREAMS.md, naming the 6.38% loss share (7.50% on the dev window) and the high-assist-starter skew. The panel of record itself does not change: RES-07 stays the permanent historical panel, and the footnote is the disclosure the ruling ordered.

## What was not done

- No R1 execution, no Borrow 1 Phase A (needs R1's OOF baseline), no R2, no R3 build, no holdout re-score. The desktop pipeline was not touched.
- No tape-side market log loss (no settled tape window survives the rolling retention policy; see the caveat above).
