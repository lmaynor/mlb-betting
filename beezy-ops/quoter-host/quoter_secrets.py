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
