"""
mak02-participation/secrets_loader.py -- GCP Secret Manager loader (in-memory only).

Fetches Kalshi API credentials via the local `gcloud` CLI and keeps all values strictly
in memory. Never prints, logs, writes to disk, or embeds secret values in exceptions.
"""

from __future__ import annotations

import os
import subprocess

PROJECT_ID = "concrete-crow-445205-m4"
GCLOUD_BIN = os.path.expanduser("~/google-cloud-sdk/bin/gcloud")

PROD_SECRET_NAMES = ("kalshi-prod-api-key-id", "kalshi-prod-private-key")
DEMO_SECRET_NAMES = ("kalshi-demo-api-key-id", "kalshi-demo-private-key")


def _gcloud_path() -> str:
    return GCLOUD_BIN if os.path.exists(GCLOUD_BIN) else "gcloud"


def secret_exists(name: str, *, project: str = PROJECT_ID, timeout: float = 30.0) -> bool:
    """Check whether a secret exists using `gcloud secrets describe` exit code only.
    Fetches no secret version payload."""
    cmd = [_gcloud_path(), "secrets", "describe", name, "--project", project]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return proc.returncode == 0


def load_secret(name: str, *, project: str = PROJECT_ID, timeout: float = 30.0) -> str:
    """Fetch the latest version of a secret into memory, stripping trailing newlines.
    Raises RuntimeError on failure without ever including stdout."""
    cmd = [
        _gcloud_path(), "secrets", "versions", "access", "latest",
        "--secret", name, "--project", project,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        err = (proc.stderr or "").strip()[:300]
        raise RuntimeError(
            f"failed to load secret {name!r} (exit {proc.returncode})"
            + (f": {err}" if err else "")
        )
    return proc.stdout.rstrip("\r\n")


def _list_secret_names(*, project: str = PROJECT_ID, timeout: float = 30.0) -> list[str]:
    """List secret names only (no payloads) in the configured project."""
    cmd = [
        _gcloud_path(), "secrets", "list",
        "--project", project, "--format=value(name)",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        err = (proc.stderr or "").strip()[:300]
        raise RuntimeError(
            f"failed to list secrets (exit {proc.returncode})"
            + (f": {err}" if err else "")
        )
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def _pick_demo_pair(names: list[str]) -> tuple[str, str] | None:
    """Match a (key_id, private_key) pair from secret names containing 'kalshi' and 'demo'."""
    candidates = [n for n in names if "kalshi" in n.lower() and "demo" in n.lower()]
    key_id_names = [n for n in candidates if "key-id" in n.lower() or "key_id" in n.lower() or n.lower().endswith("-id")]
    priv_names = [n for n in candidates if "private" in n.lower() or "pem" in n.lower()]
    if len(key_id_names) == 1 and len(priv_names) == 1:
        return key_id_names[0], priv_names[0]
    if key_id_names and priv_names:
        return sorted(key_id_names)[0], sorted(priv_names)[0]
    return None


def load_kalshi_credentials(environment: str, *, project: str = PROJECT_ID) -> tuple[str, bytes]:
    """Load (key_id, pem_bytes) for 'production' or 'demo' into memory."""
    env = str(environment or "").strip().lower()
    if env == "production":
        key_id_name, priv_name = PROD_SECRET_NAMES
    elif env == "demo":
        key_id_name, priv_name = DEMO_SECRET_NAMES
        if not (secret_exists(key_id_name, project=project) and secret_exists(priv_name, project=project)):
            pair = _pick_demo_pair(_list_secret_names(project=project))
            if pair is None:
                raise RuntimeError(
                    f"demo Kalshi secrets not found ({DEMO_SECRET_NAMES[0]}, {DEMO_SECRET_NAMES[1]})"
                )
            key_id_name, priv_name = pair
    else:
        raise ValueError(f"unsupported Kalshi environment {environment!r}; expected 'production' or 'demo'")

    key_id = load_secret(key_id_name, project=project).strip()
    pem_text = load_secret(priv_name, project=project)
    if not key_id or not pem_text:
        raise RuntimeError(f"loaded empty credential component for env={env!r}")
    return key_id, pem_text.encode("utf-8")
