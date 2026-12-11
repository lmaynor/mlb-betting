# Research compile 2 — journals + forecasting canon (2026-11-13)

Second sweep, companion to the Sloan sweep. Result: 25 papers obtained and verified, 34 identified but not obtained, full inventory in MANIFEST.md inside both ZIPs.

## Deliverables

- research-papers-beezy-2.zip (35.4 MB): 25 verified PDFs + MANIFEST.md
- research-papers-beezy-2-txt.zip (582 KB): UTF-8 plain-text extraction of every paper (same filenames) + MANIFEST.md, for the Argon consult
- Text extraction health: all 25 extractions are full-size (smallest 19,099 bytes); none under the ~2 KB flag threshold, none empty.

## Counts

| Source | TOC screened | Selected | Obtained | Not obtained |
|---|---|---|---|---|
| JQAS (De Gruyter) | 664 works | 38 | 14 | 24 |
| Journal of Sports Analytics | 255 works | 16 | 8 | 8 |
| Named canon | n/a | 5 | 3 | 2 |
| Total | | 59 | 25 | 34 |

Screening bar (same as the Sloan sweep): betting markets and efficiency; prediction, calibration, forecast evaluation; NBA impact/minutes/rotations/lineups; prop-relevant modeling in NBA/NHL/NFL/MLB; in-game win probability; availability/injuries/rest; Kelly/sizing; CLV/line movement. Business, ticketing, sponsorship, media, and salary/draft papers excluded unless a method transfers.

## Canon: what landed, and three citation corrections

Obtained:

- Levitt (2004), bookmakers as price-setters who exploit bettor bias instead of balancing books. Copy is the published version (JSTOR scan).
- Snowberg & Wolfers (2010), favorite-longshot bias as misperception, not risk-love. Copy is the NBER working-paper version (WP 15923) of the JEP article.
- Constantinou, Fenton & Neil (2013), the Bayesian-networks football paper. Copy is the authors' pre-publication draft from the first author's site, marked open access by the authors.

Corrections to the briefed citations (verified against Crossref):

- Levitt (2004) is The Economic Journal 114(495): 223-246, not the Journal of Political Economy.
- Dixon & Coles (1997) is JRSS Series C (Applied Statistics) 46(2): 265-280, not Series A.
- The canonical BN paper is Constantinou, Fenton & Neil (2013), Knowledge-Based Systems 50: 60-86. The 2012 JQAS scoring-rules paper is the companion piece; it was selected in the JQAS screen but is paywalled (see below).

Not obtained:

- Dixon & Coles (1997): paywalled at Wiley/JSTOR, no lawful open copy found anywhere checked. The model is well covered second-hand in obtained papers (for example Wheatcroft 2021, in the ZIP).
- Forrest, Goddard & Simmons (2005), "Odds-setters as forecasters", IJF 21(3): 551-564: paywalled at Elsevier. A copy sits in the University of Salford repository (record 815) but that host bot-walls automated fetching (Cloudflare 403). A manual download in a normal browser should work if Luc wants it in the set.

## Why the not-obtained list is long

- JQAS is paywalled. The 24 misses had no lawful open copy after checking the publisher, OpenAlex, Unpaywall, Semantic Scholar, arXiv, and author/repository pages. What was obtained came mostly from arXiv and university repositories (including two published-version PDFs from the University of Pennsylvania repository).
- JSA is open access, but its publisher CDNs (content.iospress.com and SAGE) refuse this network (403 / connection reset). The 8 JSA misses are all that failure mode, with no repository copy located; their DOI links are in the manifest and will open fine from a normal browser.
- One version caveat: the Kiriazis two-stage lineup framework (JQAS 2024) is included as the author's McGill MSc thesis (July 2023), the lawful full version of the same work; the journal article itself is paywalled. It is labeled as such in the manifest.

## Near-misses

Nine papers were screened out at the bar and are listed with reasons in the manifest, including the JQAS state-space NFL team-strengths paper (2012), hypergraph adjusted plus-minus (2025), the JSA NHL scouting-ROI paper (2015, front-office category), and the JSA NBA shot-trajectory defensive-impact paper (2020, no market or prop link).

## Method notes

- TOCs pulled in full from Crossref (JQAS ISSN 1559-0410, 664 works; JSA ISSN 2215-020X / 2215-0218, 255 works) and every title screened against the bar.
- Every obtained PDF verified: %PDF magic bytes, openable, page count over 0, first-page title and author match against the Crossref record.
- Fetches used the declared User-Agent "Beezy Research (beezy.fyi; research@beezy.fyi)". No paywall was bypassed and no paper was substituted for a paywalled one.
- WORKSTREAMS.md untouched. No consultation run; the ZIPs go to the parent for the Argon step.
