# VPS fallback runbook — Kalshi RFQ recorder host

Spec basis: RUL-20261125 spec, Half 1, Step 3 VPS cost case ("One dedicated single-vCPU
Ubuntu VPS ($4–$6/month flat, systemd auto-restart, persistent journald logs) hosting both
Half 1 (RFQ) and Half 2 (NBA prop shadow)... Re-run Step 2 on the VPS before proceeding").
Host research: `~/workspace/beezy/vps-shortlist-2026-11-25.md`.

Status: RUNBOOK ONLY. Nothing in here has been purchased, provisioned, or created.

## 1. Host choice

- **Primary: OVHcloud US — VPS-1 (2027 range), $4.54/mo.** 2 vCores, 4 GB RAM, 40 GB NVMe,
  unlimited traffic, daily backup included, US datacenters (Vint Hill VA / Hillsboro OR),
  IPv4 included, full root, 99.9% SLA. Confirm at checkout that the no-commitment monthly
  rate matches the $4.54 list (the shortlist's one open check; the $5.35 ceiling seen on
  the same page still wins the frame).
- **Fallback: Vultr — Cloud Compute Regular Performance 1 GB, $5.00/mo** (hourly billing
  capped at $5.00, no setup fee, many US regions) if OVHcloud checkout or capacity fails.
- OS image: Ubuntu 24.04 LTS, x86-64.

## 2. Provisioning steps (after Luc approves the purchase)

1. Order the VPS (Luc's account/card — agents do not purchase). Pick the US region closest
   to Chicago with capacity (Vint Hill VA on OVHcloud; Chicago on Vultr).
2. First login as root via the provider console; create the service user and lock down SSH:
   ```bash
   adduser --disabled-password beezy
   mkdir -p /home/beezy/.ssh && cp ~/.ssh/authorized_keys /home/beezy/.ssh/ \
     && chown -R beezy:beezy /home/beezy/.ssh && chmod 700 /home/beezy/.ssh
   # sshd: PasswordAuthentication no, PermitRootLogin no (edit /etc/ssh/sshd_config, restart ssh)
   ufw allow OpenSSH && ufw enable
   apt-get update && apt-get -y upgrade && apt-get -y install unattended-upgrades git python3-venv python3-pip
   ```
3. Persistent journald (the spec requires persistent logs; default on Ubuntu server images
   may already persist — verify, don't assume):
   ```bash
   mkdir -p /var/log/journal
   grep -q '^Storage=persistent' /etc/systemd/journald.conf || \
     sed -i 's/^#\?Storage=.*/Storage=persistent/' /etc/systemd/journald.conf
   systemctl restart systemd-journald && journalctl --disk-usage
   ```
4. Install the gcloud CLI (needed for the secret-access route in section 3):
   follow Google's apt repo install for `google-cloud-cli`, then
   `gcloud config set project concrete-crow-445205-m4`.
5. Check out the repo (post-Step-4 merge state) and build the venv:
   ```bash
   sudo -iu beezy
   git clone https://github.com/lmaynor/mlb-betting.git ~/mlb-betting   # read access via a repo-scoped credential Luc provides
   cd ~/mlb-betting && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   ```

## 3. Secret access from a non-GCP host — DECISION FOR LUC (nothing created here)

The recorder reads the Kalshi production pair from GCP Secret Manager
(`kalshi-prod-api-key-id`, `kalshi-prod-private-key`). A VPS has no GCP identity of its
own, so one of these routes must be chosen. **Recommended: route A.**

- **Route A (recommended): dedicated least-privilege service account.**
  A new SA (e.g. `rfq-recorder-vps@concrete-crow-445205-m4.iam.gserviceaccount.com`) with
  `roles/secretmanager.secretAccessor` granted on EXACTLY those two secrets and nothing
  else. One key file for it lives on the VPS at `/home/beezy/.config/gcloud/rfq-sa.json`
  (mode 0600, owned by beezy), activated once with
  `gcloud auth activate-service-account --key-file=...`. The recorder and the Step 2
  script then read secrets exactly as they do on GCP, key rotation in Secret Manager
  propagates automatically, and revoking the SA key kills VPS access without touching
  anything else. Cost: one SA + one key to custody; the key file on the VPS is the
  exposure, bounded by the two-secret grant.
  **This SA and its key do NOT exist yet. Creating them is Luc's explicit decision.**
- **Route B (no new GCP identity): env injection.** At provision time (and at every key
  rotation) someone with GCP access fetches the two values once and writes them into a
  root-owned `EnvironmentFile` (mode 0600) that the systemd unit loads; the Step 2 script
  and daemon already accept `KALSHI_PROD_API_KEY_ID` / `KALSHI_PROD_PRIVATE_KEY_PEM` from
  the environment. Simpler, but the Kalshi private key itself then sits on the VPS disk,
  and rotations are manual. Weaker than A; acceptable only as a stopgap.

Either way: the Kalshi key ID's 36-char gate in `step2_auth_retest.py` runs unchanged on
the VPS, and no credential value is ever printed or written anywhere else.

## 4. systemd unit sketch (recorder)

`/etc/systemd/system/kalshi-rfq-recorder.service`:

```ini
[Unit]
Description=Kalshi RFQ tape recorder (production-readonly, record mode)
After=network-online.target
Wants=network-online.target

[Service]
User=beezy
WorkingDirectory=/home/beezy/mlb-betting
# Route A: secrets are fetched by gcloud at runtime; nothing secret lives in this unit.
# Route B: uncomment and point at the root-owned 0600 env file instead.
# EnvironmentFile=/etc/kalshi-rfq-recorder.env
Environment=GCP_PROJECT=concrete-crow-445205-m4
Environment=KALSHI_RFQ_ENV=production-readonly
Environment=KALSHI_RFQ_MODE=record
Environment=KALSHI_RFQ_TAPE_PREFIX=Kalshi/rfq_tape/production
Environment=KALSHI_RFQ_MAX_UNPRICED_LEGS=16
Environment=KALSHI_RFQ_ALLOW_SAME_GAME=1
Environment=KALSHI_RFQ_GAME_SPORTS=nfl:nba:nhl
Environment=KALSHI_RFQ_GAME_MARKETS=h2h:spreads:totals
Environment=KALSHI_RFQ_PROP_SPORTS=nfl:nba:nhl
Environment=KALSHI_RFQ_GAME_BUDGET=120
ExecStart=/home/beezy/mlb-betting/.venv/bin/python scripts/kalshi_rfq_daemon.py --mode record --env production-readonly --max-runtime-sec 85200
Restart=always
RestartSec=15
# The daemon exits cleanly at --max-runtime-sec; Restart=always starts the next day's run.
StandardOutput=journal
StandardError=journal
SyslogIdentifier=kalshi-rfq-recorder

[Install]
WantedBy=multi-user.target
```

Enable with `systemctl enable --now kalshi-rfq-recorder`; watch with
`journalctl -u kalshi-rfq-recorder -f`. (The Cloud Run shape runs one ~23h40m execution
per day off a scheduler; under systemd, Restart=always reproduces that cadence without a
scheduler, and a crash restarts in 15 s instead of waiting for the next firing.)

Note for whoever wires credentials: the daemon's `load_credentials` accepts the production
pair as (a) env `KALSHI_PROD_API_KEY_ID` + `KALSHI_PROD_PRIVATE_KEY_PEM` (the Cloud Run
pattern), (b) env `KALSHI_PROD_API_KEY_ID` + `KALSHI_PROD_PRIVATE_KEY_PATH` pointing at a
PEM file, or (c) a dotenv file via `KEXEC_ENV_FILE`. Under route A, a thin wrapper
(ExecStartPre running the two `gcloud secrets versions access` calls into a tmpfs env
file under /run, loaded via EnvironmentFile=/run/kalshi-rfq.env, pattern (a)) keeps
values off persistent disk; build that wrapper at provision time, not before the route
is chosen.

## 5. Bring-up order on the VPS (do not skip)

1. Provision per section 2; settle the section 3 decision; wire credentials.
2. **Re-run Step 2 on the VPS** (spec requirement):
   `~/mlb-betting/.venv/bin/python ~/rfq-deploy-prep/step2_auth_retest.py`
   (copy the prep folder over; set BEEZY_REPO=~/mlb-betting). Must print PASS 20/20 from
   the VPS's own egress before anything records.
3. Start the unit; verify the first tape chunks land under
   `gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production/<day>/` and the run
   header shows tape_schema 2.
4. Only then does the Spec Step 5 24-hour clean-banking clock start (judged by banked
   rows, never by process existence).
