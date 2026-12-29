# MOD-35 PEEK-LOG (append-only)

Source: Dec 28, 2026 Neon ruling on MOD-35, Q4 (item 4, "Peek logging"), file
beezy-docs/argon-rulings/2026-12-28-mod35-nhl-sog-v2-refinement-2-NEON-RULING.md.

## Rules (read first)

1. Append-only. Add entries at the bottom. Never edit or delete an earlier entry. A
   mistake is corrected by a new entry that cites the old one.
2. Every interim read of the MOD-35 forward results after Dec 11, 2026 gets an entry
   with: date, row count, slate-date count, and purpose. Log it before the number is
   shared or acted on.
3. Between Dec 28, 2026 and Feb 28, 2027 there is exactly ONE scheduled interim read:
   Jan 18, 2027. Any other look is an unscheduled descriptive peek; it is allowed only
   as a logged descriptive read and can never be used to promote.
4. The Jan 18 read is FUTILITY-ONLY with NO EARLY PROMOTION. Early termination only if
   post-freeze n >= 1,500 AND a simultaneous 99% game-clustered bound confirms clear
   inferiority (blended LL at w = 0.20 worse than v2 at the 99% lower bound, or ECE >=
   0.035 or |bias| >= 2.5pp at the 99% bound).
5. The binding population is slates dated >= 2026-12-04. The 1,732 rows of 2026-11-14
   to 2026-12-03 are appendix-only and never count toward the floors.
6. The Feb 28, 2027 read is the promotion read, not a peek. It is recorded here too,
   so the log is complete.

## Entries

Format: | date read | who | rows | slate dates | population | purpose | outcome-bearing? |

| 2026-12-11 | (registry-attested; OUTCOME-GRADE-2026-12-11.md is off-git) | 1,732 | 11 pre-freeze slates (2026-11-14 to 2026-12-03), 88 games per the ruling | appendix population (pre-freeze) | forward-bank grade of Variant B vs v2 (ECE 0.0291 vs 0.0247 reported) | yes |
| 2026-12-28 | C1 worker | 0 | 0 | none | log created; no results read | no |
