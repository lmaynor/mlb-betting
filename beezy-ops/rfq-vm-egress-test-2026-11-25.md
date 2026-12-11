# RFQ recorder — VM egress test and the corrupt key-ID finding (Nov 25, 2026)

## Bottom line

The VM's egress reaches Kalshi fine. The recorder still cannot run, because the
production key ID stored in Secret Manager is corrupt: secret
`kalshi-prod-api-key-id` version 2 holds a single byte (0x16), not the key ID.
That same corrupt value is what the Cloud Run recorder ran with on Nov 24, and
it fully explains the HTTP 400s without any egress rejection. One short fix by
Luc (re-store the key ID) unblocks everything; a five-minute retest then
settles the placement question for good.

## What was tested from this VM (Nov 25, 2026, ~05:05–05:20 CT)

Through the recorder's own HTTP stack (Python requests, User-Agent
beezy-kexec/0.1, via the VM egress proxy):

- `GET https://external-api.kalshi.com/trade-api/v2/exchange/status` (unsigned) → **HTTP 200**
- `GET https://external-api.kalshi.com/trade-api/v2/communications/rfqs` (unsigned) → **HTTP 401** — Kalshi's application layer reached; it answered with an auth demand, not an edge rejection.
- `GET https://api.elections.kalshi.com/trade-api/v2/communications/rfqs` (unsigned) → **HTTP 401** (same, on the elections host).
- curl through the proxy to both hosts' status endpoints → 200.
- One earlier Python attempt hit a transient proxy refusal ("Unable to connect to proxy, RemoteDisconnected"); the proxy recovered within minutes. This matches the known transient egress-proxy flakiness on this VM, not a Kalshi block.

The authenticated test could not be completed: the private key in Secret
Manager is good (1,674-byte RSA PEM, loads and signs), but the key ID is the
corrupt value below, so no valid signed request can be built from the stored
pair. The recorder's WebSocket library on this VM rejects the corrupt header
locally (InvalidHeaderValue) before connecting.

## The corrupt secret (verified three ways)

- `gcloud secrets versions access latest` for `kalshi-prod-api-key-id` returns **1 byte: 0x16** (key_id length 1 in-process).
- API-level read of version 2: `data=Fg==` (base64 for the single byte 0x16), dataCrc32c=1686270934 — the stored payload really is one byte; this is not a CLI display artifact.
- Version timeline: v1 created 2026-11-25T02:11:48Z (disabled), v2 created 2026-11-25T02:31:08Z (enabled). The private key v2 was created 02:31:21Z and is intact.
- The Cloud Run verification execution (Nov 25, 04:41–04:43 UTC) therefore ran with the corrupt key ID. Its logs show real Kalshi 400 responses (empty body, connection close) to both the REST poll and the WS handshake — exactly what Kalshi's edge returns for a malformed auth header. Luc's PC diagnostic (Nov 25, 04:57 CT) used the correct key ID pasted by hand plus the key file from disk, and got HTTP 200 with 100 RFQs on both hosts.

**Implication for the earlier verdict:** "Kalshi's edge rejects the shared GCP
egress" is not established. The 400s are explained by the corrupt key ID alone.
GCP egress may be fine; so may this VM (application-layer reachability proven
above). Placement should be decided after the credential fix and one
authenticated retest, not before.

## The fix (Luc, one step)

Re-store the key ID as a new version of the same secret, using the correct key
ID from the Kalshi API settings page (the same value pasted into the PC
check), e.g. the same PowerShell pattern as the original load:

```powershell
printf '%s' "<key id>" | gcloud secrets versions add kalshi-prod-api-key-id --data-file=- --project=concrete-crow-445205-m4
```

Then verify the read-back length is 36 (a UUID) before telling Iggy it is
done. Do not send the key ID in chat. The private key secret needs no change.

After that: a five-minute authenticated retest from this VM (signed
GET /communications/rfqs + the recorder's read-only client + a short WS
listen). If it passes, one bounded record-only run from the VM proves banking,
the daily VM cron is set up, and the 24h clean-banking clock starts.

## Placement options (if the authenticated retest still fails somewhere)

1. **This VM (preferred).** $0 incremental. Application-layer reachability already proven; runs the exact tape v2 code; banking verified by banked rows. Risk: the VM's egress proxy has shown transient refusals (minutes-long, self-recovering); the recorder's reconnect/watchdog design tolerates these, and a health-check cron covers VM reboots.
2. **Existing Cloud Run job.** $0 incremental (already provisioned, scheduler PAUSED). Back in play if the retest shows the 400s were purely the credential: the job, image, and paused scheduler need no changes beyond the fixed secret. Risk: if a genuine GCP-egress rejection also exists, it will show up immediately as fresh 400s on the first execution.
3. **Luc's PC on a schedule.** $0. Proven 200s from that egress today. Reliability is the weak point: PC sleep, reboots, and network changes silently gap the tape; needs a scheduled task plus a banking watchdog to be trustworthy.
4. **Small non-GCP VPS.** Roughly $4–6/mo (Hetzner / DigitalOcean / Vultr entry tier). Clean static egress, high reliability, no dependency on the PC or this VM's proxy. Costs a little ongoing maintenance (updates, key custody on a second machine).

## State after this test

- No recorder run was made; no cron was created; the Cloud Run scheduler remains PAUSED; PR #368 remains unmerged (correctly — no clean banking run exists yet).
- The 24h clean-banking clock has NOT started.
- Read-only posture re-verified in code during this test: `RFQReadOnlyClient` has no quote methods, and `KalshiClient.request()` raises ProductionNotEnabled on any non-GET for the production-readonly env before any network call (demonstrated live in the test).
- The `scripts.rfq_tape_finalize` ModuleNotFoundError does not affect the VM path (the import resolves from the repo root on this machine); it remains an in-image packaging defect to fix before any future Cloud Run use.
