# RES-33: Natural Stat Trick extracts dig (MichaelKuby/HockeyDataScrape_NaturalStatTrick)

## Lead

The repo holds one public-site scrape of Natural Stat Trick player tables: 54 CSV files, three report types (on-ice, individual, bios) for each of 18 labeled seasons, 2007-08 through 2024-25. Every file is all strengths, all scores, skaters only, and rates only (per-60), because that is what the included scrape script requested.

The recent seasons, which are the ones that matter to us, do not hold up:

- **2025-26 is absent entirely.** There is no file labeled 2025 in any report type.
- **The files labeled 2024 (the 2024-25 season) are duplicates of the files labeled 2023 (2023-24).** In all three report types the 2024 file is exactly the same byte size as the 2023 file (on-ice 259,351; individual 149,494; bios 65,459), and the sampled head and tail rows are value-identical between the two files, with only the Year label changed. Sampled player-team rows also match 2023-24 rosters, not 2024-25 (Zemgus Girgensons listed with Buffalo, A.J. Greer with Calgary). So the newest season in this repo that can be trusted is 2023-24, and the 2024-25 label cannot be relied on.
- **There are no quality-of-competition or quality-of-teammates fields anywhere in the extracts.** The full column census is below. The on-ice table's closest deployment fields are zone starts and zone faceoffs. There are no linemate or teammate tables either; the scrape ran with lines=single.

**Verdict: bank nothing.** Two independent reasons. First, process: the cloned content failed an execution-risk check on arrival, so processing, loading, or copying its files is prohibited without the owner's explicit go-ahead; this dig was done by plain text reading only, and no file was copied into the advanced-stats bank. Second, merit: even if processing were approved tomorrow, the extracts are stale at exactly the recent end we need (2025-26 missing, 2024-25 a relabeled duplicate), they exist only at all-strengths granularity where our models need 5v5 and strength splits, and they contain neither of the two field families (QoC, QoT) that the whole exercise is hunting for.

## What the extracts are

Provenance, from the repo's own scrape script (`player_naturalstattrick_scrape.py`, read as text, not run): a one-pass scrape of the public Natural Stat Trick player table endpoint (not the keyed data API), with parameters stype=2 (regular season), sit=all (all strengths), score=all, rate=y (rates), pos=S (skaters), team=ALL, one file per report type per season, seasons hard-coded 2007 to 2024 where the year is the season's start year (file 2024 was requested as fromseason 20242025). No README exists in the repo. No update cadence is stated anywhere; the script is a single fixed-range pass, so there is no machinery keeping these current.

License state: **no LICENSE file exists in the repo** (root contains only .gitattributes, the data folder, and the scrape script). Under the standing precedent from the jacknola dig (RES-29), no license file means all rights reserved: concepts may be assessed, nothing is incorporated. The underlying numbers are Natural Stat Trick's published tables in any case.

## Inventory

All files are CSV, one row per player per season, keyed by player name and team (there is no player ID column). Row counts were confirmed by reading for the four most recent files: each of the 2023 and 2024 files in all three report types has 802 lines, i.e. 801 player rows plus a header. Row counts for older seasons were not individually read, per the owner's scope note.

| Season label | Season | On-ice (oi) bytes | Individual (std) bytes | Bios (bio) bytes |
|---|---|---:|---:|---:|
| 2007 | 2007-08 | 274,917 | 159,856 | 70,188 |
| 2008 | 2008-09 | 286,025 | 165,830 | 72,893 |
| 2009 | 2009-10 | 284,496 | 164,899 | 72,535 |
| 2010 | 2010-11 | 288,226 | 166,824 | 73,532 |
| 2011 | 2011-12 | 289,113 | 167,726 | 73,816 |
| 2012 | 2012-13 | 271,413 | 156,239 | 69,151 |
| 2013 | 2013-14 | 286,826 | 166,296 | 73,010 |
| 2014 | 2014-15 | 285,227 | 164,531 | 72,930 |
| 2015 | 2015-16 | 290,699 | 167,559 | 74,291 |
| 2016 | 2016-17 | 287,389 | 165,692 | 73,546 |
| 2017 | 2017-18 | 289,195 | 167,452 | 73,636 |
| 2018 | 2018-19 | 294,528 | 170,378 | 74,982 |
| 2019 | 2019-20 | 286,938 | 166,034 | 73,117 |
| 2020 | 2020-21 | 295,136 | 169,604 | 75,268 |
| 2021 | 2021-22 | 325,261 | 187,027 | 83,003 |
| 2022 | 2022-23 | 309,092 | 178,440 | 78,677 |
| 2023 | 2023-24 | 259,351 | 149,494 | 65,459 |
| 2024 | 2024-25 | 259,351 | 149,494 | 65,459 |

The identical 2023/2024 sizes in all three types are the duplication flagged in the lead. Total repo data size is roughly 9.6 MB across the 54 files.

Coverage summary against what we need:

- Seasons: labeled 2007-08 to 2024-25; trustworthy through 2023-24; 2025-26 missing.
- Situations: all strengths only. No 5v5, no even-strength, no power-play or penalty-kill splits, no score-state splits.
- Report types: on-ice (oi), individual (std), bios (bio). No goalie report (the scrape never requested stdoi=g). No lines or linemate report.
- Values: rates only (per-60 and percentages). No counts variant.

## Column census

Confirmed identical headers on the 2023 and 2024 on-ice files; the census below is from the recent files.

**On-ice (oi), 55 columns:** Year, Player, Team, Position, GP, TOI, TOI/GP, CF/60, CA/60, CF%, FF/60, FA/60, FF%, SF/60, SA/60, SF%, GF/60, GA/60, GF%, xGF/60, xGA/60, xGF%, SCF/60, SCA/60, SCF%, HDCF/60, HDCA/60, HDCF%, HDGF/60, HDGA/60, HDGF%, MDCF/60, MDCA/60, MDCF%, MDGF/60, MDGA/60, MDGF%, LDCF/60, LDCA/60, LDCF%, LDGF/60, LDGA/60, LDGF%, On-Ice SH%, On-Ice SV%, PDO, Off. Zone Starts/60, Neu. Zone Starts/60, Def. Zone Starts/60, On The Fly Starts/60, Off. Zone Start %, Off. Zone Faceoffs/60, Neu. Zone Faceoffs/60, Def. Zone Faceoffs/60, Off. Zone Faceoff %.

**QoC/QoT answer: no column in this list measures quality of competition or quality of teammates.** Nothing references opponents or teammates at all. Zone starts and zone faceoffs are deployment context, not competition quality.

**Individual (std), 36 columns:** Year, Player, Team, Position, GP, TOI, TOI/GP, Goals/60, Total Assists/60, First Assists/60, Second Assists/60, Total Points/60, IPP, Shots/60, SH%, ixG/60, iCF/60, iFF/60, iSCF/60, iHDCF/60, Rush Attempts/60, Rebounds Created/60, PIM/60, Total Penalties/60, Minor/60, Major/60, Misconduct/60, Penalties Drawn/60, Giveaways/60, Takeaways/60, Hits/60, Hits Taken/60, Shots Blocked/60, Faceoffs Won/60, Faceoffs Lost/60, Faceoffs %.

**Bios (bio), 17 columns:** Year, Player, Team, Position, Age, Date of Birth, Birth City, Birth State/Province, Birth Country, Nationality, Height (in), Weight (lbs), Draft Year, Draft Team, Draft Round, Round Pick, Overall Draft Position.

**Linemate/teammate tables: none.** No file, folder, or column carries linemate information.

## Sample verification and join coverage: not run

Neither the prescribed sample check (five players' TOI and CF% against the BNK-18 MoneyPuck bank) nor the RES-31 join-coverage count was run. Two reasons, stated plainly:

1. The cloned content failed an execution-risk check when it arrived. Under that restriction its files may be read as text but not processed, loaded, or copied, and no code was run over them. Running either check requires exactly that processing. Either check can be run later if the owner explicitly approves processing this clone.
2. The sample check as specified cannot be performed on these extracts in any case. It calls for the extract closest to 2024-25 5v5 on-ice; no 5v5 extract exists (all files are all strengths), the BNK-18 comparison numbers are strictly 5v5, and the one file labeled 2024-25 is a duplicate of the 2023-24 data. Any agreement number produced from it would compare different situations under a wrong season label.

What inspection alone supports: the on-ice schema is the genuine Natural Stat Trick player table (the column set, the per-60 rate format, and the player population of 801 skaters are all consistent with the real source), so the older-season files are most likely authentic NST output. Authentic is not the same as usable here: wrong granularity, wrong end of the calendar.

## Duplication note (for re-scoping the keyed-API lane)

What these extracts would have made unnecessary, had they been sound: only the all-strengths corner of the API matrix for older seasons. Specifically, all-strengths on-ice rates and individual rates for 2007-08 through 2023-24, plus bios for the same span. That corner is background history for us, not part of the API lane's priority queue, so the practical token saving is near zero even before the duplication defect.

What only the keyed API can still fill, unchanged:

- **Every situation split.** 5v5, even strength, power play, penalty kill, and any score-state cuts, in counts, rates, and relative variants. The extracts prove the standard all-strengths table is the only granularity this repo has.
- **The recent seasons.** A genuine 2024-25 and any 2025-26 at all.
- **Goalies.** The extracts are skaters only.
- **The QoC/QoT hunt.** The extracts settle one thing usefully: the standard on-ice table carries no competition or teammate quality fields, so the API lane should aim its hunt at the relative (rate=r) tables and any dedicated reports rather than re-pulling the standard table hoping to find them.
- **Linemates.** Nothing here touches them; the API lane's lines=split or dedicated-endpoint discovery remains the only route short of the shift-chart computation already running.

Net: do not re-scope the keyed-API lane downward on account of this repo. If the owner later approves processing the clone, the single worthwhile pickup is the 2007-08 to 2023-24 all-strengths history as low-priority background context, and even that should first re-verify the duplicated-season problem file by file.

## Addendum (Dec 2, 2026): owner consent and banking outcome

The verdict above stands as written for the dig itself; what changed is the rights question and the owner's direction. Luc spoke with the GitHub repo owners by phone on Dec 2, 2026 and they agreed to our use of these data extracts. That consent resolves the no-LICENSE blocker for the CSV data files, and on Luc's instruction the extracts have now been banked, as inert data only (no code from the clone was executed, imported, or copied).

**Banked at ~/workspace/beezy/nhl-advanced/nst-extracts/** (manifest.md there is the full record):

- All 51 genuine files: on-ice, individual, and bios for 2007-08 through 2023-24, under their original names in oi/, std/, bio/. Row counts were read back from the banked copies (the 2023 files hold 800 data rows each; the dig's text count of 801 was off by one).
- The three files labeled 2024 were NOT banked as 2024-25. They sit in _quarantine_mislabeled_2024/ as evidence, and the duplicate claim is now proven on the banked set, not just sampled: with only the leading Year field normalized, each 2024 file is byte-identical to its 2023 counterpart (md5 oi 9c9d6bb4a801bca0f1b42acc982af9e9, std 6e0f7b97574c850aae7a3ab5c6c1baf9, bio b4652474fda881f955afcce8adfb81be).
- A derived joined table, joined_skaters_2023-24_oi_std.csv: on-ice + individual merged on name + team with zero loss and zero fan-out (800 of 800 rows both sides), plus a player_id column resolved against the BNK-18 MoneyPuck bank (cross-checked against RES-31's name/id pairs, 774 shared names, 0 disagreements). All 800 rows carry an ID: 787 exact name matches, 1 accent-normalized, 2 team-disambiguated (the two Sebastian Ahos), 10 via a curated alias list documented in the manifest. The systematic mismatches are all MoneyPuck-side name forms (diacritics deleted or truncated, first-name variants) plus incompatible team-code styles; the manifest lists them.

**What the bank is and is not good for.** It is good for: long-run, all-strengths rate history (on-ice and individual, per-60) for every skater season from 2007-08 through 2023-24, with bios alongside, now keyed to NHL player IDs for the most recent trusted season. It is not good for: anything recent (no genuine 2024-25, no 2025-26), any strength or score-state split, counts, goalies, linemates, or the QoC/QoT hunt (the standard on-ice table provably carries no such fields). The recent-season gap and the competition-quality hunt stay exactly where the dig left them: with the keyed-API lane and the shift-chart computation. Nothing in this banking changes the API lane's scope.
