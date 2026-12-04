# OSS review — Prometheus-Frameworks/TIBER-Research (Nov 11, 2026)

VERDICT: SKIP as an adoption; kindred-spirit reference only.

## What it is
A research-governance framework for agent-run football/fantasy research: file-backed custody of immutable inputs, evidence lineage, deterministic packets, preflight activation checks, reviews, and terminal seals. ~17k LOC TypeScript (incl. a 6,232-line validator), JSON-Schema contracts, extensive adversarial tests, MIT license, active since Jul 2026. Authority split across sibling repos: TIBER-Ops owns authority (activation/promotion/revocation), TIBER Research owns custody, executors (Codex/Claude Code/local models) are interchangeable roles; "no Research artifact grants action authority; consumers pull."

## Why not for us
- It is an operating system, not a tool: adopting it means adopting their multi-repo authority structure and contract machinery. Our equivalents already run lighter and lived-in: dated memory files, the profitability/ evidence folder, verbatim Argon records, pre-registered bars inside spike docs, PR discipline, git history as the seal.
- No market content: the football studies are descriptive/fantasy; nothing market-relative exists to grade against our bars.
- The one mechanism worth naming: hash-bound preflight + terminal seals, i.e. sealing a pre-registration so it cannot be edited after results land. Our pre-registrations already live in committed docs and PR bodies; a hash seal is a marginal upgrade, not a gap.
