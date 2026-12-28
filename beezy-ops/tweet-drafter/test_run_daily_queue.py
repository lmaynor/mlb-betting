"""Tests for run_daily's posting step: main-line only, rungs held.

Luc's queue policy (Dec 27, 2026): #tweet-queue receives main-line
drafts only; rung drafts are held at the posting step (drafted,
self-checked, sampled, counted as held, never posted). The poster is
stubbed throughout: no webhook is resolved and no HTTP happens.

Run: ~/workspace/.minutes-venv/bin/python -m pytest test_run_daily_queue.py
(or python -m unittest test_run_daily_queue).
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace

import post_queue
import run_daily


def _draft(text):
    """A (pick, draft) pair as the runner carries them; the posting
    step reads only draft.text."""
    return (None, SimpleNamespace(text=text))


class RecordingPoster:
    """Stands in for post_queue.post_drafts. Records the texts it was
    handed; can be told to fail after landing N of them."""

    def __init__(self, fail_after: int | None = None):
        self.texts: list[str] = []
        self.fail_after = fail_after

    def __call__(self, texts):
        texts = list(texts)
        if self.fail_after is not None:
            landed = texts[: self.fail_after]
            self.texts.extend(landed)
            raise post_queue.QueuePostError(
                f"posted {len(landed)} of {len(texts)} drafts before a "
                "failure: webhook POST failed: HTTP 500",
                posted=len(landed),
            )
        self.texts.extend(texts)
        return len(texts)


class PostMainLineOnlyTests(unittest.TestCase):
    def test_mixed_pass_posts_only_main_line_and_holds_rungs(self):
        poster = RecordingPoster()
        complete = [_draft("main one"), _draft("main two"),
                    _draft("main three")]
        rungs = [_draft("rung one"), _draft("rung two")]
        posted, held, error = run_daily.post_main_line_only(
            complete, rungs, post=poster)
        self.assertEqual(posted, 3)
        self.assertEqual(held, 2)
        self.assertIsNone(error)
        self.assertEqual(
            poster.texts, ["main one", "main two", "main three"])

    def test_rungs_alone_post_nothing_and_never_call_the_poster(self):
        poster = RecordingPoster()
        posted, held, error = run_daily.post_main_line_only(
            [], [_draft("rung one")], post=poster)
        self.assertEqual((posted, held, error), (0, 1, None))
        self.assertEqual(poster.texts, [])

    def test_empty_pass_posts_and_holds_nothing(self):
        poster = RecordingPoster()
        posted, held, error = run_daily.post_main_line_only(
            [], [], post=poster)
        self.assertEqual((posted, held, error), (0, 0, None))
        self.assertEqual(poster.texts, [])

    def test_poster_failure_keeps_partial_count_and_still_holds_rungs(self):
        poster = RecordingPoster(fail_after=1)
        complete = [_draft("main one"), _draft("main two")]
        rungs = [_draft("rung one")]
        posted, held, error = run_daily.post_main_line_only(
            complete, rungs, post=poster)
        self.assertEqual(posted, 1)
        self.assertEqual(held, 1)
        self.assertIsNotNone(error)
        self.assertIn("posted 1 of 2", error)
        self.assertEqual(poster.texts, ["main one"])

    def test_today_shaped_pass_would_post_43_and_hold_15(self):
        # The Dec 27, 2026 live pass's shape (run_log.jsonl, 16:58Z
        # entry): 43 main-line drafts completed, 15 rung drafts kept.
        poster = RecordingPoster()
        complete = [_draft(f"main {i}") for i in range(43)]
        rungs = [_draft(f"rung {i}") for i in range(15)]
        posted, held, error = run_daily.post_main_line_only(
            complete, rungs, post=poster)
        self.assertEqual((posted, held, error), (43, 15, None))
        self.assertEqual(len(poster.texts), 43)
        self.assertTrue(all(t.startswith("main") for t in poster.texts))


if __name__ == "__main__":
    unittest.main()
