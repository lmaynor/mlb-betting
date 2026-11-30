#!/bin/bash
# kalshi-quoter-1 startup script (idempotent; runs every boot).
# SPEED PACKAGE quoter host. Brings up: swap, persistent journald, Python
# 3.12, the quoter directory layout, the secrets-fetch helper, the runner
# wrapper, and the two systemd units. It deliberately does NOT enable or
# start the quoter: the swap procedure in quoter-host/README.md does that,
# once, after the dev-VM runner is verified down.
set -x

# ---------- deploy race guard (recorder lesson, 2026-11-26) ----------
# On reboot the units could start before this script rewrites their files;
# a process re-reading its own script mid-rewrite crashes. Stop the units
# BEFORE any rewrite; nothing in this script starts the quoter at the end.
systemctl stop kalshi-quoter.service kalshi-quoter-secrets.service 2>/dev/null || true

# ---------- swap (2 GB; e2-small has 2 GB RAM) ----------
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

# ---------- packages (Ubuntu 24.04 ships Python 3.12, the repo's pin) ----------
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y python3 python3-venv ca-certificates

# ---------- layout ----------
install -d -m 755 /opt/kalshi-quoter /opt/kalshi-quoter/releases
install -d -m 750 /var/lib/kalshi-quoter /var/log/kalshi-quoter

# ---------- secrets helper (atomic write: .new then rename) ----------
cat > /usr/local/bin/quoter_secrets.py.new <<'PYEOF'
#!/usr/bin/env python3
"""Fetch the two Kalshi production secrets into tmpfs for the quoter.

Runs as the kalshi-quoter-secrets.service oneshot on kalshi-quoter-1.
Uses the instance service account (metadata-server token) and the Secret
Manager REST API; stdlib only. Secret VALUES are never printed or logged;
only lengths are reported. The key ID is length-checked at exactly 36
characters (the Nov 25, 2026 one-byte-corruption lesson): any other length
fails the unit and the quoter never starts.

Outputs (mode 600, in the tmpfs RuntimeDirectory /run/kalshi-quoter):
  key_id                          the Kalshi production API key ID
  kalshi-prod-private-key.pem     the Kalshi production RSA private key
"""
import base64
import json
import os
import sys
import urllib.request

PROJECT = "concrete-crow-445205-m4"
OUT_DIR = "/run/kalshi-quoter"
META = "http://metadata.google.internal/computeMetadata/v1"
SECRETS = {
    "kalshi-prod-api-key-id": "key_id",
    "kalshi-prod-private-key": "kalshi-prod-private-key.pem",
}


def token() -> str:
    req = urllib.request.Request(
        META + "/instance/service-accounts/default/token",
        headers={"Metadata-Flavor": "Google"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["access_token"]


def access_secret(tok: str, name: str) -> bytes:
    url = (
        "https://secretmanager.googleapis.com/v1/projects/%s/secrets/%s"
        "/versions/latest:access" % (PROJECT, name)
    )
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)["payload"]["data"]
    return base64.b64decode(payload)


def write_atomic(path: str, data: bytes) -> None:
    tmp = path + ".new"
    with open(tmp, "wb") as f:
        f.write(data)
    os.chmod(tmp, 0o600)
    os.rename(tmp, path)


def main() -> int:
    tok = token()
    os.makedirs(OUT_DIR, mode=0o700, exist_ok=True)
    for name, fname in SECRETS.items():
        raw = access_secret(tok, name)
        write_atomic(os.path.join(OUT_DIR, fname), raw)
        print("fetched %s: %d bytes (value not logged)" % (name, len(raw)))
    key_id = open(os.path.join(OUT_DIR, "key_id"), encoding="utf-8").read().strip()
    if len(key_id) != 36:
        print(
            "REFUSING: kalshi-prod-api-key-id length is %d, expected 36" % len(key_id),
            file=sys.stderr,
        )
        return 1
    pem = open(
        os.path.join(OUT_DIR, "kalshi-prod-private-key.pem"), encoding="utf-8"
    ).read()
    if "-----BEGIN" not in pem or "PRIVATE KEY-----" not in pem:
        print("REFUSING: kalshi-prod-private-key does not look like a PEM", file=sys.stderr)
        return 1
    print("secret checks passed: key id 36 chars, PEM shape ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
PYEOF
chmod 755 /usr/local/bin/quoter_secrets.py.new
mv /usr/local/bin/quoter_secrets.py.new /usr/local/bin/quoter_secrets.py

# ---------- runner wrapper (atomic write) ----------
cat > /usr/local/bin/run-quoter.sh.new <<'SHEOF'
#!/bin/bash
# run-quoter.sh — ExecStart wrapper for kalshi-quoter.service.
# Reads the key ID fetched into tmpfs by kalshi-quoter-secrets.service,
# length-checks it (36 chars; the value is never logged), exports the same
# env contract as the dev-VM fill-test runner, and execs the quoter from
# the release the /opt/kalshi-quoter/current symlink points at.
set -eu

KEY_ID="$(cat /run/kalshi-quoter/key_id)"
if [ "${#KEY_ID}" -ne 36 ]; then
  echo "run-quoter: key id length check failed (got ${#KEY_ID}, expected 36); refusing to start" >&2
  exit 1
fi
export KALSHI_PROD_KEY_ID="$KEY_ID"
export KALSHI_PROD_PRIVATE_KEY_PATH=/run/kalshi-quoter/kalshi-prod-private-key.pem
export KALSHI_PROD_QUOTES_ARMED=1
export KALSHI_RFQ_FILL_TEST_ENABLE=1
export KALSHI_RFQ_LIVE=1
export GCS_BUCKET=concrete-crow-445205-m4-mlb-data
export MLB_GCS_BUCKET=concrete-crow-445205-m4-mlb-data
export GOOGLE_CLOUD_PROJECT=concrete-crow-445205-m4

cd /opt/kalshi-quoter/current
exec /opt/kalshi-quoter/current/.venv/bin/python scripts/kalshi_rfq_fill_test.py live \
  --sizing-mode caps_only_test \
  --quote-ttl-sec 300 \
  --tier-a-per-quote-cap 125 \
  --aggregate-cap 271 \
  --db /var/lib/kalshi-quoter/fill_test_ledger.sqlite \
  --decision-log /var/log/kalshi-quoter/fill_test_decisions.jsonl \
  --decision-log-prefix Kalshi/rfq_fill_test/decisions \
  --espn-base-url https://site.web.api.espn.com
SHEOF
chmod 755 /usr/local/bin/run-quoter.sh.new
mv /usr/local/bin/run-quoter.sh.new /usr/local/bin/run-quoter.sh

# ---------- systemd units (atomic writes) ----------
cat > /etc/systemd/system/kalshi-quoter-secrets.service.new <<'UNITEOF'
[Unit]
Description=Fetch Kalshi production secrets into tmpfs for the RFQ quoter
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
RuntimeDirectory=kalshi-quoter
RuntimeDirectoryMode=0700
ExecStart=/usr/local/bin/quoter_secrets.py
UNITEOF
mv /etc/systemd/system/kalshi-quoter-secrets.service.new /etc/systemd/system/kalshi-quoter-secrets.service

cat > /etc/systemd/system/kalshi-quoter.service.new <<'UNITEOF'
[Unit]
Description=Kalshi RFQ fill-test quoter (SPEED PACKAGE host; start ONLY via the swap procedure in quoter-host/README.md)
Requires=kalshi-quoter-secrets.service
After=network-online.target kalshi-quoter-secrets.service
Wants=network-online.target

[Service]
Type=simple
ExecStart=/usr/local/bin/run-quoter.sh
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
UNITEOF
mv /etc/systemd/system/kalshi-quoter.service.new /etc/systemd/system/kalshi-quoter.service

systemctl daemon-reload
# Provisioning posture: the quoter stays DISABLED and STOPPED until the
# swap procedure runs. Do not enable or start it here.
systemctl disable kalshi-quoter.service 2>/dev/null || true

date -u +%Y-%m-%dT%H:%M:%SZ > /var/lib/kalshi-quoter/startup-done
echo "kalshi-quoter-1 startup complete; quoter unit installed, disabled, stopped"
