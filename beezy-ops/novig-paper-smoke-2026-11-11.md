# Novig paper job wiring + signed smoke test (Nov 11, 2026)

Authorized by Luc, Nov 11, 2026: "Wire the paper job on Cloud Run and run the signed smoke test."

## Verdict

**All three questions the smoke test existed to answer are answered YES:**

1. **Signature valid.** POST /v3/echo, Novig's own signature-check route, returned HTTP 200. The repo's NOVIG-V3 signer (`ev/novig/signing.py` + `ev/novig/client.py`, used unchanged) produces signatures Novig accepts.
2. **Location check passed.** No 451 on any route. Signed account routes answered normally from Cloud Run us-central1 datacenter egress.
3. **Key scope is MANAGEMENT.** The stored key read the account-wide paper wallet balance and the subaccounts list (HTTP 200 on both). A trading key cannot do either. The subaccounts list shows **1 subaccount already present** on the paper account.

One step failed for an understood, non-credential reason: the unsigned server-time read (detail below).

## The job

| Field | Value |
|---|---|
| Job name | `novig-paper-smoke` (new, one-off; no scheduler) |
| Region | us-central1 |
| Image | `gcr.io/concrete-crow-445205-m4/mlb-betting-feeds@sha256:baa92cebb9472fe2bdad4ebe98156ffce04a20f480b42951e778a1df35555e57` (the current feeds image; `ev/novig/` is byte-identical between this image's build commit `e52092d` and current main `2c20d87f`, so no new build was needed) |
| Service account | `mlb-betting-sa@concrete-crow-445205-m4.iam.gserviceaccount.com` |
| Retries / timeout | max-retries 0, task timeout 300s, 1 task |
| Execution | `novig-paper-smoke-ps5g2` — completed successfully, container exit(0) |

`novig-shadow-nfl` and every other job were left untouched. No repo code was changed and no PR was opened: the smoke driver is a one-off script carried in the job's args (base64 bootstrap) that constructs the repo's `NovigClient("paper", ...)` directly. Full driver source is in the appendix.

### Secret wiring

Mirrors the `mlb-kalshi-rfq-recorder-demo` pattern (same service account, secrets via Secret Manager):

- `NOVIG_PAPER_KEY_ID` ← env var from secret `novig-paper-key-id` (version `latest`).
- The PEM is mounted as a secret volume file at `/secrets/novig/paper.pem`, and `NOVIG_PAPER_PRIVATE_KEY_PATH=/secrets/novig/paper.pem` points the code at it, exactly the indirection `ev/novig/setup.py` already uses (it reads the key ID + a key file path).
- No new IAM grant was needed: `mlb-betting-sa` already holds project-level `roles/secretmanager.secretAccessor`, which covers both secrets.
- In-job setup checks (status only, no key material logged): key ID present, PEM file 119 bytes (the exact size of an Ed25519 PKCS8 PEM), loaded key type `Ed25519PrivateKey` — matching the client's Ed25519-only signer.

## Per-step results (execution novig-paper-smoke-ps5g2)

| Step | Call | Result |
|---|---|---|
| (a) Server time / skew | `GET /v3/time`, sent unsigned | **FAIL — HTTP 401, code `SIGNATURE_REJECTED`, message "novig-key-id header is required"** |
| (b) Signature check | `POST /v3/echo`, signed | **PASS — HTTP 200** |
| (c1) Wallet balance | `GET /v3/account/balance`, signed | **PASS — HTTP 200** |
| (c2) Subaccounts list | `GET /v3/account/subaccounts`, signed | **PASS — HTTP 200, subaccount_count = 1** |

### About the step (a) failure

The driver sent the time read unsigned, on the reasonable assumption that a clock endpoint is public. On the paper host it is not: Novig demands the key-id header there too, and said so precisely (401 `SIGNATURE_REJECTED`, missing-header message). This is a driver design artifact, not a credential, signature, or location failure — steps (b) and (c) prove the same key, signer, and egress path work, and the signed calls that followed in the same run are all timestamped within Novig's ±30s window, which bounds the real skew as acceptable. The one-line fix, if a skew number is ever wanted, is to sign the time request like the others. The job was not re-run for this; the run's purpose was classification, and every classification is settled.

## Location-check verdict

**PASSED.** Novig's signed routes run location checks that can return 451. None did. us-central1 (Google datacenter egress, Iowa) is accepted by the paper host for signed account routes. The 451 question that blocked committing to a GCP-hosted Novig executor is closed for paper; production egress behavior remains untested by design (production is refused in code and out of scope).

## The named follow-on: real paper order placement

The management key **cannot place orders**, by Novig's design. Placing paper orders requires the trading-subaccount step, which was explicitly out of scope here and has **not** been done:

1. **Check the existing subaccount first.** The account already lists 1 subaccount. Whether it has a usable trading key is unknown from this smoke test; its trading PEM is not in Secret Manager. If Luc created it in the web UI, its key may exist only there.
2. **Open a trading subaccount** (repo: `python -m ev.novig.setup open-subaccount`, or an equivalent one-off Cloud Run job). This generates a **fresh Ed25519 trading keypair locally**, registers only the public half via `POST /v3/account/subaccounts` signed by the management key, and receives a trading key ID. (This is also the moment the client's documented trap applies: Novig POSTs have no idempotency, so a registration is never blindly retried.)
3. **Store the trading pair in Secret Manager** under its own names (suggested: `novig-paper-trading-key-id` / `novig-paper-trading-private-key`) and wire them into a separate execution job the same way this one was wired (`NOVIG_PAPER_TRADING_KEY_ID` + `NOVIG_PAPER_TRADING_KEY_PATH`).
4. **Fund the subaccount** from the paper wallet (repo: `setup fund --amount ...`, a signed transfer by the management key).
5. Only then can the paper executor path (`ev/novig/paper_orders.py` / the shadow executor's mirror mode) place paper orders against `api.paper.novig.com`.

## Appendix: smoke driver source (as executed)

```python
import json, os, time
from ev.novig.client import NovigClient, NovigAPIError
from ev.novig import signing

def log(step, **kw):
    print(json.dumps(dict(smoke_step=step, **kw)), flush=True)

kid = os.environ.get("NOVIG_PAPER_KEY_ID", "")
path = os.environ.get("NOVIG_PAPER_PRIVATE_KEY_PATH", "")
pem = open(path, "rb").read()
log("setup", key_id_present=bool(kid), pem_path=path, pem_bytes=len(pem))
key = signing.load_ed25519(pem)
log("key", key_type=type(key).__name__)
c = NovigClient("paper", kid, pem)

def attempt(step, fn, extra=None):
    try:
        r = fn()
        out = dict(status="PASS", http=200)
        if extra:
            out.update(extra(r))
        log(step, **out)
        return r
    except NovigAPIError as e:
        log(step, status="FAIL", http=e.status, code=e.code, message=str(e.message)[:200])
    except Exception as e:
        log(step, status="FAIL", error_class=type(e).__name__, error=str(e)[:200])
    return None

def time_extra(resp):
    server_ms = None
    if isinstance(resp, (int, float)):
        server_ms = int(resp)
    elif isinstance(resp, dict):
        for k in ("time", "timestamp", "serverTime", "server_time", "now", "ts"):
            v = resp.get(k)
            if isinstance(v, (int, float)):
                server_ms = int(v)
                break
    out = {"response_shape": type(resp).__name__}
    if server_ms is not None:
        out["skew_ms_approx"] = server_ms - int(time.time() * 1000)
    elif isinstance(resp, dict):
        out["response_keys"] = sorted(resp.keys())
    return out

attempt("time", lambda: c.request("GET", "/v3/time"), time_extra)
attempt("echo", c.echo, lambda r: {"response_keys": sorted(r.keys()) if isinstance(r, dict) else []})
attempt("balance", c.balance, lambda r: {"response_keys": sorted(r.keys()) if isinstance(r, dict) else []})

def subs_extra(r):
    if isinstance(r, dict):
        items = r.get("items") or r.get("subaccounts") or []
        return {"response_keys": sorted(r.keys()),
                "subaccount_count": len(items) if isinstance(items, list) else -1}
    if isinstance(r, list):
        return {"subaccount_count": len(r)}
    return {}

attempt("subaccounts", lambda: c.request("GET", "/v3/account/subaccounts", signed=True), subs_extra)
log("done")
```
