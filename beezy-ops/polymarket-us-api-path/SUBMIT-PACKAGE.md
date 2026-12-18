# One-command submit package — DESIGN ONLY (OPS-69)

Status: **design only.** Nothing in this file was built in OPS-69,
and the package is deliberately **not wired to any agent path**: no
cron, hook, desk, or executor can call it. It exists so that when
the owner wants a manual one-off (see WHAT-WOULD-TRADE.md), he runs
one command himself, with his keys, after a real preview.

The working pieces already exist and are owner-run today:
`~/workspace/polymarket-us/pm.py` (read + preview CLI, no order
commands at all) and `~/workspace/polymarket-us/submit_order.py`
(the live submit, account-holder-only). This package wraps those two
with the two things they currently leave to the operator: pulling
the keys from Secret Manager, and forcing a confirmation gate
between preview and submit.

## Shape

Location: `~/workspace/polymarket-us/pmus_submit.py`, beside the
tools it wraps. One command:

```bash
python3 pmus_submit.py <market-slug> <limit-price> <quantity>
```

## Flow

1. **Key pull (owner's machine, owner's session).** The script reads
   the two Secret Manager entries by name —
   `polymarket-us-key-id` and `polymarket-us-private-key` — via
   `gcloud secrets versions access` and places the values in the
   child process environment only. Keys never appear in argv, on
   disk, in the log, or on screen. Absent or empty entries: refuse
   with a pointer to OWNER-STEPS.md.
2. **Market validation.** Keyless fetch of the market by slug;
   refuse if the market is not open, the limit price is off the
   market's tick size, outside 0.01-0.99, or the quantity is under
   the market's minimum. (These are the checks `pm.py preview`
   already performs.)
3. **Preview.** Authenticated `orders.preview` for the exact order
   (YES limit buy, immediate-or-cancel,
   `manualOrderIndicator = MANUAL` — the `submit_order.py` shape).
   The full preview prints: expected average fill, filled/leaves
   quantities, commission. A preview older than 120 seconds at
   confirmation time is stale and forces a re-preview (the OPS-27
   wrapper's freshness rule).
4. **Confirmation gate.** The owner must type the market slug back,
   exactly, to proceed. Anything else — including a bare Enter —
   aborts with nothing submitted. There is no `--yes` flag and no
   environment override; the gate is the point.
5. **One submit.** Exactly one `orders.create` call. The order ID
   prints on success, with the follow-up command
   (`pm.py order <order-id>`).
6. **Timeout rule, printed before the preview, not after:** if the
   submit call times out, the request may still have placed the
   order. Check open orders and recent fills first; **never rerun
   blind** — the API offers no idempotency key, so a rerun can
   double-place.

## Guards baked into the design

- **Premium cap.** A hard one-off premium cap (contracts × limit
  price) set in a constant at the top of the file, default **$25**
  — the scale of a manual one-off, consistent with the OPS-27
  wrapper's conservative caps. The owner can edit his own copy; the
  script refuses above the cap rather than trimming.
- **No automation surface.** No loop, no batch mode, no reading of
  order parameters from files, pipes, or the environment. One
  invocation, one market, one order.
- **Owner-side audit line.** Each run appends one line to a local
  log in the same directory: timestamp, slug, limit price, quantity,
  outcome (aborted / refused with reason / order ID). No keys, no
  signatures, ever.
- **Kill behavior.** If the Secret Manager entries are emptied or
  the key is revoked at the developer portal, the package refuses
  at step 1 — that is the owner's remote kill switch, and it needs
  no code change.

## Build note

Building this is a small follow-up (an hour-scale task) once the
owner's keys land, and only on the owner's word. Until then the
manual path is the two existing commands in sequence —
`pm.py preview <slug> <price> <qty>` then, if he wants it,
`submit_order.py <slug> <price> <qty>` — which already enforce the
preview discipline by separation: the preview tool cannot submit,
and the submit tool is a separate file the owner runs personally.
