# Contest cash-out and keypad fix (OPS-236), Jan 2, 2027

Outcome: both member bugs Bry reported are real, both are fixed on a branch, and nothing is deployed. Production is untouched; the deploy is Luc's call.

- Branch: `beezy-ops/contest-cashout-keypad-fix` in lmaynor/mlb-betting, one commit `180d7af` on top of production main `6f90a2c`. Not merged, not deployed.
- Scope: 7 files, all in `contest-app/` (TypeScript only). No Python changed.

## Bug 1: cash out, confirm, and the app "brings me back to the original spot"

### What Bry saw
He tapped Cash Out on a bet, tapped Confirm, and landed back at the unchanged bet, as if nothing had happened. During the attempt something mentioned odds being unknown.

### What is actually wrong (two layers, both traced in code)

Layer 1, the confirm is refused by rules the preview cannot see. The page prices the cash-out offer from the feed snapshot it already holds (`cashoutOffer` in `contest-app/lib/contest/cashout.ts`). The server re-prices at confirm time (`cashout_offer` in `contest/cashout.py`) and refuses when the quote behind the offer is not usable:

- a live leg's quote source is not a live source, or there is no two-sided price: `NO_QUOTE`, message "no live price for game {id} {market}" (`contest/cashout.py`, via `contest/slips.py` `LIVE_QUOTE_SOURCES`);
- a live quote aged 80 s or more: `QUOTE_UNAVAILABLE`, "this live price is being refreshed; cash out is suspended until it refreshes" (`LIVE_QUOTE_AVAILABILITY_CUTOFF_S = 80` in `contest/slips.py`);
- a live quote aged over 90 s: `QUOTE_STALE` (`rules.live_quote_max_age_s = 90` in `contest/rules.py`); pregame legs refuse `QUOTE_STALE` past their sport's quote age (1,800 s NCAAF / 4,500 s NCAAB);
- the repriced total differs from what the member confirmed: `VALUE_CHANGED` (`contest/store.py`).

The TypeScript preview cannot evaluate any of this: its `BoardGame` type carries prices and lines but no quote source and no quote timestamp, and the feed it polls every 60 s (`contest-client.tsx`) only applies the live-source/80 s rule at feed-build time. So a quote that was fresh when the feed was built can be past the server's cutoff by the time Confirm is tapped, and the page still shows a firm "Confirm $X".

Layer 2, the refusal is effectively invisible. The plumbing works: the service maps the refusal to HTTP 409 with `{error: {code, message, detail}}`, the Next route passes it through, and the client returns the text. But in `MyBets` (`contest-app/components/contest/bets-table.tsx`), `confirm()` calls `setConfirming(null)` unconditionally, so the confirm control collapses back to the plain Cash Out button, and the refusal text is stored in the single `notice` state rendered once at the very bottom of the entire My Bets list (12 px grey text). On a phone, that line is far off-screen from the bet. The member sees the tap "do nothing", which is exactly Bry's description. After the refusal the client also refreshes; if the refreshed feed no longer shows that market, the control is replaced by the reason line "No price to cash out against", the closest text in the app to Bry's "odds unknown" (no literal "odds unknown" string exists anywhere in the codebase; the server's own `NO_QUOTE` message, naming a game id and a market, is the other candidate for what he saw).

### Evidence
- Python, the server half (existing suite, run on this branch): `tests/test_contest_cadence.py::test_cashout_suspends_in_the_cutoff_band` proves an offer at 79 s, `QUOTE_UNAVAILABLE` at 85 s, `QUOTE_STALE` for placement at 91 s; `test_the_board_hides_a_live_market_once_its_quote_reaches_the_cutoff` proves the board itself only hides the market at feed-build time. Both pass.
- TypeScript, the client half (scripted repro on the unmodified code): a live straight bet priced from a snapshot with prices present returns `{ ok: true, cents: 12093 }`, so the page renders "Confirm $120.93" with no way to know the server is about to refuse. The repro inputs carry no quote age because the type has none to carry.
- Ruled out: a transport failure (the route and client error mapping pass codes and messages through intact, and `VALUE_CHANGED` already produced a proper sentence through the same path), and a lost write (a refused confirm writes nothing by design; the bet is correctly unchanged).

### The fix
- New pure helper `cashoutRefusalText(code, message, movedTo)` in `contest-app/lib/contest/cashout.ts`: each refusal code gets a plain sentence a member can act on (for example `NO_QUOTE` becomes "The odds for this bet are not available right now, so it cannot be cashed out.", `QUOTE_UNAVAILABLE` explains the odds are being refreshed and to try again shortly). `VALUE_CHANGED` keeps its existing wording including the new value. Unlisted codes fall back to the server's message, then to a generic line. `contest-client.tsx` now builds its refusal return through this helper.
- The refusal is surfaced at the bet: `MyBets` stores it as `rowError {key, text}` and renders it as a red `role="alert"` line directly under that row's cash-out control in both layouts (the mobile card's cash-out bar and the desktop table's `CashoutControl`, which also shows it when the refreshed preview has flipped to a reason). The success notice is unchanged. A refusal no longer goes only to the end-of-list notice.

Deliberately out of scope: making the server re-verify-and-honor like bet placement does (the OPS-110 pattern). The confirm-time refusal rules are intentional (they stop a cash out against a dead price); the defect was that the member could not see them. If Luc wants the preview to stop offering in the cutoff band, the feed would need to carry quote timestamps to the client; that is a bigger change and is not needed to fix the reported symptom.

## Bug 2: the +50 / +100 quick-add buttons are "still buggy"

### What is actually wrong
The OPS-222 fix (Dec 2026) established the rule for the stake box: while it holds the untouched pre-fill (the default stake, $50), "the first interaction replaces it instead of appending to it." The keypad component tracks that state in a `fresh` flag and passes it to digit presses, backspace, and clear. It never passed it to the quick-add chips: `CustomStakeKeypad.quickAdd` called `keypadQuickAdd(raw, c)` without the flag, so the first chip tap summed the pre-fill the player never typed. One tap of +$50 on the untouched $50 pre-fill produced $100. That is the same pre-fill mechanism as the December report ("+50 made 504 then 554"), surviving on the one path OPS-222 missed. OPS-222's own test even enshrined it ("quick-add chips were never the defect: they add numerically from the pre-fill"), which is true only once the stake is the player's own.

Ruled out with evidence: double-firing (the chips are plain `onClick` buttons; no second handler exists), string appending (the chip path is numeric via `parseDollars`), and display desync (the box is a controlled input bound to the same state the chips write; exactly one `CustomStakeKeypad` usage exists, in `slip-panel.tsx`).

### Evidence (scripted repro, handlers transcribed from the component)
Before the fix:

```
digit path, fresh pre-fill '50' + press '4'      -> '4'   (pre-fill replaced, OPS-222)
chip path,  fresh pre-fill '50' + tap +$50 chip   -> '100' (pre-fill silently counted)
chip path,  tap +$50 again                        -> '150'
```

### The fix
`keypadQuickAdd(raw, addCents, freshEntry = false)` in `contest-app/lib/contest/keypad.ts`: with `freshEntry`, the result is the chip amount alone (`centsToStakeInput(addCents)`), mirroring `keypadPress`. `stake-keypad.tsx` passes its `fresh` state. Non-fresh behavior is byte-identical to before. After the fix, the same transcription gives:

```
fixed chip path, fresh pre-fill '50' + tap +$50   -> '50'
fixed chip path, tap +$50 again                   -> '100'
fixed chip path, tap +$100                       -> '200'
```

## Verification
- TypeScript unit suites (via the repo's own npm scripts, node v24): keypad 12/12 (new fresh-chip tests, the accumulation sequence, and a wiring assertion that the component passes `fresh`; the OPS-222 chip assertion was deliberately re-scoped to the non-fresh case), cashout 15/15 (new `cashoutRefusalText` mapping tests and wiring tests: the client uses the helper, the refusal is stored per-row and rendered as an alert, and the old notice-only line is gone). All 19 contest-app test scripts pass: search, cashout, links, onboarding, roles, oidc, stranded, callback, format, filters, slip, group, altlines, keypad, ladder, tickets, inputs, install, chat.
- `npm run typecheck` (`tsc --noEmit`): clean.
- Python (scratch venv, repo pins): all contest tests 457 passed, 2 skipped, including the cashout and cadence files (77 tests) that prove the server refusal behavior this fix surfaces. The full repo Python suite was not run to completion in the scratch environment (it runs long there); the one non-contest failure observed along the way (`test_admin_auth.py`, missing `google` module in the scratch venv) fails identically on unmodified origin/main and passes 18/18 once the library is installed, so it is an environment gap, not a regression. This branch changes no Python.
- Not done, by design: no merge, no deploy, no production change. The next step is Luc's deploy call; the contest deploy route is the usual one (merge the branch, then the Vercel contest deploy from the repo root per OPS-235's note).
