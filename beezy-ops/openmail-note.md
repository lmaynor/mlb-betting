# OpenMail (openmail.sh) — note, Nov 2, 2026
Luc flagged it while choosing a @beezy.fyi email provider. Checked live Nov 2, 2026. NOT signed up.

## What it actually is
- Email API built for AI agents, not a human mailbox service. Each agent gets its own inbox, created by API or CLI (`openmail init`, POST /v1/inboxes), replies arrive instantly by webhook or WebSocket, attachments are parsed into LLM-ready text, MCP server available.
- Built for OpenClaw, Hermes and Claude Code out of the box. Modes: Tool (agent sends/reads only when asked), Notify (agent alerts the human on new mail), Channel (agent answers incoming mail autonomously).
- No Gmail-style human inbox experience is the product. The human interacts through the agent or a console, not a mail app.

## Pricing (their site, Nov 2, 2026)
- Free forever: 3 inboxes, 3,000 emails/month, 3 GB, 100 sends/day, no credit card. Addresses on their domain only.
- Pro: €9/month (pricing page also shows $9 in places) for 10 inboxes, 10,000 emails/month, 10 GB, then €1 per extra inbox, €0.001 per extra email. Custom domains only on Pro and above, unlimited on Pro.
- Enterprise: custom, dedicated sending IPs, SSO, SLA.
- Custom domain setup: point DNS records, verify, SPF/DKIM/DMARC handled by them. EU data residency on every plan. SOC 2 in progress, not completed.

## Risk / evidence check
- Founded 2026 (Slashdot listing). No public reviews found: no G2 reviews, nothing meaningful on Trustpilot/Reddit/HN per an independent Infraforge review, which was built entirely from OpenMail's own docs because nobody has written about running it in production.
- Deliverability claims ("pre-warmed", lands in primary inbox) are vendor claims only, unverified independently.
- Pro sends from shared IPs (dedicated IPs are Enterprise only), so IP reputation is partly other customers' behavior. Per-inbox reputation isolation is their stated mitigation.
- Cold sending is capped on the network (review notes a 500/day account-wide cold cap on Pro). Irrelevant at beezy's outreach volume, but it shows the network is managed tightly.

## Verdict for beezy
- Does NOT replace the luc@beezy.fyi human mailbox. Luc needs to personally send and read partner negotiations (Gambly, ParlayAPI) in an inbox he controls and can check on his phone. Google Workspace at $7/user/mo annual is cheaper than OpenMail Pro, proven, and is Gmail. OpenMail Pro at €9/mo buys no price advantage for this job.
- Where it IS genuinely interesting: a separate agent inbox on the domain later, e.g. an address Iggy/agents use to sign up for services, receive API key and verification mail (Unabated key signup is a live example), and monitor replies, without touching Luc's personal Gmail. That is the use case it was built for.
- Recommendation: Workspace for Luc first. Revisit OpenMail only when there is a concrete agent-mail workflow, and test deliverability on the free tier (their domain) before paying or pointing beezy.fyi DNS at a 2026 startup with no track record.
