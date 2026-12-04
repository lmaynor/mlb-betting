# Argon consult packet: PRD-04 officials market scope and score threshold (Nov 15, 2026)

Decision needed: gate direction for the beezy Daily Card (the site's public commitment: the plays we lock, publish, and grade). Luc's direction is set: the officials market allowlist comes out as a restriction; markets widen; volume is controlled by the Beezy Score threshold instead. What we need from you is the specific configuration and the guardrails, judged against the measured replay below.

## The current gate stack (final board state, repo's own qualifies() code)

Board rows → confluence → card gate (Beezy Score ≥ 40; market EV ≥ 3% and capped at 10%; blended/shrunk EV in band, capped at 10%; sharp-agreement check; ≥4 books behind the consensus) → officials allowlist {NBA threes, NBA rebounds, NHL saves} → dedupe (max 1 per player, max 2 per game). An hourly job locks officials at first sighting intraday. The Score is built from the same three inputs in every market (market edge at 4 points per 1% up to 60, book count up to 20, fair-probability hit points up to 20, the last two scaled by edge), so one threshold is commensurable across markets by construction.

Doctrines in force: all models are market-anchored residuals (de-vigged consensus as fixed offset); we aim to beat soft lines, not closing lines; the blend weight c on the model's disagreement with the market is fitted per stat (NBA threes 0.28, rebounds 0.19, assists 0.18, points 0.07, PRA 0.05; NHL sog 0.30; everything else 0, market stands). Nov 11, 2026 trims set the current allowlist on evidence: NBA assists pricing was contaminated by unreliable minutes projections; NHL skater goals/assists/points never validated as a trained signal; NHL saves is the trained signal. Since then the minutes chapter closed (the prose minutes model was killed on its grade; official injury-report capture is live and complete).

## The replay (Nov 8–14, 2026; 14,303 board rows; sanity-checked: the current gates reproduce the published week exactly: 26 logged officials, 1,483 tracked-eligible, 114 card-gate passes, 6 officials at final state)

State warning: the replay is final board state. The published ~26/week is a first-sighting count (plays locked intraday); today's gates replay to 6 at final state. Thresholds below are therefore calibrated like-for-like on final state unless stated.

Allowlist removed entirely, officials/week at final state by Score floor: 40 → 42, 45 → 14, 50 → 6, 55 → 2, 60+ → 0. Mix at 50: NBA assists 3, NHL sog 2, NBA points 1.
Allowlist widened to fitted-blend markets + NHL saves: 40 → 32, 45 → 14, 50 → 6, 55 → 2, 60+ → 0. The two variants differ only in the 40–44 band (10 plays: NHL points 4, NHL assists 3, NBA pr 1, NFL 2 — note NFL hierarchical rows are also gated out of the served board in production by a separate serving gate).
NHL saves yields ZERO final-state officials at every threshold; all its published plays are intraday first-sightings that do not survive to the final board. NHL sog is the strongest final-state producer (15 plays in the 40 band, 5 at 45, 2 at 50) and is also the only market that ever beat a closing line in our full search program (log-loss 0.6806 vs Pinnacle close 0.6823, n=16,267; soft-layer blend ROI +5.1% [+0.2, +10.0] at the 3–12pp gate).

## The longshot question (Luc's example)

Luc asks why a play like "our fair 2% on a touchdown, book offers +20000" never surfaces. Measured answer: exactly 10 rows in the week carried a bet-side price ≥ +2000 (9 NHL goals o0.5 on defensemen, 1 NFL anytime TD). All 10 fail confluence, all score 0, none passes even with the allowlist off and the score floor at 0. Their claimed market EVs run −0.3% to +87.4% (thin consensus, model does not agree with the side). Structurally, Luc's example is a market EV of about +302%, and the gate caps market EV at 10% and blended EV at 10%, so that class is excluded by the EV caps at any threshold. The caps are the standing phantom-longshot-EV guard (proportional de-vig inflates tail fairs; our RES-06 bake-off on exactly this question ended in no promotion).

## Questions

1. Configuration: with the allowlist gone, which operating point do you rule: Score 50 (reproduces today's final-state volume with the wider mix), Score 40 on the fitted-blend-plus-saves variant (32 final-state, publishes materially above today's ~26/week live), or a different point/variant? Name the variant definition you intend (fully open list vs fitted-blend list) and the score floor as one ruling.
2. Assists: at Score 50, NBA assists is the single largest contributor (3 of 6). Its blend weight is fitted and significant (c 0.18, t +7.65), but it was trimmed Nov 11 over minutes-projection contamination of its pricing. The minutes situation has since changed (model killed, official-report capture live). Does assists belong on the card now, and if so under any extra condition?
3. Longshots and the EV caps: should there be any reachable lane for extreme-price plays (a separate carve-out with its own conditions), or do the 10% market-EV and blended-EV caps stay absolute? If a lane, state its conditions exactly (price band, book minimum, confluence requirement, de-vig method for the tail fair, publication treatment). Judge against this week's evidence: all 10 candidate rows failed confluence and scored 0.
4. Saves: its officials exist only as intraday first-sightings and never survive to the final board. Does that change how saves should be treated under the new configuration (kept as a first-sighting product, dropped, or gated differently)? 
5. Rollout: is a shadow week under the new rule required before it goes live, or can it ship and be judged on the published record? If shadow, name the pass bar.

Answer each question with a ruling and the numbers that bind it. Thresholds, sample sizes, and conditions will be copied exactly into the build spec.
