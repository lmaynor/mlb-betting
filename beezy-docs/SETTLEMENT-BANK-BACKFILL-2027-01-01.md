# Settlement bank backfill and integrity repair (INV-08 / INV-09), Jan 1, 2027

Plain summary: the bank is whole again. The 279-byte shrink was three Dec 30 rows
resolving, not data loss. The 12 missing fires from Dec 27 and Dec 29 are banked
and graded (4 wins, 4 losses across the 8 distinct keys). Of the three stale
UNRESOLVED rows, one (Dec 1 Portis) turned out to be resolvable and is now a
WIN; the other two are confirmed did-not-plays whose settlement price only
Kalshi knows, so they stay UNRESOLVED by the resolver's standing no-guess rule.
Both guards re-ran clean on their own: the settlement guard's missing counter
is back to zero and the bank integrity guard lifted the blocked flag itself.

## 1. The shrink (INV-09): explained, nothing lost

The bank fell from 315,019 to 314,740 bytes (279 bytes) at an unchanged 502
rows. Cause, proven byte-for-byte: exactly three rows changed in the Jan 1
11:00 resolver run, all Dec 30 NOP@DET rebounds rows (J. Joe, K. Huerter,
Z. Williamson). Each had been banked on Dec 31 as UNRESOLVED / SOURCE_STALE
carrying a 93-byte explanatory note ("games master max date 2026-12-30 <
provider date 2026-12-31; game not yet banked") plus the unresolved_reason
string. On Jan 1 they resolved to LOSS (actuals 4, 0, 5), which nulls both
fields: each resolved row is exactly 93 bytes shorter, 3 x 93 = 279. The
per-date append-only history retains both versions of each row. No field was
dropped, no precision changed; the resolved rows gained data (actual_stat,
outcome). Nothing to restore.

## 2. Backfill (INV-08): Dec 27 and Dec 29 seeded through the normal resolver

Why they were missing: the nightly capture only ever seeds "yesterday" and
retries dates that already have bank rows. Dec 27 and Dec 29 were never seeded
at all (no per-date directory existed), so no later run could ever pick them
up; the retry window only revisits dates already in the bank.

Ran the normal path: `resolve_settlements.py --date 2026-12-27` (with the
standard GCS master refresh) and `--date 2026-12-29`. Dec 27: 8 fires banked,
8 resolved. Dec 29: 7 fires banked, 7 resolved. Index: 502 -> 517 rows.
(The Dec 27 run also banked 7 NHL goal fires from that slate that had never
been banked; they sit outside the guard's desk population: Podkolzin WIN,
Caufield WIN, Benn WIN, Holmstrom WIN, L'Heureux LOSS, Nelson LOSS,
Hughes LOSS.)

Graded outcomes for the 12 INV-08 fires (8 distinct bank keys; net per dollar
at the verified ask plus the banked fee, the grader's formula):

| Date | Player (ticker key) | Strike / side | Actual | Result | Graded at (ask + fee) | Net/$ |
|---|---|---|---|---|---|---|
| Dec 27 | Jared McCain (OKCJMCCAIN3-4, 4 fire rows) | 3.5 / yes | 5 reb | WIN | 0.44 + 0.0173 | +1.1867 |
| Dec 29 | Isaac Okoro (CHIIOKORO35-2, 2 fire rows) | 1.5 / no | 0 reb | WIN | 0.27 + 0.0138 | +2.5236 |
| Dec 29 | Norman Powell (CHINPOWELL24-2) | 1.5 / no | 3 reb | LOSS | 0.27 + 0.0138 | -1.0000 |
| Dec 29 | Andrew Nembhard (INDANEMBHARD2-2) | 1.5 / no | 0 reb | WIN | 0.25 + 0.0132 | +2.7994 |
| Dec 29 | Naji Marshall (DALNMARSHALL3-2) | 1.5 / no | 3 reb | LOSS | 0.37 + 0.0164 | -1.0000 |
| Dec 29 | Santi Aldama (DALSALDAMA34-4) | 3.5 / no | 5 reb | LOSS | 0.32 + 0.0153 | -1.0000 |
| Dec 29 | Dennis Schroder (CHADSCHRODERPG-2) | 1.5 / no | 4 reb | LOSS | 0.26 + 0.0135 | -1.0000 |
| Dec 29 | Victor Wembanyama (SASVWEMBANYAMA1-10) | 9.5 / no | 9 reb | WIN | 0.33 + 0.0155 | +1.8944 |

Slate grades from grade_settlements.py: Dec 27 n=8, hit 0.625, net +25.89%
per dollar (interval -65.32% to +117.11%). Dec 29 n=7, hit 0.429, net +45.96%
per dollar (interval -90.35% to +182.28%). Small samples; both intervals cross
zero.

## 3. The three stale UNRESOLVED rows

**Dec 1, Bobby Portis Jr. (KXNBAREB-26DEC01ATLMIA-MIABPORTIS95-4):
RESOLVED, WIN.** The row was a Dec 5 seed import from the Dec 1 race bank,
which had no outcome row for the ticker, so it was stamped PLAYER_NOT_IN_GAME
without any box-score source ever being consulted, and the resolver's retry
never touches that seed population. The evidence was there all along: the
resolver's own source 1 (sportsleader game-logs parquet) has Portis, MIA vs
ATL, Dec 1, 17 minutes, 5 rebounds; the NBA box-score master agrees (same
line, banked Dec 2 under the known provider date convention). Strike 3.5,
side yes: WIN. Corrected through the resolver docstring's sanctioned route for
frozen rows, a manual logged re-resolve: the corrected row is appended to
2026-12-01/settlements.jsonl with the correction and evidence in its notes,
and the index was rebuilt with the resolver's own rebuild function.
Consequence, stated plainly: the grader's frozen Dec 1 acceptance target for
the A2/challenger population (n=93, -9.77%, hit 0.387) was computed with this
row wrongly excluded; it now reads n=94, -8.95%, hit 0.394, and
--reproduce-dec1 no longer passes against that frozen target. The bank is
right; the target is the stale artifact.

**Dec 7, Nikita Kucherov (KXNHLGOAL-26DEC07CBJTB-TBNKUCHEROV86-1): stays
UNRESOLVED, and now we know why.** He did not play. The skater master carries
the full Dec 7 CBJ@TBL game (36 skaters, both teams) and Kucherov is not in
it; his game log jumps from Nov 28 to Dec 17, a three-week absence. No
box-score source can settle a did-not-play: under Kalshi's player-market
terms the settlement is an exchange-set fair price, which no local source
carries (checked: the ticker appears outside the bank only in the desk's own
decision and verification files). This is the resolver's standing no-guess
rule (the MAK-01 precedent), not a missing file.

**Dec 13, Isaiah Hartenstein (KXNBAREB-26DEC13TOROKC-OKCIHARTENSTEIN55-10):
stays UNRESOLVED, confirmed did-not-play.** Both sources agree: the parquet
row reads did_not_play with the reason "LOW BACK MUSCLE SPASMS", and the NBA
master row reads played=False. Same structural block as Kucherov: the stat is
not zero, it is an exchange-set DNP settlement price that box scores do not
observe. Resolving either DNP row would require Kalshi's settled price for
the ticker, which is not in any source this lane reads.

The settlement guard's aging trip will keep naming these two rows (Tier 1,
never pages). That is now a known-by-design standing item, not a mystery: two
DNP rows awaiting an exchange settlement price that may never be banked.

## 4. Guard confirmation

No guard state was hand-edited at any point. After the repair, both guards
were run in their normal modes:

- settlement_guard.py: inv08_missing consecutive trips 3 -> 0 (clean). The
  only remaining alert is the Tier 1 aging line naming the two DNP rows.
- bank_integrity_guard.py --nightly: exit 0, INV-09 settlement-bank trip
  cleared to 0, "settlement_bank" removed from the blocked list by the guard
  itself, and the high-water mark advanced to the repaired bank
  (517 rows / 323,806 bytes).

## Standing gap worth naming

The capture job's seeding hole is still open: any future night the nightly
capture misses entirely (a dead VM night, a failed run) leaves that slate
unseeded forever, and INV-08 only notices two days later. A cheap fix exists
(seed any date with VERIFIED fires and no bank directory, as part of the
nightly run), but it changes the capture job's behavior and was not part of
this task's authority; flagged here for a decision.
