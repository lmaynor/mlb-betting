"""Post completed tweet drafts to the Discord #tweet-queue webhook.

This replaces the old bot path's Discord posting for the picks/morning
drafts. Each completed draft lands in #tweet-queue as its own message,
in order, where it waits for Luc's 1-tap approval. Nothing posts to X
from here, ever; the queue is a review queue, not a publisher.

Webhook: Secret Manager `discord-webhook-tweets`, falling back to
`discord-ops-webhook-url`, fetched at runtime with gcloud and held in
memory only. The URL is a secret: it is never printed, logged, or
written to disk, and every error message in this module is built so it
cannot contain it. If neither secret resolves, the poster fails
closed and posts nothing.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

GCLOUD = Path.home() / "google-cloud-sdk" / "bin" / "gcloud"
SECRET_NAMES = ("discord-webhook-tweets", "discord-ops-webhook-url")
DISCORD_CONTENT_LIMIT = 2000
# Discord sits behind Cloudflare, which rejects urllib's default
# User-Agent with HTTP 403 (Cloudflare error 1010) before Discord ever
# sees the request. The declared Beezy agent UA passes; a missing or
# default UA makes a healthy webhook look deleted (proven 2026-12-27:
# default UA 403/1010, declared UA 200 with live webhook metadata).
USER_AGENT = "Beezy Research (beezy.fyi; research@beezy.fyi)"


class QueuePostError(Exception):
    """A posting failure. `posted` counts drafts that landed before it."""

    def __init__(self, message: str, posted: int = 0):
        super().__init__(message)
        self.posted = posted


def fetch_webhook_url(secret_names=SECRET_NAMES) -> str | None:
    """Resolve the #tweet-queue webhook URL from Secret Manager.

    Returns the URL string (held in memory only) or None when neither
    secret resolves. The secret value travels from gcloud's stdout
    straight into the return value; it is never printed or logged.
    """
    for name in secret_names:
        try:
            proc = subprocess.run(
                [str(GCLOUD), "secrets", "versions", "access", "latest",
                 f"--secret={name}"],
                capture_output=True, text=True, timeout=30,
            )
        except Exception:
            continue
        if proc.returncode == 0:
            value = proc.stdout.strip()
            if value.startswith("https://"):
                return value
    return None


def _default_http_post(url: str, payload: dict) -> None:
    """One webhook POST. Raises QueuePostError on any failure; the
    error text carries the HTTP status only, never the URL."""
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "User-Agent": USER_AGENT},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status not in (200, 204):
                raise QueuePostError(f"webhook POST returned HTTP {resp.status}")
    except urllib.error.HTTPError as e:
        raise QueuePostError(f"webhook POST failed: HTTP {e.code}") from None
    except urllib.error.URLError:
        raise QueuePostError("webhook POST failed: connection error") from None


def post_drafts(drafts, *, fetch_webhook=fetch_webhook_url, http_post=None,
                sleep_s: float = 0.35, sleep=time.sleep) -> int:
    """Post each draft text to #tweet-queue, in order. Returns the
    number posted.

    - An empty draft list posts nothing and does not even resolve the
      webhook: an empty day is silent by design.
    - Every draft is length-checked before the first post, so a bad
      draft can never leave a partial sequence behind.
    - A missing webhook secret fails closed: QueuePostError, nothing
      posted.
    """
    texts = list(drafts)
    if not texts:
        return 0
    for i, t in enumerate(texts):
        if not isinstance(t, str) or not t.strip():
            raise QueuePostError(f"draft {i} is empty or not text; nothing posted")
        if len(t) > DISCORD_CONTENT_LIMIT:
            raise QueuePostError(
                f"draft {i} is {len(t)} chars, over Discord's "
                f"{DISCORD_CONTENT_LIMIT} char limit; nothing posted"
            )
    url = fetch_webhook()
    if not url:
        raise QueuePostError(
            "no #tweet-queue webhook secret resolved "
            f"({' or '.join(SECRET_NAMES)}); failing closed, nothing posted"
        )
    poster = http_post if http_post is not None else _default_http_post
    posted = 0
    for i, t in enumerate(texts):
        if i:
            sleep(sleep_s)
        try:
            poster(url, {"content": t})
        except QueuePostError as e:
            raise QueuePostError(
                f"posted {posted} of {len(texts)} drafts before a failure: {e}",
                posted=posted,
            ) from None
        except Exception:
            raise QueuePostError(
                f"posted {posted} of {len(texts)} drafts before a failure: "
                "webhook POST raised an unexpected error",
                posted=posted,
            ) from None
        posted += 1
    return posted


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Post draft texts (JSON list of strings) to #tweet-queue.")
    ap.add_argument("drafts_json", help="path to a JSON list of draft texts")
    args = ap.parse_args(argv)
    raw = json.loads(Path(args.drafts_json).read_text())
    texts = raw["drafts"] if isinstance(raw, dict) else raw
    try:
        n = post_drafts(texts)
    except QueuePostError as e:
        print(f"post_queue: FAILED CLOSED: {e}", file=sys.stderr)
        return 2
    print(f"post_queue: posted {n} draft(s) to #tweet-queue")
    return 0


if __name__ == "__main__":
    sys.exit(main())
