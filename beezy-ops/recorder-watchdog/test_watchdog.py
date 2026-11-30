"""Unit tests for watchdog.py pure decision logic and run orchestration."""

from __future__ import annotations

import io
import json
from pathlib import Path
import tempfile
import unittest

import watchdog


def ts(iso: str) -> float:
    return watchdog.parse_iso_utc_timestamp(iso)


class FakeClock:
    def __init__(self, start: float) -> None:
        self.now = start
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class TestParsingAndSelection(unittest.TestCase):
    def test_utc_date_folders_rollover(self) -> None:
        now = ts("2026-11-28T00:02:00Z")
        curr, prev = watchdog.utc_date_folders(now)
        self.assertTrue(curr.endswith("/2026-11-28/"))
        self.assertTrue(prev.endswith("/2026-11-27/"))

    def test_parse_ls_output_ignores_total_and_parses_objects(self) -> None:
        sample = "\n".join(
            [
                "     48659  2026-11-28T00:10:10Z  gs://bucket/2026-11-28/001004_00035.jsonl",
                "      2611  2026-11-28T00:09:45Z  gs://bucket/2026-11-27/day_summary.json",
                "TOTAL: 2 objects, 51270 bytes (50.07KiB)",
            ]
        )
        records = watchdog.parse_ls_output(sample)
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].name, "001004_00035.jsonl")
        self.assertEqual(records[1].name, "day_summary.json")

    def test_parse_ls_output_rejects_unparseable_line(self) -> None:
        with self.assertRaises(ValueError):
            watchdog.parse_ls_output("not a valid gcloud storage ls line")

    def test_newest_chunk_ignores_non_jsonl_objects(self) -> None:
        records = [
            watchdog.ChunkRecord(
                name="001004_00035.jsonl",
                uri="gs://bucket/2026-11-28/001004_00035.jsonl",
                upload_ts=ts("2026-11-28T00:10:10Z"),
            ),
            watchdog.ChunkRecord(
                name="day_summary.json",
                uri="gs://bucket/2026-11-28/day_summary.json",
                upload_ts=ts("2026-11-28T00:15:00Z"),
            ),
            watchdog.ChunkRecord(
                name="notes.txt",
                uri="gs://bucket/2026-11-28/notes.txt",
                upload_ts=ts("2026-11-28T00:20:00Z"),
            ),
            watchdog.ChunkRecord(
                name="001004_00035.jsonl.bak",
                uri="gs://bucket/2026-11-28/001004_00035.jsonl.bak",
                upload_ts=ts("2026-11-28T00:25:00Z"),
            ),
        ]
        chosen = watchdog.newest_chunk(records)
        self.assertIsNotNone(chosen)
        assert chosen is not None
        self.assertEqual(chosen.name, "001004_00035.jsonl")

    def test_newest_chunk_across_two_day_folders(self) -> None:
        prev_folder = watchdog.FolderListing(
            folder_url="gs://bucket/2026-11-27/",
            ok=True,
            records=(
                watchdog.ChunkRecord(
                    name="235950_00099.jsonl",
                    uri="gs://bucket/2026-11-27/235950_00099.jsonl",
                    upload_ts=ts("2026-11-27T23:59:51Z"),
                ),
                watchdog.ChunkRecord(
                    name="day_summary.json",
                    uri="gs://bucket/2026-11-27/day_summary.json",
                    upload_ts=ts("2026-11-28T00:05:00Z"),
                ),
            ),
        )
        curr_folder_empty = watchdog.FolderListing(
            folder_url="gs://bucket/2026-11-28/",
            ok=False,
            error="One or more URLs matched no objects.",
        )
        chosen, err = watchdog.select_newest_across_folders(
            [curr_folder_empty, prev_folder]
        )
        self.assertIsNone(err)
        self.assertIsNotNone(chosen)
        assert chosen is not None
        self.assertEqual(chosen.name, "235950_00099.jsonl")

        curr_folder_newer = watchdog.FolderListing(
            folder_url="gs://bucket/2026-11-28/",
            ok=True,
            records=(
                watchdog.ChunkRecord(
                    name="000105_00001.jsonl",
                    uri="gs://bucket/2026-11-28/000105_00001.jsonl",
                    upload_ts=ts("2026-11-28T00:01:06Z"),
                ),
            ),
        )
        chosen2, err2 = watchdog.select_newest_across_folders(
            [curr_folder_newer, prev_folder]
        )
        self.assertIsNone(err2)
        self.assertIsNotNone(chosen2)
        assert chosen2 is not None
        self.assertEqual(chosen2.name, "000105_00001.jsonl")


class TestStaleAndCooldownLogic(unittest.TestCase):
    def test_stale_vs_healthy_boundary_at_stall_seconds(self) -> None:
        self.assertFalse(watchdog.is_stale(watchdog.STALL_SECONDS - 1))
        self.assertFalse(watchdog.is_stale(watchdog.STALL_SECONDS))
        self.assertFalse(watchdog.is_stale(float(watchdog.STALL_SECONDS)))
        self.assertTrue(watchdog.is_stale(watchdog.STALL_SECONDS + 0.001))
        self.assertTrue(watchdog.is_stale(watchdog.STALL_SECONDS + 1))

    def test_reboot_cooldown_gating(self) -> None:
        now = 10_000.0
        self.assertTrue(watchdog.reboot_allowed(now, None))
        # Allowed at exactly the cooldown
        self.assertTrue(
            watchdog.reboot_allowed(now, now - watchdog.REBOOT_COOLDOWN_SECONDS)
        )
        # Allowed past the cooldown
        self.assertTrue(
            watchdog.reboot_allowed(now, now - watchdog.REBOOT_COOLDOWN_SECONDS - 1)
        )
        # Blocked inside the cooldown
        self.assertFalse(
            watchdog.reboot_allowed(now, now - watchdog.REBOOT_COOLDOWN_SECONDS + 1)
        )
        self.assertFalse(watchdog.reboot_allowed(now, now - 60))
        # Blocked when AUTO_REBOOT is False
        self.assertFalse(watchdog.reboot_allowed(now, None, auto_reboot=False))


class TestRunWatchdogOrchestration(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.state_path = Path(self.tmpdir.name) / "state.json"

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_failed_read_returns_2_and_never_reboots(self) -> None:
        clock = FakeClock(ts("2026-11-28T02:00:00Z"))
        reboots = 0

        def fail_listings(now: float) -> list[watchdog.FolderListing]:
            curr, prev = watchdog.utc_date_folders(now)
            return [
                watchdog.FolderListing(curr, ok=False, error="network error"),
                watchdog.FolderListing(prev, ok=False, error="network error"),
            ]

        def fake_reset() -> None:
            nonlocal reboots
            reboots += 1

        out = io.StringIO()
        rc = watchdog.run_watchdog(
            fetch_listings=fail_listings,
            now_fn=clock,
            sleep_fn=clock.sleep,
            reset_fn=fake_reset,
            state_path=self.state_path,
            stdout=out,
        )
        self.assertEqual(rc, 2)
        self.assertEqual(reboots, 0)
        self.assertEqual(clock.sleeps, [])
        self.assertTrue(out.getvalue().startswith("WATCHDOG_ERROR"))
        self.assertFalse(self.state_path.exists())

    def test_failed_recheck_returns_2_and_never_reboots(self) -> None:
        start = ts("2026-11-28T02:20:00Z")
        stale_chunk = watchdog.ChunkRecord(
            name="020500_00001.jsonl",
            uri="gs://bucket/2026-11-28/020500_00001.jsonl",
            upload_ts=start - 700,
        )
        clock = FakeClock(start)
        calls = 0
        reboots = 0

        def listings_fn(now: float) -> list[watchdog.FolderListing]:
            nonlocal calls
            calls += 1
            curr, prev = watchdog.utc_date_folders(now)
            if calls == 1:
                return [
                    watchdog.FolderListing(curr, ok=True, records=(stale_chunk,)),
                    watchdog.FolderListing(prev, ok=True, records=()),
                ]
            return [
                watchdog.FolderListing(curr, ok=False, error="timeout"),
                watchdog.FolderListing(prev, ok=False, error="timeout"),
            ]

        def fake_reset() -> None:
            nonlocal reboots
            reboots += 1

        out = io.StringIO()
        rc = watchdog.run_watchdog(
            fetch_listings=listings_fn,
            now_fn=clock,
            sleep_fn=clock.sleep,
            reset_fn=fake_reset,
            state_path=self.state_path,
            stdout=out,
        )
        self.assertEqual(rc, 2)
        self.assertEqual(reboots, 0)
        self.assertEqual(clock.sleeps, [watchdog.RECHECK_WAIT_SECONDS])
        self.assertTrue(out.getvalue().startswith("WATCHDOG_ERROR"))

    def test_healthy_run_is_silent_and_updates_state(self) -> None:
        now = ts("2026-11-28T02:20:00Z")
        chunk_ts = now - 30
        chunk = watchdog.ChunkRecord(
            name="021930_00010.jsonl",
            uri="gs://bucket/2026-11-28/021930_00010.jsonl",
            upload_ts=chunk_ts,
        )
        self.state_path.write_text(
            json.dumps(
                {
                    "last_seen_chunk_ts": chunk_ts - 1000,
                    "last_alert_ts": now - 4000,
                    "last_reboot_ts": now - 4000,
                    "stall_since_ts": now - 4500,
                }
            ),
            encoding="utf-8",
        )
        clock = FakeClock(now)
        out = io.StringIO()
        rc = watchdog.run_watchdog(
            fetch_listings=lambda t: [
                watchdog.FolderListing("gs://bucket/2026-11-28/", ok=True, records=(chunk,))
            ],
            now_fn=clock,
            sleep_fn=clock.sleep,
            reset_fn=lambda: self.fail("should not reboot"),
            state_path=self.state_path,
            stdout=out,
        )
        self.assertEqual(rc, 0)
        self.assertEqual(out.getvalue(), "")
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.assertEqual(state["last_seen_chunk_ts"], chunk_ts)
        self.assertIsNone(state["stall_since_ts"])
        self.assertEqual(state["last_reboot_ts"], now - 4000)

    def test_confirmed_stall_with_auto_reboot_recovers(self) -> None:
        start = ts("2026-11-28T02:18:00Z")
        stale_ts = ts("2026-11-28T02:04:00Z")
        stale_chunk = watchdog.ChunkRecord(
            name="020400_00001.jsonl",
            uri="gs://bucket/2026-11-28/020400_00001.jsonl",
            upload_ts=stale_ts,
        )
        clock = FakeClock(start)
        reboots: list[float] = []
        poll_count = 0

        def listings_fn(now: float) -> list[watchdog.FolderListing]:
            nonlocal poll_count
            poll_count += 1
            # Calls 1 & 2: initial + recheck still stale; call 3: poll 1 still stale; call 4: recovered
            if poll_count >= 4:
                new_chunk = watchdog.ChunkRecord(
                    name="022230_00001.jsonl",
                    uri="gs://bucket/2026-11-28/022230_00001.jsonl",
                    upload_ts=ts("2026-11-28T02:22:30Z"),
                )
                return [
                    watchdog.FolderListing("gs://bucket/2026-11-28/", ok=True, records=(stale_chunk, new_chunk))
                ]
            return [
                watchdog.FolderListing("gs://bucket/2026-11-28/", ok=True, records=(stale_chunk,))
            ]

        out = io.StringIO()
        rc = watchdog.run_watchdog(
            fetch_listings=listings_fn,
            now_fn=clock,
            sleep_fn=clock.sleep,
            reset_fn=lambda: reboots.append(clock()),
            state_path=self.state_path,
            stdout=out,
        )
        self.assertEqual(rc, 0)
        self.assertEqual(len(reboots), 1)
        output = out.getvalue()
        self.assertIn("stopped banking", output)
        self.assertIn("Reboot issued", output)
        self.assertIn("Banking resumed", output)
        self.assertIn("UTC", output)
        self.assertRegex(output, r"\b(CST|CDT|CT)\b")
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        self.assertEqual(state["last_reboot_ts"], reboots[0])
        self.assertIsNone(state["stall_since_ts"])
        self.assertEqual(state["last_seen_chunk_ts"], ts("2026-11-28T02:22:30Z"))

    def test_confirmed_stall_with_auto_reboot_disabled_prints_alert_only(self) -> None:
        start = ts("2026-11-28T02:18:00Z")
        stale_chunk = watchdog.ChunkRecord(
            name="020400_00001.jsonl",
            uri="gs://bucket/2026-11-28/020400_00001.jsonl",
            upload_ts=ts("2026-11-28T02:04:00Z"),
        )
        clock = FakeClock(start)
        out = io.StringIO()
        rc = watchdog.run_watchdog(
            fetch_listings=lambda t: [
                watchdog.FolderListing("gs://bucket/2026-11-28/", ok=True, records=(stale_chunk,))
            ],
            now_fn=clock,
            sleep_fn=clock.sleep,
            reset_fn=lambda: self.fail("should not reboot when AUTO_REBOOT=False"),
            state_path=self.state_path,
            stdout=out,
            auto_reboot=False,
        )
        self.assertEqual(rc, 0)
        output = out.getvalue()
        self.assertIn("stopped banking", output)
        self.assertIn("auto-reboot is disabled", output)

    def test_confirmed_stall_inside_cooldown_prints_alert_only(self) -> None:
        start = ts("2026-11-28T02:18:00Z")
        stale_chunk = watchdog.ChunkRecord(
            name="020400_00001.jsonl",
            uri="gs://bucket/2026-11-28/020400_00001.jsonl",
            upload_ts=ts("2026-11-28T02:04:00Z"),
        )
        self.state_path.write_text(
            json.dumps(
                {
                    "last_seen_chunk_ts": stale_chunk.upload_ts,
                    "last_alert_ts": start - 600,
                    "last_reboot_ts": start - 600,
                    "stall_since_ts": start - 650,
                }
            ),
            encoding="utf-8",
        )
        clock = FakeClock(start)
        out = io.StringIO()
        rc = watchdog.run_watchdog(
            fetch_listings=lambda t: [
                watchdog.FolderListing("gs://bucket/2026-11-28/", ok=True, records=(stale_chunk,))
            ],
            now_fn=clock,
            sleep_fn=clock.sleep,
            reset_fn=lambda: self.fail("should not reboot during cooldown"),
            state_path=self.state_path,
            stdout=out,
        )
        self.assertEqual(rc, 0)
        output = out.getvalue()
        self.assertIn("stopped banking", output)
        self.assertIn("cooldown is active", output)

    def test_initial_stale_then_healthy_on_recheck_is_silent(self) -> None:
        start = ts("2026-11-28T02:18:00Z")
        stale_chunk = watchdog.ChunkRecord(
            name="020400_00001.jsonl",
            uri="gs://bucket/2026-11-28/020400_00001.jsonl",
            upload_ts=ts("2026-11-28T02:04:00Z"),
        )
        clock = FakeClock(start)
        calls = 0

        def listings_fn(now: float) -> list[watchdog.FolderListing]:
            nonlocal calls
            calls += 1
            if calls == 1:
                return [
                    watchdog.FolderListing("gs://bucket/2026-11-28/", ok=True, records=(stale_chunk,))
                ]
            fresh_chunk = watchdog.ChunkRecord(
                name="022030_00002.jsonl",
                uri="gs://bucket/2026-11-28/022030_00002.jsonl",
                upload_ts=now - 30,
            )
            return [
                watchdog.FolderListing("gs://bucket/2026-11-28/", ok=True, records=(fresh_chunk,))
            ]

        out = io.StringIO()
        rc = watchdog.run_watchdog(
            fetch_listings=listings_fn,
            now_fn=clock,
            sleep_fn=clock.sleep,
            reset_fn=lambda: self.fail("should not reboot when recheck is healthy"),
            state_path=self.state_path,
            stdout=out,
        )
        self.assertEqual(rc, 0)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(clock.sleeps, [watchdog.RECHECK_WAIT_SECONDS])

    def test_confirmed_stall_reboot_timeout_escalates(self) -> None:
        start = ts("2026-11-28T02:18:00Z")
        stale_chunk = watchdog.ChunkRecord(
            name="020400_00001.jsonl",
            uri="gs://bucket/2026-11-28/020400_00001.jsonl",
            upload_ts=ts("2026-11-28T02:04:00Z"),
        )
        clock = FakeClock(start)
        reboots = 0

        def fake_reset() -> None:
            nonlocal reboots
            reboots += 1

        out = io.StringIO()
        rc = watchdog.run_watchdog(
            fetch_listings=lambda t: [
                watchdog.FolderListing("gs://bucket/2026-11-28/", ok=True, records=(stale_chunk,))
            ],
            now_fn=clock,
            sleep_fn=clock.sleep,
            reset_fn=fake_reset,
            state_path=self.state_path,
            stdout=out,
        )
        self.assertEqual(rc, 0)
        self.assertEqual(reboots, 1)
        output = out.getvalue()
        self.assertIn("Reboot issued", output)
        self.assertIn("NOT resumed", output)
        self.assertIn("human needs to look", output)

    def test_selftest_read_only(self) -> None:
        now = ts("2026-11-28T02:20:00Z")
        chunk = watchdog.ChunkRecord(
            name="021915_00007.jsonl",
            uri="gs://bucket/2026-11-28/021915_00007.jsonl",
            upload_ts=now - 45,
        )
        out = io.StringIO()
        rc = watchdog.run_selftest(
            fetch_listings=lambda t: [
                watchdog.FolderListing("gs://bucket/2026-11-28/", ok=True, records=(chunk,))
            ],
            now_fn=lambda: now,
            stdout=out,
        )
        self.assertEqual(rc, 0)
        self.assertIn("021915_00007.jsonl", out.getvalue())
        self.assertIn("45 seconds", out.getvalue())
        self.assertFalse(self.state_path.exists())


if __name__ == "__main__":
    unittest.main()
