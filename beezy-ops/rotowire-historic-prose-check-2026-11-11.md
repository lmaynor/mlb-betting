# RotoWire historic prose check — Nov 11, 2026

**VERDICT: BACKTESTABLE to 2021-22** — RotoWire's player-news archive serves dated, full-text blurbs continuously back through the spike's entire design span (verified by direct paging to April 2021, with the archive not yet exhausted). The binding constraint is no longer data: it is consent. RotoWire's Terms (Article VI) bar automated collection without express prior **written** consent, and Article VII as written restricts AI-tool use and persistent storage of their content. The existing arrangement is a verbal OK covering the NHL lineups names-only cache. Banking the NBA news archive is technically a ~2,000-request job; doing it cleanly is Luc's written-consent call.

**CORRECTION (same day):** an earlier version of §1 quoted three Kawhi Leonard blurbs — a Jan 1, 2025 item raising the restriction question, a Jan 3, 2025 item headlined "Likely to operate with minutes restriction," and a Jan 4, 2025 item citing a "hard cap of 20 minutes" — taken from a mid-run output delivery for the paging job. When the job's own saved response files were parsed afterward, those items were **not in the data**. They are withdrawn. §1's Kawhi subsection below was rewritten from the saved files; the Embiid and Banchero subsections were re-parsed from their saved files and are unchanged. The verdict does not rest on the withdrawn quotes (it rests on archive depth and dated-prose existence, both file-verified), but the case accounting changes: explicit restriction language appeared in **0 of 3** sampled pre-return windows, not 1 of 3.

This addendum corrects the minutes-restriction spike (`minutes-restriction-unders-spike-2026-11-11.md`) where the evidence requires it. The spike's §1.3 / §4 conclusion — "Arm T (text): FORWARD-ONLY. No historical comment corpus exists" — is **refuted as a claim about availability**. It is true only of our own bucket: our banking drops the prose. The corpus exists, at the source, at full depth. Details and consequences in §5 below.

Method note: verification sampling only. ~30 requests to rotowire.com, paced, declared User-Agent `Beezy Research (beezy.fyi; research@beezy.fyi)`; two reads of our own GCS box-score files; no GCS writes; no repo changes.

---

## 1. Archive depth — three verified return cases

Cases identified from banked hoopR box scores (absence = consecutive team games not played, bounded by played games):

| Player | Season | Missed | Return game | Return minutes |
|---|---|---|---|---|
| Joel Embiid (PHI) | 2023-24 | 29 team games (Feb 1 – Mar 31, 2024) | Apr 2, 2024 vs OKC | 29 |
| Kawhi Leonard (LAC) | 2024-25 | 34 team games (Oct 23, 2024 – Jan 2, 2025) | Jan 4, 2025 vs ATL | 19 |
| Paolo Banchero (ORL) | 2024-25 | 34 team games (Nov 1, 2024 – Jan 9, 2025) | Jan 10, 2025 vs MIL | 27 |

For each, the player's RotoWire news archive was paged backwards from today to the return window. **Dated blurbs exist in the pre-return window in all three cases**, carrying coach quotes, beat-source attribution, and status-trajectory language.

**Kawhi Leonard — dense trajectory, no pre-return restriction statement; explicit restriction language in the same stint, nine days post-return.** Six blurbs in the window, Dec 29, 2024 – Jan 5, 2025: a G League assignment and recall (Dec 29–30, the ramp-up signal), Jan 3 "Questionable, but likely to play Saturday" (Chris Haynes), a contradictory Jan 3 "Ruled out for Saturday" item (Joey Linn of SI.com) that the archive carries even though Leonard played — a reminder that the archive contains superseded and occasionally wrong updates, not a cleaned record — Jan 4 "Cleared to suit up" (Law Murray of The Athletic), and the Jan 5 recap of his 19-minute debut. His debut cap was **not** pre-announced anywhere in this window. The archive does carry explicit, coach-attributed restriction language for this exact capped stint, one game-week later:

- Jan 13, 2025 — "Remains on minutes limit Monday": *"Head coach Tyronn Lue confirmed that Leonard (knee) will remain under a minutes restriction during Monday's game against the Heat, independent NBA writer Justin Russo reports."*

Across all 300 sampled Kawhi updates, "restriction" appears exactly twice (the Jan 13, 2025 item above, and a Jan 12, 2026 item limiting him to around 30 minutes with an ankle issue). So the archive proves the *kind* of language exists at this depth, but in this case it confirmed the regime after the return rather than predicting the debut: the text arm's value here would have had to come from the ramp-up trajectory (G League assignment, recall, questionable-but-likely), not from a stated cap.

**Joel Embiid — coach quotes and trajectory, no explicit cap language.** Eight blurbs, Mar 27 – Apr 2, 2024, including:

- Mar 27, 2024 — "Hopeful for regular-season return": *"Coach Nick Nurse said Wednesday that Embiid (knee) has a "very good" chance of playing before the end of the regular season, Tim Bontemps of ESPN.com reports."*
- Apr 1, 2024 — Wojnarowski reports a return "at some point this week"; the same day a second blurb rules him out for Tuesday; Apr 2 he "ascends to questionable," is "expected to play," and plays 29 minutes. No blurb in the window states a minutes cap; his realized cap was mild (29 minutes vs a mid-30s baseline). This window is trajectory/availability signal, not restriction signal — consistent with the spike's warning that the classifier's job is reading trajectory, not transcribing stated caps.

**Paolo Banchero — dense trajectory, coach quote, no explicit cap language.** Ten blurbs, Jan 6–10, 2025, including a full practice (Jan 8), a questionable listing, a Shams Charania return report, and a Jan 9 game-time-decision blurb quoting coach Jamahl Mosley (via Jason Beede of the Orlando Sentinel). He returned Jan 10, started, and played 27 minutes. No explicit minutes-restriction statement appears in the sampled window.

**Deepest season reachable.** Paging Embiid (the league's highest-volume news subject) from Nov 2026 backwards: 900 updates in 9 requests reached **April 25, 2021** — i.e., 2020-21 season items — with the endpoint still reporting more available (`noMoreUpdates: false`). No archive floor was hit anywhere in the tested range. Within-case reach differed only by news volume: Kawhi's Jan 2025 window took 3 requests, Banchero's took 2, Embiid's Apr 2024 window took 5. Depth is uniform in time; cost varies by player.

One caveat on timestamps: displayed blurb dates are day-granular. The underlying records carry full timestamps (the pagination cursor is timestamp-precise) and cursor order is chronological, so within-day ordering is reconstructible, but a blurb's clock time versus a same-day tip is not printed in the fragment. For the design's decision time (last official report ≥60 min pre-tip), date + ordering will usually suffice; same-day edge cases need the official report as the timing anchor, which the design already uses.

## 2. Access surface

**How the pull works (measured, not inferred).** The player page (`/basketball/player/{slug}-{id}`; IDs verified: Embiid 3572, Kawhi 3195, Banchero 5700) server-renders the latest ~6 updates with full factual text — the factual news is public; only RotoWire's fantasy "ANALYSIS" take is subscriber-gated ("Subscribe now to instantly reveal our take on this news"). A "Read More News" button pages the archive through a public AJAX endpoint:

```
GET /basketball/ajax/get-more-updates.php?type=player&itemID={id}&lastUpdateTime={cursor}&numUpdates={n}
```

It returns JSON (`updatesHTML`, `newLastUpdateTime`, `noMoreUpdates`). The site's own UI requests 25 at a time; `numUpdates=100` was honored on every call in this check. Each update fragment carries headline, date, full factual text, and injury tag where applicable. No login was needed or used for anything sampled.

**How the repo consumes RotoWire today.** Exactly one integration: `nhl/data/rotowire_lineups.py` — a single public page (`/hockey/nhl-lineups.php`), one request per job firing, identifiable User-Agent, and only a names-only derived cache stored (`EVSweep/nhl_games/confirmed_goalies.json` plus a per-day archive). Its docstring and CONTEXT.md both record the basis: a **verbal** OK from RotoWire, with their terms (Article VI) requiring written consent — "get it in writing" is already the repo's own standing note. There is **no NBA RotoWire wiring at all** (zero references under `nba/`); NBA news enters only via the ESPN injuries feed, whose banked frame drops the comment fields. No RotoWire API key, feed, or credential exists in the stack; no public self-serve RotoWire API for historical news was found in this check (RotoWire licenses data commercially — a sanctioned feed is a sales conversation, not a signup page).

**Terms posture (reported, not ruled on).**

- robots.txt: `User-agent: *` carries no blanket disallow (only /account/, /forum/, login paths). Robots is not the constraint.
- Terms of Service (`/termsandconditions.php`, fetched today), Article VI — "Automated Access; No Scraping; Rate Limits and Access Controls": *"Except with RotoWire's express prior written consent, you shall not... access, collect, harvest, or extract the Services or any Content by any automated means, including, without limitation, web scraping, data mining, harvesting, crawling, spidering, indexing, screen scraping, robots, bots, crawlers, spiders... or any other automated device, method, or process."*
- Article VII — "Artificial Intelligence; Prohibited AI Use" — as written prohibits using an AI tool to "scrape, extract, reproduce, restate, summarize, translate, or generate output based on or substantially derived from any RotoWire Data or other Content," and prohibits storing RotoWire Data in "any context window, working memory, vector store, embedding store, knowledge base, or other persistent index or data store designed or configured to enable an AI Tool's subsequent retrieval, query, or use of such data."

Read together: the current terms text bars exactly the two things a text-arm backtest needs — automated bulk collection of the archive, and persistent storage of the prose for AI calibration — absent express prior written consent. The existing verbal arrangement covers a names-only lineups cache fetched one page at a time; an NBA news-archive crawl for model calibration is a different scope on both axes. The clean path is the same one the repo already took for lineups, upgraded to writing and scoped to NBA player news for internal calibration. That is Luc's decision; nothing in this check pulled more than verification samples.

## 3. Case-window pull size

Pagination is cursor-based and strictly backward from the present — there is no date jump. Cost per player is therefore driven by news volume *since* the window, but a single backward pass banks every season's windows at once, and a job can stop as soon as it passes a player's oldest needed window.

Measured per-player costs (player page + AJAX at 100/update batches, ~117 KB JSON per batch):

| Player | Target window | Requests to reach it | Full pass to Oct 2021 |
|---|---|---|---|
| Embiid (highest volume) | Apr 2024 | 5 AJAX | 9 AJAX (900 updates, archive still open) |
| Kawhi | Jan 2025 | 3 AJAX | n/a (not run) |
| Banchero | Jan 2025 | 2 AJAX | n/a (not run) |

Population math, using the spike's numbers: rotation return cases run ~1,300/season all-reason (baseline ≥15); the design's text-relevant filter (injury returns, missed ≥4, baseline ≥18, plus the Questionable/Probable class) is ~200–500 cases/season. Cases cluster on repeat players; distinct players across 2021-22 → 2025-26 ≈ 550–800. Typical rotation regulars carry far less news than the three sampled stars (whole archives often under 300 updates = ≤3 batches). At a weighted average of ~3 requests per distinct player:

- **Total: roughly 1,700–2,400 requests** for the complete five-season corpus (all updates for case players; the 10-day case windows are sliced locally afterward).
- Raw volume ≈ 200–280 MB of JSON fragments; the parsed corpus (date, headline, text) is tens of MB; the window-sliced subset (~20k blurbs) is a few MB.
- Wall clock at polite pacing (1 request / 2.5 s): **~1.5 hours**. This is a one-time backfill; the forward feed thereafter is one small daily pass per active player using the same endpoint.

Per-player pagination does **not** force full-archive pulls in the expensive sense: the pass stops at the oldest needed window, and multi-season players amortize — one walk serves all their cases. The honest inefficiency is that a player whose only case is recent still costs the walk from today to that window (usually 1–2 batches).

## 4. ESPN fallback — not a fallback for history

Checked briefly, as scoped. ESPN's per-athlete news endpoint (`site.api.espn.com/apis/site/v2/sports/basketball/nba/athletes/3059318/news`, Embiid) returned **403 Access Denied at ESPN's edge** from this network — the same egress block class this stack has hit on ESPN before — so its depth could not be verified from here. Structurally: ESPN's public player surfaces carry wire-story news, not the fantasy blurb stream; the `longComment` prose in our injuries feed is a live payload (banked only as change snapshots from 2026-10-20, comments discarded). No reachable ESPN surface with multi-season dated per-player blurbs was found. The fallback is moot in any case: RotoWire depth is proven, so ESPN history is not needed.

## 5. What this corrects in the spike

1. **"Arm T is forward-only" → withdrawn.** The text arm is backtestable on the same span as Arm S: designations reconstructible 2021-22 → today (spike §1.2, unchanged), prose now verified over the identical span. Arm T's band→minutes calibration can be fit on dev seasons (2021-22 → 2023-24), and the pre-registered text kill bar (band-mapped MAE beats Arm S by ≥10% relative and ≥0.4 min at n ≥ 150, on the *same cases*) can be executed as a **historical backtest on 2024-25 / 2025-26** instead of waiting ~5 weeks of forward shadow to accumulate n=150. The forward shadow remains valuable as a drift check, and is still required for the prop arm — but it is no longer the text arm's only path to a verdict.
2. **What does not change.** The prop arm stays forward-only (that rested on line storage — opener + near-tip snapshot, CLV ≈ 0 by construction — untouched by this check). The spike's central reframe also stands: the near-tip line already reflects public text, so any historical text edge is interpretation (this cap is harder than the average cap), exactly the claim the backtest now gets to judge. And the coverage reality from the cases: explicit restriction language is rarer than the rosiest reading — it appeared in **0 of 3** sampled pre-return windows (the one verified instance in these players' archives, Kawhi on Jan 13, 2025, confirmed an ongoing restriction nine days after his return). Trajectory and ramp-up language is the rule, and that is what a historical text backtest would actually be grading.
3. **The blocker moved, it did not vanish.** Storage was the spike's blocker; consent is this check's. Bulk automated banking of RotoWire prose, and storing it for AI calibration, sit squarely inside Terms Articles VI and VII as written, and the existing verbal OK does not cover this scope. Recommended sequence for Luc: (a) written consent request to RotoWire scoped to NBA player-news archive for internal model calibration (the lineups relationship is the door; ask about a licensed data feed in the same conversation); (b) on a yes, the backfill is a ~2,000-request, ~1.5-hour job and Arm T becomes a backtest, not a waiting period; (c) on a no, Arm T reverts to forward-only on prose we generate rights to ourselves (our own ESPN-feed banking with the comment fields retained, which the spike already specced).

*Verification tally for this check: 3 cases confirmed from banked box scores; 500 Embiid updates + 400 depth-probe updates + 300 Kawhi updates + 200 Banchero updates sampled, every quoted item re-parsed from the saved response files; terms and robots read in full text; ESPN fallback attempted once (403). No bulk collection was performed; sampled fragments were held in /tmp only.*
