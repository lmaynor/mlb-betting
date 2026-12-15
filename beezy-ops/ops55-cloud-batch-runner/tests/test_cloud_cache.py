"""Unit tests for cloud_cache.py (fake in-memory GCS client)."""
import io
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import cloud_cache as cc  # noqa: E402


class FakeBlob:
    def __init__(self, store, name):
        self.store, self.name = store, name

    def exists(self):
        return self.name in self.store

    def upload_from_string(self, data, content_type=None):
        self.store[self.name] = data if isinstance(data, bytes) \
            else data.encode()

    def download_as_bytes(self):
        return self.store[self.name]


class FakeBucket:
    def __init__(self):
        self.store = {}

    def blob(self, name):
        return FakeBlob(self.store, name)


class FakeClient:
    def __init__(self):
        self._bucket = FakeBucket()

    def bucket(self, name):
        assert name == cc.CACHE_BUCKET
        return self._bucket


@pytest.fixture()
def cache():
    return cc.GcsCache(client=FakeClient())


def entry(layer="fundamental", name="trunks/nba_t1"):
    return cc.CacheEntry(layer, name, cc.content_key("v1", "abc", {"x": 1}))


def test_key_is_deterministic_and_sensitive():
    k1 = cc.content_key("v1", "abc", {"x": 1})
    k2 = cc.content_key("v1", "abc", {"x": 1})
    k3 = cc.content_key("v1", "abc", {"x": 2})
    k4 = cc.content_key("v2", "abc", {"x": 1})
    assert k1 == k2 and k1 != k3 and k1 != k4


def test_write_then_read_roundtrip(cache):
    e = entry()
    df = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})
    assert cache.read(e) is None
    cache.write(e, df, source_event_ts_max=100.0, target_eval_ts_min=200.0)
    out = cache.read(e)
    pd.testing.assert_frame_equal(out, df)
    meta = cache.read_meta(e)
    assert meta["rows"] == 3 and meta["source_event_ts_max"] == 100.0


def test_unsealed_payload_is_invisible(cache):
    e = entry()
    # payload written without the _SUCCESS seal (a crashed writer)
    df = pd.DataFrame({"a": [1]})
    buf = io.BytesIO(); df.to_parquet(buf, index=False)
    cache._put_bytes(e.data_uri, buf.getvalue())
    assert cache.read(e) is None


def test_causality_violation_writes_nothing(cache):
    e = entry()
    df = pd.DataFrame({"a": [1]})
    with pytest.raises(cc.CausalityError):
        cache.write(e, df, source_event_ts_max=200.0,
                    target_eval_ts_min=200.0)
    assert not cache._exists(e.data_uri)
    assert cache.read(e) is None


def test_fit_read_prefix_separation(cache):
    w = entry(layer="witness", name="panel_witness")
    f = entry(layer="fundamental", name="trunks/nba_t1")
    df = pd.DataFrame({"a": [1]})
    cache.write(w, df)
    cache.write(f, df)
    assert cache.read(w) is not None               # witness reads fine
    with pytest.raises(PermissionError):           # ... but not for fits
        cache.read(w, for_fit=True)
    assert cache.read(f, for_fit=True) is not None


def test_state_log_local(tmp_path):
    p = tmp_path / "state.jsonl"
    log = cc.StateLog(str(p), "test-job")
    log.stamp("start")
    log.stamp("end", "ok")
    lines = p.read_text().strip().split("\n")
    assert len(lines) == 2
    rec = json.loads(lines[1])
    assert rec["job"] == "test-job" and rec["phase"] == "end"
    assert rec["peak_rss_mb"] > 0
