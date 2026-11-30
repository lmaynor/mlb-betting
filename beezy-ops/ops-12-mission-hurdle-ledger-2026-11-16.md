# OPS-12 — mission-hurdle profit ledger (built Nov 16, 2026)

**Outcome: the mission now has a scoreboard. One report counts all three income streams together, month by month, and says plainly whether the hurdle is met.**

PR #326 (open, unmerged): https://github.com/lmaynor/mlb-betting/pull/326 — branch `feat/ops-12-mission-hurdle-ledger`, remote commit dd009833 (snapshot push via the GitHub connector; local commit 489231a in worktree `~/workspace/mlb-betting-ops12`, based on main aa7a30e8). New package `ev/hurdleledger/` (7 modules) + `tests/test_hurdle_ledger.py`, 19 tests, all passing; scoped regression with the AUT-01 shadow and closing-lines suites 46/46. Purely additive; AUT-01, AUT-09, PRD-04 and RES-11 untouched (the ledger parses AUT-09's audit files from disk and imports nothing from those packages).

## What the ledger counts

The hurdle exactly as adopted (MISSION.md): combined net profit of at least $500 a month, sustained for 2 consecutive months, inside the 90-day window that opened Nov 16, 2026 (window closes Feb 14, 2027). Every figure is computed from source records — the ledger accepts no hand-entered totals. Profit counts in the month it **settles** (cash reality), and months are calendar months in America/New_York, the repo's bookkeeping timezone. November 2026 is flagged as a partial month (the window opened on the 16th) but counts like any other month if it clears.

| Stream | Source of truth | What counts |
|---|---|---|
| Kalshi (automated) | AUT-09's audit files (`~/.ownbettor/audit-*.jsonl`, or `OWNBETTOR_AUDIT_DIR`) | `settlement` rows with `mode == "live"` only. Paper settlements are totalled and reported, never counted. |
| Recreational books | This ledger's append-only log (`~/.hurdle-ledger/rec-bets.jsonl`) | Settled bets only, at the settlement row's P&L. Open bets are listed in the report, never counted. |
| Subscriptions | Records file (`~/.hurdle-ledger/subscription-records.jsonl`) | One row per cash event; payments positive, refunds negative; the reader nets them. |

A missing source is a true zero with a written explanation in the report, never an error: today all three streams read $0, each with its reason (bettor still paper-only, no bets logged yet, pre-launch).

## How Luc's manual bets get logged in v1 (exact steps)

One command when the bet is fired, one when it settles. No prompts, no file editing. Measured: the log command completes in 0.16 seconds; typing it is the only real time, roughly 5–10 seconds.

```
# the moment the bet is placed (book, what, stake, american price):
python -m ev.hurdleledger.runner rec log --book draftkings \
    --bet "Tatum over 26.5 points" --stake 25 --price -110
# -> Logged rec-20261116-d7363af0: ... and prints the settle command with the id filled in.

# when it settles (P&L is computed from stake and price):
python -m ev.hurdleledger.runner rec settle --id rec-20261116-d7363af0 --result win
# -> Settled rec-20261116-d7363af0: win, P&L +$22.73.
```

- `--decimal 1.91` works instead of `--price -110`. If the book's own settled figure differs (cash-out, partial void), `--pnl 21.40` records the book's number instead of the computed one.
- A wrong settlement is corrected, never edited: settle again with `--supersede`; the reader takes the latest row and the report notes the correction.
- `rec list` shows every open bet, so nothing fired goes ungraded.
- Iggy can log on Luc's word from chat (`--source chat`): Luc says what he fired, the row exists seconds later. Rows also reserve `source: "gambly-deeplink"` for the future site capture, which will write identical rows.

**Why not capture the click on the site in v1:** the /ev bet list renders Gambly deeplinks as plain links off banked board data. Capturing a click needs a new API endpoint plus durable storage reachable from Vercel, and it would still only see bets that start on beezy.fyi — not bets fired from the Gambly app or a book's own app. That is real product surface for partial coverage, and the adopted sprawl fence (no net-new top-level routes) counsels against it as a first step. The log covers every bet from anywhere, today. If Luc later wants click-capture inside the existing bet list, it lands as a writer of these same rows; the ledger does not change.

## The report

```
python -m ev.hurdleledger.runner report [--out PATH]
```

Answer first (hurdle state: met / on track / not met yet, with the deadline), then one block per month — Kalshi net, recreational net, subscriptions net, combined, clears-or-not — then the open-bet count and the notes explaining any zero. Today's actual output (Nov 16, 2026): all streams $0.00 with their three reasons, hurdle not met yet, bar $500 × 2 months by February 14, 2027.

## What remains open

- **Stream 3's live wire.** The site treats Stripe as its billing source of truth, but nothing in the repo banks revenue rows. The records file is the drop-in point: a Stripe payments export converts to it row-for-row, or a small puller against the Stripe invoices API (using the key the site already holds) can write it monthly. Needs a decision at launch, not now — pre-launch revenue is $0 either way. Flagged here rather than guessed.
- **Stream 1 goes live only when AUT-09 does.** Until Luc's switch-on, the Kalshi column is paper-only by design and the report says so. The first live settlement row AUT-09 banks is counted automatically; no ledger change needed.
- **Site click-capture** (above) is a product decision for Luc, specced here, not built.
- **No scheduler.** The report is on-demand in v1. If Luc wants a standing monthly read, a cron that runs `report --out` on the 1st is a five-minute follow-on under this same item.
