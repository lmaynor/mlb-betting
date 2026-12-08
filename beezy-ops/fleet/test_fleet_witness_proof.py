"""OPS-140: the fleet watchdog's deep proof for the witness.

The Dec 8, 2026 stall ran 3.5h with a live process and a fresh state
file while the board held 12,143 of 72,363 lines and whole markets
froze. These tests pin the two legs that see that failure class:
  (1) lines_in_state floor, after a rebuild grace period;
  (2) tape freshness vs stream flow (skipped when the stream is quiet,
      so a legitimately stall tape overnight does not false-alarm).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fleet_check as fc  # noqa: E402


NOW = 1796766600.0  # 2026-12-08T21:30:00Z


def _state(path, lines, started_ago_s, **extra):
    started = time.strftime("%Y-%m-%dT%H:%M:%S.000000+00:00",
                            time.gmtime(NOW - started_ago_s))
    s = {"ts": "2026-12-08T21:30:00.000000+00:00",
         "pos": {"key": "LIVE", "offset": 1, "records": 1},
         "lines_in_state": lines, "live": True,
         "started_utc": started}
    s.update(extra)
    with open(path, "w") as f:
        json.dump(s, f)
    return str(path)


def _health(path, update_counts):
    """Stats lines 60s apart; update_counts are the cumulative
    by_type.update values."""
    with open(path, "w") as f:
        for i, u in enumerate(update_counts):
            f.write(json.dumps(
                {"ts": "2026-12-08T21:29:00.000000+00:00",
                 "kind": "stats", "msgs": 100 + i,
                 "bytes": 1000 + i,
                 "by_type": {"snapshot": 1, "update": u},
                 "live": True, "uptime_s": 100}) + "\n")
    return str(path)


def _tape(path, newest_ago_s):
    # Several rows: the tail scan drops a possibly partial first line,
    # as it does on a real 2 MB tail.
    with open(path, "w") as f:
        for ago in (newest_ago_s + 600, newest_ago_s + 300,
                    newest_ago_s):
            f.write(json.dumps({"t": NOW - ago,
                                "ts": "2026-12-08T21:30:00+00:00",
                                "source": "bestbook", "game": "BOSATL",
                                "market": "player_rebounds"}) + "\n")
    return str(path)


def _entry(state_path):
    return {"name": "bestbook-witness",
            "proof": {"path": state_path, "threshold_s": 600,
                      "type": "file"}}


def test_healthy_board_and_fresh_tape(tmp_path, monkeypatch):
    monkeypatch.setattr(fc, "now", lambda: NOW)
    monkeypatch.setattr(fc, "WITNESS_TAPE_PATH",
                        _tape(tmp_path / "tape.jsonl", 60))
    monkeypatch.setattr(fc, "WITNESS_HEALTH_PATH",
                        _health(tmp_path / "health.log", [100, 220]))
    ok, _ = fc.deep_proof_ok(
        _entry(_state(tmp_path / "state.json", 70000, 7200)))
    assert ok


def test_dec8_replay_thin_board_fails_floor(tmp_path, monkeypatch):
    monkeypatch.setattr(fc, "now", lambda: NOW)
    monkeypatch.setattr(fc, "WITNESS_TAPE_PATH",
                        _tape(tmp_path / "tape.jsonl", 60))
    monkeypatch.setattr(fc, "WITNESS_HEALTH_PATH",
                        _health(tmp_path / "health.log", [100, 220]))
    ok, reason = fc.deep_proof_ok(
        _entry(_state(tmp_path / "state.json", 12143, 7200)))
    assert not ok
    assert "12143" in reason and "floor" in reason


def test_thin_board_inside_grace_passes_floor(tmp_path, monkeypatch):
    # A restart 5 minutes ago is still rebuilding; the floor must not
    # fire during legitimate catch-up.
    monkeypatch.setattr(fc, "now", lambda: NOW)
    monkeypatch.setattr(fc, "WITNESS_TAPE_PATH",
                        _tape(tmp_path / "tape.jsonl", 60))
    monkeypatch.setattr(fc, "WITNESS_HEALTH_PATH",
                        _health(tmp_path / "health.log", [100, 220]))
    ok, _ = fc.deep_proof_ok(
        _entry(_state(tmp_path / "state.json", 12143, 300)))
    assert ok


def test_frozen_tape_with_flowing_stream_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(fc, "now", lambda: NOW)
    monkeypatch.setattr(fc, "WITNESS_TAPE_PATH",
                        _tape(tmp_path / "tape.jsonl", 3600))
    monkeypatch.setattr(fc, "WITNESS_HEALTH_PATH",
                        _health(tmp_path / "health.log", [100, 220]))
    ok, reason = fc.deep_proof_ok(
        _entry(_state(tmp_path / "state.json", 70000, 7200)))
    assert not ok
    assert "tape newest row" in reason


def test_stale_tape_with_quiet_stream_skipped(tmp_path, monkeypatch):
    # Overnight: no updates anywhere, so a stale tape is legitimate.
    monkeypatch.setattr(fc, "now", lambda: NOW)
    monkeypatch.setattr(fc, "WITNESS_TAPE_PATH",
                        _tape(tmp_path / "tape.jsonl", 3600))
    monkeypatch.setattr(fc, "WITNESS_HEALTH_PATH",
                        _health(tmp_path / "health.log", [100, 100]))
    ok, reason = fc.deep_proof_ok(
        _entry(_state(tmp_path / "state.json", 70000, 7200)))
    assert ok
    assert "quiet" in reason


def test_unreadable_state_fails_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(fc, "now", lambda: NOW)
    ok, reason = fc.deep_proof_ok(
        _entry(str(tmp_path / "missing.json")))
    assert not ok
    assert "unreadable" in reason


def test_old_format_state_skips_floor(tmp_path, monkeypatch):
    # A state file from before lines_in_state existed carries no floor
    # evidence; the freshness leg still applies.
    monkeypatch.setattr(fc, "now", lambda: NOW)
    monkeypatch.setattr(fc, "WITNESS_TAPE_PATH",
                        _tape(tmp_path / "tape.jsonl", 60))
    monkeypatch.setattr(fc, "WITNESS_HEALTH_PATH",
                        _health(tmp_path / "health.log", [100, 220]))
    state = tmp_path / "state.json"
    with open(state, "w") as f:
        json.dump({"ts": "2026-12-08T21:30:00.000000+00:00",
                   "pos": {"key": "LIVE", "offset": 1, "records": 1}},
                  f)
    ok, _ = fc.deep_proof_ok(_entry(str(state)))
    assert ok
