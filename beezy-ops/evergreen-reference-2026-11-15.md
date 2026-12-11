# Evergreen (EVergreen) reference — Nov 15, 2026

Shared by Luc as "another good reference," with the note that its Autopilot feature is interesting: "it just auto bets on PMs if you log your API key."

## What Evergreen is (verified from its site, App Store listing, and the BetSmart review, Nov 15, 2026)

- +EV feed app for newer/recreational bettors. iOS-first (App Store Jul 31, 2026), solo builder (Drzik Company LLC), web app rough. Premium $4.99/mo or $49.99/yr; free tier with a partial feed.
- Fair price from sharp books + prediction markets, shown with its working: per-book no-vig pills with weights. Default game-line weights: Pinnacle 27%, Kalshi 18%, Novig 18%, Polymarket 18%, BetOnline 14%, Betfair Exchange 6%. Users can move the sliders; weights set per bet type (game lines vs props). FanDuel/DraftKings default to zero weight ("I'm an EV pro" toggle enables them).
- Every card: best price + book, fair odds, EV, letter grade + confidence, suggested stake (% bankroll), all books quoting. Grades, not raw percentages, as the headline.
- Arbs+ tab (arbitrage, middles with stake splits and miss cost, promos). Parlay builder that prices the parlay vs singles and actively talks the user out of the parlay when singles are better EV. 21-lesson +EV course, bet tracking graded against the closing line.

## The Optimizer Bot (verified live at evergreenbets.app/bot, Nov 15, 2026)

- A PAPER account running one fixed, pre-committed rule set, with every bet published: Grade A or better, 3%+ EV, fair price anchored to a sharp book, 85+ confidence (70+ props), priced by 8+ books (4+ props), price under 60 seconds old (20 min props), odds −250..+200 (−300 props), quarter Kelly.
- Live state Nov 15: $1,060.76 from $1,000 (+6.1%), record 1215–1375, 2,601 settled bets, +0.2% per dollar staked on $39,866.74, average CLV +5.4% over 424 bets, 25 open.
- Downswing is public: the BetSmart review's Nov 9 snapshot was $1,105.82 (+10.6%); the bankroll peaked at $1,949.14 in late September per the review. The page itself carries "small sample, cannot tell you whether an edge is real" caveats.
- Exclusion handling is exemplary: 312 NHL launch-week bets (−$673.93) are excluded from totals because a grading bug (SOG read from an always-zero box-score column) distorted the bankroll, and every one of the 312 is still listed individually with the reason. This is a step beyond a plain results ledger: exclusions with reasons, in public.

## Autopilot: NOT verified for Evergreen

- No mention of an "Autopilot" feature, API-key connection, or any bet placement exists in Evergreen's homepage, App Store listing (v1.0.5, Oct 5), the /bot page, or the BetSmart review (updated ~Nov 9, 2026). The review states the opposite: "EVergreen is an analytics tool, not a sportsbook, and it never takes bets or holds your money."
- Luc may have seen an in-app screen, a beta, or a roadmap tease that is not on the public web. Treat Evergreen Autopilot as UNVERIFIED until seen directly.
- The category pattern Luc describes is real and moving, from the same day's search: KalshiEdge markets itself as "Prediction Market Autopilot" (user connects a Kalshi API key, trading permissions only, no withdrawal access or custody, paper bot live, real connections "coming soon"); Snapp AI's App Store listing lets users connect Kalshi / Polymarket US / ProphetX and trade in-app; Arbocado Pro ($49.99/mo) auto-places arbitrage bets at DraftKings, FanDuel, BetMGM, and Caesars through a desktop app.

## Takeaways for beezy

1. **The direction Luc picked on Nov 12 is becoming the category's next feature.** Auto-execution on prediction markets via user API keys is where adjacent products are heading. Evergreen's public sequence is the trust-building order: publish a fixed rule set and a full public paper ledger FIRST (Optimizer Bot), execution later. That mirrors beezy's own stack: NOV-01 paper executor + Results as the public record. If beezy ships user-facing execution, the ledger-first order is the proven packaging.
2. **Steal the exclusion ledger.** Evergreen lists excluded bets individually with reasons. Beezy's Results page should carry the same: any play excluded from headline numbers appears with its reason. Cheap to build, large trust yield, and it matches the verified-public-ledger wedge.
3. **Steal the fair-value transparency.** Per-book no-vig pills with visible weights, and user-adjustable weights with sane defaults, is a clean answer to "why is this the fair price." It maps directly onto beezy's consensus construction and the sharp-weighted consensus adopted in PRD-04; the display pattern is proven at consumer scale.
4. **Pricing pressure is real but segment-different.** $4.99/mo buys a working +EV feed for beginners, against beezy's $39 all-access. Evergreen wins beginners on teaching (course, plain-English explanations) and price; it does not contest beezy's sharper surface. The risk is not head-on competition, it is the beginner segment graduating inside Evergreen instead of discovering beezy.
5. **API-key custody is the category's live risk.** A key that can trade can also be abused if the vault leaks. The emerging standard (KalshiEdge): trade-only permissions, no withdrawal access, encrypted vault, funds never leave the user's account. Any beezy execution design (NOV) should adopt that language and those constraints from the start, and note the regulatory edge: placing bets on users' behalf is closer to an execution service than an analytics tool, which may be exactly why Evergreen's version is not public yet.
6. **Their known gap is our doctrine.** The review's top criticism: no education about sportsbook limits. Evergreen sends beginners to retail books that will limit them; beezy's answer is already exchanges and prediction markets, which do not limit winners the retail way.

Status: reference note only. No backlog item created; Luc can direct registering it (Locktopus precedent was IA-05) if he wants the patterns queued.
