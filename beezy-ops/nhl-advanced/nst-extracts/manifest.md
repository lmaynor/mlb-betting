# NST extracts bank: manifest

Banked Dec 2, 2026, under RES-33 (banking addendum).

**Provenance:** Source repo MichaelKuby/HockeyDataScrape_NaturalStatTrick (GitHub), folder NHL_PlayerData_NaturalStatTrick; the files are a one-pass scrape of Natural Stat Trick's public player tables (regular season, all strengths, all scores, rates). The repo carries no LICENSE; the rights question for these data files was resolved by consent: Luc spoke with the GitHub repo owners by phone on Dec 2, 2026 and they agreed to our use. The CSVs were banked as inert data only; no code from the source repo was executed, imported, or copied.

**Coverage statement:** All strengths, all scores, regular season only. Values are rates only (per-60 and percentages); no counts variant exists in this source. Skaters only; there is no goalie report. Rows are keyed by player name + team; there is no player ID column in the source. There are NO quality-of-competition (QoC) or quality-of-teammates (QoT) fields anywhere in these extracts, and no linemate or teammate tables. Trusted seasons run 2007-08 through 2023-24. There is NO genuine 2024-25 in this source and NO 2025-26 at all: the three files labeled 2024 are duplicates of the 2023 files with only the Year label changed (proven on the banked set: with the leading Year field normalized, each 2024 file is byte-identical to its 2023 counterpart, md5 oi 9c9d6bb4a801bca0f1b42acc982af9e9, std 6e0f7b97574c850aae7a3ab5c6c1baf9, bio b4652474fda881f955afcce8adfb81be). They are excluded from the bank proper and held in _quarantine_mislabeled_2024/ as evidence. Row counts below are read back from the banked copies. Headers are identical across every season within each report type (verified), so the column list is stated once per type.

Layout: oi/, std/, bio/ hold the trusted seasons under their original file names; _quarantine_mislabeled_2024/{oi,std,bio}/ holds the three mislabeled duplicates; joined_skaters_2023-24_oi_std.csv is the derived joined table described at the end.

## On-ice (oi): 55 columns

Columns: Year, Player, Team, Position, GP, TOI, TOI/GP, CF/60, CA/60, CF%, FF/60, FA/60, FF%, SF/60, SA/60, SF%, GF/60, GA/60, GF%, xGF/60, xGA/60, xGF%, SCF/60, SCA/60, SCF%, HDCF/60, HDCA/60, HDCF%, HDGF/60, HDGA/60, HDGF%, MDCF/60, MDCA/60, MDCF%, MDGF/60, MDGA/60, MDGF%, LDCF/60, LDCA/60, LDCF%, LDGF/60, LDGA/60, LDGF%, On-Ice SH%, On-Ice SV%, PDO, Off. Zone Starts/60, Neu. Zone Starts/60, Def. Zone Starts/60, On The Fly Starts/60, Off. Zone Start %, Off. Zone Faceoffs/60, Neu. Zone Faceoffs/60, Def. Zone Faceoffs/60, Off. Zone Faceoff %

| File | Labeled season | Trusted season | Rows |
|---|---|---|---|
| oi/regSeason_allStrengths_allScores_oi_2007.csv | 2007-08 | 2007-08 | 852 |
| oi/regSeason_allStrengths_allScores_oi_2008.csv | 2008-09 | 2008-09 | 885 |
| oi/regSeason_allStrengths_allScores_oi_2009.csv | 2009-10 | 2009-10 | 879 |
| oi/regSeason_allStrengths_allScores_oi_2010.csv | 2010-11 | 2010-11 | 891 |
| oi/regSeason_allStrengths_allScores_oi_2011.csv | 2011-12 | 2011-12 | 894 |
| oi/regSeason_allStrengths_allScores_oi_2012.csv | 2012-13 | 2012-13 | 839 |
| oi/regSeason_allStrengths_allScores_oi_2013.csv | 2013-14 | 2013-14 | 886 |
| oi/regSeason_allStrengths_allScores_oi_2014.csv | 2014-15 | 2014-15 | 882 |
| oi/regSeason_allStrengths_allScores_oi_2015.csv | 2015-16 | 2015-16 | 898 |
| oi/regSeason_allStrengths_allScores_oi_2016.csv | 2016-17 | 2016-17 | 888 |
| oi/regSeason_allStrengths_allScores_oi_2017.csv | 2017-18 | 2017-18 | 890 |
| oi/regSeason_allStrengths_allScores_oi_2018.csv | 2018-19 | 2018-19 | 906 |
| oi/regSeason_allStrengths_allScores_oi_2019.csv | 2019-20 | 2019-20 | 883 |
| oi/regSeason_allStrengths_allScores_oi_2020.csv | 2020-21 | 2020-21 | 913 |
| oi/regSeason_allStrengths_allScores_oi_2021.csv | 2021-22 | 2021-22 | 1004 |
| oi/regSeason_allStrengths_allScores_oi_2022.csv | 2022-23 | 2022-23 | 951 |
| oi/regSeason_allStrengths_allScores_oi_2023.csv | 2023-24 | 2023-24 | 800 |
| _quarantine_mislabeled_2024/oi/regSeason_allStrengths_allScores_oi_2024.csv | 2024-25 | 2023-24 (duplicate, quarantined) | 800 |

## Individual (std): 36 columns

Columns: Year, Player, Team, Position, GP, TOI, TOI/GP, Goals/60, Total Assists/60, First Assists/60, Second Assists/60, Total Points/60, IPP, Shots/60, SH%, ixG/60, iCF/60, iFF/60, iSCF/60, iHDCF/60, Rush Attempts/60, Rebounds Created/60, PIM/60, Total Penalties/60, Minor/60, Major/60, Misconduct/60, Penalties Drawn/60, Giveaways/60, Takeaways/60, Hits/60, Hits Taken/60, Shots Blocked/60, Faceoffs Won/60, Faceoffs Lost/60, Faceoffs %

| File | Labeled season | Trusted season | Rows |
|---|---|---|---|
| std/regSeason_allStrengths_allScores_std_2007.csv | 2007-08 | 2007-08 | 852 |
| std/regSeason_allStrengths_allScores_std_2008.csv | 2008-09 | 2008-09 | 885 |
| std/regSeason_allStrengths_allScores_std_2009.csv | 2009-10 | 2009-10 | 879 |
| std/regSeason_allStrengths_allScores_std_2010.csv | 2010-11 | 2010-11 | 891 |
| std/regSeason_allStrengths_allScores_std_2011.csv | 2011-12 | 2011-12 | 894 |
| std/regSeason_allStrengths_allScores_std_2012.csv | 2012-13 | 2012-13 | 839 |
| std/regSeason_allStrengths_allScores_std_2013.csv | 2013-14 | 2013-14 | 886 |
| std/regSeason_allStrengths_allScores_std_2014.csv | 2014-15 | 2014-15 | 882 |
| std/regSeason_allStrengths_allScores_std_2015.csv | 2015-16 | 2015-16 | 898 |
| std/regSeason_allStrengths_allScores_std_2016.csv | 2016-17 | 2016-17 | 888 |
| std/regSeason_allStrengths_allScores_std_2017.csv | 2017-18 | 2017-18 | 890 |
| std/regSeason_allStrengths_allScores_std_2018.csv | 2018-19 | 2018-19 | 906 |
| std/regSeason_allStrengths_allScores_std_2019.csv | 2019-20 | 2019-20 | 883 |
| std/regSeason_allStrengths_allScores_std_2020.csv | 2020-21 | 2020-21 | 913 |
| std/regSeason_allStrengths_allScores_std_2021.csv | 2021-22 | 2021-22 | 1004 |
| std/regSeason_allStrengths_allScores_std_2022.csv | 2022-23 | 2022-23 | 951 |
| std/regSeason_allStrengths_allScores_std_2023.csv | 2023-24 | 2023-24 | 800 |
| _quarantine_mislabeled_2024/std/regSeason_allStrengths_allScores_std_2024.csv | 2024-25 | 2023-24 (duplicate, quarantined) | 800 |

## Bios (bio): 17 columns

Columns: Year, Player, Team, Position, Age, Date of Birth, Birth City, Birth State/Province, Birth Country, Nationality, Height (in), Weight (lbs), Draft Year, Draft Team, Draft Round, Round Pick, Overall Draft Position

| File | Labeled season | Trusted season | Rows |
|---|---|---|---|
| bio/regSeason_allStrengths_allScores_bio_2007.csv | 2007-08 | 2007-08 | 852 |
| bio/regSeason_allStrengths_allScores_bio_2008.csv | 2008-09 | 2008-09 | 885 |
| bio/regSeason_allStrengths_allScores_bio_2009.csv | 2009-10 | 2009-10 | 879 |
| bio/regSeason_allStrengths_allScores_bio_2010.csv | 2010-11 | 2010-11 | 891 |
| bio/regSeason_allStrengths_allScores_bio_2011.csv | 2011-12 | 2011-12 | 894 |
| bio/regSeason_allStrengths_allScores_bio_2012.csv | 2012-13 | 2012-13 | 839 |
| bio/regSeason_allStrengths_allScores_bio_2013.csv | 2013-14 | 2013-14 | 886 |
| bio/regSeason_allStrengths_allScores_bio_2014.csv | 2014-15 | 2014-15 | 882 |
| bio/regSeason_allStrengths_allScores_bio_2015.csv | 2015-16 | 2015-16 | 898 |
| bio/regSeason_allStrengths_allScores_bio_2016.csv | 2016-17 | 2016-17 | 888 |
| bio/regSeason_allStrengths_allScores_bio_2017.csv | 2017-18 | 2017-18 | 890 |
| bio/regSeason_allStrengths_allScores_bio_2018.csv | 2018-19 | 2018-19 | 906 |
| bio/regSeason_allStrengths_allScores_bio_2019.csv | 2019-20 | 2019-20 | 883 |
| bio/regSeason_allStrengths_allScores_bio_2020.csv | 2020-21 | 2020-21 | 913 |
| bio/regSeason_allStrengths_allScores_bio_2021.csv | 2021-22 | 2021-22 | 1004 |
| bio/regSeason_allStrengths_allScores_bio_2022.csv | 2022-23 | 2022-23 | 951 |
| bio/regSeason_allStrengths_allScores_bio_2023.csv | 2023-24 | 2023-24 | 800 |
| _quarantine_mislabeled_2024/bio/regSeason_allStrengths_allScores_bio_2024.csv | 2024-25 | 2023-24 (duplicate, quarantined) | 800 |

## Joined skater table, 2023-24: joined_skaters_2023-24_oi_std.csv

On-ice + individual merged on player name + team (the source's own key). Neither 2023 file has a duplicated (Player, Team) key; the merge matched all 800 rows on both sides (800 both, 0 left-only, 0 right-only), so the joined table has exactly the on-ice file's 800 rows: no join loss and no fan-out. Shared non-key columns (Year, Position, GP, TOI, TOI/GP) carry _oi / _std suffixes. Traded players are kept as the source holds them: a single row whose Team field lists both clubs (for example "BUF, CBJ"); they were not split into stints.

**Player ID join.** A player_id column (plus id_match_method) was added from the BNK-18 MoneyPuck bank (player_onice.csv, season 2023-24), cross-checked against the RES-31 aggregates' name/id pairs (774 names shared by the two banks' maps, 0 disagreements). Result: 800 of 800 rows carry a player_id (100%). Methods: 787 rows exact name match; 1 normalized match (Gustav Lindström, accent); 2 rows team-disambiguated (Sebastian Aho: the name is shared by two NHL players, Carolina 8478427 and NY Islanders 8480222, and the source holds one row per team, which resolves them); 10 rows via the curated alias list below.

Systematic mismatches found in the ID join, all on the MoneyPuck side's name forms:

- Diacritics deleted outright, sometimes truncating the name: NST "Tim Stützle" is "Tim Sttzle" in MoneyPuck; "Jesse Ylönen" is "Jesse Ylnen"; "Jani Hakanpää" is "Jani Hakanp"; "Alexis Lafrenière" is "Alexis Lafrenire"; "Marián Studenic" is "Marin Studenic".
- First-name form differences: NST "Mitchell Marner" / "Matthew Benning" vs MoneyPuck "Mitch Marner" / "Matt Benning"; the reverse for "Alex Nylander" / "Zach Sanford" vs "Alexander Nylander" / "Zachary Sanford".
- One different surname form: NST "Alex Barré-Boulet" vs MoneyPuck "Alex Barr-Boulet".
- Team codes differ in style between the sources (NST "L.A", "S.J", "T.B", "N.J" vs MoneyPuck "LAK", "SJS", "TBL", "NJD"), and NST's combined-team strings for traded players have no counterpart in MoneyPuck's per-stint team field; 150 of the name-matched 2023-24 rows differ on the raw team string for one of these reasons. Team is therefore not a safe cross-source join key; name (with the resolutions above) is.

Curated alias list applied (NST name -> MoneyPuck name): Mitchell Marner -> Mitch Marner; Alex Nylander -> Alexander Nylander; Matthew Benning -> Matt Benning; Zach Sanford -> Zachary Sanford; Alexis Lafrenière -> Alexis Lafrenire; Jani Hakanpää -> Jani Hakanp; Alex Barré-Boulet -> Alex Barr-Boulet; Marián Studenic -> Marin Studenic; Tim Stützle -> Tim Sttzle; Jesse Ylönen -> Jesse Ylnen. Each alias was verified to resolve to exactly one player_id in the BNK-18 2023-24 bank before use.
