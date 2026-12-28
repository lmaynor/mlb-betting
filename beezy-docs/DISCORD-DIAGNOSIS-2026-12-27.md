# Discord diagnosis, Dec 27, 2026

Luc's report (11:12 CT): "Disc is completely broken." Checked piece by piece the same morning. One surface was genuinely broken, one was never broken, and one is still waiting on Luc. No webhook URLs, tokens, or bot credentials appear in this file; secrets are named, never printed.

## What was broken: the #tweet-queue webhook path (tweet drafter)

Symptom: the 11:00 CT tweet drafter pass built 58 complete drafts and posted 0; the poster failed closed with "webhook POST failed: HTTP 403" (run_log.jsonl, 2026-12-27T16:58:45Z, slate 2026-12-27, 463 candidates).

Finding: the webhook itself was never dead. Both stored webhooks are live:

- Primary (Secret Manager `discord-webhook-tweets`, webhook name "Beezy Terminal", channel 1560485309983227924, guild 1476027259956494533): metadata GET with a real User-Agent returns HTTP 200 with live webhook metadata.
- Fallback (Secret Manager `discord-ops-webhook-url`, webhook name "beezy-ops", channel 1506788044160893092, same guild): also HTTP 200 live. It was not used and did not need to be.

Root cause: Discord sits behind Cloudflare, and Cloudflare rejects the Python urllib default User-Agent with HTTP 403 and the plain-text body "error code: 1010" before Discord ever sees the request. The drafter's poster (`post_queue.py`, `_default_http_post`) sent no User-Agent header, so urllib's default went out and every POST died at Cloudflare. Proven by controlled probes on the primary webhook's metadata endpoint:

- Default urllib UA: HTTP 403, body "error code: 1010".
- Declared Beezy UA ("Beezy Research (beezy.fyi; research@beezy.fyi)"): HTTP 200, live metadata.
- DiscordBot UA and a browser UA: also HTTP 200.

So the webhook was not deleted, its token was not rotated, and the channel still exists. Any poster anywhere that sends Discord webhooks with a default Python UA will hit the same wall; see the sweep note below.

## The fix, and its proof

Change (checker-style, minimal): `post_queue.py` now sends the declared Beezy agent User-Agent on the webhook POST, with a comment naming the failure mode. Applied to both copies of the file:

- Live copy: ~/workspace/beezy/tweet-drafter/post_queue.py
- Git-tracked copy: ~/workspace/mlb-betting-main/beezy-ops/tweet-drafter/post_queue.py (verified identical to the live copy apart from this fix; left uncommitted in the working tree)

Proof:

1. Unit tests: test_post_queue.py, 5 passed (minutes venv interpreter).
2. Test post: one clearly labeled test message posted to #tweet-queue through the fixed request shape with wait=true. Discord returned HTTP 200 with the created message: message id 1586794615389032460, channel id 1560485309983227924 (the webhook's own channel), author "Beezy Terminal", content matching the test text exactly.
3. Re-post of today's drafts: the runner has no re-post-from-samples mode, so the 58 draft texts were extracted mechanically from samples-2026-12-27.md (every fenced draft block in the Complete drafts and Alt-line ladder sections followed by "Self-check: PASS", in file order; count verified at exactly 58 = 43 main-line + 15 rung, matching the run log's 43 + 15) and fed to the poster's own CLI (`post_queue.py` main), which is the same posting step the runner calls. Result: "posted 58 draft(s) to #tweet-queue", exit 0. The drafting pipeline was not re-run.

## What was not broken: the Discord bot

The bot still runs on Cloud Run (service beezy-discord-bot, us-central1, revision beezy-discord-bot-00007-hxx, Ready). It was NOT moved to this VM; see the Cloudflare section.

- Gateway: instance recycled Dec 26, 19:16Z (SIGTERM, then relaunch); stdout shows "Logged in as beezy-bot#6050, 1 guild(s)" and 13 slash commands registered for the guild. No ERROR-severity logs in the last 48 hours.
- HTTP surface (:8080, the site sync-role and pipeline post-message routes): answering today. A burst of POST /internal/post-message calls at 17:02Z today all returned 200. In that handler a 200 is returned only after the message is actually posted to Discord (a Discord rejection returns 502, a missing channel 404), so those 200s are proof the bot posted to its channels today, minutes after the drafter's webhook failure. No 4xx or 5xx responses in the last 24 hours.
- Conclusion: bot posting and the bot HTTP routes work. The only posting path that was down was the drafter's direct webhook.

## Still waiting on Luc: the bot move and Cloudflare

State checked live today: beezy.fyi nameservers are still ns1.vercel-dns.com and ns2.vercel-dns.com (public DNS lookup). bot.beezy.fyi still resolves inside the Vercel zone; no Cloudflare tunnel record is live. The Dec 27 lane's prep stands (26-record zone export at ~/workspace/beezy-discord-bot/beezy-fyi-zone-export-2026-12-27.txt, cloudflared 2026.12.2 installed), and the Cloud Run bot is untouched, which is the safe state.

The exact step that is Luc's: authorize the Cloudflare connector and move beezy.fyi's nameservers to Cloudflare at the registrar. Until that happens the bot cannot move to this VM (no public inbound route), and the roughly $7/month Cloud Run saving stays unrealized. Nothing about today's breakage depends on this; the bot works where it is.

## Sweep note: other Discord posters

- Pipeline alerts and cards post through the bot's /internal/post-message (Node, sets its own headers): unaffected, proven above.
- Subscriber role sync goes through the same bot HTTP surface: answering 200 today.
- The only other copies of the buggy poster are archived trees (ops160/ops163 backend trees, cloud-model-migration) and the old bot-path tweet_drafter.py in the bot and main repos; none of them is the live poster. The two live-relevant copies are fixed (above).

## Bottom line

"Completely broken" was one broken surface: the tweet queue webhook path, killed by a missing User-Agent header, not by anything in Discord, the server settings, or the credentials. It is fixed and proven, and today's 58 drafts are in #tweet-queue awaiting Luc's review, below one labeled test message. The bot is healthy on Cloud Run. The only open Discord item is the Cloudflare nameserver move, which needs Luc's authorization and is a cost/hosting matter, not an outage.
