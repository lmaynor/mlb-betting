#!/bin/bash
# kalshi-recorder-1 startup script (idempotent; runs every boot).
# Brings up: swap, persistent journald, Docker, the recorder image (via the
# mlb-data bucket, since the instance SA intentionally has no registry rights),
# a Secret-Manager fetch into tmpfs, an authcheck oneshot (Step 2 retest in a
# container), and the recorder unit, which waits for the operator start flag
# (GCS object deploy-control/kalshi-recorder-1/start) before recording.
set -x

# ---------- deploy race guard (added 2026-11-26) ----------
# On reboot the enabled units start before this script rewrites their files;
# a wrapper bash re-reading its own script mid-rewrite crashed the authcheck
# on the 2026-11-26 filter deploy. Stop the units and clear containers BEFORE
# any rewrite; this script (re)starts them at the end from the fresh files.
systemctl stop kalshi-rfq-recorder.service kalshi-rfq-authcheck.service kalshi-rfq-secrets.service 2>/dev/null || true
docker rm -f kalshi-rfq-recorder kalshi-rfq-authcheck 2>/dev/null || true

# ---------- swap (2 GB; e2-micro has 1 GB RAM) ----------
if [ ! -f /swapfile ]; then
  fallocate -l 2G /swapfile || dd if=/dev/zero of=/swapfile bs=1M count=2048
  chmod 600 /swapfile
  mkswap /swapfile
fi
swapon /swapfile 2>/dev/null || true
grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab

# ---------- persistent journald ----------
mkdir -p /var/log/journal
sed -i 's/^#\?Storage=.*/Storage=persistent/' /etc/systemd/journald.conf
systemctl restart systemd-journald || true

# ---------- packages ----------
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y docker.io python3 ca-certificates
systemctl enable --now docker

# ---------- GCS helper (stdlib python; SA token from metadata) ----------
cat > /usr/local/bin/rfq_gcs.py.new <<'PYEOF'
#!/usr/bin/env python3
import json, sys, urllib.parse, urllib.request, urllib.error

META = "http://metadata.google.internal/computeMetadata/v1"
BUCKET = "concrete-crow-445205-m4-mlb-data"

def token():
    req = urllib.request.Request(META + "/instance/service-accounts/default/token",
                                 headers={"Metadata-Flavor": "Google"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["access_token"]

def _req(url, data=None, ctype=None):
    req = urllib.request.Request(url, data=data,
                                 headers={"Authorization": "Bearer " + token()})
    if ctype:
        req.add_header("Content-Type", ctype)
    return urllib.request.urlopen(req, timeout=300)

def get(obj, out):
    url = "https://storage.googleapis.com/storage/v1/b/%s/o/%s?alt=media" % (
        BUCKET, urllib.parse.quote(obj, safe=""))
    with _req(url) as r, open(out, "wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)

def put(obj, path):
    with open(path, "rb") as f:
        data = f.read()
    url = "https://storage.googleapis.com/upload/storage/v1/b/%s/o?uploadType=media&name=%s" % (
        BUCKET, urllib.parse.quote(obj, safe=""))
    _req(url, data=data, ctype="application/octet-stream").read()

def exists(obj):
    url = "https://storage.googleapis.com/storage/v1/b/%s/o/%s" % (
        BUCKET, urllib.parse.quote(obj, safe=""))
    try:
        _req(url).read()
        return True
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return False
        raise

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "get":
        get(sys.argv[2], sys.argv[3])
    elif cmd == "put":
        put(sys.argv[2], sys.argv[3])
    elif cmd == "exists":
        sys.exit(0 if exists(sys.argv[2]) else 1)
PYEOF
mv /usr/local/bin/rfq_gcs.py.new /usr/local/bin/rfq_gcs.py
chmod +x /usr/local/bin/rfq_gcs.py

# ---------- secret fetch (SA -> Secret Manager REST -> tmpfs only) ----------
cat > /usr/local/bin/rfq-fetch-secrets.py.new <<'PYEOF'
#!/usr/bin/env python3
import base64, json, os, sys, time, urllib.request, urllib.error
sys.path.insert(0, "/usr/local/bin")
from rfq_gcs import token

PROJECT = "concrete-crow-445205-m4"

def access(name):
    url = "https://secretmanager.googleapis.com/v1/projects/%s/secrets/%s/versions/latest:access" % (PROJECT, name)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token()})
    with urllib.request.urlopen(req, timeout=60) as r:
        return base64.b64decode(json.load(r)["payload"]["data"])

def access_with_retry(name, tries=30):
    last = None
    for i in range(tries):
        try:
            return access(name)
        except Exception as e:  # IAM propagation can lag a fresh SA by ~a minute
            last = e
            print("fetch %s attempt %d failed: %r" % (name, i + 1, e), flush=True)
            time.sleep(10)
    raise RuntimeError("could not access %s: %r" % (name, last))

os.makedirs("/run/secrets", exist_ok=True)
os.chmod("/run/secrets", 0o700)
kid = access_with_retry("kalshi-prod-api-key-id")
pem = access_with_retry("kalshi-prod-private-key")
assert len(kid) == 36, "key ID length %d != 36 (gate: lengths only, value never printed)" % len(kid)
with open("/run/secrets/kalshi_key_id", "wb") as f:
    f.write(kid)
with open("/run/secrets/kalshi_private_key.pem", "wb") as f:
    f.write(pem)
os.chmod("/run/secrets/kalshi_key_id", 0o600)
os.chmod("/run/secrets/kalshi_private_key.pem", 0o600)
print("secrets fetched ok: key_id_len=%d pem_len=%d" % (len(kid), len(pem)))
PYEOF
mv /usr/local/bin/rfq-fetch-secrets.py.new /usr/local/bin/rfq-fetch-secrets.py
chmod +x /usr/local/bin/rfq-fetch-secrets.py

# ---------- authcheck wrapper (Step 2 retest inside the recorder image) ----------
cat > /usr/local/bin/rfq-run-authcheck.sh.new <<'SHEOF'
#!/bin/bash
set -u
LOG=/var/log/rfq-authcheck.log
: > "$LOG"
export KALSHI_PROD_API_KEY_ID="$(cat /run/secrets/kalshi_key_id)"
export KALSHI_PROD_PRIVATE_KEY_PEM="$(cat /run/secrets/kalshi_private_key.pem)"
docker run --rm --name kalshi-rfq-authcheck \
  -e KALSHI_PROD_API_KEY_ID -e KALSHI_PROD_PRIVATE_KEY_PEM -e BEEZY_REPO=/app \
  -v /opt/rfq-prep:/opt/rfq-prep:ro \
  gcr.io/concrete-crow-445205-m4/mlb-betting:rfq-recorder-v4-20261127intake2 \
  python /opt/rfq-prep/step2_auth_retest.py >> "$LOG" 2>&1
RC=$?
cat "$LOG"
echo "authcheck exit=$RC at $(date -u +%FT%TZ)" >> "$LOG"
python3 /usr/local/bin/rfq_gcs.py put deploy-logs/kalshi-recorder-1/authcheck.log "$LOG" || true
if [ $RC -eq 0 ]; then
  echo "PASS $(date -u +%FT%TZ)" > /tmp/rfq-auth-result.txt
  touch /run/rfq-auth-ok
else
  echo "FAIL rc=$RC $(date -u +%FT%TZ)" > /tmp/rfq-auth-result.txt
fi
python3 /usr/local/bin/rfq_gcs.py put deploy-logs/kalshi-recorder-1/authcheck-result.txt /tmp/rfq-auth-result.txt || true
exit $RC
SHEOF
mv /usr/local/bin/rfq-run-authcheck.sh.new /usr/local/bin/rfq-run-authcheck.sh
chmod +x /usr/local/bin/rfq-run-authcheck.sh

# ---------- recorder start gate ----------
cat > /usr/local/bin/rfq-wait-flag.sh.new <<'SHEOF'
#!/bin/bash
# Gate order: secrets present -> authcheck PASS marker -> operator start flag in GCS
# (the flag is created only after PR #368 is merged).
for i in $(seq 1 90); do [ -f /run/secrets/kalshi_key_id ] && break; sleep 10; done
for i in $(seq 1 120); do [ -f /run/rfq-auth-ok ] && break; sleep 10; done
[ -f /run/rfq-auth-ok ] || { echo "authcheck PASS marker never appeared; recorder will not start"; exit 1; }
for i in $(seq 1 1080); do
  if python3 /usr/local/bin/rfq_gcs.py exists deploy-control/kalshi-recorder-1/start 2>/dev/null; then
    echo "start flag found at $(date -u +%FT%TZ)"; exit 0
  fi
  sleep 20
done
echo "start flag never appeared within 6h"; exit 1
SHEOF
mv /usr/local/bin/rfq-wait-flag.sh.new /usr/local/bin/rfq-wait-flag.sh
chmod +x /usr/local/bin/rfq-wait-flag.sh

# ---------- recorder wrapper (mirrors the Cloud Run job env/args) ----------
cat > /usr/local/bin/rfq-run-recorder.sh.new <<'SHEOF'
#!/bin/bash
set -u
export KALSHI_PROD_API_KEY_ID="$(cat /run/secrets/kalshi_key_id)"
exec docker run --rm --name kalshi-rfq-recorder \
  --memory=512m --memory-swap=1536m \
  -v /run/secrets:/run/secrets:ro \
  -e GCP_PROJECT=concrete-crow-445205-m4 \
  -e GCP_REGION=us-central1 \
  -e KALSHI_RFQ_ENV=production-readonly \
  -e KALSHI_RFQ_MODE=record \
  -e KALSHI_RFQ_TAPE_PREFIX=Kalshi/rfq_tape/production \
  -e KALSHI_RFQ_MAX_UNPRICED_LEGS=16 \
  -e KALSHI_RFQ_ALLOW_SAME_GAME=1 \
  -e KALSHI_RFQ_GAME_SPORTS=nfl:nba:nhl \
  -e KALSHI_RFQ_GAME_MARKETS=h2h:spreads:totals \
  -e KALSHI_RFQ_PROP_SPORTS=nfl:nba:nhl \
  -e KALSHI_RFQ_GAME_BUDGET=120 \
  -e KALSHI_RFQ_GIT_SHA=097ef3c \
  -e MLB_GCS_BUCKET=concrete-crow-445205-m4-mlb-data \
  -e KALSHI_PROD_API_KEY_ID \
  -e KALSHI_PROD_PRIVATE_KEY_PATH=/run/secrets/kalshi_private_key.pem \
  gcr.io/concrete-crow-445205-m4/mlb-betting:rfq-recorder-v4-20261127intake2 \
  python scripts/kalshi_rfq_daemon.py --mode record --env production-readonly --max-runtime-sec 85200
SHEOF
mv /usr/local/bin/rfq-run-recorder.sh.new /usr/local/bin/rfq-run-recorder.sh
chmod +x /usr/local/bin/rfq-run-recorder.sh

# ---------- health snapshot (observability without SSH) ----------
cat > /usr/local/bin/rfq-snapshot.sh.new <<'SHEOF'
#!/bin/bash
OUT=/tmp/rfq-health.txt
{
  echo "=== $(date -u +%FT%TZ) ==="
  free -m
  df -h / | tail -1
  uptime
  docker ps --format '{{.Names}} {{.Status}}' 2>/dev/null
  docker stats --no-stream --format '{{.Name}} mem={{.MemUsage}} cpu={{.CPUPerc}}' 2>/dev/null
  echo "--- recorder journal (last 50) ---"
  journalctl -u kalshi-rfq-recorder.service -n 50 --no-pager 2>/dev/null
  echo "--- authcheck journal (last 10) ---"
  journalctl -u kalshi-rfq-authcheck.service -n 10 --no-pager 2>/dev/null
  echo "--- OOM / killed ---"
  dmesg 2>/dev/null | grep -iE 'out of memory|oom-kill|killed process' | tail -5
} > "$OUT" 2>&1
python3 /usr/local/bin/rfq_gcs.py put deploy-logs/kalshi-recorder-1/health.txt "$OUT" || true
SHEOF
mv /usr/local/bin/rfq-snapshot.sh.new /usr/local/bin/rfq-snapshot.sh
chmod +x /usr/local/bin/rfq-snapshot.sh

# ---------- control poller (stretch staging, flag-driven, idempotent) ----------
cat > /usr/local/bin/rfq-control.sh.new <<'SHEOF'
#!/bin/bash
mkdir -p /var/lib/rfq
while true; do
  if [ ! -f /var/lib/rfq/harness-staged ] && python3 /usr/local/bin/rfq_gcs.py exists deploy-control/kalshi-recorder-1/stage-harness 2>/dev/null; then
    if python3 /usr/local/bin/rfq_gcs.py get deploy-artifacts/wide-spread-harness.tar.gz /tmp/harness.tar.gz 2>/dev/null; then
      mkdir -p /opt/wide-spread
      tar -xzf /tmp/harness.tar.gz -C /opt/wide-spread && touch /var/lib/rfq/harness-staged
      echo "harness staged $(date -u +%FT%TZ)" > /tmp/harness-staged.txt
      python3 /usr/local/bin/rfq_gcs.py put deploy-logs/kalshi-recorder-1/harness-staged.txt /tmp/harness-staged.txt || true
    fi
  fi
  sleep 30
done
SHEOF
mv /usr/local/bin/rfq-control.sh.new /usr/local/bin/rfq-control.sh
chmod +x /usr/local/bin/rfq-control.sh

# ---------- artifacts: retest script + recorder image ----------
mkdir -p /opt/rfq-prep /var/lib/rfq
for i in $(seq 1 30); do
  python3 /usr/local/bin/rfq_gcs.py get deploy-artifacts/step2_auth_retest.py /opt/rfq-prep/step2_auth_retest.py && break
  sleep 10
done
if ! docker image inspect gcr.io/concrete-crow-445205-m4/mlb-betting:rfq-recorder-v4-20261127intake2 >/dev/null 2>&1; then
  for i in $(seq 1 30); do
    python3 /usr/local/bin/rfq_gcs.py get deploy-artifacts/recorder-image-20261127intake2.tar.gz /tmp/recorder-image.tar.gz && break
    sleep 10
  done
  docker load -i /tmp/recorder-image.tar.gz
  rm -f /tmp/recorder-image.tar.gz
fi

# ---------- systemd units ----------
cat > /etc/systemd/system/kalshi-rfq-secrets.service <<'UEOF'
[Unit]
Description=Fetch Kalshi recorder secrets into tmpfs (SA -> Secret Manager)
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/local/bin/rfq-fetch-secrets.py
TimeoutStartSec=600

[Install]
WantedBy=multi-user.target
UEOF

cat > /etc/systemd/system/kalshi-rfq-authcheck.service <<'UEOF'
[Unit]
Description=Kalshi RFQ Step 2 authenticated retest (on-host, read-only)
After=network-online.target docker.service kalshi-rfq-secrets.service
Wants=network-online.target
Requires=kalshi-rfq-secrets.service

[Service]
Type=oneshot
ExecStart=/usr/local/bin/rfq-run-authcheck.sh
TimeoutStartSec=1500

[Install]
WantedBy=multi-user.target
UEOF

cat > /etc/systemd/system/kalshi-rfq-recorder.service <<'UEOF'
[Unit]
Description=Kalshi RFQ tape recorder (production-readonly, record mode)
After=network-online.target docker.service kalshi-rfq-authcheck.service
Wants=network-online.target

[Service]
Type=simple
TimeoutStartSec=infinity
ExecStartPre=-/usr/bin/docker rm -f kalshi-rfq-recorder
ExecStartPre=/usr/local/bin/rfq-wait-flag.sh
ExecStart=/usr/local/bin/rfq-run-recorder.sh
ExecStop=/usr/bin/docker stop -t 30 kalshi-rfq-recorder
Restart=always
RestartSec=15
StandardOutput=journal
StandardError=journal
SyslogIdentifier=kalshi-rfq-recorder

[Install]
WantedBy=multi-user.target
UEOF

cat > /etc/systemd/system/kalshi-rfq-control.service <<'UEOF'
[Unit]
Description=Kalshi recorder control-flag poller (staging actions)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
ExecStart=/usr/local/bin/rfq-control.sh
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
UEOF

cat > /etc/systemd/system/kalshi-rfq-monitor.service <<'UEOF'
[Unit]
Description=Kalshi recorder health snapshot upload

[Service]
Type=oneshot
ExecStart=/usr/local/bin/rfq-snapshot.sh
UEOF

cat > /etc/systemd/system/kalshi-rfq-monitor.timer <<'UEOF'
[Unit]
Description=Every 3 minutes: health snapshot

[Timer]
OnBootSec=3min
OnUnitActiveSec=3min
AccuracySec=30s

[Install]
WantedBy=timers.target
UEOF

systemctl daemon-reload
systemctl enable kalshi-rfq-secrets.service kalshi-rfq-authcheck.service \
  kalshi-rfq-recorder.service kalshi-rfq-control.service kalshi-rfq-monitor.timer
systemctl start kalshi-rfq-secrets.service
systemctl start --no-block kalshi-rfq-authcheck.service
systemctl start --no-block kalshi-rfq-recorder.service
systemctl start --no-block kalshi-rfq-control.service
systemctl start kalshi-rfq-monitor.timer
echo "RFQ STARTUP COMPLETE $(date -u +%FT%TZ)"


