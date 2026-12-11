# OPS-15 Track B — Move the beezy Discord bot from Cloud Run to this VM: spec

Status: SPEC ONLY (researched Nov 16, 2026). Nothing was moved or changed.
Decision needed from Luc. Verdict at the bottom: **move, with conditions** — one
condition (a public inbound route to the VM) gates everything else.

## 1. Current state

### The service

- Cloud Run service **`beezy-discord-bot`**, project `concrete-crow-445205-m4`,
  region `us-central1`. Created Oct 16, 2026; current revision
  `beezy-discord-bot-00007-hxx` (Oct 22, 2026), 100% of traffic.
- Config: **min instances 1, max instances 1, CPU throttling OFF**
  (always-allocated CPU), startup CPU boost on, 1 vCPU, 512 MiB, container
  concurrency 80, timeout 300 s, port 8080.
- Image: source-deploy build,
  `us-central1-docker.pkg.dev/concrete-crow-445205-m4/cloud-run-source-deploy/beezy-discord-bot@sha256:a44803d6…`.
  Deploys are `gcloud run deploy beezy-discord-bot --source .` from
  `discord-bot/` (see that folder's README for the canonical command).
- Runtime service account: `mlb-betting-sa@concrete-crow-445205-m4.iam.gserviceaccount.com`.
- Plain env vars: `CLIENT_ID`, `GUILD_ID`, `OWNER_ID`, `BETTING_API_URL`
  (`https://api.beezy.fyi`), `SITE_URL` (`https://beezy.fyi`).
- Secret Manager references (names only): `DISCORD_TOKEN` ← `discord-bot-token`,
  `BETTING_API_KEY` ← `site-api-key`, `GEMINI_API_KEY` ← `gemini-api-key`,
  `BEEZY_BOT_SECRET` ← `beezy-bot-secret`.
- Notably absent: no `DB_PATH` env var and no volume mounts (see state, below).

### What the ~$6.90/mo is

It is rent for the always-warm minimum instance, not usage. At Cloud Run's
published idle min-instance rates for us-central1 (CPU $0.0000025 per
vCPU-second, memory $0.00000028 per GiB-second):

- CPU: 1 vCPU × 2,592,000 s (30 days) = **$6.48**
- Memory: 0.5 GiB × 2,592,000 s × rate = **~$0.36**
- Total ≈ **$6.84–7.07/mo** depending on month length, plus pennies of
  active/request charges — which reproduces the observed $6.88–6.90.

The bot must hold a Discord gateway websocket open 24/7, so it can never scale
to zero on Cloud Run; min-instances 1 is structural, not a tuning mistake.

### The code (`~/workspace/mlb-betting-main/discord-bot/`)

- Node.js ESM, **discord.js 14.27** + dotenv only. Entry `src/index.js`,
  start command `node --experimental-sqlite src/index.js` (needs Node ≥ 22.5
  for the built-in `node:sqlite`).
- Connects to Discord over the **gateway websocket** (intents: Guilds,
  GuildMembers, GuildMessages, MessageContent — the last two are privileged).
  On startup it also re-registers all slash commands.
- What it does:
  - Slash commands: `/ev`, `/proj`, `/edge`, `/record` (data from
    `BETTING_API_URL` with the API key), `/ask` and @mention Q&A via Gemini
    (default model `gemini-2.5-flash`), `/link` (account linking), plus
    owner-only admin: `/setup-server`, `/cleanup`, `/channel`, `/category`,
    `/role`, `/purge`, `/server`.
  - Moderation: cross-channel spam and mention-fanout **auto-bans**, optional
    banned-word / invite / mention-limit filtering.
  - Welcome embed + Explorer role on member join.
  - An **HTTP server on :8080** with three routes:
    - `GET /health`
    - `POST /internal/sync-role` — called by the **site** (beezy-vip,
      `lib/discord-sync.ts`, env `BEEZY_BOT_SYNC_URL`) when a subscription
      changes: persists the member's tier in SQLite, then grants/revokes the
      paid Discord roles immediately. The site treats it as best-effort and
      never retries.
    - `POST /internal/post-message` — called by the **mlb-betting pipeline**
      (`mlb_core/alerts/discord_routes.py`, env `BEEZY_BOT_URL` on the
      `mlb-betting` service and in several `deploy/setup_*.sh` job scripts)
      to post EV alerts, sport cards, free plays, recaps and ops alerts **as
      the bot user** into allowlisted channels, including daily threads and
      @mentions of GamblyBot / Playbook (they only act on real bot messages —
      this is the one-touch slip path). Both internal routes require the
      `X-Beezy-Secret` header (constant-time compared).
    - On any post-message failure the pipeline **falls back to Discord
      webhooks**: the alert still lands, but as a webhook message the slip
      bots cannot read, with no mentions and no daily thread.

### State it holds

- **SQLite file** (`node:sqlite`): tables `guild_settings`, `warnings`,
  `mod_logs`, `member_links` (Discord user ↔ email / Clerk id / tier /
  sport choice). On Cloud Run this file lives on the container filesystem —
  **it is ephemeral today and is wiped on every deploy/restart** (7 revisions
  since Oct 16). `member_links` re-populates from the site's sync calls;
  moderation history and guild settings do not. The bot's own README says
  exactly this and suggests a mounted volume + `DB_PATH` if persistence is
  wanted. Nobody set that up.
- **In-memory only**: antispam/mention trackers (20–30 s windows), Gemini
  per-user rate-limit and history windows (1 h), slip-bot ID cache (10 min).
  All safe to lose on restart.
- No other database, bucket, or file state. Outbound calls only: Discord
  gateway + REST, `api.beezy.fyi`, Gemini API.

### Restart behavior today

Process death → Cloud Run starts a fresh instance (min 1). discord.js
auto-reconnects and resumes the gateway session on transient drops while the
process lives; the code handles SIGTERM/SIGINT gracefully (closes HTTP,
destroys the client). A cold start re-logins and re-registers commands.

## 2. The VM as a host (measured Nov 16, 2026)

- This VM already runs 24/7. Node **v24.22.1** is installed (bot needs
  ≥ 22.5 — satisfied; the bot's README says it is tested on 22.x and 26).
  173 GB free disk. RAM is the tight resource: ~7.9 GB total, ~0.9 GB free at
  check time, 1 GB swap partially used. The bot's Cloud Run cap is 512 MiB
  and a single-guild discord.js bot typically runs 100–250 MB, so it fits,
  but the host has little headroom (see risks).
- **Outbound network: all egress goes through the hatch egress proxy**
  (`http_proxy`/`https_proxy` env, `NODE_USE_ENV_PROXY=1`). Direct egress is
  blocked — a direct TLS connection to `gateway.discord.gg:443` fails with a
  TLS interception error. Verified live during this research:
  - HTTPS via the proxy to `discord.com` and `gateway.discord.gg`: works.
  - A raw `ws` websocket to the gateway **direct** fails; **via an explicit
    proxy agent it connects** (~600 ms).
  - Node 24's built-in (undici) WebSocket with `NODE_USE_ENV_PROXY=1` in the
    environment: **connected to `wss://gateway.discord.gg` and received the
    gateway Hello frame**; with the variable off, it failed. This matters
    because discord.js 14.27's `@discordjs/ws` prefers the global WebSocket
    when available, and its REST layer uses global fetch — both honor the env
    proxy. Expected result: **the bot runs on this VM with zero code
    changes**, as long as its process is launched with `NODE_USE_ENV_PROXY=1`
    and the proxy env vars present. (Verified to the Hello frame; a full
    authenticated login is a staging step in the move plan, not something
    this read-only research could do.)
- **Inbound network: the VM has no public inbound route.** Nothing on the
  open internet can reach its :8080. This is the one hard problem (see §3).
  Tailscale is installed but its login has **expired** ("approval link
  expired — disconnect and connect again"), so Tailscale Funnel is not
  currently available either.
- **Supervision options**:
  - systemd 255 is present, is PID 1, and we run as root with passwordless
    sudo. But almost nothing runs under it here, and whether hand-made units
    in `/etc/systemd/system` survive this VM's replacement/reboot cycle is
    unverified — durable state on this box lives in `~/workspace`.
  - The **established pattern** on this VM is a `run.sh` supervisor loop
    (flock single-instance guard, restart child on exit, append to a log
    file) plus a **Muse health-check cron** that restarts the supervisor
    when it is gone: the iMessage agent uses exactly this (health check every
    5 min) and the Action Network backfill chainer likewise (every 30 min).
    Per the Nov 16 record, the chainer died ~8 times in one day of repeated
    VM reboots and the health check restarted it every time. This pattern is
    proven on this host; the spec uses it.
- **This VM does reboot, and today was a bad day.** During this research the
  VM rebooted at ~21:06 UTC (15:06 CT): uptime reset to zero, `/tmp` was
  wiped, and a running test was killed mid-flight. `~/workspace` survived.
  The reboot-gap risk in §5 is priced from this, not from theory.

## 3. Target state

- Bot runs on the VM from a dedicated checkout, `~/workspace/beezy-discord-bot/`
  (a clean clone of the repo's `discord-bot/`, so deploys never touch the
  shared `mlb-betting-main` working copy).
- Supervised by `run.sh` (flock guard, restart-on-exit, log to
  `~/workspace/beezy-discord-bot/bot.log`) + a Muse health-check cron every
  5 min modeled on `imessage-agent-health`: it checks the supervisor, checks
  `GET http://localhost:8080/health`, checks the bot process RSS, restarts
  what is dead, and **posts an ops alert whenever it restarts the bot** (so
  every gap is visible, not silent).
- Node launched with `--max-old-space-size=384` and `NODE_USE_ENV_PROXY=1`
  plus the proxy env vars baked into `run.sh` (a cron/systemd-launched
  process does not inherit this shell's environment — the vars must be set
  explicitly or the gateway login fails).
- `DB_PATH=~/workspace/beezy-discord-bot/data/beezy-bot.db` — for the first
  time the bot's SQLite **persists** across restarts (member links, guild
  settings, warnings, mod logs). Strictly better than today. Optional: the
  health cron copies the .db to the mlb-data bucket daily as a backup.
- Secrets: fetched at process start from Secret Manager with the gcloud CLI
  already on this VM (`~/google-cloud-sdk/bin/gcloud secrets versions access
  latest`), using Luc's existing ADC login — the same identity pattern the
  backfill chainer already runs under. Values are exported into the process
  environment only, **never written to disk**. If a fetch fails, `run.sh`
  exits and the supervisor retries; the health cron's ops alert fires. (The
  plain env vars — CLIENT_ID, GUILD_ID, OWNER_ID, BETTING_API_URL, SITE_URL —
  are not secret and live in `run.sh` / a non-secret env file.)
- **Inbound route (the gating piece):** the bot's :8080 must be reachable by
  two outside callers — Vercel (site sync-role) and Cloud Run (post-message).
  Ranked options:
  1. **Tailscale Funnel** — binary already installed; Luc re-approves this VM
     on his tailnet once, Funnel publishes
     `https://<host>.<tailnet>.ts.net` → localhost:8080 over HTTPS. Free,
     stable URL, no DNS changes. The endpoints already require the shared
     secret header, and the allowlisted-channel design caps the blast radius.
  2. **Cloudflare Tunnel** — also free and stable, but it needs a domain
     whose DNS is on Cloudflare; beezy.fyi's DNS is on Vercel, so this means
     moving DNS or using another domain. More disruptive than option 1.
  3. Not viable: quick/ephemeral tunnels (URL changes on every restart, and
     both callers have the URL configured statically), or dropping the HTTP
     surface (sync-role has no fallback — paid role sync would silently
     stop; see risks).
- Callers repointed at cutover: `BEEZY_BOT_URL` on the `mlb-betting` service
  and in the `deploy/*.sh` defaults, and `BEEZY_BOT_SYNC_URL` in the site's
  Vercel env — all to the tunnel URL.
- Logs: `bot.log` on disk (tail/grep), plus the health cron's restart alerts
  in the ops channel. No more Cloud Logging for this service — acceptable;
  the log file persists in `~/workspace`.

## 4. Move plan (when Luc says go)

Staging first — all of it reversible, Cloud Run untouched:

1. Clone the repo to `~/workspace/beezy-discord-bot/`, check out the same
   commit Cloud Run is running, `npm ci --omit=dev`.
2. Write `run.sh` (flock guard, env incl. `NODE_USE_ENV_PROXY=1` + proxy
   vars, secrets fetched from Secret Manager at start, `DB_PATH` set,
   `--max-old-space-size=384`, restart loop with 5 s backoff) — modeled on
   `~/workspace/luc-imessage-agent/run.sh`.
3. **Gateway login test with the real token while Cloud Run is still the
   live bot is NOT safe** (two live gateway sessions double-handle events).
   Instead: first do a no-token smoke test (process starts, HTTP /health
   answers, login fails cleanly with the expected error), then schedule the
   real login test inside the cutover window (step 6).
4. Luc re-approves the VM in Tailscale; enable Funnel for port 8080; verify
   from outside (a `curl` to `/health` via the Funnel URL from the GCP side,
   e.g. a Cloud Shell or a one-off Cloud Run job) that the route answers.
5. Create the health-check cron (5 min, ops alert on restart).

Cutover (pick a quiet window — no game slate in progress):

6. Stop the VM bot if running; set Cloud Run `beezy-discord-bot`
   min-instances to 0 (this ends the $6.90 rent from this moment and stops
   the old bot's gateway session).
7. Start the VM bot via `run.sh`; watch `bot.log` for `Logged in as …` and
   the command-registration line. (This is the real-token login test; if it
   fails, rollback is step R1 and takes ~2 minutes.)
8. Repoint callers: update `BEEZY_BOT_URL` on `mlb-betting` (and the
   `deploy/*.sh` defaults) and `BEEZY_BOT_SYNC_URL` in Vercel to the Funnel
   URL.
9. Verify end to end: a test post-message lands as a bot message in
   #ops-alerts; a test sync-role for Luc's own account applies the expected
   role; run `/ev` and `/ask` in Discord; confirm #welcome/automod are live
   by sending a test message.
10. Leave the Cloud Run service in place at min-instances 0 for a 2-week
    trial (costs ~$0 idle; nothing will call it once callers are repointed).
    After a clean trial, delete the service and note the deletion in the
    OPS-15 registry entry.

Deploy/update flow after the move: `git pull` in the VM checkout → `npm ci`
→ kill the node child; `run.sh` restarts it on the new code. Rollback of a
bad deploy is `git checkout <prev>` + the same restart. Faster and cheaper
than a Cloud Run source deploy.

## 5. Risks, priced plainly

1. **Reboot gaps (the main risk).** This VM rebooted repeatedly on Nov 16 —
   the backfill chainer died ~8 times that day, and this research session
   itself lost a test to a reboot at 15:06 CT. The health-check pattern
   recovered the chainer every time, and it would recover the bot the same
   way: expected downtime per reboot is the boot time plus up to 5 minutes
   until the health check fires plus ~30 s to log in — **roughly 3–10
   minutes per event, so on a day like Nov 16, plausibly 30–80 minutes of
   cumulative bot downtime, arriving without warning.** In a normal month
   with no reboots, downtime is ~zero. What a gap actually costs:
   - Slash commands and @mentions during the gap: no response. Nothing
     queues; users just see the bot as offline.
   - Moderation/welcome: Discord does not replay events missed while the
     bot is fully disconnected. A spam burst inside a gap is not auto-banned
     until the bot is back (and the triggering messages are already past).
   - Post-message during a gap: **alerts still post** via the webhook
     fallback — but as webhook messages, so GamblyBot/Playbook cannot build
     one-touch slips from them and there are no daily threads. Degraded,
     not lost.
   - Sync-role during a gap: the sharp edge. The site fires once and never
     retries, so a subscription change inside a gap leaves that member's
     Discord roles stale until their next sync event or a manual re-sync.
     Low frequency (subscription changes are rare), and the health cron's
     restart alert tells us a gap happened so a manual re-sync can be run —
     but it is a real, accepted failure mode of the move, not a solved one.
   - The SQLite DB is **not** at risk from reboots: it lives in
     `~/workspace`, which survives them (verified today).
2. **Inbound route dependency.** If the tunnel (Funnel) is down while the
   bot is up, the gateway side works but sync-role fails silently at the
   site and post-message degrades to webhooks. The health check must
   therefore probe the **public** Funnel URL, not just localhost. Funnel
   also depends on Luc's Tailscale account staying connected to this VM —
   a new dependency Cloud Run did not have.
3. **Host memory pressure.** The VM had ~0.9 GB free at check time. A bot
   leak or a heavy host day could OOM the bot — or, worse, the bot could
   add pressure to the agent's own host. Mitigated by the 384 MB heap cap
   and the health cron's RSS check/restart, but the headroom is genuinely
   thin and worth watching for the first weeks.
4. **Egress proxy dependency.** The bot reaches Discord, the betting API
   and Gemini only through the hatch egress proxy, via env vars that must
   be set in `run.sh`. If the proxy is down (it has refused connections
   before, per the iMessage agent's history), the bot is down even though
   the VM is up — the same failure class the iMessage agent already lives
   with. discord.js reconnects on its own when the proxy recovers.
5. **Secret-fetch dependency.** Restart requires Luc's gcloud ADC login on
   this VM to still be valid (the chainer already depends on the same
   login). If it expires while the bot needs a restart, the bot stays down
   until the login is refreshed. Same exposure as existing VM workloads,
   not a new class of risk.
6. **Losing Cloud Run's isolation.** On the VM the bot shares a host with
   the agent runtime and other workloads; a bot bug can no longer be
   contained by a container boundary. The bot is small, dependency-light
   (discord.js + dotenv) and single-guild, so this is a modest, accepted
   trade — but it is a trade.

## 6. Saving

- **~$6.88–6.90/mo, ~$83/yr** — the entire Cloud Run min-instance rent goes
  away. Marginal cost on the VM is $0 (already always-on; Tailscale Funnel
  and the health-check cron are free).
- Plain framing: this is ~1.4% of the $500/mo self-funding hurdle. It is
  worth doing because the effort is a few hours and the supervision pattern
  is already proven on this host — not because it moves the hurdle by
  itself. The move also buys one real improvement for free: the bot's
  SQLite state persists for the first time.

## 7. Verdict

**Move, with conditions.** All five must hold:

1. **Inbound first.** A stable public HTTPS route to the VM's :8080 is live
   and verified from outside (Tailscale Funnel preferred; Cloudflare Tunnel
   if Luc would rather move a domain) **before** cutover, and the health
   check probes that public URL. Without this, do not move — sync-role
   would silently stop working.
2. **Established supervision only.** `run.sh` + flock + 5-minute
   health-check cron with an ops alert on every restart. No systemd units
   (unproven persistence on this VM), no bare `nohup`.
3. **Secrets from Secret Manager at start**, env-only, via the existing
   gcloud login; nothing secret written to disk.
4. **Cutover in a quiet window** with the §4 verification list run end to
   end (bot-authored test alert, role sync on Luc's account, one slash
   command), and the Cloud Run service kept at min-instances 0 as the
   rollback path for a 2-week trial before deletion.
5. **Luc accepts the reboot-gap cost in §5.1 as priced** — including the
   sync-role staleness edge — in exchange for ~$6.90/mo and a persistent
   bot database.

### Rollback (any time in the trial)

R1. `gcloud run services update beezy-discord-bot --min-instances 1`
    (old bot is logged back in within ~a minute; the service config was
    never changed).
R2. Repoint `BEEZY_BOT_URL` / `BEEZY_BOT_SYNC_URL` back to
    `https://beezy-discord-bot-628109313129.us-central1.run.app`
    (and `…/internal/sync-role` for the site).
R3. Stop the VM bot (`pkill` the supervisor) so only one gateway session
    exists. Total rollback time: a few minutes. The VM-side SQLite is a
    superset of what Cloud Run ever kept, and `member_links` re-syncs from
    the site anyway, so no state migration is needed in either direction.


---

## 8. Execution note — Nov 16, 2026 (Luc approved the move: "Yes do all of that")

**Outcome: staging complete; cutover blocked on Luc's one Tailscale step (below).
The bot still runs on Cloud Run, untouched. No saving has started yet — the
~$6.90/mo starts at cutover, when Cloud Run min-instances goes to 0.**

### Done and verified

- **Checkout**: `~/workspace/beezy-discord-bot/` — sparse clone of
  lmaynor/mlb-betting at HEAD `aa7a30e` (Nov 16). Code parity with the live
  service is proven, not assumed: the last commit touching `discord-bot/` is
  `a479f63` (Oct 21, 2026), which was current at the Oct 22 Cloud Run deploy,
  and the diff of `discord-bot/` between that state and HEAD is empty.
  `npm ci --omit=dev` done (26 packages). No `.env` file exists in the
  checkout (only `.env.example`).
- **Supervisor**: `~/workspace/beezy-discord-bot/run.sh`, modeled on the
  iMessage agent's: flock single-instance guard on `.run.lock`, restart loop
  with 5 s backoff, log to `bot.log` in the checkout root. It bakes in the
  plain env exactly as the Cloud Run service has it (CLIENT_ID, GUILD_ID,
  OWNER_ID, BETTING_API_URL, SITE_URL — read from the live service), sets
  `NODE_USE_ENV_PROXY=1` plus the proxy vars (runtime-provided when present;
  the credential-less `http://hatch-egress-proxy:3128` as fallback — verified
  working from this host with a 200 from discord.com, so no credential is
  written to disk), caps the heap at 384 MB, and sets
  `DB_PATH=~/workspace/beezy-discord-bot/data/beezy-bot.db` so the SQLite
  state persists for the first time. Secrets (all four) are fetched from
  Secret Manager at every child start via this VM's existing gcloud login
  and exist only in the process environment — never written to disk; a
  failed fetch logs and retries in 30 s instead of starting the bot.
  All four secret fetches were test-verified from this VM (non-empty
  responses; values discarded unprinted).
- **Smoke test (spec step 3) PASSED**: the bot was run directly with a dummy
  token (Cloud Run still the only live gateway session). It started,
  `GET /health` answered `{"ok":true,"bot":null}`, the SQLite schema
  initialized at a throwaway path, and login then failed cleanly with
  Discord's own "An invalid token was provided" — i.e. the full outbound
  path (proxy → Discord auth) works from the VM. Exit code 1, port 8080
  released afterward, throwaway DB deleted.
- **Health-check cron created**: `discord-bot-health`, every 5 min, modeled
  on `imessage-agent-health` (pgrep bracket trick, setsid detached restart,
  daily-log note plus one short chat line on any restart; also probes the
  public Funnel URL once `funnel.url` exists, and restarts a node child
  whose RSS exceeds ~500 MB). **It is gated on the marker file
  `~/workspace/beezy-discord-bot/ARMED`, which does not exist** — until
  cutover creates it, every firing is a silent no-op and the cron can never
  start the VM bot early (which would double the gateway session).
- **Cloud Run verified untouched** after all staging: `beezy-discord-bot`,
  min 1 / max 1, revision `beezy-discord-bot-00007-hxx`, 100% traffic.

### The one step waiting on Luc (exactly this)

The VM's Tailscale login had expired, as the spec found. The stale state was
reset (`tailscale down`, then `tailscale up`) and the daemon is now waiting
in "Not connected" state on a fresh approval link:

**Luc: open https://login.tailscale.com/a/g1eba01f80ef34fa6 , sign in with
your Tailscale account, and approve this device.** That is the whole step.
(If the link has expired by the time he opens it, say the word and a fresh
one takes a minute to mint.) One possible second click in the same sitting:
Funnel has to be permitted for this device in the tailnet — if the admin
console offers HTTPS/Funnel settings for the machine (Machines page →
this device; or the DNS page's HTTPS toggle), enable them. If anything in
the console is unclear, stop and ask; do not improvise around the tailnet.

### Remaining cutover checklist (runs once Luc approves)

Chosen window: **the first weekday morning after approval, ~06:30–07:30 CT**
— no NBA/NHL slate in progress (games are evenings), MLB is in the
offseason, and subscription changes (the one-shot, never-retried sync-role
calls) are at their daily scarcest, which minimizes the sharp-edge exposure
in §5.1. Expected duration ~15 minutes.

1. Enable Funnel for port 8080 (`tailscale funnel 8080`), record the public
   URL in `~/workspace/beezy-discord-bot/funnel.url`, verify `GET /health`
   on it from outside (from the GCP side).
2. Set Cloud Run `beezy-discord-bot` min-instances to 0 (the $6.90 rent
   ends here; the old bot's gateway session ends with it).
3. Start the VM bot: `setsid nohup bash ~/workspace/beezy-discord-bot/run.sh
   > /dev/null 2>&1 < /dev/null &`; watch `bot.log` for `Logged in as …`
   plus the command-registration line. (This is the real-token login test;
   on failure, rollback R1 in §7 takes ~2 minutes.)
4. Create `~/workspace/beezy-discord-bot/ARMED` (arms the health cron).
5. Repoint callers to the Funnel URL: `BEEZY_BOT_URL` on the `mlb-betting`
   Cloud Run service and in the `deploy/*.sh` defaults;
   `BEEZY_BOT_SYNC_URL` in the site's Vercel env.
6. End-to-end verification per spec §4 step 9: bot-authored test post to
   #ops-alerts, test sync-role on Luc's own account, `/ev` and `/ask` live,
   automod/welcome alive.
7. Leave the Cloud Run service at min-instances 0 as the rollback path for
   the 2-week trial (idle cost ~$0); delete it after a clean trial and note
   the deletion in the OPS-15 registry row.
