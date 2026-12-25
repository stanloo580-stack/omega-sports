#!/usr/bin/env python3
"""Static registry of competitions and providers.

Only describes *where* data lives. It contains no fixtures, no scores, no prices.
"""

# football-data.co.uk divisions (historical results + bookmaker prices)
MAIN_META = {
    "E0": ("Premier League", "England", "Europe", 1, "league"),
    "E1": ("Championship", "England", "Europe", 2, "league"),
    "E2": ("League One", "England", "Europe", 3, "league"),
    "E3": ("League Two", "England", "Europe", 4, "league"),
    "EC": ("National League", "England", "Europe", 5, "league"),
    "SC0": ("Scottish Premiership", "Scotland", "Europe", 1, "league"),
    "SC1": ("Scottish Championship", "Scotland", "Europe", 2, "league"),
    "SC2": ("Scottish League One", "Scotland", "Europe", 3, "league"),
    "SC3": ("Scottish League Two", "Scotland", "Europe", 4, "league"),
    "D1": ("Bundesliga", "Germany", "Europe", 1, "league"),
    "D2": ("2. Bundesliga", "Germany", "Europe", 2, "league"),
    "I1": ("Serie A", "Italy", "Europe", 1, "league"),
    "I2": ("Serie B", "Italy", "Europe", 2, "league"),
    "SP1": ("La Liga", "Spain", "Europe", 1, "league"),
    "SP2": ("Segunda División", "Spain", "Europe", 2, "league"),
    "F1": ("Ligue 1", "France", "Europe", 1, "league"),
    "F2": ("Ligue 2", "France", "Europe", 2, "league"),
    "N1": ("Eredivisie", "Netherlands", "Europe", 1, "league"),
    "B1": ("Belgian Pro League", "Belgium", "Europe", 1, "league"),
    "P1": ("Primeira Liga", "Portugal", "Europe", 1, "league"),
    "T1": ("Süper Lig", "Turkey", "Europe", 1, "league"),
    "G1": ("Super League Greece", "Greece", "Europe", 1, "league"),
}

EXTRA_META = {
    "ARG": ("Liga Profesional", "Argentina", "South America", 1, "league"),
    "AUT": ("Bundesliga", "Austria", "Europe", 1, "league"),
    "BRA": ("Serie A", "Brazil", "South America", 1, "league"),
    "CHN": ("Super League", "China", "Asia", 1, "league"),
    "DNK": ("Superliga", "Denmark", "Europe", 1, "league"),
    "FIN": ("Veikkausliiga", "Finland", "Europe", 1, "league"),
    "IRL": ("Premier Division", "Ireland", "Europe", 1, "league"),
    "JPN": ("J1 League", "Japan", "Asia", 1, "league"),
    "MEX": ("Liga MX", "Mexico", "North America", 1, "league"),
    "NOR": ("Eliteserien", "Norway", "Europe", 1, "league"),
    "POL": ("Ekstraklasa", "Poland", "Europe", 1, "league"),
    "ROU": ("Liga I", "Romania", "Europe", 1, "league"),
    "RUS": ("Premier League", "Russia", "Europe", 1, "league"),
    "SWE": ("Allsvenskan", "Sweden", "Europe", 1, "league"),
    "SWZ": ("Super League", "Switzerland", "Europe", 1, "league"),
    "USA": ("Major League Soccer", "USA", "North America", 1, "league"),
}

FDF_META = {
    "epl": ("Premier League", "England", "Europe", 1, "league"),
    "championship": ("Championship", "England", "Europe", 2, "league"),
    "efl-league-one": ("League One", "England", "Europe", 3, "league"),
    "efl-league-two": ("League Two", "England", "Europe", 4, "league"),
    "la-liga": ("La Liga", "Spain", "Europe", 1, "league"),
    "serie-a": ("Serie A", "Italy", "Europe", 1, "league"),
    "bundesliga": ("Bundesliga", "Germany", "Europe", 1, "league"),
    "ligue-1": ("Ligue 1", "France", "Europe", 1, "league"),
    "ligue-2": ("Ligue 2", "France", "Europe", 2, "league"),
    "eredivisie": ("Eredivisie", "Netherlands", "Europe", 1, "league"),
    "primeira-liga": ("Primeira Liga", "Portugal", "Europe", 1, "league"),
    "super-lig": ("Süper Lig", "Turkey", "Europe", 1, "league"),
    "scottish-premiership": ("Scottish Premiership", "Scotland", "Europe", 1, "league"),
    "champions-league": ("UEFA Champions League", "Europe", "Europe", 0, "cup"),
    "europa-league": ("UEFA Europa League", "Europe", "Europe", 0, "cup"),
    "conference-league": ("UEFA Conference League", "Europe", "Europe", 0, "cup"),
    "mls": ("Major League Soccer", "USA", "North America", 1, "league"),
    "nwsl": ("NWSL", "USA", "North America", 1, "league"),
    "wsl": ("Women's Super League", "England", "Europe", 1, "league"),
    "aleague-men": ("A-League Men", "Australia", "Oceania", 1, "league"),
    "aleague-women": ("A-League Women", "Australia", "Oceania", 1, "league"),
    "australia-cup": ("Australia Cup", "Australia", "Oceania", 0, "cup"),
    "fifa-world-cup": ("FIFA World Cup", "World", "International", 0, "international"),
    "nations-league": ("UEFA Nations League", "Europe", "Europe", 0, "international"),
    "afc-asian-cup": ("AFC Asian Cup", "Asia", "Asia", 0, "international"),
}

# ESPN soccer league slugs (verified live 2026-12-25)
ESPN_SOCCER = {
    "eng.1": ("Premier League", "England", "Europe"),
    "eng.2": ("Championship", "England", "Europe"),
    "esp.1": ("La Liga", "Spain", "Europe"),
    "ita.1": ("Serie A", "Italy", "Europe"),
    "ger.1": ("Bundesliga", "Germany", "Europe"),
    "ger.2": ("2. Bundesliga", "Germany", "Europe"),
    "fra.1": ("Ligue 1", "France", "Europe"),
    "fra.2": ("Ligue 2", "France", "Europe"),
    "ned.1": ("Eredivisie", "Netherlands", "Europe"),
    "por.1": ("Primeira Liga", "Portugal", "Europe"),
    "tur.1": ("Süper Lig", "Turkey", "Europe"),
    "sco.1": ("Scottish Premiership", "Scotland", "Europe"),
    "usa.1": ("Major League Soccer", "USA", "North America"),
    "mex.1": ("Liga MX", "Mexico", "North America"),
    "arg.1": ("Liga Profesional", "Argentina", "South America"),
    "bra.1": ("Serie A", "Brazil", "South America"),
    "jpn.1": ("J1 League", "Japan", "Asia"),
    "ksa.1": ("Saudi Pro League", "Saudi Arabia", "Asia"),
    "aus.1": ("A-League Men", "Australia", "Oceania"),
    "ind.1": ("Indian Super League", "India", "Asia"),
    "chi.1": ("Primera División", "Chile", "South America"),
    "col.1": ("Primera A", "Colombia", "South America"),
    "ecu.1": ("LigaPro", "Ecuador", "South America"),
    "uefa.champions": ("UEFA Champions League", "Europe", "Europe"),
    "uefa.europa": ("UEFA Europa League", "Europe", "Europe"),
    "uefa.europa.conf": ("UEFA Conference League", "Europe", "Europe"),
    "uefa.nations": ("UEFA Nations League", "Europe", "Europe"),
    "fifa.world": ("FIFA World Cup", "World", "International"),
    "caf.nations": ("Africa Cup of Nations", "Africa", "Africa"),
}

ESPN_SPORTS = {
    "basketball": ("nba", "NBA", "USA", "North America"),
    "icehockey": ("nhl", "NHL", "USA", "North America"),
}

PROVIDERS = {
    "football-data.co.uk": {"sport": "football", "key_required": 0, "role": "results + historical bookmaker prices"},
    "fixturedownload.com": {"sport": "football", "key_required": 0, "role": "fixture calendars"},
    "espn-public": {"sport": "football,basketball,icehockey", "key_required": 0, "role": "fixtures, results, live scores, DraftKings prices"},
    "nhl-api": {"sport": "icehockey", "key_required": 0, "role": "NHL schedule, scores, standings"},
    "football-data.org": {"sport": "football", "key_required": 1, "role": "standings, squads, injuries, fixtures (key)"},
    "api-football": {"sport": "football", "key_required": 1, "role": "worldwide fixtures, live scores, lineups (key)"},
    "the-odds-api": {"sport": "football,basketball,icehockey", "key_required": 1, "role": "multi-bookmaker odds incl. props (key)"},
}
