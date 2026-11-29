"""mlb_core.storage.exists must pass a bounded timeout to the GCS probe:
the unpinned call could park a caller indefinitely on a stalled connection
(one of the two unbounded blocking hazards on the RFQ quoter's evaluation
path; see the Nov 28, 2026 wedge memo)."""

from mlb_core import storage


class _FakeBlob:
    def __init__(self):
        self.kwargs = None

    def exists(self, **kwargs):
        self.kwargs = kwargs
        return True


def test_exists_passes_bounded_timeout(monkeypatch):
    blob = _FakeBlob()
    monkeypatch.setattr(storage, "_get_bucket", lambda: "bucket")
    monkeypatch.setattr(storage, "_gcs_blob", lambda key: blob)
    assert storage.exists("some/key") is True
    assert blob.kwargs is not None
    timeout = blob.kwargs.get("timeout")
    assert timeout is not None and 0 < timeout <= 30
