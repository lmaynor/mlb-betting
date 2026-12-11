# Supereo audit + Google-Agent doc — review notes (Nov 17, 2026, ~11:54 PM CT)

Luc shared two artifacts for the SEO/AI-visibility strategy:
1. Supereo free audit of beezy.fyi: https://supereo.app/audit/bb462293-f134-4817-9714-c879adca1fe9/report
2. Google doc: https://developers.google.com/crawling/docs/crawlers-fetchers/allow-google-agent

## Supereo audit findings
- AI visibility 0/20 on every engine tested (ChatGPT, Gemini, Google AI Mode, AI Overviews, Perplexity). Matches our own Oct 29, 2026 AI search audit (generic discovery still 0). OddsJam is the top pick nearly everywhere (10/20 ChatGPT, 11/20 Gemini, 9/20 AI Mode).
- Most-cited sources across 608 citations, 0 of them beezy pages: betwatch.io (39), oddsshopper.com (29), reddit.com (26).
- Its #1 fix is REAL and verified live Nov 17: beezy.fyi/robots.txt blocks Google-Extended site-wide (Disallow: /), so Gemini app answers cannot read/cite beezy pages. BUT the block is deliberate — it is part of RUL-20261115-crawler-policy (Nov 15, 2026), which disallows training/bulk crawlers and allows search/retrieval crawlers on canonical pages only. Google-Extended is one token covering both Gemini grounding/retrieval AND future training use, so it fell on the training side of that policy.
- Regular Googlebot is NOT blocked (falls in the * group, canonical pages allowed), so the 0/20 on Google AI Overviews / AI Mode is a content-and-authority gap, not a crawler block. Supereo's fix only moves the Gemini app number.
- The rest of the audit's recommendations are gated behind supereo paid plans ($149/mo Copilot, $499/mo Autopilot). NOT recommended under Luc's earn-first / no-new-paid-sources rules; the free layer's one actionable item is the robots question, which we can do ourselves.

## Google-Agent doc (Google for Developers)
- Google-Agent is the user-agent for user-triggered agents on Google infrastructure (e.g., Gemini browsing on a user's behalf) — distinct from Googlebot and Google-Extended.
- Identification: UA contains "Google-Agent", source IPs published in user-triggered-agents.json, plus an experimental Web Bot Auth signature (Signature-Agent: g="https://agent.bot.goog", keys at agent.bot.goog).
- Guidance: allow verified Google-Agent through CDN/WAF/bot rules; the allow must outrank broad bot/ASN rules; skip interactive challenges for verified requests; per-IP rate limits must account for shared egress pools (many users, same IPs) — the same failure shape as our Nov 16, 2026 Vercel 429 incident.
- Fit with Luc's crawler reciprocity rule: Google-Agent is a declared, signed agent — the class the policy labels by name and welcomes. Current state: robots.txt has no named Google-Agent group (it falls under *, canonical allowed); whether the Vercel Firewall "Block training and bulk bots" rule catches it is unverified.

## Decisions for Luc (posed in chat Nov 17, 2026)
1. Google-Extended: allow on canonical pages (Gemini can cite beezy; accepts lifting Google's training opt-out) vs keep blocked (Nov 15 policy stands; Gemini app stays blind).
2. Google-Agent: add an explicit verified allow (Vercel Firewall rule via dashboard on Luc's direction + a named robots.txt group mirroring the retrieval crawlers). Iggy recommends yes.

## Decision and implementation (Nov 17, 2026)
- Luc decided (23:56 CT): ALLOW Google-Extended on canonical pages, in exactly the same shape as the other retrieval crawlers. His stated constraint: he does not want to get throttled by Vercel, so the anti-enumeration protections stay at full strength.
- Implemented under registry item OPS-10 (crawler-policy) as PR #340: https://github.com/lmaynor/mlb-betting/pull/340 — OPEN AND UNMERGED, merging is Luc's call. Branch feat/google-extended-canonical-allow, base main f6e8a07, head c414917d.
- Shape: in beezy-vip/public/robots.txt, Google-Extended left the training/bulk site-wide Disallow group and got the retrieval group byte-for-byte as OAI-SearchBot (Allow: /, Allow: /api/og, Disallow: /*?*, /api/, /dashboard, /login, /signup, /admin, /blocked). Parameterized URLs stay closed to it; no blanket allow. The robots header comment records the amendment; the rest of RUL-20261115-crawler-policy stands. tests/aeo.test.ts pin updated (Google-Extended out of TRAINING_BOTS, into the canonical-only list; all other training assertions intact). Verification on the branch: jest tests/aeo.test.ts 34/34 passed (robots block 13/13 incl. the new Google-Extended canonical case); tsc --noEmit clean; remote files byte-identical to the tested copies.
- Firewall question (from repo + ruling record only, no dashboard): the repo holds no firewall config-as-code (vercel.json carries only a cron; middleware.ts does no user-agent filtering), and the RUL-20261115 verbatim WAF Rule 1 ("Block training and bulk bots") UA list is GPTBot|Applebot-Extended|CCBot|Bytespider|ClaudeBot|Meta-ExternalAgent|Amazonbot — Google-Extended is NOT in it, so per the design record the dashboard hard block was never specced to catch Google-Extended and robots.txt was its only block. The live dashboard rule's exact contents cannot be confirmed from the repo; that check is Luc's, in the dashboard.
- Still open from the decisions list above: item 2 (explicit verified allow for Google-Agent) — not yet directed.


## Companion AEO additions (Nov 17, 2026, ~11:59 PM CT, Luc's direction)

Separate lane from the robots.txt Google-Extended change; robots and its tests untouched.

- **llms.txt added.** beezy.fyi/llms.txt 404'd (verified live Nov 17). New file at `beezy-vip/public/llms.txt` (served at /llms.txt, same static-root convention as robots.txt). Follows the llms.txt convention: H1, blockquote summary, link sections. Factual content only: pre-launch, waitlist open, prices lock at launch, $0 Explorer / $19/mo single-sport / $39/mo all-access / $299/yr, projections with full distributions, line shopping across 14+ books plus Kalshi and Novig, public results ledger. Links (no query strings): /, /pricing, /about, /picks (free Today's Card), /results (public ledger), /compare/oddsjam-alternative (comparison table), /models, /learn.
- **Prices in the /pricing title.** Metadata title changed from "Pricing" to "Pricing: $19/mo single-sport, $39/mo all-access" (renders as "Pricing: $19/mo single-sport, $39/mo all-access — beezy.fyi" via the layout template). Page copy unchanged. This closes the gap first flagged in the Oct 29, 2026 AI search audit.
- **Comparison table confirmed.** The beezy-vs table is on the canonical page https://beezy.fyi/compare/oddsjam-alternative (in the sitemap, reachable with no query string). Not modified; linked from llms.txt.
- **Verification:** AEO tests 34/34 passed; `tsc --noEmit` clean; full jest suite 1470 passed with 2 failures in tests/odds-screen.test.ts that reproduce as a pre-existing timing flake (suite passes standalone 56/56 with and without the change).
- **PR:** #341, open and unmerged (Luc's merge call): https://github.com/lmaynor/mlb-betting/pull/341 — branch `feat/aeo-llms-pricing-title`.
