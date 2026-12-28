# Tweet drafter: do the three Dec 27 behaviors exist on main? (verification report)

Dec 27, 2026. Read-only check of origin/main (tip 6f90a2cc) against the two Dec 27 reports. Registry: OPS-37 tweet-drafter-thesis-widening. Code: beezy-ops/tweet-drafter/ on main.
Reports checked against: TWEET-DRAFTER-SELFCHECK-FIX-2026-12-27.md and DISCORD-DIAGNOSIS-2026-12-27.md.

## 1. Plain language first

**None of the three behaviors is on main.** Main's tweet-drafter folder was last changed on Dec 3, 2026. All three Dec 27 changes live only in an uncommitted working tree on the VM, which the Discord diagnosis says in so many words ("left uncommitted in the working tree"). So "verify main carries all three" has the answer: it carries none, and I did not need to run anything to see that.

**What that means.** If main were deployed or copied today, the drafter would repeat the Dec 27 failures: the self-check would reject drafts with negative prices and drafts that name the MOD-AST-v2 / MOD-3PM-v2 models, the Discord post would die at Cloudflare with HTTP 403, and rung drafts would be queued alongside main-line ones.

**Third behavior caveat.** The "main-line only queue policy" is not described in either report. Both call draft volume an open product question and "Luc's." The only source for the policy is the item text and the shopping list. See section 3. This is the same gap as in the retro cleanup (RETRO-SOURCE-CLEANUP-2026-12-27.md, Block C).

**Deliverable.** A proposed patch that reconstructs the three behaviors from the reports and applies cleanly to main: `beezy-docs/tweet-drafter-verify/dec27-reconstruction-proposal.patch`. It is a proposal for review, not a merge, and it is a reconstruction. The real commit set is the VM working tree; the cleanest PR is `git diff` of that tree, with this patch used only to cross-check it.

**Decision for Luc:** (1) confirm the queue policy wording and time (section 3); (2) decide whether the VM working-tree diff or this reconstruction becomes the PR.

## 2. Behavior by behavior

| # | Behavior (per the reports) | Where it should be | What main has | Verdict |
|---|---|---|---|---|
| 1a | Self-check allows the price magnitude (the header prints "-150", the token scan reads 150) | selfcheck.py inside verify()'s sourced-number block | Line 187: `add(price.get("american"), 0)` adds only the signed value. No magnitude. | MISSING |
| 1b | Structural constants gain 2.0 and 3.0 (the "Dec 2" day, the "v2" numerals, the "3PM" numeral) | same block | Line 145: `allowed.update({5.0, 8.0, 10.0, 36.0})`. No 2.0, no 3.0. | MISSING |
| 1c | New `test_selfcheck.py`, 5 tests; full suite 27 | tweet-drafter/ | The folder holds `test_post_queue.py` and `test_rung_pricing.py` only. No `test_selfcheck.py`. | MISSING |
| 2 | Webhook POST sends a declared Beezy User-Agent | post_queue.py `_default_http_post` | Line 69: `headers={"Content-Type": "application/json"}`. No User-Agent, so urllib's default goes out and Cloudflare returns 403 (error 1010). | MISSING |
| 3 | Queue holds rung drafts; only main-line drafts are queued | run_daily.py, the queue assembly | Line 866: `all_complete = complete + rung_drafts`, which queues main-line drafts first, then rungs. | MISSING |

How I checked: `git show origin/main:<path>` and line searches on each file; `git ls-tree` for the test file; `git log origin/main -- beezy-ops/tweet-drafter` (latest commits Dec 2 and Dec 3). Not done: I did not run the drafter, and I did not run its pre-fix failures. The reports' numbers (49 of 49 captured failures failing pre-fix and passing post-fix, 54 main-line plus 28 rung drafts on the Dec 27 dry pass, the HTTP 403 and 200 probes, 58 drafts re-posted) are the reports' own, not verified here.

## 3. What each behavior rests on

1. **Self-check fix: well specified.** The report names the exact two edits and the three classes of unsourced token. The reconstruction matches that description. One tradeoff the report states and I repeat: a bare 2 or 3 printed as a statistic would now pass the token scan; the report argues the evidence-recompute checks still guard real statistics. I did not test that argument.
2. **User-Agent fix: well specified.** Root cause and proof are in the Discord diagnosis. The declared agent string is in that document; the reconstruction uses it verbatim. No webhook URL or secret appears in the patch.
3. **Queue policy: not specified in either report.** Both reports say the pass built 80-odd drafts (54 main-line plus 28 rung in the dry run; 43 plus 15 in the live 11:00 CT pass) and that volume is open. Neither mentions holding rungs. The reconstruction implements "rungs built, rendered, logged and held, released only by `TWEET_QUEUE_RUNGS`" because the item and the shopping list name a "main-line-only queue policy". That wording, the default and the env flag name are my choices; confirm or replace them. I also added a `rung_drafts_held` key to the run log entry so a held rung is visible rather than silently dropped.

## 4. The proposed patch

File: `beezy-docs/tweet-drafter-verify/dec27-reconstruction-proposal.patch` (4 files, 71 insertions, 4 deletions).

- selfcheck.py: adds `{2.0, 3.0}` to the structural constants and `abs(price["american"])` to the allowed set, each with a comment naming its source.
- post_queue.py: adds `WEBHOOK_USER_AGENT` and sends it as the `User-Agent` header; adds `select_queue_drafts(complete, rung_drafts, queue_rungs=False)`.
- run_daily.py: imports `os`, adds `QUEUE_RUNG_DRAFTS` read from `TWEET_QUEUE_RUNGS` (accepts 1, true, on, yes; anything else holds), calls the helper, logs `rung_drafts_held`.
- test_post_queue.py: three new unittest tests: the User-Agent is declared and not urllib's default; the request actually carries it (urlopen stubbed, no network); the queue is main-line only by default and includes rungs when asked.

Checks I ran, in a scratch extract of main (not in this repo):

- `git apply --check` on a fresh `git archive` of origin/main: applies cleanly.
- `python3 -m unittest test_post_queue`: 8 tests pass (5 existing plus 3 new). Syntax parse of all three edited modules passes.

Not run: `test_rung_pricing.py` (needs pytest, which is not installed here), `run_daily.py` itself (needs pandas and the data tree), and any test of the two `selfcheck.py` hunks. The self-check tests are not reconstructable from the report (they mirror real captured drafts, including the Ace Bailey and Keyonte George threes drafts and the -8991 price); the five behaviors they must cover are in the Dec 27 fix report, and the true `test_selfcheck.py` should come from the VM tree. So the self-check part of this patch is untested here and should not be merged without that file.

## 5. Other things I noticed

- The Discord diagnosis says the only other copies of the buggy poster are archived trees and the old bot-path tweet_drafter.py in the bot and main repos. I did not check them; the repo root of this worktree has a `tweet_drafter.py` (the old drafter), which I did not open.
- Registry: the OPS-37 row on this branch should record that the three fixes are not on main. I did not edit it.
