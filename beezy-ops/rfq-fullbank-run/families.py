"""Shared family taxonomy for the full-bank RFQ analysis. Series -> family.
Covered = NBA/NHL/NFL full-game props + game lines (the harness stores' families)."""
NBA_P = {"KXNBAPTS","KXNBAPTSPROT","KXNBAREB","KXNBAREBPROT","KXNBAAST","KXNBAASTPROT","KXNBA3PT","KXNBA3PTPROT","KXNBAPRA","KXNBASTL","KXNBABLK","KXNBA2D","KXNBA3D"}
NBA_G = {"KXNBAGAME","KXNBASPREAD","KXNBATOTAL","KXNBATEAMTOTAL"}
NHL_P = {"KXNHLGOAL","KXNHLPTS","KXNHLAST"}
NHL_G = {"KXNHLGAME","KXNHLSPREAD","KXNHLTOTAL"}
NFL_P = {"KXNFLTD","KXNFLTDPROT","KXNFLPASSYDS","KXNFLPASSYDSPROT","KXNFLPASSTDS","KXNFLPASSTDSPROT","KXNFLRECYDS","KXNFLRECYDSPROT","KXNFLREC","KXNFLRECPROT","KXNFLRSHYDS","KXNFLRSHYDSPROT","KXNFLRSHATT","KXNFLRRYDS","KXNFLPASSCOMP","KXNFLPASSATT","KXNFLPASSINT"}
NFL_G = {"KXNFLGAME","KXNFLSPREAD","KXNFLTOTAL","KXNFLTEAMTOTAL"}
COVERED = NBA_P|NBA_G|NHL_P|NHL_G|NFL_P|NFL_G
SOCCER_PREFIXES = ("KXUCL","KXEPL","KXSERIEA","KXLALIGA","KXBUNDESLIGA")

def family_of(series: str) -> str:
    if series in NBA_P: return "nba_props_fg"
    if series in NBA_G: return "nba_game_fg"
    if series in NHL_P: return "nhl_props_fg"
    if series in NHL_G: return "nhl_game_fg"
    if series in NFL_P: return "nfl_props_fg"
    if series in NFL_G: return "nfl_game_fg"
    if series.startswith(("KXNBA1Q","KXNBA1H")): return "nba_period"
    if series.startswith(("KXNFL1Q","KXNFL1H")): return "nfl_period"
    if series.startswith("KXNCAAF"): return "ncaaf"
    if series.startswith(("KXNCAAMB","KXNCAAWB")): return "ncaab"
    if series.startswith(SOCCER_PREFIXES): return "soccer"
    if series.startswith("KXMLB"): return "mlb"
    if series.startswith("KXMLS"): return "mls"
    if series in ("KXNBARACE","KXNBASTOCK"): return "nba_special"
    if series.startswith(("KXNBA","KXNHL","KXNFL")): return "big3_special"
    return "unclassified"

COVERED_FAMILIES = {"nba_props_fg","nba_game_fg","nhl_props_fg","nhl_game_fg","nfl_props_fg","nfl_game_fg"}

def market_type(series: str) -> str:
    if "SPREAD" in series: return "spread"
    if "TEAMTOTAL" in series: return "team_total"
    if "TOTAL" in series: return "total"
    if series.endswith("GAME") or series in ("KXNBA1Q","KXNBA1H","KXNFL1Q","KXNFL1H","KXNCAAF1Q","KXNCAAF1H"): return "moneyline"
    if "BTTS" in series: return "btts"
    if "CORNERS" in series or "TCORNERS" in series: return "corners"
    return "other"
