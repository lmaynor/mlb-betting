"""Tests for post_queue, the #tweet-queue poster.

The webhook is mocked throughout: no real HTTP reaches Discord and no
real secret is fetched. The fake URL below is an invalid test value,
not a credential.

Run: ~/workspace/.minutes-venv/bin/python -m pytest test_post_queue.py
(or python -m unittest test_post_queue).
"""

from __future__ import annotations

import unittest

import post_queue

FAKE_URL = "https://discord.invalid/webhook/FAKE-TEST-VALUE"


class FakeHTTP:
    """Records (url, payload) calls; can be told to fail on call N."""

    def __init__(self, fail_on: int | None = None):
        self.calls: list[tuple[str, dict]] = []
        self.fail_on = fail_on

    def __call__(self, url: str, payload: dict) -> None:
        if self.fail_on is not None and len(self.calls) == self.fail_on:
            raise post_queue.QueuePostError("webhook POST failed: HTTP 500")
        self.calls.append((url, payload))


class FakeFetch:
    def __init__(self, value):
        self.value = value
        self.calls = 0

    def __call__(self):
        self.calls += 1
        return self.value


class PostDraftsTests(unittest.TestCase):
    def test_posts_each_draft_in_order(self):
        http = FakeHTTP()
        fetch = FakeFetch(FAKE_URL)
        n = post_queue.post_drafts(
            ["first draft", "second draft", "third draft"],
            fetch_webhook=fetch, http_post=http, sleep_s=0,
        )
        self.assertEqual(n, 3)
        self.assertEqual(fetch.calls, 1)
        self.assertEqual(
            [payload for _url, payload in http.calls],
            [{"content": "first draft"}, {"content": "second draft"},
             {"content": "third draft"}],
        )
        self.assertTrue(all(url == FAKE_URL for url, _p in http.calls))

    def test_empty_list_posts_nothing_and_never_fetches(self):
        http = FakeHTTP()
        fetch = FakeFetch(FAKE_URL)
        n = post_queue.post_drafts(
            [], fetch_webhook=fetch, http_post=http, sleep_s=0)
        self.assertEqual(n, 0)
        self.assertEqual(http.calls, [])
        self.assertEqual(fetch.calls, 0)

    def test_missing_secret_fails_closed(self):
        http = FakeHTTP()
        fetch = FakeFetch(None)
        with self.assertRaises(post_queue.QueuePostError):
            post_queue.post_drafts(
                ["a draft"], fetch_webhook=fetch, http_post=http, sleep_s=0)
        self.assertEqual(http.calls, [])

    def test_http_error_never_leaks_the_webhook_url(self):
        http = FakeHTTP(fail_on=1)
        fetch = FakeFetch(FAKE_URL)
        with self.assertRaises(post_queue.QueuePostError) as ctx:
            post_queue.post_drafts(
                ["one", "two", "three"],
                fetch_webhook=fetch, http_post=http, sleep_s=0)
        self.assertNotIn(FAKE_URL, str(ctx.exception))
        self.assertEqual(ctx.exception.posted, 1)
        self.assertEqual(len(http.calls), 1)

    def test_oversize_draft_rejected_before_any_post(self):
        http = FakeHTTP()
        fetch = FakeFetch(FAKE_URL)
        with self.assertRaises(post_queue.QueuePostError):
            post_queue.post_drafts(
                ["fine", "x" * (post_queue.DISCORD_CONTENT_LIMIT + 1)],
                fetch_webhook=fetch, http_post=http, sleep_s=0)
        self.assertEqual(http.calls, [])


if __name__ == "__main__":
    unittest.main()
