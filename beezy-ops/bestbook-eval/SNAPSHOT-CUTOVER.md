# Repo odds snapshot cutover to BestBook — pointer + verdict

**PR: https://github.com/lmaynor/mlb-betting/pull/392** (OPS-21, branch
`feat/bestbook-snapshot-cutover`, base `main`, OPEN and unmerged —
opened Nov 30, 2026 at Luc's direction that the repo snapshot runners
still pointed at ParlayAPI should cut over to BestBook.)

## The one-paragraph verdict

The cutover cannot happen yet for MLB, and the reason is the provider,
not the code: **BestBook's API has no MLB league at all** (verified live
2026-11-30 — `/v1/leagues` lists only cbb/cfb/nba/nfl/nhl, and
`/v1/events?league=mlb` returns a 400 "no such value"; the docs' 46
market types are all scoped to those five leagues). The PR therefore
builds the complete BestBook provider path in the repo (client +
adapter + `ODDS_PRIMARY=bestbook` branch in
`mlb/runners/snapshot_odds.py`, credit guard bypassed by design, SGO
inning merge discipline unchanged) and **leaves the MLB default at
"parlay"** — flipping it today would zero the snapshot. The flip
becomes a one-line env change after a catalog re-probe shows an MLB
league. The NBA snapshot tool (`nba/odds/snapshot.py`, previously on
The Odds API — owner-banned Nov 27 — manual-only, no consumers) does
flip its default to BestBook in the same PR, on a complete and positive
catalog verification for every market it serves.

## Details

- Full change record (catalog table market by market, adapter design,
  flip decisions + basis, test counts, external approvals needed):
  the PR body.
- Tests: 29 passed in touched files + 106 in neighboring suites.
- External changes Luc would need to approve to go live later: wire
  Secret Manager `bestbook-api-key` onto Cloud Run as
  `BESTBOOK_API_KEY` + deploy with `ODDS_PRIMARY=bestbook` (only after
  the re-probe). No scheduler changes needed.
- Local copy: `~/workspace/mlb-betting-combined` branch
  `feat/bestbook-snapshot-cutover` @ `8fe8085`; pushed via the GitHub
  connector snapshot route (remote commit `27a29f2`, 9 files, no
  exclusions).
