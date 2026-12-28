"""cloud_cache -- content-addressed GCS Parquet cache (OPS-55, cache_v1).

Implements the cache discipline of RUL-20261204-B (Neon compute &
caching architecture ruling) as distilled in
beezy/time-audit/NEON-SOLUTIONS.md:

  * Keys are content addresses: sha256 over the canonical JSON of
    {bank_vintage, code_tree_hash, canonical_config}. Any change to
    an input bank, the producing code, or the config produces a new
    key and therefore an automatic cache miss. No TTLs, no in-place
    overwrites: a key's payload, once sealed, is immutable.
  * Writes are sealed with an atomic ``_SUCCESS`` marker object,
    written LAST. Readers treat an entry as present only when the
    marker exists; a crashed writer leaves an unsealed (invisible)
    payload, never a half-valid cache hit.
  * Write-time causality assertion: the caller stamps the maximum
    source event timestamp and the minimum target evaluation
    timestamp; the write FAILS unless max(source) < min(target).
    A cache keyed on anything post-event is a leak (ruling, Pass 1
    section 5); this makes the leak a hard error at write time.
  * Hard prefix separation: fundamental data lives under
    ``gs://beezy-cache/fundamental/`` and market/witness data under
    ``gs://beezy-cache/witness/``. Fitting code paths may read
    fundamental/ ONLY; ``assert_fit_read_allowed`` enforces it and
    ``FIT_READ_LAYERS`` is the allowlist. Market odds are a witness,
    never a model input.

Every job using this helper appends start/end/peak-RSS stamps to a
state log (see ``StateLog``), per the OPS-54 audit's instrumentation
recommendation: the lane state log, not scheduler history, is the
duration source of record.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import resource
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

CACHE_BUCKET = "beezy-cache"
LAYERS = ("fundamental", "witness")
FIT_READ_LAYERS = ("fundamental",)  # fitting paths: fundamental only


def _canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      default=str)


def content_key(bank_vintage: str, code_tree_hash: str,
                canonical_config: dict) -> str:
    """The content address for one cache entry."""
    payload = {"bank_vintage": bank_vintage,
               "code_tree_hash": code_tree_hash,
               "canonical_config": canonical_config}
    return hashlib.sha256(_canonical(payload).encode()).hexdigest()


def code_tree_hash(root: str, suffixes=(".py",)) -> str:
    """Hash a code tree (relative paths + file bytes), order-free."""
    h = hashlib.sha256()
    entries = []
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            if name.endswith(suffixes):
                p = os.path.join(dirpath, name)
                entries.append(os.path.relpath(p, root))
    for rel in sorted(entries):
        h.update(rel.encode())
        with open(os.path.join(root, rel), "rb") as f:
            h.update(f.read())
    return h.hexdigest()


class CausalityError(AssertionError):
    """Raised when a cache write would key on post-event data."""


@dataclass
class CacheEntry:
    layer: str
    name: str
    key: str

    def __post_init__(self):
        if self.layer not in LAYERS:
            raise ValueError(f"layer must be one of {LAYERS}: {self.layer!r}")

    @property
    def prefix(self) -> str:
        return f"gs://{CACHE_BUCKET}/{self.layer}/{self.name}/{self.key}"

    @property
    def data_uri(self) -> str:
        return f"{self.prefix}/data.parquet"

    @property
    def success_uri(self) -> str:
        return f"{self.prefix}/_SUCCESS"

    @property
    def meta_uri(self) -> str:
        return f"{self.prefix}/meta.json"


def assert_fit_read_allowed(uri: str) -> None:
    """Fitting code paths read fundamental/ only. Witness URIs raise."""
    ok = any(uri.startswith(f"gs://{CACHE_BUCKET}/{layer}/")
             for layer in FIT_READ_LAYERS)
    if not ok:
        raise PermissionError(
            f"fit read refused (fundamental/ only): {uri}")


class GcsCache:
    """Thin GCS wrapper implementing the sealed-write protocol."""

    def __init__(self, client=None):
        if client is None:
            from google.cloud import storage
            client = storage.Client()
        self.client = client
        self.bucket = client.bucket(CACHE_BUCKET)

    # -- low-level object helpers -------------------------------------
    def _blob(self, uri: str):
        assert uri.startswith(f"gs://{CACHE_BUCKET}/"), uri
        return self.bucket.blob(uri[len(f"gs://{CACHE_BUCKET}/"):])

    def _exists(self, uri: str) -> bool:
        return self._blob(uri).exists()

    def _put_bytes(self, uri: str, data: bytes,
                   content_type: str = "application/octet-stream"):
        self._blob(uri).upload_from_string(data, content_type=content_type)

    def _get_bytes(self, uri: str) -> bytes:
        return self._blob(uri).download_as_bytes()

    # -- public API ----------------------------------------------------
    def is_sealed(self, entry: CacheEntry) -> bool:
        return self._exists(entry.success_uri)

    def write(self, entry: CacheEntry, df, *,
              source_event_ts_max: float | None = None,
              target_eval_ts_min: float | None = None,
              meta: dict | None = None):
        """Seal ``df`` under ``entry``. Fails on causality violation.

        The causality assertion runs before any byte is written: a
        refused write leaves nothing behind, sealed or otherwise.
        """
        if source_event_ts_max is not None and target_eval_ts_min is not None:
            if not source_event_ts_max < target_eval_ts_min:
                raise CausalityError(
                    f"causality violation for {entry.prefix}: max source "
                    f"event ts {source_event_ts_max} !< min target eval "
                    f"ts {target_eval_ts_min}")
        import pandas as pd  # local import: helper stays light for tests
        buf = io.BytesIO()
        df.to_parquet(buf, index=False)
        meta_doc = {"layer": entry.layer, "name": entry.name,
                    "key": entry.key, "rows": int(len(df)),
                    "columns": [str(c) for c in df.columns],
                    "source_event_ts_max": source_event_ts_max,
                    "target_eval_ts_min": target_eval_ts_min,
                    "sealed_utc": datetime.now(timezone.utc).isoformat(),
                    "meta": meta or {}}
        self._put_bytes(entry.data_uri, buf.getvalue(),
                        "application/octet-stream")
        self._put_bytes(entry.meta_uri,
                        json.dumps(meta_doc, indent=2).encode(),
                        "application/json")
        # _SUCCESS goes last: its presence is the seal.
        self._put_bytes(entry.success_uri,
                        json.dumps({"key": entry.key,
                                    "rows": int(len(df))}).encode(),
                        "application/json")
        return entry

    def write_file(self, entry: CacheEntry, local_path: str, *,
                   source_event_ts_max: float | None = None,
                   target_eval_ts_min: float | None = None,
                   meta: dict | None = None, rows: int | None = None,
                   columns: list | None = None):
        """Seal a local parquet file under ``entry`` (large entries).

        Same protocol as ``write``: causality assertion first, data
        uploaded from filename (never held whole in memory), meta,
        then the _SUCCESS seal last.
        """
        if source_event_ts_max is not None and target_eval_ts_min is not None:
            if not source_event_ts_max < target_eval_ts_min:
                raise CausalityError(
                    f"causality violation for {entry.prefix}: max source "
                    f"event ts {source_event_ts_max} !< min target eval "
                    f"ts {target_eval_ts_min}")
        meta_doc = {"layer": entry.layer, "name": entry.name,
                    "key": entry.key, "rows": rows,
                    "columns": columns,
                    "source_event_ts_max": source_event_ts_max,
                    "target_eval_ts_min": target_eval_ts_min,
                    "sealed_utc": datetime.now(timezone.utc).isoformat(),
                    "meta": meta or {}}
        blob = self._blob(entry.data_uri)
        blob.upload_from_filename(local_path)
        self._put_bytes(entry.meta_uri,
                        json.dumps(meta_doc, indent=2).encode(),
                        "application/json")
        self._put_bytes(entry.success_uri,
                        json.dumps({"key": entry.key,
                                    "rows": rows}).encode(),
                        "application/json")
        return entry

    def download_file(self, entry: CacheEntry, local_path: str,
                      *, for_fit: bool = False) -> bool:
        """Download a sealed entry's parquet to a local path."""
        if for_fit:
            assert_fit_read_allowed(entry.data_uri)
        if not self.is_sealed(entry):
            return False
        self._blob(entry.data_uri).download_to_filename(local_path)
        return True

    def read(self, entry: CacheEntry, *, for_fit: bool = False):
        """Return the cached frame, or None when unsealed/absent."""
        if for_fit:
            assert_fit_read_allowed(entry.data_uri)
        if not self.is_sealed(entry):
            return None
        import pandas as pd
        return pd.read_parquet(io.BytesIO(self._get_bytes(entry.data_uri)))

    def read_meta(self, entry: CacheEntry) -> dict | None:
        if not self.is_sealed(entry):
            return None
        return json.loads(self._get_bytes(entry.meta_uri))


@dataclass
class StateLog:
    """Append-only per-job state log (OPS-54 instrumentation rule).

    Local file path or gs:// URI. One JSON object per line: job,
    phase, ts_utc, elapsed_s, peak_rss_mb, note.
    """
    uri: str
    job: str
    _t0: float = field(default_factory=time.time)

    def stamp(self, phase: str, note: str = ""):
        rec = {"job": self.job, "phase": phase,
               "ts_utc": datetime.now(timezone.utc).isoformat(),
               "elapsed_s": round(time.time() - self._t0, 3),
               "peak_rss_mb": round(
                   resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                   / 1024.0, 1),
               "note": note}
        line = json.dumps(rec) + "\n"
        if self.uri.startswith("gs://"):
            from google.cloud import storage
            bucket_name, _, blob_name = self.uri[5:].partition("/")
            blob = storage.Client().bucket(bucket_name).blob(blob_name)
            prior = blob.download_as_bytes().decode() if blob.exists() else ""
            blob.upload_from_string(prior + line,
                                    content_type="application/json")
        else:
            with open(self.uri, "a") as f:
                f.write(line)
        return rec
