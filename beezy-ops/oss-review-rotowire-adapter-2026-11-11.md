# OSS review — JordonNes rotowire_adapter.py (Nov 11, 2026)

VERDICT: READ — the most useful link of the day for the RotoWire thread. It documents RotoWire's OFFICIAL API surface from a working third-party integration.

## What it reveals
- RotoWire runs a keyed JSON API at api.rotowire.com (?key=ROTOWIRE_API_KEY&format=json):
  - News updates: /Basketball/NBA/News/Updates.php (also NFL, MLB, CFB paths) — called with hours=24; returns Updates[] with Player {Id, names, InjuryStatus / NBAInjuryStatus, Link}, Team, Injury, Headline, Notes (THE PROSE), DateTime, Id.
  - Injuries: /Basketball/NBA/Injuries.php (NFL, MLB) — Players[] with Injury {Status, Type, Location, Detail, Side, ReturnDate}.
  - Depth charts (NFL/MLB/NBA/CFB/CBB) and MLB projected lineups also exist.
- Public RSS is the free/default source: rotowire.com/rss/news.php?sport=NBA (current items only) — a syndication surface designed for consumption, i.e. the clean FORWARD-capture source.
- The adapter itself is an evidence-only context collector (keyword status classifier, append-only CSV, composite registry); its posture ("RotoWire is evidence only, never creates a pick") mirrors ours. Not code we need.

## Effect on the RotoWire plan
1. The consent conversation changes shape: not "may we crawl your pages" but "what does API access to NBA News + Injuries cost, and does the API expose historical updates?" — a normal vendor question to an existing partner. The News endpoint's hours=24 call suggests recent-window serving; API history depth is UNKNOWN and is now an explicit question for that conversation (site-archive depth to 2021-22 is already proven via the public paging endpoint).
2. Forward prose banking can start from RSS (sanctioned syndication) rather than page polls if we want the clock running before the consent answer lands.
3. The terms gate on the HISTORIC crawl is unchanged — this adapter confirms the keyed API is the intended commercial route, it does not weaken Articles VI/VII.
