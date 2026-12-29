# W-P1 readiness report (Dec 29, 2026)

Neon ruling 2026-12-29 (W-P1): pair-set agreement witness, amended bar (100% equivalence
precision, >=95% recall on rules-compatible witness pairs, 100% four-code disagreement
attribution, named slate >=30 games / >=300 compared game-market pairs, Kalshi-PMUS and
Kalshi-Novig graded separately). B-J1 and B-J2 are prerequisites; both are built in this
lane (config/known_non_equivalence.yaml + known_non_equivalence.py; report_header.py +
lint_report.py).

## Is the cross-venue matcher runnable? Partly.

What exists and runs today:
- ~/workspace/mlb-betting-pmus-stage1/beezy-ops/polymarket-us/venue/crosswalk/
  (match.py, build_crosswalk.py, tests: 7 passed Dec 29, 2026). It matches Kalshi and
  Polymarket US game EVENTS conservatively: same league, same two teams after an
  explicit alias table applied to both venues, same date confirmed on three independent
  fields. Ambiguity blocks the match and is reported. Prices are never used in matching.
  Inputs are keyless on both sides (Kalshi public API; the PMUS recorder's banked
  market-meta tape).

What the W-P1 run needs that does not exist yet:
1. Line-level pairing. The crosswalk establishes event identity and probes whether
   Kalshi lists spread/total series for the game; it does not pair individual ladder
   lines (exact line + side polarity) across venues, which is what the >=300 compared
   pairs and the four-condition agreement test grade. Building that pairing on top of
   the crosswalk, with B-J1 consulted before any pair is emitted as equivalent, is the
   comparison harness the ruling authorizes.
2. A Kalshi-Novig leg. The crosswalk is Kalshi-PMUS only. Novig markets map to
   canonical legs in ev/novig/map.py (the MAK-01 mapper, which already rejects
   non-FMV/PUSH rules markets); the harness must join Novig game markets to the same
   canonical event/line identity.
3. A fresh PMUS market-meta tape. The recorder's banked meta tape in
   ~/workspace/polymarket-us/venue/recorder/ is stale (books file dated Dec 1, 2026);
   build_crosswalk.py needs a current discovery run before a slate snapshot means
   anything.
4. The synchronized Predictitrage capture. The ruling requires manual page reads
   within 15 minutes of our matcher's own snapshot of the same slate. That capture is
   live-browser work; it cannot be done from this build lane and must be scheduled
   through the parent agent's browser route, in the same sitting as the matcher
   snapshot.

## Recommendation

Do not run W-P1 until items 1-3 are built and item 4 is scheduled: a run without the
synchronized witness capture cannot be graded against the amended bar at all. The
harness build is a scoped follow-on (crosswalk extension + Novig leg + B-J1 hookup +
disagreement coder, graded on banked slates before any live-slate run). A pass, when it
eventually runs, authorizes Stage 3 offline shadow preparation only.
