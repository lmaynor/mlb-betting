#!/usr/bin/env python3
"""Kalshi RFQ 400 diagnostic -- run on Luc's PC.

Reproduces the production RFQ recorder's exact signed requests from a
different machine/egress, to separate key entitlement vs host vs request
construction vs cloud-egress rejection.

What it does (4 signed GETs, nothing else):
  * GET /portfolio/balance      on api.elections.kalshi.com   (control)
  * GET /portfolio/balance      on external-api.kalshi.com    (control)
  * GET /communications/rfqs    on api.elections.kalshi.com   (recorder's request, status=open&limit=100)
  * GET /communications/rfqs    on external-api.kalshi.com    (recorder's request, status=open&limit=100)

It reads the private key file directly from a path you paste and takes the
key ID as a paste. No gcloud. It prints NO key material and NO balance
figures -- only HTTP status codes, and on an error the first ~200 chars of
Kalshi's error body.

Signing follows Kalshi's documented scheme (and our production client):
signature = sign(timestamp_ms + "GET" + "/trade-api/v2" + path), query
string excluded; RSA keys use RSA-PSS/SHA-256 with salt length = digest
length; Ed25519 keys sign directly. The key type is detected from the file.
"""

import sys
import time

try:
    import requests
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519, padding, rsa
except ImportError:
    print("Missing a Python package. Run:  pip install requests cryptography")
    sys.exit(1)

HOSTS = [
    "https://api.elections.kalshi.com/trade-api/v2",
    "https://external-api.kalshi.com/trade-api/v2",
]
PATH_PREFIX = "/trade-api/v2"


def sign(private_key, message: str) -> str:
    import base64

    if isinstance(private_key, ed25519.Ed25519PrivateKey):
        sig = private_key.sign(message.encode())
    elif isinstance(private_key, rsa.RSAPrivateKey):
        sig = private_key.sign(
            message.encode(),
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.DIGEST_LENGTH,
            ),
            hashes.SHA256(),
        )
    else:
        raise TypeError("unsupported key type: %s" % type(private_key).__name__)
    return base64.b64encode(sig).decode()


def signed_get(key_id: str, private_key, base_url: str, path: str, params=None):
    ts = str(int(time.time() * 1000))
    headers = {
        "KALSHI-ACCESS-KEY": key_id,
        "KALSHI-ACCESS-TIMESTAMP": ts,
        "KALSHI-ACCESS-SIGNATURE": sign(private_key, ts + "GET" + PATH_PREFIX + path),
    }
    return requests.get(base_url + path, headers=headers, params=params, timeout=15)


def report(label: str, resp) -> None:
    line = "%s -> HTTP %s" % (label, resp.status_code)
    if resp.status_code >= 400:
        body = " ".join((resp.text or "").split())[:200]
        line += "  error: %s" % body
    else:
        try:
            data = resp.json()
            if isinstance(data, dict) and "rfqs" in data:
                line += "  (rfqs returned: %d)" % len(data.get("rfqs") or [])
            elif isinstance(data, dict) and "balance" in data:
                line += "  (balance field present)"
        except ValueError:
            pass
    print(line)


def main() -> None:
    key_path = input("Paste the full path to your Kalshi private key file (.pem or .txt): ").strip().strip('"').strip("'")
    key_id = input("Paste your Kalshi API key ID: ").strip()

    with open(key_path, "rb") as f:
        private_key = serialization.load_pem_private_key(f.read(), password=None)
    kind = "Ed25519" if isinstance(private_key, ed25519.Ed25519PrivateKey) else "RSA"
    print("Key loaded OK (type: %s). Key material is never printed.\n" % kind)

    for base in HOSTS:
        host = base.split("//", 1)[1].split("/", 1)[0]
        try:
            report("%s  GET /portfolio/balance" % host,
                   signed_get(key_id, private_key, base, "/portfolio/balance"))
        except Exception as e:  # noqa: BLE001 -- report and continue to the next call
            print("%s  GET /portfolio/balance -> REQUEST FAILED: %r" % (host, e))
        try:
            report("%s  GET /communications/rfqs" % host,
                   signed_get(key_id, private_key, base, "/communications/rfqs",
                              params={"status": "open", "limit": 100}))
        except Exception as e:  # noqa: BLE001
            print("%s  GET /communications/rfqs -> REQUEST FAILED: %r" % (host, e))

    print("\nDone. Copy this whole output and send it back.")


if __name__ == "__main__":
    main()
