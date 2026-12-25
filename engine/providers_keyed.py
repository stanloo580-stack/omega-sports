#!/usr/bin/env python3
"""Key-gated providers: football-data.org, API-Football, The Odds API.

Each adapter is complete and writes into the same store as the free feeds.
When the key is absent the provider is recorded as KEY_MISSING — the UI shows
DATA UNAVAILABLE for that source instead of inventing anything.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

from . import net, store
from .normalize import norm_name, parse_dt, to_float, to_int

# football-data.org competition codes available on the free tier
FDORG_COMPS = {
    "PL": ("Premier League", "England", "Europe"),
    "ELC": ("Championship", "England", "Europe"),
    "EC": ("League One", "England", "Europe"),
    "PD": ("La Liga", "Spain", "Europe"),
    "SA": ("Serie A", "Italy", "Europe"),
    "BL1": ("Bundesliga", "Germany", "Europe"),
    "FL1": ("Ligue 1", "France", "Europe"),
    "DED": ("Eredivisie", "Netherlands", "Europe"),
    "PPL": ("Primeira Liga", "Portugal", "Europe"),
    "CL": ("UEFA Champions League", "Europe", "Europe"),
    "WC": ("FIFA World Cup", "World", "International"),
}

# API-Football league ids (top divisions; free tier allows current season)
APIFOOTBALL_LEAGUES = {
    39: ("Premier League", "England", "Europe"),
    140: ("La Liga", "Spain", "Europe"),
    135: ("Serie A", "Italy", "Europe"),
    78: ("Bundesliga", "Germany", "Europe"),
    61: ("Ligue 1", "France", "Europe"),
    88: ("Eredivisie", "Netherlands", "Europe"),
    94: ("Primeira Liga", "Portugal", "Europe"),
    203: ("Süper Lig", "Turkey", "Europe"),
    307: ("Saudi Pro League", "Saudi Arabia", "Asia"),
    98: ("J1 League", "Japan", "Asia"),
    71: ("Brasileirão", "Brazil", "South America"),
    128: ("Liga Profesional", "Argentina", "South America"),
    253: ("MLS", "USA", "North America"),
    2: ("UEFA Champions League", "Europe", "Europe"),
    3: ("UEFA Europa League", "Europe", "Europe"),
    6: ("Africa Cup of Nations", "Africa", "Africa"),
    12: ("CAF Champions League", "Africa", "Africa"),
    17: ("AFC Champions League", "Asia", "Asia"),
}

# The Odds API sport keys
ODDS_SPORTS = {
    "soccer_epl": ("football", "Premier League"),
    "soccer_spain_la_liga": ("football", "La Liga"),
    "soccer_italy_serie_a": ("football", "Serie A"),
    "soccer_germany_bundesliga": ("football", "Bundesliga"),
    "soccer_france_ligue_one": ("football", "Ligue 1"),
    "soccer_uefa_champs_league": ("football", "UEFA Champions League"),
    "soccer_usa_mls": ("football", "MLS"),
    "basketball_nba": ("basketball", "NBA"),
    "icehockey_nhl": ("icehockey", "NHL"),
}


def _key(name: str) -> str | None:
    v = os.environ.get(name, "").strip()
    return v or None


def _mark_missing(conn, provider, sport, env_name):
    db = __import__("engine.db", fromlist=["db"])
    db.set_provider(conn, provider, sport=sport, state="KEY_MISSING", key_required=1,
                    key_present=0, last_attempt=db.utcnow(),
                    notes=f"set {env_name} to activate")


# ---------------------------------------------------------------------------
# football-data.org
# ---------------------------------------------------------------------------
def sync_football_data_org(conn, days_ahead=10) -> dict:
    from . import db
    key = _key("FOOTBALLDATA_ORG_KEY")
    if not key:
        _mark_missing(conn, "football-data.org", "football", "FOOTBALLDATA_ORG_KEY")
        return {"status": "KEY_MISSING", "written": 0}

    run = store.Run(conn, "football-data.org", "football")
    headers = {"X-Auth-Token": key}
    today = datetime.now(timezone.utc).date()
    date_from = (today - timedelta(days=3)).isoformat()
    date_to = (today + timedelta(days=days_ahead)).isoformat()

    for code, (name, country, continent) in FDORG_COMPS.items():
        cid = store.ensure_competition(
            conn, sport="football", provider="football-data.org", code=code, name=name,
            country=country, continent=continent, kind="league",
            source_url="https://api.football-data.org/")
        url = (f"https://api.football-data.org/v4/competitions/{code}/matches"
               f"?dateFrom={date_from}&dateTo={date_to}")
        try:
            data, _ = net.fetch_json(url, headers=headers, ttl=600)
        except net.FetchError as e:
            run.error(str(e), endpoint=url, status=e.status)
            continue

        for mt in data.get("matches") or []:
            try:
                home = (mt.get("homeTeam") or {}).get("name")
                away = (mt.get("awayTeam") or {}).get("name")
                if not home or not away:
                    continue
                status = {"FINISHED": "FINISHED", "IN_PLAY": "LIVE", "PAUSED": "LIVE",
                          "SCHEDULED": "SCHEDULED", "TIMED": "SCHEDULED"}.get(
                              mt.get("status"), "SCHEDULED")
                ft = mt.get("score", {}).get("fullTime", {})
                mid = store.match_id("football", "fdataorg", str(mt.get("id")))
                m = {
                    "id": mid, "sport": "football", "competition_id": cid,
                    "season": str((mt.get("season") or {}).get("startDate", ""))[:4] or None,
                    "round": mt.get("matchday"),
                    "home_name": home, "away_name": away,
                    "kickoff_utc": parse_dt(mt.get("utcDate")),
                    "status": status,
                    "home_score": ft.get("home") if status == "FINISHED" else None,
                    "away_score": ft.get("away") if status == "FINISHED" else None,
                    "venue": mt.get("venue"), "provider": "football-data.org",
                    "source_url": url, "country": country,
                }
                ok, why = store.upsert_match(conn, m)
                if ok:
                    run.rows_in += 1
                    run.rows_written += 1
                else:
                    run.reject(why)
            except Exception as ex:
                run.reject(f"fdorg parse: {ex}")

    run.finish("OK" if run.rows_written else "EMPTY")
    return {"status": "OK", "written": run.rows_written}


# ---------------------------------------------------------------------------
# API-Football (api-sports.io)
# ---------------------------------------------------------------------------
def sync_api_football(conn, days_ahead=7) -> dict:
    from . import db
    key = _key("APIFOOTBALL_KEY")
    if not key:
        _mark_missing(conn, "api-football", "football", "APIFOOTBALL_KEY")
        return {"status": "KEY_MISSING", "written": 0}

    run = store.Run(conn, "api-football", "football")
    headers = {"x-apisports-key": key}
    today = datetime.now(timezone.utc).date()

    for delta in range(-2, days_ahead + 1):
        d = (today + timedelta(days=delta)).isoformat()
        url = f"https://v3.football.api-sports.io/fixtures?date={d}"
        try:
            data, _ = net.fetch_json(url, headers=headers, ttl=600)
        except net.FetchError as e:
            run.error(str(e), endpoint=url, status=e.status)
            continue

        for fx in data.get("response") or []:
            try:
                lg = fx.get("league") or {}
                lid = lg.get("id")
                meta = APIFOOTBALL_LEAGUES.get(lid)
                cname = lg.get("name") or (meta[0] if meta else f"League {lid}")
                country = (meta[1] if meta else lg.get("country"))
                continent = (meta[2] if meta else None)
                cid = store.ensure_competition(
                    conn, sport="football", provider="api-football", code=str(lid),
                    name=cname, country=country, continent=continent,
                    tier=1, kind="league", source_url="https://www.api-football.com/")

                teams = fx.get("teams") or {}
                home = (teams.get("home") or {}).get("name")
                away = (teams.get("away") or {}).get("name")
                if not home or not away:
                    continue
                st = (fx.get("fixture") or {}).get("status", {}).get("short", "NS")
                status = "FINISHED" if st in ("FT", "AET", "PEN") else (
                    "LIVE" if st in ("1H", "2H", "HT", "ET", "P", "LIVE") else "SCHEDULED")
                goals = fx.get("goals") or {}
                mid = store.match_id("football", "apifootball", str((fx.get("fixture") or {}).get("id")))
                m = {
                    "id": mid, "sport": "football", "competition_id": cid,
                    "season": str(lg.get("season", "")) or None,
                    "round": lg.get("round"),
                    "home_name": home, "away_name": away,
                    "kickoff_utc": parse_dt((fx.get("fixture") or {}).get("date")),
                    "status": status,
                    "home_score": goals.get("home") if status == "FINISHED" else None,
                    "away_score": goals.get("away") if status == "FINISHED" else None,
                    "venue": ((fx.get("fixture") or {}).get("venue") or {}).get("name"),
                    "provider": "api-football", "source_url": url, "country": country,
                }
                ok, why = store.upsert_match(conn, m)
                if ok:
                    run.rows_in += 1
                    run.rows_written += 1
                else:
                    run.reject(why)
            except Exception as ex:
                run.reject(f"apifootball parse: {ex}")

    run.finish("OK" if run.rows_written else "EMPTY")
    return {"status": "OK", "written": run.rows_written}


# ---------------------------------------------------------------------------
# The Odds API
# ---------------------------------------------------------------------------
def sync_the_odds_api(conn) -> dict:
    key = _key("ODDS_API_KEY")
    if not key:
        _mark_missing(conn, "the-odds-api", "football,basketball,icehockey", "ODDS_API_KEY")
        return {"status": "KEY_MISSING", "written": 0}

    run = store.Run(conn, "the-odds-api", None)
    for sport_key, (sport, comp_name) in ODDS_SPORTS.items():
        url = (f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds"
               f"?apiKey={key}&regions=eu,uk&markets=h2h,totals&oddsFormat=decimal")
        try:
            data, _ = net.fetch_json(url, ttl=600)
        except net.FetchError as e:
            run.error(str(e), endpoint=url.split("apiKey")[0], status=e.status)
            continue

        cid = store.ensure_competition(
            conn, sport=sport, provider="the-odds-api", code=sport_key, name=comp_name,
            kind="league", source_url="https://the-odds-api.com/")

        for ev in data or []:
            try:
                home, away = ev.get("home_team"), ev.get("away_team")
                ko = parse_dt(ev.get("commence_time"))
                if not home or not away or not ko:
                    continue
                mid = store.match_id(sport, "oddsapi",
                                     f"{ev.get('id')}")
                m = {
                    "id": mid, "sport": sport, "competition_id": cid, "season": None,
                    "round": None, "home_name": home, "away_name": away,
                    "kickoff_utc": ko, "status": "SCHEDULED",
                    "home_score": None, "away_score": None, "venue": None,
                    "provider": "the-odds-api", "source_url": "https://the-odds-api.com/",
                    "country": None,
                }
                ok, _ = store.upsert_match(conn, m)
                if not ok:
                    continue
                run.rows_in += 1
                for bm in ev.get("bookmakers") or []:
                    for mk in bm.get("markets") or []:
                        outcomes = {o.get("name"): o for o in mk.get("outcomes") or []}
                        if mk.get("key") == "h2h":
                            h = (outcomes.get(home) or {}).get("price")
                            a = (outcomes.get(away) or {}).get("price")
                            d = (outcomes.get("Draw") or {}).get("price")
                            store.add_odds(conn, mid, bm.get("title", "book"), "1X2",
                                           home=h, draw=d, away=a,
                                           captured_at=net.now_iso(),
                                           source="the-odds-api:current")
                        elif mk.get("key") == "totals":
                            line = None
                            over = under = None
                            for name, o in outcomes.items():
                                if line is None:
                                    line = o.get("point")
                                if name.lower() == "over":
                                    over = o.get("price")
                                elif name.lower() == "under":
                                    under = o.get("price")
                            if line is not None:
                                store.add_odds(conn, mid, bm.get("title", "book"), "OU",
                                               line=float(line), over=over, under=under,
                                               captured_at=net.now_iso(),
                                               source="the-odds-api:current")
                run.rows_written += 1
            except Exception as ex:
                run.reject(f"oddsapi parse: {ex}")

    run.finish("OK" if run.rows_written else "EMPTY")
    return {"status": "OK", "written": run.rows_written}
