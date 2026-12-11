# Card view mockup, Nov 16, 2026

A phone-width card feed for beezy prop screens, built as a static mockup (Space slug: card-view-mockup). No production code changed. The layout model is the StatsHub prop card Luc screenshotted on Nov 16. The numbers and the claims are beezy's.

## What maps from StatsHub

- One prop per card, stacked in a feed.
- Header row: tip time and a matchup pill, the player's team underlined.
- Player row: headshot circle, name, team, and a book chip at right with the line and price.
- A market band naming the bet, with three proof numbers at right.
- An evidence strip under the band.
- A footer row of three labeled values, plus a thin context line.

## What we changed, and why

- Proof numbers. StatsHub shows record, hit rate, and average. Beezy copy carries no hit rates or recent form, so the band shows our blended chance, our fair price, and the best live price with its book. The card's claim is the price pop: the best live price beats our fair price.
- Evidence strip. StatsHub fills it with recent game results. Ours shows the projection distribution the feed already emits: the span from the 10th to the 90th percentile, a dot at the projection, and a tick at the betting line. The reader sees where the line sits inside our distribution.
- Prices. American odds with the book named. StatsHub shows Bet365 decimal.
- Footer. Projection, projected minutes, and the edge in probability points. StatsHub's season average and opponent-allows cells are absent because the engine does not stand behind them as the card's claim.
- Headshots. The first version used initials. The Nov 16 revision (Luc's direction: logos and headshots for a more premium weight) fills the circle with the real headshot, sourced the way production sources it. See Imagery below.

## The three cards, and where every figure came from

Source: EVSweep/nba_props/projections_latest.json in the site bucket, the same file the projections screen serves. Feed timestamp Nov 16, 2026, 23:26 UTC (5:26 PM CT), lines 7.3 minutes old at pull, engine empirical_ewm_v2, NBA model hier_v1, game logs through Nov 16. Fair prices are computed from the feed's blended probability for the bet side. Edge is that probability minus the best price's implied probability, in points. EV is the feed's own market_ev field.

1. Sam Hauser, threes under 1.5, Orlando at Boston, 6:00 PM CT. Blended chance 43.9% (card shows 44%). Fair price +128. Best price +142 at DraftKings. EV +6.0%. Edge +2.5 points. Projection 1.97 (card shows 2.0), 10th percentile 0, 90th percentile 4. Projected minutes 21.4. Priced at 8 books.
2. Noah Clowney, rebounds over 3.5, Philadelphia at Brooklyn, 6:30 PM CT. Blended chance 52.3% (card shows 52%). Fair price -110. Best price +108 at Novig. EV +6.1%. Edge +4.2 points. Projection 4.52 (card shows 4.5), 10th percentile 1, 90th percentile 8. Projected minutes 21.0. Priced at 7 books.
3. Tari Eason, rebounds under 6.5, Houston at Miami, 6:30 PM CT. Blended chance 48.6% (card shows 49%). Fair price +106. Best price +117 at Novig. EV +4.1%. Edge +2.5 points. Projection 6.72 (card shows 6.7), 10th percentile 3, 90th percentile 11. Projected minutes 26.6. Priced at 9 books. The feed tags this row official tier.

Selection note: the three cards are the largest fair-versus-best gaps in rebounds and threes with at least six books pricing the line. One row had a larger raw gap and was left out: Day'Ron Sharpe threes over 0.5 (fair +260, best +300 at Novig, EV +10.4%). Only four books price it and the engine scores the row 19, so it is not a card the engine stands behind.

Percentile note: the feed carries a 10th and a 90th percentile and a mean. It has no 25th, median, or 75th percentile field, so the strip uses the three values that exist. Nothing was interpolated.

## Imagery (Nov 16 revision)

Every image mirrors the production site's own sourcing, from `beezy-vip/lib/sport-assets.ts` and the assets the repo already ships. All URLs were verified live (HTTP 200, image content type) before the rebuild.

- Headshots: ESPN's CDN, the pattern the site hotlinks today, keyed by ESPN athlete id from the site's own map (`beezy-vip/public/headshots/nba_player_map.json`). Sam Hauser 4065804, Noah Clowney 4712896, Tari Eason 4433192. URL form: `https://a.espncdn.com/combiner/i?img=/i/headshots/nba/players/full/{espnId}.png&w=200&h=146`. Note the site deliberately uses ESPN ids, not NBA personIds; the official NBA endpoints are blocked from our infrastructure.
- Team logos: the site's own dark-variant SVGs (`/logos/nba/{abbr}-dark.svg` on beezy.fyi), the same files the games strip and tables serve. Shown in the matchup pill before each abbreviation and beside the team name in the player row: Orlando, Boston, Philadelphia, Brooklyn, Houston, Miami.
- Book logos: the repo's shipped book marks (`/logos/books/{book}.png` on beezy.fyi), the same assets `components/ui/book-logo.tsx` renders. DraftKings on card 1, Novig on cards 2 and 3, on the price chip beside the book name.
- Fallbacks: a failed headshot reveals the initials circle from the first version; a failed team or book logo hides and leaves the text (abbreviation, team name, book name) exactly as it was. No broken image frames, no placeholder silhouettes. No image fell back in the verified build; all 15 image placements loaded.

## What a production version needs

- A home on an existing screen: a card view toggle on the projections board, which already serves this feed. No new route.
- No new data. Every field on the cards is already in projections_latest.json: line, side, blended probability, best price and book, projection percentiles, projected minutes, book count, game start.
- The feed's own refresh cadence. The mockup is a fixed snapshot of the 5:26 PM CT feed; a production card would re-render on the same cycle the board uses now.


## Revision: initials behind headshots removed

Later on Nov 16, Luc asked for the initials to be removed from behind the headshots. In the rebuilt mockup, a loaded headshot sits clean in its circle with no initials layer behind it or peeking around the edges. The initials remain only as the no-image fallback, shown solely when a headshot fails to load.


## Revision update: grey silhouette fallback, no initials

Luc then replaced the fallback direction: no initials anywhere on the cards. A loaded headshot sits clean in its circle, and if a headshot fails to load the fallback is a grey headshot silhouette (the standard grey default headshot), not initials. This supersedes the fallback wording in the sections above.
