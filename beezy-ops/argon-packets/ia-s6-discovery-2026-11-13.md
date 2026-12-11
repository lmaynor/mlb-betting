# Argon review packet: IA S6, discovery sequencing (Decision 22, T-4 then T-2)

PR: feat/ia-s6-discovery, stacked on the S5 branch.

## T-4: player-entity search

- New API route /api/player-search?q= searches today's Prop Research universe: the sweep feed merged with
  the projection boards, exactly the rows /edge shows (loadCockpit), after the viewer's own cockpit cut,
  so a league the reader cannot open is not searchable either. Name matching is diacritic-folded and
  case-insensitive, two characters minimum.
- Each result is a player with every prop he has today: the prop label (side, line, stat), the flagged
  price and book, and a source badge, MARKET SWEEP or MODEL PROJECTION, from the row's own source field.
- Results link to /edge?sport=<league>&prop=<row id>. The /edge page now reads those params: the cockpit
  opens on that league with that exact row selected in the inspector (book matrix, game log, L10 where
  the row carries it). Search never lands on a game page, per the study's anti-pattern note (N-7).
- The search box renders at the top of the Odds Screen and Prop Research pages, the two Scanner doors a
  reader who knows a name would enter through.

## T-2: league stat pills

- /ev/projections: a Stat pill row under the header for the current league, built from the day's census
  (each stat market with its row count), setting the existing market filter on the board. Category at
  league level, across all games, in census form, as the study specifies.
- /ev Odds Screen: the desktop stat Select is now a pill group (All props + each stat present on the
  board), same state and behavior; the mobile filter sheet keeps its select for space.

## Deviations to rule on

1. Search coverage is the cockpit universe (sweep rows plus the NBA/NHL/NFL projection boards the
   cockpit merges). MLB players appear when they are in the sweep feed; the MLB model board is a
   different row shape and is not merged into the cockpit today, so its players are not separately
   indexed. Widening means a board-merge decision, flagged rather than taken.
2. The projections stat pills set the board's market filter, whose rows are keyed by the registry system
   derived from (sport, stat) one-to-one (lib/pick-systems via getSystemByStat). The pill label is the
   stat's market label, so the reader sees stats, not system names.

## Stranger answers for touched routes

No stage or question changed; no new page routes (the gate's route walk is unaffected; /api/player-search
is an API route, not a page). The search box's placeholder carries its own stranger answer: "Search a
player: every prop for him today".
