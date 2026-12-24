# Handoff -- 2026-12-23 -- Catch-up review of the last 50 merges (Dec 8 - Dec 23) and areas of need

Docs only. Branch `docs/context-handoff-catchup-2026-12-23`, based on `origin/main` at `6cf8819d` (PR #507). No code, no deploy, nothing run
against Cloud Run, Clerk or GCS. The last handoff before this one was 2026-12-09 (`handoff_2026-12-09_oidc_callback_roles.md`), so this
covers what merged after it. `CONTEXT.md` section 29 and 30 (added in the same PR) hold the standing description; this file holds the status.

Method: `git log --first-parent` over the last 50 merges on `origin/main` (487 files, +43k / -4k), merge subjects and PR bodies, `git diff
--numstat` by directory, and spot reads of the module docstrings. Counts below are from that read. Nothing here was verified against a live
service. Every "deployed / live" statement is explicitly marked UNCHECKED or comes from the 12-09 handoff.

## What merged (grouped)

| Area | PRs (examples) | Notes |
|---|---|---|
| Contest auth crossing | OPS-140..152, 204, 205, 206 (#446-#453, #475-#480) | Hosted Account Portal, nonce bridge, OIDC code flow with Clerk as IdP, roles lookup, embedded sign-in, stranded-crossing retry, code-exchange telemetry |
| Contest sportsbook | OPS-110, 121, 122, 124, 134, 158, 159, 161-165, 170, 172, 174, 178, 215, 216, 221, 222 | Live betting + cash out, parlay groups (10-leg cap), SGPx, alt ladders and alt legs, boosts, chat tab, snapshots/rollback, adaptive cadence |
| Contest polish / fixes | #486, #487, #492-#497, #503 | Layout fixes, FAU team-name canonicalization, pool Settled column, fixture time fix |
| ProphetX (MAK-04) | #474, #484, #489 | Two-sided quoting built DARK, fee model rebuild, freshness policy, paper clock and paper grader. Enablement OFF |
| NBA in-game win model (MOD-58) | #505 | Market-free penalized logistic GAM, capture/replay, preregistration, control harness. Research only |
| NHL SOG | #504 plus `sog-book-channel`, `nhl-sog-prospective-bank` | Card-layer hillclimb, prospective evidence bank |
| Other | OPS-134 (#441, #478), OPS-146 (#450) | SGP market blend (shadow only), NFL wind alias fix |

## Areas of need (ranked)

1. **contest-app has no committed deploy path, and what is live is unknown.** `contest-app/` has no Dockerfile or `.dockerignore`, and `deploy/`
   has only `setup_contest_scheduler.sh` for contest. The 12-09 handoff found `beezy-contest` on Cloud Run running a pre-OIDC image
   (`beezy-contest-00003-jlx`, tag `690e448`), with the OIDC image `2d6d482` built but never deployed. About 30 contest-app commits have merged since.
   UNCHECKED: which revision serves traffic today, and whether `CLERK_OAUTH_CLIENT_ID` / `CLERK_OAUTH_CLIENT_SECRET` / `CLERK_SECRET_KEY` are set.
2. **Contest money and pricing logic is being fixed by patching.** Most-touched files in the window: `contest/service.py` (11 commits),
   `contest-app/components/contest/contest-client.tsx` (11), `contest/slips.py` (10). Cash out went through OPS-122, 163, 221 and 222 (payout legs,
   keypad entry). A design pass plus property tests on the Python/TS parity surface (`cashout`, `sgp`, `margin`, slip math) would cost less than
   the next three patches.
3. **contest-app tests do not run in CI.** No file under `.github/workflows` mentions `contest-app`. Its tests are about 19 files run by hand through
   per-file `tsc && node --test` scripts in `contest-app/package.json`. PR #494 merged with a red `test_contest_api` check (a time-dependent
   fixture); PR #495 fixed it. A red check merged on direction, which is the owner's call, but it shows the gate is not trusted.
4. **Docs drift.** `CONTEXT.md` was last updated 2026-11-17 and had no contest-app, OIDC, ProphetX paper clock, MOD-58 or SOG book-channel
   description. Fixed in this PR (sections 29 and 30). The 12-09 handoff's step 7 asked for exactly this.
5. **Evidence discipline on the research lanes.** MOD-58, NHL-09 and ProphetX are large (about 5.3k, 4.1k and 5k+ lines). All three are labelled
   research / dark / paper in their code, but none has forward CLV. NHL-09 is a hillclimb: its PR body should state how many variants were tried
   and the multiple-testing penalty (CLAUDE.md rule). I read only the PR subject, not the body. UNCHECKED.
6. **Older backlog.** E05 (NRFI drift), T12 (live lineups), T17 (promotion criteria) and E07 (scheduler health) are still unticked in section 16, whose
   own date is 2026-11-02. Some may be done without the tick.
7. **GCP burn.** `contest/cadence.py` records that the main service's billable instance time rose about 25x when the contest arrived, driven by an
   every-minute pass. OPS-216 and the Astra cadence policy (PR #498) address it. UNCHECKED: whether the burn actually fell. The 80 s worst-case
   stored-quote age is explicitly not measured in production.

## Next steps (in order)

1. Owner: confirm what revision `beezy-contest` serves (`gcloud run services describe beezy-contest --region us-central1`), then follow the
   12-09 runbook if OIDC is still not live.
2. Infra PR (its own PR): contest-app `Dockerfile`, `.dockerignore`, `deploy/deploy_contest_app.sh`. Check the old Dockerfile with the owner first.
3. Infra PR: run the contest-app `test:*` scripts in CI.
4. Retire the old beezy-vip contest crossing (`/auth/entry` intent=contest, `/auth/handoff` contest finish, `lib/auth/shell.ts`) once OIDC is proven.
5. Small hardening: require `aud` in `contest-app/lib/contest/oidc.ts`; cache JWKS.
6. Tick or retire the stale section 16 items.

## Gotchas

- `beezy-ops/` is the ops stack's canonical home inside this repo (`beezy-ops/GIT-WORKFLOW.md`): merged changes are synced by hand into the
  deployed working copy `~/workspace/beezy` on the dev VM. A merged `beezy-ops/` PR that was never synced has not landed.
- Several `beezy-ops/` documents cite rulings under `~/workspace/beezy/astra-rulings/` that are not in this repo (for example the MOD-58 and
  cadence rulings). The repo holds the code and the preregistration, not the rulings.
- Use `origin/main` for diffs: a stale local `main` showed 1967 files in the 12-09 session.
