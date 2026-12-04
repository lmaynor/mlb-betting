# Argon ruling: the ladders tab (verbatim)

Source: Gemini notebook "Beezy fyi", new chat "Beezy's Ladders Tab Redesign Ruling" — https://gemini.google.com/app/298dee4bb34165b8
Run: Nov 13, 2026, 12:07–12:12 AM CST. Packet: ~/workspace/beezy/argon-packets/ladders-tab-consult-2026-11-12.md (attached in full; SEND TEXT sent verbatim; Q1–Q7 answered completely, no truncation).
Saved verbatim before any summary, per house rule.

---

Q1. The Tab's Job, Organizing States, and Per-Category Dynamic Cards

Ruling — Split Job (Distribution & Price-Comparison Research by Default, Gated Action Overlay Only):
The Alt & Tail Ladders mode (?view=longshots) is a grouped multi-rung research and cross-book price-comparison surface by default, with an actionable dislocation badge unlocked strictly on rungs that clear the verified consensus gates. Only 23.6% of banked NFL ladder groups reach 4+ books on any rung and 17.2% reach 4+ books on two-sided rungs, while 83%–94% of off-main deviations of 3pp or more are stale openers whose fades lose -6.9% ROI (95% CI [-16.1%, +2.3%]). Making the tab a pure action scanner forces false positives onto the screen; making it a pure chart hides genuine executable dislocations when 4+ fresh two-sided books agree.

Waterfall States vs. Display States (Category Error Rejected):
Do not import the November 12 Novig execution waterfall states (TAKE, REST, WITNESS, OFF) into the UI. Retail sportsbook users cannot rest passive one-sided exchange bids at fair - 3.0c, and WITNESS ONLY (internal routing to Sink A) is an execution concern, not user-facing decision logic. Replace them with three user-facing display states:

VERIFIED DISLOCATION (Actionable — Emerald #57F287 badge): Assigned only when a rung has n_two_sided_ref_books >= 4 at that exact line, dispersion disp <= 0.06, fresh timestamps, and net EV after rung overround above the market's noise floor. Displays both +% vs Mkt and verified +% Net EV (extending OutlierCard's verified badge pattern).

MARKET LADDER (Research / Price Comparison — Slate/Sky #38bdf8 state): Assigned to multi-book ladders that either have no net-of-vig dislocation or sit below the 4-book exact-rung floor (2–3 two-sided books, or a deep two-sided Novig ladder with fewer than 4 external reference books). Shows raw prices, rung overround, and peer payout bars (+% vs Mkt payout only), with zero EV, Edge, or Mispriced claims.

MILESTONE / THIN (Raw Price Directory — Muted #9ca3af state): Assigned to 100% one-sided milestone markets (such as Anytime TD) and single-book ladders. Displays raw American prices and unadjusted implied probability (1 / decimal) with an explicit 1-Sided / No consensus fair tag—no fair odds, no curve, and no deviation badge.

Per-Category Dynamic Cards (Extending OutlierCard):
Every card preserves the OutlierCard layout skeleton (matchup and kickoff header, player headshot, hero price and dislocation badge in the top right, and horizontal peer-book comparison bars below), grouped at the (game, player, stat) ladder level with interactive rung selector pills (40.5, 50.5, 60.5, etc.) instead of isolated single-rung rows:

Category 1 — Continuous Yardage Ladders (rec_yds, rush_yds, pass_yds):

Header: Matchup/kickoff, player headshot, main-line movement anchor (Main: Open 58.5 -> Now 64.5), interactive rung pills, hero price (+441 at 99.5), and dislocation badge.

Dynamic Body: A compact survival probability strip (P(Over) across rungs, drawn as a solid line strictly within fit_ladder's [speak_lo, speak_hi] range and never past 1.5 model SDs) above the OutlierCard horizontal per-book bars for the selected rung, plus a mandatory Rung Vig: X.X% pill.

Category 2 — Discrete Count Ladders (receptions, pass_tds):

Header: Same OutlierCard header with discrete integer rung pills (4+, 5+, 6+, 7+).

Dynamic Body: No smooth continuous curve (count markets carry ~5pp curve-fit residual noise and sharp integer step quantization). Renders a discrete rung step strip (each integer line's consensus probability or raw price range + book count) above the OutlierCard horizontal book bars for the selected rung, subject to a 5.0pp noise floor.

Category 3 — One-Sided Milestone Markets (anytime_td, multi-TD milestones, DFS/Bovada-only ladders):

Header: Matchup/kickoff, player headshot, [1-SIDED MILESTONE] badge, and hero best price (+165).

Dynamic Body: Pure cross-book payout bars (OutlierCard bars with zero fair/EV layer). Because Anytime TD has 0.0% two-sided quotes across all 27,170 banked rows, the card omits Fair Odds, EV%, and curves entirely, showing only the horizontal payout bars (FanDuel +165, DraftKings +150, BetMGM +145), raw implied probability (37.7% implied), and Market avg · N books.

Q2. Unit of Display and What a Deviation May Claim

Primary Displayed Number per Rung:
Display raw American odds as the primary hero figure (matching OutlierCard), paired with its raw implied probability (1 / decimal) and option (i): leave-one-book-out de-vigged consensus probability / American odds at that exact rung whenever n_two_sided_ref_books >= 4 quote that exact line.

Option (ii) (book vs. its own curve) only surfaces internal exchange fragmentation (such as Novig's mid-ladder inversions) rather than a corroborated edge.

Option (iii) (book vs. consensus curve) injects ~5pp fit residual in count markets and breaks across non-monotonic clusters.

Option (iv) (raw prices only) applies automatically whenever exact-rung two-sided reference books drop below 4.

Overround Netting and Noise-Floor Suppression:

Mandatory Overround Netting: Because median rung overround rises from ~2.0pp at main lines to ~8–9pp on alt rungs while tail deviations shrink to 1.72–2.27pp, every probability edge must be computed net of the target quote's vig: Net_EV% = (P_cons_exact * dec_ask - 1) * 100. Gross probability differences without vig deduction are barred.

Noise-Floor Suppression by Market Family: Deviations below the market's structural noise floor are suppressed (— / In line with market):

Continuous Yardage (rec_yds, rush_yds, pass_yds): Suppress anything below +2.5% Net EV (or 2.5pp net probability edge), clearing the 0.3–1.0pp split-half book noise and matching the Nov 12 taker floor.

Discrete Counts (receptions, pass_tds): Suppress anything below +5.0% Net EV (or 5.0pp net probability edge), matching the Nov 11 audit's ~5pp count-market residual floor.

One-Sided Milestones (anytime_td and 1-sided rungs): Suppress all probability/EV claims. Permit only a raw payout premium badge (+% vs Mkt) when at least 4 books quote that exact milestone, the best book beats the leave-self-out peer decimal average by >= +8.0%, and beats the runner-up book by >= +3.0% (matching computeOutliers).

Vocabulary Ban and Named Gate for Edge / EV / Mispriced:

Banned Permanently: The word mispriced is barred across all ladder UI copy, badges, and tooltips (83%–94% of flagged deviations are stale openers).

Named Gate for EV / Edge: A rung may display EV or Edge only if all five conditions hold:

n_two_sided_ref_books >= 4 at that exact rung (leave-target-out);

Cross-book probability dispersion disp <= 0.06;

Reference consensus is fresh (at least 4 reference books updated within <= 30 min on the served board, or <= 900s in live/sink mode) and the target quote is not flagged as a stale opener;

Net EV clears the market-family noise floor (>= +2.5% yards; >= +5.0% counts);

Quote is not a placeholder cap (-99900 or +15000 class).

Q3. Eligibility Under the 4-Book Floor

Treatment of Ladders Under the 4-Book Floor:
Shown with raw prices only and zero fair value, curve fair, or deviation claims of any kind (neither hidden entirely nor shown with a fallback Est. fair badge). Hiding the 76.4%–82.8% of ladders below 4 books eliminates legitimate cross-book price shopping on milestones like Anytime TD, while attaching an Est. fair scalar violates the Nov 12 ruling excluding ladders lacking at least 4 exact reference books. Display a N/4 ref books · Prices only pill so the user knows why fair odds are withheld.

Granularity of the Floor (Group + Exact Rung):

Per (player, game, stat) group: Controls inclusion in the default Two-Sided Ladders (4+ Ref Books) filter (>= 4 distinct reference books quoting two-sided rungs in that player's ladder).

Per exact rung: Controls whether that specific rung displays a consensus fair and can earn a VERIFIED DISLOCATION badge (>= 4 two-sided reference books quoting that exact line). Rungs within the same player card that only have 1–3 books render raw prices only.

Novig Deep Two-Sided Ladder with Only 1–3 Reference Books:

Visibility: Hidden under the default 4+ Ref Books filter; visible when the user switches the filter pill to All Ladders (incl. Exchange-Only).

Surviving Claims: Only self-descriptive exchange market facts survive: raw Over/Under bid-ask prices, each rung's own two-way overround %, and Novig's own monotone-smoothed empirical curve shape (within fit_ladder's speak limit, badged Novig Exchange Shape · Uncorroborated (N ref books)). Zero external fair odds, zero EV%, and zero dislocation badges are permitted.

Q4. Staleness

How Quote Age Enters the Tab:
Display relative lag behind the ladder's freshest reference quote (quote_ts_freshest_ref - quote_ts_book) alongside the kickoff countdown (Kickoff in Xh Ym). The Nov 11 audit showed off-main median |dev| jumps from 2.29pp when quotes are within 5 minutes of the freshest book to 7.22pp when 6–24 hours older. On each book's horizontal bar, display a muted amber lag badge (+42m older) whenever a book trails the freshest reference book in that ladder by more than 30 min (15 min once 15m sweep timestamps are wired).

Suppression Thresholds:

Warn / Strip Action (lag > 30 min behind freshest peer, or board age > 45 min): Keep the quote visible for completeness, strip any EV or Dislocation badge, and label it Stale quote (Xm behind market).

Grey Out & Exclude from Consensus (lag > 120 min behind freshest peer, or quote predates a known lineup/injury status change): Render the bar at 0.45 opacity, exclude it from leave-self-out P_cons, and disable action styling.

Hard Drop (commence_ts - now <= 0): Remove live/post-kickoff quotes completely.

Stale-Opener Detection and Label (Unmoved since open):
Use the stale-opener check both as an internal filter and as an explicit factual label:

Detection rule: A book's alt rung has quote_ts <= modal_open_ts + 5 min while the consensus modal main line has shifted by at least 1.5 yards (or 0.5 receptions/TDs) since open.

Action: Internally block the rung from VERIFIED DISLOCATION (% EV) status (since 83%–94% of these are unmoved openers and fading them loses -6.9% ROI), and render a crisp factual pill on that book's bar: Unmoved since open (Main moved X -> Y).

Main Line's Movement State (Opened X -> Now Y):
Required as a first-class displayed object in every card's subheader (Main: Open 58.5 -> Now 64.5 (+6.0) or Main: 64.5 · Unchanged). Alt rungs cannot be read accurately without seeing where the main distribution sits and which way it has steamed.

Q5. Two-Sided Exchange Ladders vs. One-Sided Milestones

View Architecture:
Keep both inside the existing Alt & Tail Ladders mode pill (?view=longshots) via a primary segmented control: LADDER TYPE: Two-Sided Curves (Default) | One-Sided Milestones | All. Defaulting to Two-Sided Curves ensures the opening screen shows de-vigged multi-book ladders, while Anytime TD and DFS/Bovada milestones remain accessible in one click using the Category 3 milestone card layout.

What One-Sided Milestones May Show:

Allowed: Raw American prices, raw unadjusted implied probability (1 / decimal), an explicit 1-Sided · Overround Unremovable pill, OutlierCard horizontal payout bars across books, and a raw payout premium badge (+% vs Mkt) when at least 4 books quote that exact milestone (>= +8.0% over peer average and >= +3.0% over runner-up).

Forbidden: Never anchor a one-sided milestone against a two-sided curve fitted from other books to claim Fair Odds or % EV.

Handling Placeholder Caps (-99900, +15000) and Plateau Rungs:

Placeholder / Cap Prices (<= -5000 or >= +10000, covering Novig's -99900 through -9900 caps and Bovada's +15000 far-tail cap):

In curve fitting: Exclude strictly prior to fitting (tighten fit_ladder's (0.01, 0.99) filter to American in [-4500, +4500] / P(over) in [0.02, 0.98]).

In display: Hide from the rung strip (with a muted +N extreme tail caps hidden note) and disqualify from Best Price or Outlier badges.

Plateau Rungs (16.1% of multi-rung snapshots with identical adjacent over odds):

In display: Show as posted with a subtle Flat rung tag so bettors see they can take the easier threshold (Over 54.5 vs. Over 55.5) for the same price.

In curve fitting: Collapse consecutive identical-price rungs to the tightest informative boundary (lowest line for identical Overs; highest line for identical Unders) before WLS so flat bookmaker tables do not double-weight a step.

Handling Novig's Non-Monotonic Mid-Ladder Clusters (e.g., Cam Skattebo 48.5–64.5):
fit_ladder's 0.35 RMS logit residual cap alone is insufficient because broken exchange quotes (like 48.5: -344 / -111, which carries a 30.1% two-way overround) either blow up the residual for the entire 24-rung ladder or distort the fit. Enforce a three-step pre-filter before fit_ladder:

Overround screen: Drop any two-sided rung whose two-way vig exceeds 12.0% (1/dec_over + 1/dec_under > 1.12).

Pool-Adjacent-Violators (PAVA) isotonic check: Run book-count-weighted PAVA across a book's surviving rungs to enforce non-increasing P_over(line). If PAVA must adjust any rung by more than 4.0pp (severe mid-ladder fragmentation), exclude that book from anchoring the consensus curve (still show its raw rungs in the table/bars).

Fail-closed fit gate: Pass surviving anchors into fit_ladder, enforcing its 0.35 RMS logit residual cap and 1.5 model SD speak limit.

Q6. Defaults, Scope, and Never-Do Rules

Opening Scope:
NFL only for v1. NFL is the only sport backed by the rung-level sink (182,985 rows, 100% quote_ts coverage); NBA and NHL exist only in accumulator snapshots and NHL has no alternate-market source in any current feed.

Opening NFL Markets (Ranked by Measured Sink Coverage and Two-Sided Share):

Rank | Market | Banked Volume & Two-Sided Share | V1 Card Category & Gate
1 | Receiving Yards (rec_yds) | 67,894 rows · 891 player-games · 55.9% two-sided | Category 1 (Yardage Curve) · >= +2.5% Net EV floor
2 | Rushing Yards (rush_yds) | 32,574 rows · 57.8% two-sided | Category 1 (Yardage Curve) · >= +2.5% Net EV floor
3 | Receptions (receptions) | 37,271 rows · 35.6% two-sided | Category 2 (Discrete Count) · >= +5.0% Net EV floor
4 | Passing Yards (pass_yds) | 15,979 rows · 146 player-games · 71.2% two-sided | Category 1 (Yardage Curve) · Ranked 4th on thin sample depth
5 | Passing TDs (pass_tds) | 1,954 rows · 7.5% two-sided | Category 2 (Discrete Count) · Strict 4-book gate (mostly 1-sided)
6 | Anytime TD (anytime_td) | 27,170 rows · 0.0% two-sided | Category 3 (One-Sided Milestones segment only; zero fair/EV)
— | rush_att, pass_att, pass_comp | 93 / 28 / 22 rows total | Excluded (negligible coverage)

Defaults:

Sport: NFL.

Segment: Two-Sided Ladders (4+ Ref Books).

Fair Source: Exact Multi-Book Consensus Only (n >= 4, disp <= 0.06) (remove the Multi-Book + Player Curve scalar fallback).

Reference Books: All active two-sided sportsbooks and exchanges on the board (Novig, DraftKings, FanDuel, Caesars, bet365, BetMGM, Fanatics, plus Pinnacle where present), evaluated leave-target-out. One-sided DFS apps (Underdog, PrizePicks) and 84%-one-sided Bovada count toward the 4-book reference floor only on rungs where they post a valid two-sided quote (overround <= 12%).

Sort Order:

Within a player card: Strictly ascending rung line order (39.5, 49.5, 59.5...).

Across player cards: Kickoff time (soonest first), pinning VERIFIED DISLOCATION cards to the top of each game window, followed by MARKET LADDER cards sorted by two-sided book count descending.

Never-Do List (Confirmed and Extended):

Confirmed (all 5 candidates):

Never show a deviation without its rung's overround (Rung Vig: X.X%) beside it.

Never let a single-book (or 2–3 book) ladder render a fair value.

Never draw a curve past its fit's speak limit ([speak_lo, speak_hi] and <= 1.5 model SDs).

Never rank rungs across players by an unverified deviation or EV number.

Never display a rung whose quote predates a known lineup or injury state change.

Extended (+4 binding rules):
6. Never use the word mispriced anywhere in ladder UI copy, badges, or tooltips.
7. Never compare a book's price at line K against consensus fair at modal line M without a curve (prevents 12–37pp quantization artifacts).
8. Never render placeholder tail caps (-99900, -49900, +15000) or broken overround quotes (> 12% two-way vig) as valid prices or curve anchors.
9. Never render trend, streak, or L5/L10 hit-rate text anywhere on a ladder card.

Q7. Feasibility Ruling (Backend Items 1–6 & Sequencing)

Backend Item | Ruling | Rationale
1. Per-quote timestamps (quote_ts / lag_sec) | REQUIRED FOR V1 | Without quote-level age, Q4's staleness suppression and Unmoved since open labels cannot run, exposing users to the 83%–94% stale-opener trap. Already present on 100% of NFL sweep rows.
2. Group eligibility metadata (n_books_any, n_books_2sided, disp, modal_open, modal_now) | REQUIRED FOR V1 | Must be computed pre-cap in ev/odds_board.py where the full rung set is visible so the 4-book floor and disp <= 0.06 gate are never corrupted by client-side row truncation.
3. Curve points + fit metadata (curve_points, residual, speak_lo, speak_hi) | DEFERRABLE TO V1.1 | V1 can ship full grouped cards using exact-rung consensus bars and discrete rung-by-rung probabilities; adding curve_points (post-PAVA fit_ladder) in v1.1 adds the continuous yardage survival line.
4. Row-cap relief for ladders (group-atomic cap or /api/public/odds/ladder) | REQUIRED FOR V1 | Splitting a player's rungs at the 3,000-row board cap breaks grouped ladder cards; ev/odds_board.py must keep (game, player, stat) groups atomic or expose a full-ladder endpoint.
5. Model probability per prop rung (GameModelLadder analogue) | REJECTED / STRUCK | Unnecessary machinery. Market consensus is the primary anchor, and the Hydrogen compound-tail thesis is INSUFFICIENT-DATA (n = 55, zero pricing validation). Do not build a per-rung prop model feed before a banked season validates it.
6. Explicit is_one_sided & is_placeholder_cap flags | REQUIRED FOR V1 | Lightweight boolean flags (overround > 0.12 or -99900 / +15000 cap detection) prevent exchange cap dirt from leaking into cards or consensus math.

Minimum V1 Set and Sequencing:

Minimum V1 Backend Set: Items 1, 2, 4, and 6 (quote_ts / lag_sec, pre-cap group eligibility + modal_open/modal_now, atomic ladder grouping under the row cap, and is_one_sided / is_placeholder_cap flags).

Sequencing: Wait for Items 1, 2, 4, and 6 before launching the redesigned tab—do not ship on today's payload. Today's payload lacks quote timestamps and splits ladders across the 3,000-row cap, which would force the UI either to display unverified stale-opener EV badges or render incomplete rung lists. Wire Items 1, 2, 4, and 6 into ev/odds_board.py first (1 backend PR from existing NFL sweep fields), ship V1 with per-category dynamic OutlierCard-style cards across NFL's top markets, and follow with Item 3 (curve_points) in V1.1.
