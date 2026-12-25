#!/usr/bin/env python3
"""Provider adapters. Each one returns plain dicts; nothing here writes
invented values. A failed call raises or is recorded as a failed run.
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
from datetime import datetime, timedelta, timezone

from . import net, store
from .normalize import norm_name, parse_dt, to_float, to_int
from .registry import ESPN_SOCCER, ESPN_SPORTS, FDF_META, MAIN_META, EXTRA_META

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(ROOT, "pipeline", "raw")

ESPN_BASE = "https://site.web.api.espn.com/apis/site/v2/sports"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def am_to_dec(v):
    """American odds -> decimal. None when absent."""
    try:
        n = float(str(v).replace("+", ""))
    except Exception:
        return None
    if n == 0:
        return None
    return round(1 + (n / 100 if n > 0 else 100 / abs(n)), 4)


def _odds_from_espn(odds_list):
    """Yield (market, line, home, draw, away, over, under) from ESPN odds."""
    for o in odds_list or []:
        ml = o.get("moneyline") or {}
        home = am_to_dec(((ml.get("home") or {}).get("close") or {}).get("odds"))
        away = am_to_dec(((ml.get("away") or {}).get("close") or {}).get("odds"))
        draw = am_to_dec((o.get("drawOdds") or {}).get("moneyLine"))
        if home or away or draw:
            yield ("1X2", None, home, draw, away, None, None)
        line = o.get("overUnder")
        tot = o.get("total") or {}
        over = am_to_dec(((tot.get("over") or {}).get("close") or {}).get("odds"))
        under = am_to_dec(((tot.get("under") or {}).get("close") or {}).get("odds"))
        if line is not None and (over or under):
            yield ("OU", float(line), None, None, None, over, under)
        ps = o.get("pointSpread") or {}
        sh = ((ps.get("home") or {}).get("close") or {})
        sa = ((ps.get("away") or {}).get("close") or {})
        if sh.get("line") is not None:
            yield ("AH", float(sh["line"]), am_to_dec(sh.get("odds")), None,
                   am_to_dec(sa.get("odds")), None, None)


def fetch_espn_scores(conn, sport: str, league: str, date_yyyymmdd: str,
                      *, country=None, continent=None, comp_name=None, ttl=900) -> dict:
    path = {"football": "soccer", "basketball": "basketball", "icehockey": "hockey"}[sport]
    url = f"{ESPN_BASE}/{path}/{league}/scoreboard?dates={date_yyyymmdd}"
    run = store.Run(conn, "espn-public", sport)
    try:
        data, _ = net.fetch_json(url, ttl=ttl)
    except net.FetchError as e:
        run.error(str(e), endpoint=url, status=e.status)
        run.finish("FAILED")
        return {"events": 0, "written": 0, "rejected": 0, "status": "FAILED"}

    events = data.get("events") or []
    if not events and not data.get("leagues"):
        run.error("empty payload with no league metadata", endpoint=url, status=200)
        run.finish("FAILED")
        return {"events": 0, "written": 0, "rejected": 0, "status": "FAILED"}

    if comp_name is None:
        lg = (data.get("leagues") or [{}])[0]
        comp_name = lg.get("name") or league
    cid = store.ensure_competition(
        conn, sport=sport, provider="espn", code=league, name=comp_name,
        country=country, continent=continent, kind="league", source_url=url)

    run.rows_in = len(events)
    for e in events:
        try:
            comp = (e.get("competitions") or [{}])[0]
            competitors = comp.get("competitors") or []
            home = next((c for c in competitors if c.get("homeAway") == "home"), None)
            away = next((c for c in competitors if c.get("homeAway") == "away"), None)
            if not home or not away:
                run.reject("event without both teams")
                continue

            state = ((e.get("status") or {}).get("type") or {}).get("state", "pre")
            status = {"pre": "SCHEDULED", "in": "LIVE", "post": "FINISHED"}.get(state, "SCHEDULED")
            hs = to_int(home.get("score")) if status == "FINISHED" else None
            as_ = to_int(away.get("score")) if status == "FINISHED" else None
            ko = e.get("date")
            if ko and ko.endswith("Z"):
                ko = ko[:-1] + "+00:00"
            ko = parse_dt(ko) if ko else None

            mid = store.match_id(sport, "espn", str(e.get("id")))
            m = {
                "id": mid, "sport": sport, "competition_id": cid,
                "season": str((e.get("season") or {}).get("year", "")) or None,
                "round": None,
                "home_name": home["team"].get("displayName") or home["team"].get("name"),
                "away_name": away["team"].get("displayName") or away["team"].get("name"),
                "kickoff_utc": ko, "status": status,
                "home_score": hs, "away_score": as_,
                "venue": (comp.get("venue") or {}).get("fullName"),
                "provider": "espn-public", "source_url": url, "country": country,
            }
            ok, why = store.upsert_match(conn, m)
            if not ok:
                run.reject(why)
                continue
            run.rows_written += 1

            # odds snapshot (real quotes only)
            for market, line, h, d, a, over, under in _odds_from_espn(comp.get("odds")):
                prov = ((comp.get("odds") or [{}])[0].get("provider") or {}).get("name", "ESPN")
                store.add_odds(conn, mid, prov, market, line=line, home=h, draw=d, away=a,
                               over=over, under=under, captured_at=net.now_iso(),
                               source="espn-public:current")
        except Exception as ex:  # malformed event -> record, keep going
            run.reject(f"parse error: {ex}")

    run.finish("OK" if events else "EMPTY")
    return {"events": len(events), "written": run.rows_written,
            "rejected": run.rows_rejected, "status": "OK"}


# ---------------------------------------------------------------------------
# football-data.co.uk CSV (results + genuine historical bookmaker prices)
# ---------------------------------------------------------------------------
def _read_csv(path):
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-8-sig", "replace")
    return list(csv.DictReader(io.StringIO(text)))


def import_football_csv(conn, raw_dir: str = RAW) -> dict:
    """Load every already-downloaded football-data.co.uk file into the store."""
    run = store.Run(conn, "football-data.co.uk", "football")
    files = [f for f in sorted(os.listdir(raw_dir))
             if (f.startswith("main_") or f.startswith("extra_") or f == "fixtures_upcoming.csv")
             and f.endswith(".csv")]

    for fname in files:
        path = os.path.join(raw_dir, fname)
        try:
            rows = _read_csv(path)
        except Exception as e:
            run.error(f"cannot read {fname}: {e}", endpoint=path)
            continue

        if fname == "fixtures_upcoming.csv":
            code = None
        elif fname.startswith("main_"):
            code = fname[5:-4]
        else:
            code = fname[6:-4]

        for r in rows:
            code_r = (r.get("Div") or code or "").strip()
            meta = MAIN_META.get(code_r) or EXTRA_META.get(code_r)
            if not meta:
                run.reject(f"unknown division {code_r}")
                continue
            name, country, continent, tier, kind = meta
            cid = store.ensure_competition(
                conn, sport="football", provider="football-data.co.uk", code=code_r,
                name=name, country=country, continent=continent, tier=tier, kind=kind,
                source_url="https://www.football-data.co.uk/")

            home = (r.get("HomeTeam") or "").strip()
            away = (r.get("AwayTeam") or "").strip()
            ko = parse_dt((r.get("Date") or "").strip(), (r.get("Time") or "").strip())
            if not home or not away:
                continue

            hg, ag = to_int(r.get("FTHG")), to_int(r.get("FTAG"))
            if fname == "fixtures_upcoming.csv":
                status = "SCHEDULED" if hg is None else "FINISHED"
            else:
                status = "FINISHED" if hg is not None else "SCHEDULED"

            mid = store.match_id("football", "fdcouk",
                                 f"{code_r}:{ko[:10] if ko else ''}:{norm_name(home)}:{norm_name(away)}")
            m = {
                "id": mid, "sport": "football", "competition_id": cid,
                "season": None, "round": None,
                "home_name": home, "away_name": away, "kickoff_utc": ko,
                "status": status, "home_score": hg, "away_score": ag,
                "venue": None, "provider": "football-data.co.uk",
                "source_url": f"https://www.football-data.co.uk/", "country": country,
            }
            ok, why = store.upsert_match(conn, m)
            if not ok:
                run.reject(why)
                continue
            run.rows_in += 1
            run.rows_written += 1

            # opening + closing 1X2 prices from named bookmakers
            for prefix, kind_tag in (("", "opening"), ("C", "closing")):
                for bk in ("B365", "BFD", "BV", "BW", "PP", "SKB", "BFE"):
                    h = to_float(r.get(f"{bk}{prefix}H"))
                    d = to_float(r.get(f"{bk}{prefix}D"))
                    a = to_float(r.get(f"{bk}{prefix}A"))
                    if h or d or a:
                        store.add_odds(conn, mid, bk, "1X2", home=h, draw=d, away=a,
                                       captured_at=ko or net.now_iso(),
                                       source=f"football-data.co.uk:{kind_tag}")
                o = to_float(r.get(f"B365{prefix}>2.5") or r.get(f"BFE{prefix}>2.5"))
                u = to_float(r.get(f"B365{prefix}<2.5") or r.get(f"BFE{prefix}<2.5"))
                if o or u:
                    store.add_odds(conn, mid, "B365", "OU", line=2.5, over=o, under=u,
                                   captured_at=ko or net.now_iso(),
                                   source=f"football-data.co.uk:{kind_tag}")
            ah = to_float(r.get("AHh"))
            if ah is not None and r.get("B365AHH"):
                store.add_odds(conn, mid, "B365", "AH", line=ah,
                               home=to_float(r.get("B365AHH")), away=to_float(r.get("B365AHA")),
                               captured_at=ko or net.now_iso(),
                               source="football-data.co.uk:closing")

    run.finish("OK" if run.rows_written else "EMPTY")
    return {"written": run.rows_written, "rejected": run.rows_rejected, "files": len(files)}


def import_fixturedownload(conn, raw_dir: str = RAW) -> dict:
    run = store.Run(conn, "fixturedownload.com", "football")
    files = [f for f in sorted(os.listdir(raw_dir)) if f.startswith("fdf_") and f.endswith(".csv")]
    for fname in files:
        slug = fname[4:-4]
        slug = re.sub(r"-\d{4}$", "", slug)
        meta = FDF_META.get(slug)
        if not meta:
            run.reject(f"unknown competition {slug}")
            continue
        name, country, continent, tier, kind = meta
        cid = store.ensure_competition(
            conn, sport="football", provider="fixturedownload", code=slug, name=name,
            country=country, continent=continent, tier=tier, kind=kind,
            source_url="https://fixturedownload.com/")
        try:
            rows = _read_csv(os.path.join(raw_dir, fname))
        except Exception as e:
            run.error(f"cannot read {fname}: {e}")
            continue

        for r in rows:
            home = (r.get("Home Team") or "").strip()
            away = (r.get("Away Team") or "").strip()
            ko = parse_dt((r.get("Date") or "").strip())
            if not home or not away:
                continue
            res = (r.get("Result") or "").strip()
            hg = ag = None
            if re.match(r"^\d+\s*-\s*\d+$", res):
                parts = re.split(r"\s*-\s*", res)
                hg, ag = int(parts[0]), int(parts[1])

            mid = store.match_id("football", "fdf",
                                 f"{slug}:{ko[:10] if ko else ''}:{norm_name(home)}:{norm_name(away)}")
            m = {
                "id": mid, "sport": "football", "competition_id": cid,
                "season": None, "round": r.get("Round Number"),
                "home_name": home, "away_name": away, "kickoff_utc": ko,
                "status": "FINISHED" if hg is not None else "SCHEDULED",
                "home_score": hg, "away_score": ag,
                "venue": r.get("Location"), "provider": "fixturedownload.com",
                "source_url": "https://fixturedownload.com/", "country": country,
            }
            ok, why = store.upsert_match(conn, m)
            if not ok:
                run.reject(why)
                continue
            run.rows_in += 1
            run.rows_written += 1

    run.finish("OK" if run.rows_written else "EMPTY")
    return {"written": run.rows_written, "rejected": run.rows_rejected, "files": len(files)}


# ---------------------------------------------------------------------------
# NHL official API (schedule, results, standings)
# ---------------------------------------------------------------------------
def fetch_nhl(conn, days_back=30, days_ahead=14) -> dict:
    run = store.Run(conn, "nhl-api", "icehockey")
    today = datetime.now(timezone.utc).date()
    cid = store.ensure_competition(
        conn, sport="icehockey", provider="nhl-api", code="nhl", name="National Hockey League",
        country="USA", continent="North America", tier=1, kind="league",
        source_url="https://api-web.nhle.com/")

    for delta in range(-days_back, days_ahead + 1):
        d = today + timedelta(days=delta)
        url = f"https://api-web.nhle.com/v1/schedule/{d.isoformat()}"
        try:
            data, _ = net.fetch_json(url, ttl=1800)
        except net.FetchError as e:
            run.error(str(e), endpoint=url, status=e.status)
            continue
        for week in data.get("gameWeek") or []:
            for g in week.get("games") or []:
                try:
                    hs = g.get("homeTeam", {}).get("score")
                    as_ = g.get("awayTeam", {}).get("score")
                    state = (g.get("gameState") or "").upper()
                    status = "FINISHED" if state in ("FINAL", "OFF") else (
                        "LIVE" if state in ("LIVE", "CRIT") else "SCHEDULED")
                    mid = store.match_id("icehockey", "nhl", str(g.get("id")))
                    m = {
                        "id": mid, "sport": "icehockey", "competition_id": cid,
                        "season": str(g.get("season", "")) or None, "round": g.get("gameType"),
                        "home_name": g["homeTeam"].get("commonName", {}).get("default")
                                     or g["homeTeam"].get("name", {}).get("default"),
                        "away_name": g["awayTeam"].get("commonName", {}).get("default")
                                     or g["awayTeam"].get("name", {}).get("default"),
                        "kickoff_utc": parse_dt(g.get("startTimeUTC")),
                        "status": status,
                        "home_score": hs if status == "FINISHED" else None,
                        "away_score": as_ if status == "FINISHED" else None,
                        "venue": (g.get("venue") or {}).get("default"),
                        "provider": "nhl-api", "source_url": url, "country": "USA",
                    }
                    ok, why = store.upsert_match(conn, m)
                    if ok:
                        run.rows_in += 1
                        run.rows_written += 1
                    else:
                        run.reject(why)
                except Exception as ex:
                    run.reject(f"nhl parse: {ex}")
    run.finish("OK" if run.rows_written else "FAILED")
    return {"written": run.rows_written, "rejected": run.rows_rejected}
