# CBB team-match adaptation: report

Date: 2026-12-02. Lane: extract the team-matching layer from the Torvik screener Luc pasted in chat (Dec 2, 12:32 CT) and prove it on our own CBB join problem. Parent decision going in: adapt the matching layer only. The screener's pick filters are not adopted.

## Verdict

The matcher is worth keeping, and it is now a standalone module: `cbb_team_match.py` in this directory. On our real join problem (j-ed35 season files against our Torvik CSVs and our games master), a raw string join matches **0.0%** of the Division I team names. The adapted matcher matches **100.0%** of them, in both seasons, against both references, with every fuzzy match hand-checked and correct. At game level (unordered team pair plus both final scores as the fingerprint), the join goes from **0 matched games** naive to **95.5% / 95.3%** of j-ed35 game entries with the full name-mapping pipeline, covering **96.9% / 96.8%** of the games in our master for the seasons j-ed35 actually contains.

One finding matters beyond the matcher: **j-ed35's season labels run one season ahead of the games inside the files.** The file labeled 2024-25 contains 2023-24 games, and the file labeled 2025-26 contains 2024-25 games. For the CBB odds backfill that means j-ed35 covers the 2024-25 graded fold only (under the "2026" filename); it holds no true 2025-26 data. Detail in the game-level section.

## What was taken, what was not

Taken, from the pasted script (verbatim copy kept at `~/workspace/user/handed-code/torvik_screener_pasted_2026-12-02.py`, 937 lines):

- `ALIAS_EXACT` (102 entries, verified programmatically to be identical to the source dict, including its two identity entries)
- `MASCOT_TOKENS` (92 tokens, verified identical to the source)
- `NETWORK_TAIL_PATTERN`, `clean_team`, `base_school_key`
- The pair matcher, rebuilt as `match_pairs` over plain name strings: exact pair, swapped pair, unordered set, then fuzzy fallback at the source's 78 minimum score. Swap safety verified by test (a Duke/UNC pair matches its swapped twin; a Kansas/UConn pair matches Connecticut/Kansas through the alias layer).

Not taken:

- The pick filters (Torvik-vs-book disagreement thresholds). Our MOD-CBB-GL-v1 already beat the static Torvik prior head-to-head (+0.0455 paired log-loss), and disagreement is a witness in our doctrine, never a trigger.
- All Torvik HTML parsing and Odds API code. The script cannot run here regardless: it needs an Odds API key (off the table) and saved HTML files from a third party's PC.

## Validation: team level

References: Torvik team names from `~/workspace/beezy/cbb/torvik/{2025,2026}_team_results.csv`; games master names from `~/workspace/beezy/cbb/data/games.parquet` (same-season slice). Source names: the `team_name` column of j-ed35 (the Division I set; every row's own team is a D1 program).

| j-ed35 file | Reference | Names | Naive join | Matcher-assisted |
|---|---|---|---|---|
| 2025_ncaab.csv | Torvik | 362 | 0 (0.0%) | 362 (100.0%): 349 key-exact, 13 fuzzy |
| 2025_ncaab.csv | Games master | 362 | 0 (0.0%) | 362 (100.0%): 347 key-exact, 15 fuzzy |
| 2026_ncaab.csv | Torvik | 364 | 0 (0.0%) | 364 (100.0%): 351 key-exact, 13 fuzzy |
| 2026_ncaab.csv | Games master | 364 | 0 (0.0%) | 364 (100.0%): 349 key-exact, 15 fuzzy |

Naive is 0.0% because j-ed35 names carry mascots ("Sam Houston State Bearkats") and the references do not ("Sam Houston St."). Every fuzzy mapping in the final run was eyeballed: all 13 to 15 per set are the same school (Central Connecticut, Charleston Southern, East Tennessee State, George Mason, Georgia Tech, Loyola Chicago, Miami FL, Miami OH, New Mexico, Southern Miss, Texas A&M Corpus Christi, UT Arlington, Wake Forest, Sam Houston, San Jose State, Seattle U). Zero wrong fuzzy matches remain.

The `opponent` column is a harder, different problem: it mixes D1 teams with roughly 330 non-D1 schools per season, in looser name forms. Assisted rates there: 57.0% / 58.9% against Torvik (naive 35.7% / 36.6%; Torvik carries no non-D1 teams, so the ceiling is the D1 share of the column) and 78.7% / 81.9% against the games master (naive 60.1% / 61.8%). Residual lists are in the appendix.

## Validation: game level

Method: a game is identified by the unordered pair of team names plus both final scores (dates in j-ed35 are unreliable and were never used). Three join strengths were measured against the master season the file actually contains (see the season-shift finding below):

| j-ed35 file | True master season | Naive | school_key pair + scores | Full pipeline (names mapped first, then fingerprint) |
|---|---|---|---|---|
| 2025_ncaab.csv | 2024 (2023-24) | 0 games (0.0%) | 5,763 of 6,546 entries (88.0%); 92.3% of master games | 6,051 of 6,334 entries (95.5%); 96.9% of master games |
| 2026_ncaab.csv | 2025 (2024-25) | 0 games (0.0%) | 5,806 of 6,617 entries (87.7%); 92.3% of master games | 6,091 of 6,394 entries (95.3%); 96.8% of master games |

Residual decomposition for the keyed join (783 and 811 unmatched entries): only 5 and 6 are games whose team pair exists in the master with a different score (score disagreements). The rest carry an opponent-column variant name for a game that already matched through its other perspective row (j-ed35 writes each game twice, once per team, and the opponent column uses different name forms: "Mississippi - Ole Miss", "Saint Mary's-California", "Southern Methodist", bare "Seattle"), or a non-D1 opponent the master does not bank. Mapping names first, which is the production join order, removes the phantom duplicates; that is the 95%+ row. The full residual game list is saved next to this report as `residuals_games.json`.

### The season-shift finding

Joining the 2025 file against its labeled season (master season 2025) produced 9 fingerprint hits, indistinguishable from coincidence. Against master season 2024 it produced 5,763. The 2026 file: 9 hits against its labeled season, 5,806 against master season 2025. The files' internal dates agree with the games, not the labels (the "2024-25" file's rows are dated November 2023 onward). Consequence for the backfill lane: j-ed35's "2026" file is the 2024-25 closing-line source; there is no 2025-26 season in j-ed35 yet, whatever the filenames say. Join on teams and scores, never on j-ed35 dates or season labels.

## Why the source matcher needed fixes

The source matcher, extracted as-is, scored a headline 97.8% on the D1 team set, but roughly 30 of its fuzzy matches were the wrong school. Two measured defects:

1. **The subset trap.** Its scorer takes max(ratio, token_set_ratio). Token-set ratio is 100 whenever one key is a subset of the other, and its first-max tie-break is effectively alphabetical, so short keys swallow longer ones: Sam Houston State matched "Houston", Arkansas State matched Arkansas, Penn State matched Penn, St. Mary's matched Mount St. Mary's, UMass matched UMass Lowell. In the screener's home context both sides carried mascots and keyed equally dirty, so the trap rarely fired; against mascot-free references it fires constantly.
2. **Single-token mascot inventory.** Multi-word mascots (Crimson Tide, Golden Eagles, Fighting Illini, Golden Flashes, Red Wolves in part) left fragments in the keys ("arkansas state red"), which then fed the fuzzy trap.

Fixes in the adaptation, all in clearly separated beezy-side structures so the source content stays intact and auditable:

- Mascot inventory completed: 97 added tokens and 42 added multi-word phrases, stripped inside `base_school_key`.
- `match_teams` (the one-to-many name mapper) ranks fuzzy candidates by plain ratio and accepts ratio 78+, or 70+ when token-set is 90+ (rescues real shortenings like Grambling State to Grambling at ratio 75, while rejecting subset swallows). The pair matcher's `best_match` keeps the source scorer, where the pair context makes it safe.
- 34 alias additions (below), each a verified same-school rename, abbreviation, or reference-side shortening. Aliases are safe here because `school_key` applies them symmetrically to both sides of any join.

## Beezy alias additions (separate from the source dict)

These live in `ALIAS_ADDITIONS` in the module, not in `ALIAS_EXACT`:

```python

    "pfw": "purdue fort wayne",
    "pennsylvania": "penn",
    "dixie state": "utah tech",
    "st francis pennsylvania": "saint francis",
    "detroit": "detroit mercy",
    "utrgv": "ut rio grande valley",
    "uic": "illinois chicago",
    "st marys": "saint marys",
    "houston baptist": "houston christian",
    "southern illinois edwardsville": "siu edwardsville",
    "texas am commerce": "east texas am",
    "louisiana lafayette": "louisiana",
    "nebraska omaha": "omaha",
    "umass": "massachusetts",
    "usc upstate": "south carolina upstate",
    "albany": "ualbany",
    "appalachian state": "app state",
    "cal baptist": "california baptist",
    "queens": "queens university",
    "central florida": "ucf",
    "florida international": "fiu",
    "wisconsin green bay": "green bay",
    "wisconsin milwaukee": "milwaukee",
    "st thomas mn": "st thomas",
    "georgetown university": "georgetown",
    "stonehill college": "stonehill",
    "grambling state": "grambling",
    "mcneese state": "mcneese",
    "nicholls state": "nicholls",
    "louisiana monroe": "ul monroe",
    "southeastern louisiana": "se louisiana",
    "american": "american university",
    "connecticut": "uconn",
    "loyola maryland": "loyola md",
```

Renames included: Dixie State to Utah Tech (2022), Houston Baptist to Houston Christian (2022), Texas A&M Commerce to East Texas A&M (2024). The rest are reference-side forms (UCF, FIU, UConn, UL Monroe, SE Louisiana, App State, UAlbany, Green Bay, Milwaukee) and spelling normalizations (UMass to Massachusetts, Louisiana-Lafayette to Louisiana, UIC to Illinois Chicago).

One deliberate non-addition: j-ed35's opponent column contains "Connecticut State", a truncation of Central Connecticut State. No alias was added for it; a truncated string is a data defect, not a name variant, and its games still join through the partner perspective row.

## The screener's latent bugs, for the record

- `MAX_UNDER_BLOWOUT_SPREAD = 0.0`: the UNDER branch requires the absolute spread to be under 0.0. Every game has |spread| >= 0, so the branch is unreachable. The UNDER filter has never fired.
- The moneyline filter prints "fav<4.0" while its constant `MAX_ML_FAV_SPREAD` is 3.0. The label and the code disagree about what the filter does.

Both are consistent with the parent decision: the filters were never the asset. The matcher is.

## SBR pickle sample

Skipped. Loading the third-party pickle (`/tmp/ncaab2014.pickle`) failed an execution-risk check in this session: unpickling executes code, and this lane would not run it. The j-ed35 validation above is the required proof and it is complete; the SBR route can be exercised by the backfill lane under its own parser work if it wants the matcher numbers there too.

## Registry note (for the backfill lane's row)

No BNK row for cbb-odds-backfill exists in `~/workspace/beezy/WORKSTREAMS.md` yet (checked 2026-12-02), and the backfill lane owns that row, so this lane did not create one. Suggested note text for the row owner to append:

> Team-match adaptation (Torvik screener pasted by Luc, Dec 2): matcher extracted to `cbb-odds-backfill/team_match/cbb_team_match.py`; pick filters not adopted. Validated on j-ed35 vs Torvik CSVs + games master: D1 team names 0.0% naive to 100.0% assisted (both seasons, both references, fuzzy audit clean); games 0 naive to 95.3-95.5% via name-mapped fingerprint join (96.8-96.9% of master games covered). j-ed35 season labels run one season ahead of contents: the "2026" file holds 2024-25 games; no true 2025-26 data in j-ed35. Report: `cbb-odds-backfill/team_match/REPORT.md`.

## Files

- `~/workspace/user/handed-code/torvik_screener_pasted_2026-12-02.py`: the pasted script, verbatim.
- `~/workspace/beezy/cbb-odds-backfill/team_match/cbb_team_match.py`: the extracted, adapted matcher.
- `~/workspace/beezy/cbb-odds-backfill/team_match/REPORT.md`: this report.
- `~/workspace/beezy/cbb-odds-backfill/team_match/residuals_games.json`: full game-level residual list from the keyed join.

## Appendix: residual unmatched names

Residuals for the D1 set (`team_name` column) are empty against both references in both seasons: every name matched. The lists below are the `all names` scope (team_name plus opponent column) residuals; the opponent column's non-D1 schools and loose name forms are what remain.


### j-ed35 2025, vs torvik: 305 unmatched of 1071

- Alice Lloyd
- American Indian College
- Anderson-SC
- Angelo State
- Antelope Valley
- Aquinas
- Arcadia
- Arkansas Baptist
- Arkansas-Fort Smith
- Arlington Baptist
- Asbury
- Aurora
- Avila
- Bard
- Belhaven
- Bellevue
- Benedictine Mesa
- Berea
- Berry College
- Bethany-WV
- Bethel (IN)
- Bethesda
- Birmingham Southern
- Blackburn
- Bloomsburg
- Blue Mountain
- Bluefield College
- Boyce College
- Brescia
- Brevard
- Bridgewater
- Bryn Athyn
- Cairn
- Cal Maritime
- Cal State-Dominguez Hills
- Cal State-Stanislaus
- Calumet
- Campbellsville
- Carolina Christian
- Carroll-MO
- Central Christian (MO)
- Central Penn College
- Chaminade
- Champion Baptist
- Cheyney
- Christendom College
- Clarks Summit
- Cleary
- Coast Guard
- Coastal Georgia
- Coe College
- Coker
- Colby-Sawyer
- College of Biblical Studies
- College of Saint Elizabeth
- Colorado Christian
- Colorado College
- Columbia International
- Concordia Irvine
- Concordia Minnesota
- Covenant
- Crown College
- Curry
- D'Youville
- Dallas Christian
- Davenport
- Defiance
- Delaware Valley
- Dillard
- Doane
- East Mennonite
- East-West
- Eastern Oregon
- Ecclesia
- Edward Waters
- Elizabeth City State
- Elms
- Emerson College
- Erskine
- Eureka
- Evergreen State
- FDU-Florham
- Felician
- Ferrum
- Fisher
- Fisk
- Florida Memorial
- Fort Lauderdale
- Fort Valley State
- Framingham State
- Fredonia State
- Fresno Pacific
- Friends
- Gallaudet
- George Fox
- Goldey-Beacom
- Goshen
- Greensboro
- Gwynedd-Mercy
- Hannibal-LaGrange
- Hardin Simmons
- Harris Stowe
- Hawaii Pacific
- Heidelberg
- Hendrix College
- Hood College
- Howard Payne
- Immaculata
- Indiana Northwest
- Jarvis Christian
- John Brown
- John Jay
- Johnson & Wales-NC
- Johnson & Wales-RI
- Johnson University-Florida
- Kansas Christian
- Kean
- Keiser
- Kentucky Christian
- Kentucky Wesleyan
- Keystone
- King University
- LSU-Shreveport
- La Sierra
- LaGrange
- Lake Erie College
- Lake Superior
- Laverne
- Lemoyne-Owen
- Letourneau
- Lewis & Clark College
- Life Pacific College
- Life University
- Limestone
- Lincoln-Missouri
- Lindsey Wilson
- Linfield
- Loras
- Louisiana College
- Luther
- Lynchburg
- Lyndon State
- Lynn
- Lyon College
- MSOE
- MUW
- Maine-Presque Isle
- Malone
- Mary Baldwin
- Marywood
- Mayville State
- McMurry
- Medgar Evers
- Menlo College
- Merchant Marine
- Mercy College
- Miami-Hamilton
- Mid-American Christian
- Mid-Atlantic Christian
- Middle Georgia
- Midway University
- Milligan
- Millsaps
- Mississippi - Ole Miss
- Mississippi College
- Missouri Baptist
- Mobile
- Molloy
- Montevallo
- Montreat College
- Morehouse
- Morrisville State
- Mount Olive
- Mount Saint Vincent
- Muskingum
- Navajo Tech
- New College of Florida
- Newport News
- North American
- North Central (MN)
- North Greenville
- North Park
- Northern New Mexico
- Northern Vermont - Johnson
- Northwest Indian
- Northwest Nazarene
- Northwest University
- Northwood
- Notre Dame of Maryland
- Oak Hill Christian
- Oakwood
- Occidental
- Oglethorpe
- Ohio Christian
- Ohio Dominican
- Our Lady of the Lake
- Ozark Christian
- Pacific Lutheran
- Park University
- Paul Quinn
- Penn State-Allegheny
- Penn State-Brandywine
- Penn State-New Kensington
- Penn State-Schuylkill
- Penn State-Wilkes-Barre
- Pfeiffer
- Piedmont College
- Piedmont International
- Pittsburgh-Greensburg
- Plattsburgh State
- Point Loma
- Point Park
- Portland Bible College
- Queens College
- Regent
- Reinhardt
- Rivier
- Roberts Wesleyan
- Rockford
- Rocky Mountain
- Rust
- SUNY-Canton
- SUNY-Delhi
- SUNY-Maritime
- SUNY-Potsdam
- Saginaw Valley
- Saint Mary's-California
- Saint Mary-of-the-Woods
- Saint Xavier
- Sarah Lawrence
- Schreiner
- Shawnee State
- Siena Heights
- Sonoma State
- Southern Methodist
- Southern Wesleyan
- Southwest Adventist
- Southwest Minnesota State
- Southwestern Assemblies of God
- Southwestern Christian
- Spalding
- Spring Hill
- Springfield
- St. Ambrose
- St. Andrews
- St. Augustine
- St. Francis-Illinois
- St. Joseph's-Long Island
- St. Katherine
- St. Louis College of Pharmacy
- St. Mary's (KS)
- St. Mary's-Maryland
- St. Vincent
- Stanton
- Sterling (KS)
- Sul Ross State
- Tabor College
- Talladega
- Tennessee Wesleyan
- Texas Tyler
- Thomas College
- Tiffin
- Toccoa Falls
- Trevecca Nazrne
- Trinity Baptist
- Trinity Christian
- Trinity College-FL
- Truett-McConnell
- Truman State
- Tusculum
- UC Merced
- UNT Dallas
- University of Dallas
- University of Science and Arts
- University of the Cumberlands
- University of the Southwest
- Valley City
- Vanguard
- Vassar
- Virginia Lynchburg
- Virginia Wesleyan
- Voorhees
- Waldorf College
- Walla Walla Community College
- Warner Pacific
- Warren Wilson
- Washington & Lee
- Washington Maryland
- Wells College
- Westcliff
- Western Oregon
- Westfield State
- Westminister College-Pennsylvania
- Westmont
- Whittier College
- Wilberforce
- Wilkes
- Willamette
- William Carey
- William Jessup
- William Peace
- William Woods
- Wisconsin-River Falls
- Wittenberg
- York College-Nebraska

### j-ed35 2025, vs master: 151 unmatched of 1071

- American Indian College
- Angelo State
- Antelope Valley
- Arcadia
- Arkansas-Fort Smith
- Aurora
- Bard
- Belhaven
- Bellevue
- Berea
- Berry College
- Bethel Tennessee
- Bethesda
- Birmingham Southern
- Bloomsburg
- Blue Mountain
- Bluefield College
- Boyce College
- Bridgewater
- Cairn
- Cal State-Dominguez Hills
- Cal State-Stanislaus
- Carroll-MO
- Central Christian (MO)
- Chaminade
- Champion Baptist
- Clarks Summit
- Cleary
- Coast Guard
- Coker
- College of Saint Elizabeth
- Concordia Irvine
- Concordia Minnesota
- Covenant
- D'Youville
- Delaware Valley
- Doane
- East Mennonite
- East-West
- Elms
- FDU-Florham
- Felician
- Fisher
- Florida Memorial
- Fresno Pacific
- Friends
- George Fox
- Goldey-Beacom
- Greensboro
- Hendrix College
- Indiana Northwest
- Jarvis Christian
- John Brown
- John Jay
- Keiser
- Keystone
- LSU-Shreveport
- Lake Erie College
- Lake Superior
- Lemoyne-Owen
- Limestone
- Lincoln-Missouri
- Linfield
- Loras
- Louisiana College
- Luther
- Lyndon State
- Lynn
- MSOE
- MUW
- Maine-Presque Isle
- Malone
- Mayville State
- Mercy College
- Millsaps
- Mississippi - Ole Miss
- Missouri Baptist
- Molloy
- Montevallo
- Morrisville State
- Mount Saint Vincent
- Navajo Tech
- New College of Florida
- Newport News
- North American
- North Park
- Northern Vermont - Johnson
- Northwest Nazarene
- Northwood
- Notre Dame of Maryland
- Ohio Dominican
- Pacific Lutheran
- Penn State-Allegheny
- Penn State-Brandywine
- Penn State-New Kensington
- Piedmont College
- Piedmont International
- Pittsburgh-Greensburg
- Point Loma
- Point Park
- Portland Bible College
- Queens College
- Reinhardt
- Rhode Island College
- Roberts Wesleyan
- Rocky Mountain
- SUNY-Potsdam
- Saginaw Valley
- Saint Mary's-California
- Saint Xavier
- Sonoma State
- Southern Methodist
- Southwest Minnesota State
- Southwestern Assemblies of God
- Spalding
- St. Augustine
- St. Katherine
- St. Louis College of Pharmacy
- St. Mary's (KS)
- St. Mary's-Maryland
- St. Vincent
- Stanton
- Sterling (KS)
- Talladega
- Texas Tyler
- Tiffin
- Trevecca Nazrne
- Trinity Baptist
- Trinity College-FL
- Truman State
- UC Merced
- University of Dallas
- University of Science and Arts
- University of the Cumberlands
- Valley City
- Vanguard
- Vassar
- Walla Walla Community College
- Warner Pacific
- Warren Wilson
- Washington & Lee
- Washington Maryland
- Westfield State
- Westminister College-Pennsylvania
- Westmont
- Whittier College
- Wilberforce
- Wilkes
- William Jessup
- Wisconsin-River Falls
- Wittenberg

### j-ed35 2026, vs torvik: 286 unmatched of 1060

- Alice Lloyd
- Anderson-IN
- Aquinas
- Arkansas Baptist
- Arlington Baptist
- Asbury
- Auburn-Montgomery
- Augusta
- Averett
- Avila
- Baldwin Wallace
- Benedictine
- Benedictine Mesa
- Bethany-WV
- Bethesda
- Blackburn
- Bluefield College
- Bluffton
- Bowdoin
- Boyce College
- Brescia
- Brevard
- Brewton-Parker
- Brockport
- Bryn Athyn
- Cairn
- Cal Maritime
- Cal State-Stanislaus
- Calumet
- Calvary University
- Campbellsville
- Campbellsville-Harrodsburg
- Capital
- Carolina Christian
- Central Penn College
- Chadron State
- Champion Baptist
- Chapman
- Chatham
- Chestnut Hill
- Cheyney
- Christendom College
- Cleary
- Coastal Georgia
- Colby-Sawyer
- College of Biblical Studies
- College of Saint Elizabeth
- Colorado Christian
- Colorado College
- Columbia College
- Columbia International
- Concordia Michigan
- Concordia St. Paul
- Corban
- Crowley's Ridge College
- Crown College
- Dakota Wesleyan
- Dallas Christian
- Davenport
- Davis & Elkins
- Dean College
- Defiance
- Dickinson
- Dillard
- District of Columbia
- Earlham
- East-West
- Eastern Oregon
- Ecclesia
- Edward Waters
- Elizabeth City State
- Elms
- Embry-Riddle
- Emerson College
- Endicott
- Erskine
- Eureka
- Evergreen State
- Ferrum
- Fisher
- Fisk
- Florida National
- Fort Lauderdale
- Fort Valley State
- Framingham State
- Franklin College
- Franklin Pierce
- Fredonia State
- Friends
- Gallaudet
- Georgian Court
- Goshen
- Gwynedd-Mercy
- Hannibal-LaGrange
- Hardin Simmons
- Harris Stowe
- Haskell
- Hawaii Pacific
- Heidelberg
- Holy Family
- Howard Payne
- IU Columbus
- Immaculata
- Jamestown
- John Jay
- John Melvin
- Johnson & Wales-RI
- Judson
- Justice College
- Kansas Christian
- Kean
- Kentucky Christian
- Kentucky Wesleyan
- LSU-Alexandria
- La Sierra
- LaGrange
- Lancaster Bible College
- Laverne
- Lehman
- Lesley
- Letourneau
- Lewis & Clark College
- Life Pacific College
- Lincoln (CA)
- Lincoln-Missouri
- Lindsey Wilson
- Livingstone
- Louisiana College
- Lynchburg
- MUW
- Maine-Augusta
- Maine-Fort Kent
- Manor
- Mansfield
- Marian-Indiana
- Mary Baldwin
- Maryville (TN)
- Marywood
- McMurry
- Medgar Evers
- Menlo College
- Merchant Marine
- Mercy College
- Miami-Hamilton
- Mid-American Christian
- Mid-Atlantic Christian
- Middle Georgia
- Midway University
- Milligan
- Minnesota-Crookston
- Misericordia
- Mississippi - Ole Miss
- Mississippi College
- Mitchell
- Mobile
- Montreat College
- Morehouse
- Morris
- Mount Aloysius
- Mount Olive
- Muskingum
- Nazareth College
- Neumann
- New College of Florida
- New Mexico Highlands
- Newberry
- Newport News
- Nobel
- North Central (MN)
- North Greenville
- Northern New Mexico
- Northern Vermont - Johnson
- Northwest Indian
- Northwest University
- Notre Dame of Maryland
- Oakwood
- Occidental
- Oglethorpe
- Ohio Christian
- Ohio Wesleyan
- Old Westbury
- Ouachita Baptist
- Our Lady of the Lake
- Ozark Christian
- Pacific Oregon
- Park University
- Paul Quinn
- Penn State Shenango
- Penn State-Schuylkill
- Penn State-Scranton
- Penn State-Wilkes-Barre
- Pfeiffer
- Piedmont College
- Piedmont International
- Pittsburgh-Bradford
- Plattsburgh State
- Pratt
- Puerto Rico-Bayamon
- Puerto Rico-Mayaguez
- Puerto Rico-Rio Piedras
- Purchase College
- Purdue Calumet
- Randall
- Randolph Macon
- Regent
- Regis (MA)
- Rhodes
- Rivier
- Rockford
- Rogers State
- Rust
- SUNY Poly
- SUNY-Canton
- SUNY-Delhi
- SUNY-Maritime
- Saint Mary's-California
- Saint Mary-of-the-Woods
- Sarah Lawrence
- Schreiner
- Seattle Pacific
- Shawnee State
- Siena Heights
- Southern Methodist
- Southern Oregon
- Southern Wesleyan
- Southwest Adventist
- Southwestern Christian
- Spartanburg Methodist
- Spring Hill
- Springfield
- St. Ambrose
- St. Andrews
- St. Francis-Illinois
- St. Joseph's-Long Island
- St. Louis College of Pharmacy
- St. Mary's-Minnesota
- St. Norbert
- Sul Ross State
- Tabor College
- Tennessee Wesleyan
- Texas A&M - Texarkana
- Texas A&M-Kingsville
- Texas A&M-San Antonio
- Texas College
- Texas Wesleyan
- Texas-Dallas
- Texas-Permian Basin
- Thomas College
- Toccoa Falls
- Trinity Baptist
- Trinity Christian
- Trinity College-FL
- Trinity-TX
- Truett-McConnell
- Tusculum
- UNT Dallas
- Union College-Kentucky
- University of Dallas
- University of the Cumberlands
- University of the Southwest
- Valley Forge
- Vermont State-Randolph
- Virginia Lynchburg
- Virginia Wesleyan
- Virginia's-Wise
- Voorhees
- Waldorf College
- Walla Walla
- Warner Southern
- Washington Maryland
- Wayland Baptist
- Webber International
- Westcliff
- Western Oregon
- Westminister College-Missouri
- Westminster College-Utah
- Whittier College
- Willamette
- William Carey
- William Jessup
- William Peace
- William Woods
- Worcester Tech
- York (NY)
- York College-Nebraska
- vs

### j-ed35 2026, vs master: 126 unmatched of 1060

- Anderson-IN
- Asbury
- Avila
- Baldwin Wallace
- Bethel Tennessee
- Bluefield College
- Bluffton
- Bowdoin
- Boyce College
- Brockport
- Bryn Athyn
- Cairn
- Cal Maritime
- Cal State-Stanislaus
- Calumet
- Carolina Christian
- Chadron State
- Champion Baptist
- Chapman
- Chatham
- Chestnut Hill
- Cleary
- Colby-Sawyer
- Columbia College
- Concordia Michigan
- Concordia St. Paul
- Corban
- Crowley's Ridge College
- Crown College
- Davenport
- Davis & Elkins
- Dillard
- Edward Waters
- Emerson College
- Endicott
- Ferrum
- Franklin College
- Fredonia State
- Friends
- Goshen
- Hardin Simmons
- Heidelberg
- Immaculata
- John Melvin
- Judson
- Justice College
- Kentucky Wesleyan
- LSU-Alexandria
- Lesley
- Lincoln-Missouri
- Lindsey Wilson
- Livingstone
- Louisiana College
- MUW
- Marian-Indiana
- Maryville (TN)
- Medgar Evers
- Menlo College
- Mercy College
- Middle Georgia
- Midway University
- Minnesota-Crookston
- Mississippi - Ole Miss
- Mississippi College
- Montreat College
- Mount Aloysius
- Muskingum
- Nazareth College
- Neumann
- New College of Florida
- Newberry
- Newport News
- Northeastern Oklahoma
- Northern Vermont - Johnson
- Notre Dame of Maryland
- Ouachita Baptist
- Pacific Oregon
- Penn State - Fayette
- Penn State-Schuylkill
- Penn State-Wilkes-Barre
- Piedmont College
- Piedmont International
- Pittsburgh-Bradford
- Pratt
- Puerto Rico-Bayamon
- Puerto Rico-Mayaguez
- Puerto Rico-Rio Piedras
- Purchase College
- Purdue Calumet
- Randall
- Regis (MA)
- Rogers State
- SUNY Poly
- Saint Mary's-California
- Seattle Pacific
- Shawnee State
- Southern Methodist
- Spartanburg Methodist
- Springfield
- St. Andrews
- St. Louis College of Pharmacy
- St. Norbert
- Sul Ross State
- Tabor College
- Texas A&M - Texarkana
- Texas A&M-Kingsville
- Texas Wesleyan
- Texas-Dallas
- Trinity Baptist
- Union College-Kentucky
- University of Dallas
- University of the Cumberlands
- University of the Southwest
- Waldorf College
- Walla Walla
- Warner Southern
- Wayland Baptist
- Webber International
- Westcliff
- Westminister College-Missouri
- Westminster College-Utah
- Whittier College
- William Jessup
- William Woods
- York College-Nebraska
- vs
