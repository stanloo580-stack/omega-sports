#!/usr/bin/env python3
"""Ω Global Football Intelligence 4.1 — ingestion + intelligence build.

Reads everything in pipeline/raw/ and produces the JSON documents the terminal
consumes. Every number is derived from a real feed; nothing is simulated.

Layers
  results   historical matches with scores (and closing prices where offered)
  fixtures  scheduled / live / recently finished matches
  odds      genuine bookmaker prices, per market, per selection
  model     Dixon-Coles style bivariate Poisson with recency-weighted strengths
  streaks   verified consecutive-run statistics per team / market / venue
  value     model probability vs best genuine price
"""
from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import unicodedata
from collections import defaultdict
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(__file__)
RAW = os.path.join(HERE, "raw")
OUT = os.path.join(os.path.dirname(HERE), "public", "data")
os.makedirs(OUT, exist_ok=True)

NOW = datetime.now(timezone.utc)
TZ_DISPLAY = "Africa/Lagos"

# ----------------------------------------------------------------------------
# competition metadata
# ----------------------------------------------------------------------------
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

BOOKS_1X2 = {
    "B365": "Bet365", "BFD": "Betfair Exchange", "BV": "BetVictor",
    "BW": "Bet&Win", "PP": "Pinnacle", "SKB": "Sportingbet", "BFE": "Betfair Sportsbook",
    "Max": "Market max", "Avg": "Market average",
}
BOOKS_1X2_CLOSE = {
    "B365C": "B365", "BFDC": "BFD", "BVC": "BV",
    "BWC": "BW", "PPC": "PP", "SKBC": "SKB", "BFEC": "BFE",
}

# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
STRIP_TOKENS = re.compile(
    r"\b(fc|cf|sc|afc|ac|as|ss|us|cd|ud|sv|fsv|vfb|vfl|tsg|bsc|calcio|club|de|"
    r"the|city|town|united|utd|athletic|atletico|real|sporting|club)\b", re.I)


def norm(name: str) -> str:
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode()
    s = s.lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = STRIP_TOKENS.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def fnum(v):
    try:
        f = float(str(v).strip())
        return f if f > 1.0 else None
    except (TypeError, ValueError):
        return None


def fint(v):
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def parse_dt(d: str, t: str | None):
    d = (d or "").strip()
    t = (t or "").strip()
    if not d:
        return None
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            base = datetime.strptime(d, fmt)
            break
        except ValueError:
            base = None
    if base is None:
        return None
    hh, mm = 15, 0
    m = re.match(r"^(\d{1,2}):(\d{2})", t)
    if m:
        hh, mm = int(m.group(1)), int(m.group(2))
    return base.replace(hour=hh, minute=mm, tzinfo=timezone.utc)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", norm(s)).strip("-")


def read_csv(name):
    p = os.path.join(RAW, name)
    if not os.path.exists(p):
        return None
    with open(p, "rb") as fh:
        raw = fh.read()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        return None
    return list(csv.DictReader(io.StringIO(text)))


# ----------------------------------------------------------------------------
# load results
# ----------------------------------------------------------------------------
matches = {}          # id -> dict
comps = {}            # code -> meta
team_names = {}       # norm -> display


def ensure_comp(code, name, country, continent, tier, kind, provider):
    if code not in comps:
        comps[code] = {
            "id": code, "name": name, "country": country, "continent": continent,
            "tier": tier, "kind": kind, "providers": [provider],
            "results": 0, "upcoming": 0, "teams": set(),
        }
    elif provider not in comps[code]["providers"]:
        comps[code]["providers"].append(provider)


def add_match(rec):
    mid = rec["id"]
    if mid in matches:
        # merge: prefer existing scores, fill odds
        cur = matches[mid]
        for k, v in rec.items():
            if cur.get(k) in (None, "", 0) and v not in (None, "", 0):
                cur[k] = v
        return cur
    matches[mid] = rec
    return rec


def ingest_main(div: str):
    rows = read_csv(f"main_{div}.csv")
    if not rows:
        return
    name, country, continent, tier, kind = MAIN_META[div]
    ensure_comp(div, name, country, continent, tier, kind, "football-data.co.uk")
    for r in rows:
        ko = parse_dt(r.get("Date"), r.get("Time"))
        h, a = (r.get("HomeTeam") or "").strip(), (r.get("AwayTeam") or "").strip()
        if not ko or not h or not a:
            continue
        hg, ag = fint(r.get("FTHG")), fint(r.get("FTAG"))
        finished = hg is not None and ag is not None
        mid = f"{div}|{ko:%Y%m%d}|{slug(h)}|{slug(a)}"
        rec = add_match({
            "id": mid, "c": div, "ko": ko.isoformat(), "h": h, "a": a,
            "hn": norm(h), "an": norm(a),
            "st": "FINISHED" if finished else "SCHEDULED",
            "hg": hg, "ag": ag,
            "hthg": fint(r.get("HTHG")), "htag": fint(r.get("HTAG")),
            "hx": fnum(r.get("HxG")), "ax": fnum(r.get("AxG")),
            "hs": fint(r.get("HS")), "as_": fint(r.get("AS")),
            "hc": fint(r.get("HC")), "ac": fint(r.get("AC")),
            "hy": fint(r.get("HY")), "ay": fint(r.get("AY")),
            "hr": fint(r.get("HR")), "ar": fint(r.get("AR")),
            "prov": "football-data.co.uk",
            "odds_open": extract_open_odds(r),
            "odds_close": extract_close_odds(r),
        })
        team_names[rec["hn"]] = h
        team_names[rec["an"]] = a
        comps[div]["teams"].update([rec["hn"], rec["an"]])
        comps[div]["results" if finished else "upcoming"] += 1


def extract_open_odds(r):
    o = {}
    for k, label in (("B365", "B365"), ("BFD", "BFD"), ("BV", "BV"), ("BW", "BW"),
                     ("PP", "PP"), ("SKB", "SKB"), ("BFE", "BFE")):
        h, d, a = fnum(r.get(f"{k}H")), fnum(r.get(f"{k}D")), fnum(r.get(f"{k}A"))
        if h and d and a:
            o[label] = {"H": h, "D": d, "A": a}
    mh = fnum(r.get("MaxH"))
    if mh:
        o["Max"] = {"H": mh, "D": fnum(r.get("MaxD")), "A": fnum(r.get("MaxA"))}
    ah = fnum(r.get("AvgH"))
    if ah:
        o["Avg"] = {"H": ah, "D": fnum(r.get("AvgD")), "A": fnum(r.get("AvgA"))}
    # over/under 2.5
    ou = {}
    for tag, label in (("B365", "B365"), ("BFE", "BFE")):
        ov, un = fnum(r.get(f"{tag}>2.5")), fnum(r.get(f"{tag}<2.5"))
        if ov and un:
            ou[label] = {"O": ov, "U": un}
    mv, mu = fnum(r.get("Max>2.5")), fnum(r.get("Max<2.5"))
    if mv and mu:
        ou["Max"] = {"O": mv, "U": mu}
    av, au = fnum(r.get("Avg>2.5")), fnum(r.get("Avg<2.5"))
    if av and au:
        ou["Avg"] = {"O": av, "U": au}
    if ou:
        o["OU25"] = ou
    line = r.get("AHh")
    try:
        line = float(line)
    except (TypeError, ValueError):
        line = None
    if line is not None:
        aho = {}
        hh, aa = fnum(r.get("B365AHH")), fnum(r.get("B365AHA"))
        if hh and aa:
            aho["B365"] = {"H": hh, "A": aa}
        mh2, ma2 = fnum(r.get("MaxAHH")), fnum(r.get("MaxAHA"))
        if mh2 and ma2:
            aho["Max"] = {"H": mh2, "A": ma2}
        av2, au2 = fnum(r.get("AvgAHH")), fnum(r.get("AvgAHA"))
        if av2 and au2:
            aho["Avg"] = {"H": av2, "A": au2}
        if aho:
            o["AH"] = {"line": line, "books": aho}
    return o or None


def extract_close_odds(r):
    o = {}
    for k in BOOKS_1X2_CLOSE:
        h, d, a = fnum(r.get(f"{k}H")), fnum(r.get(f"{k}D")), fnum(r.get(f"{k}A"))
        if h and d and a:
            o[BOOKS_1X2_CLOSE[k]] = {"H": h, "D": d, "A": a}
    return o or None


def ingest_extra(code: str):
    rows = read_csv(f"extra_{code}.csv")
    if not rows:
        return
    name, country, continent, tier, kind = EXTRA_META[code]
    ensure_comp(code, name, country, continent, tier, kind, "football-data.co.uk")
    for r in rows:
        season = (r.get("Season") or "").strip()
        if season and season.isdigit() and int(season) < 2025:
            continue
        ko = parse_dt(r.get("Date"), r.get("Time"))
        h, a = (r.get("Home") or "").strip(), (r.get("Away") or "").strip()
        if not ko or not h or not a:
            continue
        hg, ag = fint(r.get("HG")), fint(r.get("AG"))
        finished = hg is not None and ag is not None
        mid = f"{code}|{ko:%Y%m%d}|{slug(h)}|{slug(a)}"
        close = {}
        for tag, label in (("PSCH", "PP"), ("MaxCH", "Max"),
                           ("AvgCH", "Avg"), ("BFECH", "BFE"),
                           ("B365CH", "B365")):
            hh, dd, aa = fnum(r.get(tag)), fnum(r.get(tag.replace("H", "D", 1)) if False else r.get(tag[:-1] + "D")), fnum(r.get(tag[:-1] + "A"))
            if hh and dd and aa:
                close[label] = {"H": hh, "D": dd, "A": aa}
        rec = add_match({
            "id": mid, "c": code, "ko": ko.isoformat(), "h": h, "a": a,
            "hn": norm(h), "an": norm(a),
            "st": "FINISHED" if finished else "SCHEDULED",
            "hg": hg, "ag": ag, "hthg": None, "htag": None,
            "prov": "football-data.co.uk",
            "odds_close": close or None,
        })
        team_names[rec["hn"]] = h
        team_names[rec["an"]] = a
        comps[code]["teams"].update([rec["hn"], rec["an"]])
        comps[code]["results" if finished else "upcoming"] += 1


def ingest_fixtures_upcoming():
    rows = read_csv("fixtures_upcoming.csv")
    if not rows:
        return
    for r in rows:
        div = (r.get("Div") or "").strip()
        if div not in MAIN_META:
            continue
        ko = parse_dt(r.get("Date"), r.get("Time"))
        h, a = (r.get("HomeTeam") or "").strip(), (r.get("AwayTeam") or "").strip()
        if not ko or not h or not a:
            continue
        mid = f"{div}|{ko:%Y%m%d}|{slug(h)}|{slug(a)}"
        odds = extract_open_odds(r)
        cur = matches.get(mid)
        if cur:
            if odds and not cur.get("odds_open"):
                cur["odds_open"] = odds
            if not cur.get("odds_close"):
                cur["odds_close"] = extract_close_odds(r)
        else:
            rec = add_match({
                "id": mid, "c": div, "ko": ko.isoformat(), "h": h, "a": a,
                "hn": norm(h), "an": norm(a), "st": "SCHEDULED",
                "hg": None, "ag": None, "prov": "football-data.co.uk",
                "odds_open": odds, "odds_close": extract_close_odds(r),
            })
            team_names[rec["hn"]] = h
            team_names[rec["an"]] = a
            comps[div]["teams"].update([rec["hn"], rec["an"]])
            comps[div]["upcoming"] += 1


def ingest_fdf(fname: str):
    rows = read_csv(fname)
    if not rows:
        return
    comp_slug = fname[len("fdf_"):-len(".csv")]
    base = re.sub(r"-20\d\d$", "", comp_slug)
    name, country, continent, tier, kind = FDF_META.get(
        base, (base.replace("-", " ").title(), "—", "—", 0, "league"))
    code = "FDF-" + base
    ensure_comp(code, name, country, continent, tier, kind, "fixturedownload.com")
    for r in rows:
        h = (r.get("Home Team") or "").strip()
        a = (r.get("Away Team") or "").strip()
        raw_date = (r.get("Date") or "").strip()
        if not h or not a or not raw_date:
            continue
        dt = None
        for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y"):
            try:
                dt = datetime.strptime(raw_date, fmt)
                break
            except ValueError:
                continue
        if dt is None:
            continue
        ko = dt.replace(tzinfo=timezone.utc)
        res = (r.get("Result") or "").strip()
        hg = ag = None
        m = re.match(r"^(\d+)\s*-\s*(\d+)$", res)
        if m:
            hg, ag = int(m.group(1)), int(m.group(2))
        mid = f"{code}|{ko:%Y%m%d}|{slug(h)}|{slug(a)}"
        cur = matches.get(mid)
        if cur and cur.get("hg") is not None:
            comps[code]["teams"].update([cur["hn"], cur["an"]])
            comps[code]["results"] += 1
            continue
        rec = add_match({
            "id": mid, "c": code, "ko": ko.isoformat(), "h": h, "a": a,
            "hn": norm(h), "an": norm(a),
            "st": "FINISHED" if hg is not None else "SCHEDULED",
            "hg": hg, "ag": ag,
            "rd": (r.get("Round Number") or "").strip() or None,
            "vn": (r.get("Location") or "").strip() or None,
            "prov": "fixturedownload.com",
        })
        team_names[rec["hn"]] = h
        team_names[rec["an"]] = a
        comps[code]["teams"].update([rec["hn"], rec["an"]])
        comps[code]["results" if hg is not None else "upcoming"] += 1


# ----------------------------------------------------------------------------
# run ingestion
# ----------------------------------------------------------------------------
for div in MAIN_META:
    ingest_main(div)
for code in EXTRA_META:
    ingest_extra(code)
ingest_fixtures_upcoming()
for f in sorted(os.listdir(RAW)):
    if f.startswith("fdf_") and f.endswith(".csv"):
        ingest_fdf(f)

print(f"matches ingested: {len(matches)}  competitions: {len(comps)}")

# dedupe cross-provider duplicates (same teams same day, different comp codes)
# keep the record that has scores; prefer richer record.
key_map = defaultdict(list)
for mid, m in matches.items():
    key_map[(m["ko"][:10], m["hn"], m["an"])].append(mid)
dup_removed = 0
for key, ids in key_map.items():
    if len(ids) < 2:
        continue
    ids.sort(key=lambda i: (-(matches[i].get("hg") is not None),
                            -len(str(matches[i].get("odds_close") or "")),
                            i))
    keep = ids[0]
    for other in ids[1:]:
        o = matches[other]
        k = matches[keep]
        if k.get("hg") is None and o.get("hg") is not None:
            k["hg"], k["ag"] = o["hg"], o["ag"]
            k["st"] = "FINISHED"
        for fld in ("odds_close", "odds_open", "vn", "rd", "hx", "ax"):
            if not k.get(fld) and o.get(fld):
                k[fld] = o[fld]
        del matches[other]
        dup_removed += 1
print(f"duplicate fixtures merged: {dup_removed}")

# resolve canonical competition per team+date for merged records
finished = [m for m in matches.values() if m["st"] == "FINISHED" and m.get("hg") is not None]
scheduled = [m for m in matches.values() if m["st"] != "FINISHED"]

# ----------------------------------------------------------------------------
# team strength model (recency weighted attack / defence) + Dixon-Coles
# ----------------------------------------------------------------------------
CUTOFF = NOW - timedelta(days=540)
recent = [m for m in finished if datetime.fromisoformat(m["ko"]) >= CUTOFF]
ref_date = max((datetime.fromisoformat(m["ko"]) for m in recent), default=NOW)
league_goals = defaultdict(lambda: [0.0, 0])  # comp -> [goals, matches]

gf = defaultdict(float); ga = defaultdict(float); wsum = defaultdict(float)
home_gf = defaultdict(float); home_n = defaultdict(float)
away_gf = defaultdict(float); away_n = defaultdict(float)

for m in recent:
    days = max(0.0, (ref_date - datetime.fromisoformat(m["ko"])).days)
    w = math.exp(-days / 260.0)
    c = m["c"]
    league_goals[c][0] += m["hg"] + m["ag"]
    league_goals[c][1] += 1
    gf[m["hn"]] += m["hg"] * w; ga[m["hn"]] += m["ag"] * w; wsum[m["hn"]] += w
    gf[m["an"]] += m["ag"] * w; ga[m["an"]] += m["hg"] * w; wsum[m["an"]] += w
    if m["hg"] > m["ag"]:
        home_gf[m["c"]] += 1
    home_n[m["c"]] += 1
    away_gf[m["c"]] += (1 if m["ag"] > m["hg"] else 0)
    away_n[m["c"]] += 1

league_avg = {c: (g / max(1, n)) for c, (g, n) in league_goals.items()}
GLOBAL_AVG = (sum(g for g, _ in league_goals.values()) /
              max(1, sum(n for _, n in league_goals.values()))) or 2.6
HOME_ADV = 1.10


def strengths(team_norm, comp):
    lam = league_avg.get(comp, GLOBAL_AVG) or GLOBAL_AVG
    if wsum.get(team_norm, 0) < 3:
        return 1.0, 1.0, 0
    att = (gf[team_norm] / wsum[team_norm]) / (lam / 2)
    dfn = (ga[team_norm] / wsum[team_norm]) / (lam / 2)
    att = max(0.45, min(2.4, att))
    dfn = max(0.45, min(2.4, dfn))
    return att, dfn, int(wsum[team_norm])


def poisson_pmf(k, lam):
    return math.exp(-lam) * lam ** k / math.factorial(k)


def score_matrix(lh, la, rho=-0.045, maxg=9):
    mat = [[0.0] * (maxg + 1) for _ in range(maxg + 1)]
    for i in range(maxg + 1):
        for j in range(maxg + 1):
            p = poisson_pmf(i, lh) * poisson_pmf(j, la)
            if i <= 1 and j <= 1:
                if i == 0 and j == 0:
                    p *= 1 - lh * la * rho
                elif i == 0 and j == 1:
                    p *= 1 + lh * rho
                elif i == 1 and j == 0:
                    p *= 1 + la * rho
                else:
                    p *= 1 - rho
            mat[i][j] = max(0.0, p)
    total = sum(sum(row) for row in mat)
    return [[v / total for v in row] for row in mat]


def market_probs(mat):
    h = d = a = 0.0
    over = defaultdict(float); btts = 0.0
    cs = []
    margins = defaultdict(float)
    for i, row in enumerate(mat):
        for j, p in enumerate(row):
            if i > j: h += p
            elif i == j: d += p
            else: a += p
            for line in (0.5, 1.5, 2.5, 3.5, 4.5, 5.5):
                if i + j > line: over[line] += p
            if i > 0 and j > 0: btts += p
            margins[i - j] += p
            if p > 0.004:
                cs.append((f"{i}-{j}", p))
    cs.sort(key=lambda x: -x[1])
    return {
        "h": h, "d": d, "a": a,
        "over": {str(k): v for k, v in over.items()},
        "btts": btts, "cs": cs[:8],
        "margins": {str(k): v for k, v in margins.items()},
        "hg": [sum(mat[i][j] for j in range(len(mat))) for i in range(4)],
        "ag": [sum(mat[i][j] for i in range(len(mat))) for j in range(4)],
    }


def model_for(m):
    att_h, dfn_h, n_h = strengths(m["hn"], m["c"])
    att_a, dfn_a, n_a = strengths(m["an"], m["c"])
    lam = league_avg.get(m["c"], GLOBAL_AVG) or GLOBAL_AVG
    lh = max(0.18, min(4.6, (lam / 2) * att_h * dfn_a * HOME_ADV))
    la = max(0.18, min(4.6, (lam / 2) * att_a * dfn_h))
    mat = score_matrix(lh, la)
    probs = market_probs(mat)
    sample = min(n_h, n_a)
    if sample >= 14:
        conf = "HIGH"
    elif sample >= 7:
        conf = "MEDIUM"
    elif sample >= 3:
        conf = "LOW"
    else:
        conf = "INSUFFICIENT"
    return {
        "lh": round(lh, 2), "la": round(la, 2),
        "p": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in probs.items() if k not in ("cs", "margins", "hg", "ag")},
        "cs": [[s, round(p, 4)] for s, p in probs["cs"][:6]],
        "hg": [round(x, 4) for x in probs["hg"]],
        "ag": [round(x, 4) for x in probs["ag"]],
        "margins": {k: round(v, 4) for k, v in probs["margins"].items() if k in ("1", "2", "3", "-1", "-2", "-3")},
        "conf": conf, "sample": sample,
    }


# ----------------------------------------------------------------------------
# odds tables
# ----------------------------------------------------------------------------
def market_table(book_prices, line=None):
    """book_prices: {book: {sel: price}} -> normalised comparison rows."""
    sels = sorted({s for d in book_prices.values() for s in d})
    rows = []
    for sel in sels:
        prices = {b: d[sel] for b, d in book_prices.items() if d.get(sel)}
        if not prices:
            continue
        clean = {b: p for b, p in prices.items() if b not in ("Max", "Avg")}
        best_book = max(clean, key=clean.get) if clean else max(prices, key=prices.get)
        best = prices[best_book]
        avg = sum(clean.values()) / len(clean) if clean else best
        rows.append({
            "sel": sel,
            "prices": {b: round(p, 2) for b, p in prices.items() if b not in ("Max", "Avg")},
            "best": [best_book, round(best, 2)],
            "avg": round(avg, 2),
            "implied": round(1 / best, 4) if best else None,
        })
    if not rows:
        return None
    # overround from a single book set (use the widest clean book coverage)
    overround = None
    if len(rows) >= 2:
        books = set.intersection(*[set(r["prices"]) for r in rows]) if rows else set()
        if books:
            b = next(iter(books))
            inv = sum(1 / r["prices"][b] for r in rows if r["prices"].get(b))
            if inv:
                overround = round(inv, 4)
    return {"line": line, "selections": rows, "overround": overround}


def build_odds(m):
    out = []
    close = m.get("odds_close") or {}
    open_ = m.get("odds_open") or {}
    src = open_ if open_ else close
    b1x2 = {k: v for k, v in src.items() if isinstance(v, dict) and set(v) >= {"H", "D", "A"} and k not in ("OU25", "AH")}
    if b1x2:
        t = market_table(b1x2)
        if t:
            if close:
                for row in t["selections"]:
                    moved = []
                    for book, pd in close.items():
                        if set(pd) >= {"H", "D", "A"} and row["sel"] in pd and book in b1x2:
                            o = b1x2[book].get(row["sel"]); c = pd.get(row["sel"])
                            if o and c:
                                moved.append({"book": book, "open": round(o, 2), "close": round(c, 2),
                                              "delta": round(c - o, 2),
                                              "pct": round((c - o) / o * 100, 1)})
                    row["movement"] = moved
            out.append({"k": "1X2", "label": "Match result", "line": None, **{kk: t[kk] for kk in ("selections", "overround")}})
    ou = src.get("OU25")
    if ou:
        t = market_table(ou)
        if t:
            out.append({"k": "OU25", "label": "Total goals 2.5", "line": 2.5,
                        **{kk: t[kk] for kk in ("selections", "overround")}})
    ah = src.get("AH")
    if ah:
        t = market_table(ah["books"])
        if t:
            out.append({"k": "AH", "label": f"Asian handicap {ah['line']:+g}", "line": ah["line"],
                        **{kk: t[kk] for kk in ("selections", "overround")}})
    return out or None


# ----------------------------------------------------------------------------
# streaks (verified consecutive runs)
# ----------------------------------------------------------------------------
MARKETS = {
    "OVER_0_5": ("Over 0.5 goals", lambda m, side: m["hg"] + m["ag"] > 0),
    "OVER_1_5": ("Over 1.5 goals", lambda m, side: m["hg"] + m["ag"] > 1),
    "OVER_2_5": ("Over 2.5 goals", lambda m, side: m["hg"] + m["ag"] > 2),
    "UNDER_2_5": ("Under 2.5 goals", lambda m, side: m["hg"] + m["ag"] < 3),
    "UNDER_3_5": ("Under 3.5 goals", lambda m, side: m["hg"] + m["ag"] < 4),
    "UNDER_4_5": ("Under 4.5 goals", lambda m, side: m["hg"] + m["ag"] < 5),
    "BTTS_YES": ("Both teams scored", lambda m, side: m["hg"] > 0 and m["ag"] > 0),
    "BTTS_NO": ("Both teams not scoring", lambda m, side: m["hg"] == 0 or m["ag"] == 0),
    "HOME_WIN": ("Home win", lambda m, side: m["hg"] > m["ag"]),
    "AWAY_WIN": ("Away win", lambda m, side: m["ag"] > m["hg"]),
    "CLEAN_SHEET": ("Clean sheet", lambda m, side: (m["ag"] == 0 if side == "HOME" else m["hg"] == 0)),
    "UNBEATEN": ("Unbeaten", lambda m, side: (m["hg"] >= m["ag"] if side == "HOME" else m["ag"] >= m["hg"])),
    "WINLESS": ("Without a win", lambda m, side: (m["hg"] <= m["ag"] if side == "HOME" else m["ag"] <= m["hg"])),
}

by_team = defaultdict(list)
for m in finished:
    by_team[m["hn"]].append(m)
    by_team[m["an"]].append(m)

streaks = []
for team, games in by_team.items():
    games.sort(key=lambda m: m["ko"], reverse=True)
    if len(games) < 10:
        continue
    for side in ("ALL", "HOME", "AWAY"):
        if side == "ALL":
            sub = games
        else:
            sub = [m for m in games if (m["hn"] == team if side == "HOME" else m["an"] == team)]
        if len(sub) < 8:
            continue
        for code, (label, fn) in MARKETS.items():
            if code in ("HOME_WIN", "AWAY_WIN") and side == "ALL":
                continue
            run = 0
            evidence = []
            for m in sub:
                ok = fn(m, side if side != "ALL" else "HOME")
                if code in ("BTTS_YES", "BTTS_NO", "OVER_0_5", "OVER_1_5", "OVER_2_5", "UNDER_2_5", "UNDER_3_5", "UNDER_4_5"):
                    ok = fn(m, side)
                if not ok:
                    break
                run += 1
                if len(evidence) < 6:
                    evidence.append({
                        "d": m["ko"][:10], "c": m["c"],
                        "opp": m["an"] if m["hn"] == team else m["hn"],
                        "v": "H" if m["hn"] == team else "A",
                        "s": f"{m['hg']}-{m['ag']}",
                    })
            if run < 6:
                continue
            streaks.append({
                "t": team_names.get(team, team), "tn": team,
                "c": sub[0]["c"], "m": code, "ml": label, "v": side,
                "l": run, "n": len(sub),
                "start": sub[run - 1]["ko"][:10] if run - 1 < len(sub) else None,
                "last": sub[0]["ko"][:10],
                "e": evidence,
            })
streaks.sort(key=lambda s: (-s["l"], s["t"]))
print(f"streaks: {len(streaks)}")

# ----------------------------------------------------------------------------
# fixtures output + model + odds + value
# ----------------------------------------------------------------------------
upcoming = sorted([m for m in scheduled if datetime.fromisoformat(m["ko"]) >= NOW - timedelta(days=1)],
                  key=lambda m: m["ko"])
recent_finished = sorted(finished, key=lambda m: m["ko"], reverse=True)[:4000]

fixtures = []
odds_index = {}
value = []
soonest = []

streak_by_team = defaultdict(list)
for s in streaks:
    streak_by_team[s["tn"]].append(s)

for m in upcoming:
    mm = model_for(m)
    o = build_odds(m)
    status = m["st"]
    if status == "SCHEDULED":
        age_h = (NOW - datetime.fromisoformat(m["ko"])).total_seconds() / 3600
        if age_h > 3:
            status = "AWAITING"
        elif age_h > 0:
            status = "IN_PLAY_WINDOW"
    rec = {
        "id": m["id"], "c": m["c"], "cn": comps.get(m["c"], {}).get("name", m["c"]),
        "co": comps.get(m["c"], {}).get("country", "—"),
        "ct": comps.get(m["c"], {}).get("continent", "—"),
        "ko": m["ko"], "h": m["h"], "a": m["a"], "hn": m["hn"], "an": m["an"],
        "st": status, "hg": m.get("hg"), "ag": m.get("ag"),
        "rd": m.get("rd"), "vn": m.get("vn"), "prov": m.get("prov"),
        "mdl": {
            "p": mm["p"], "lh": mm["lh"], "la": mm["la"],
            "conf": mm["conf"], "sample": mm["sample"],
            "cs": mm["cs"][:3], "hg": mm["hg"][:3], "ag": mm["ag"][:3],
            "margins": mm["margins"],
        },
        "has_odds": bool(o),
        "tags": [{"m": s["m"], "ml": s["ml"], "v": s["v"], "l": s["l"], "t": s["t"]}
                 for s in streak_by_team.get(m["hn"], []) + streak_by_team.get(m["an"], [])
                 if s["l"] >= 8][:4],
    }
    fixtures.append(rec)
    if o:
        odds_index[m["id"]] = o
        # best genuine value
        for mk in o:
            if mk["k"] == "1X2":
                prob = {"H": mm["p"]["h"], "D": mm["p"]["d"], "A": mm["p"]["a"]}
            elif mk["k"] == "OU25":
                prob = {"O": mm["p"]["over"].get("2.5", 0), "U": 1 - mm["p"]["over"].get("2.5", 0)}
            else:
                continue
            for row in mk["selections"]:
                p = prob.get(row["sel"])
                if not p:
                    continue
                ev = p * row["best"][1] - 1
                if ev > 0.03:
                    value.append({
                        "id": m["id"], "ko": m["ko"], "c": m["c"], "cn": rec["cn"], "co": rec["co"],
                        "h": m["h"], "a": m["a"], "market": mk["k"], "label": mk["label"],
                        "sel": row["sel"], "odds": row["best"][1], "book": row["best"][0],
                        "p": round(p, 4), "ev": round(ev, 4),
                        "implied": row["implied"], "conf": mm["conf"],
                        "overround": mk["overround"],
                    })

value.sort(key=lambda v: -v["ev"])
value = value[:400]

# soonest: next 72h fixtures with strongest verified statistical backing
for m in fixtures:
    ko = datetime.fromisoformat(m["ko"])
    if ko > NOW + timedelta(days=4) or ko < NOW - timedelta(hours=2):
        continue
    tags = m["tags"]
    if not tags and not m["has_odds"]:
        continue
    best_tag = tags[0] if tags else None
    prob = max(m["mdl"]["p"]["h"], m["mdl"]["p"]["d"], m["mdl"]["p"]["a"])
    soonest.append({**m, "countdown": (ko - NOW).total_seconds() / 3600,
                    "top_prob": round(prob, 4)})
soonest.sort(key=lambda x: (x["countdown"]))
soonest = soonest[:120]

# ----------------------------------------------------------------------------
# team profiles
# ----------------------------------------------------------------------------
teams = {}
for m in finished:
    for norm_name, display, is_home in ((m["hn"], m["h"], True), (m["an"], m["a"], False)):
        t = teams.setdefault(norm_name, {
            "n": display, "c": m["c"], "p": 0, "w": 0, "d": 0, "l": 0,
            "gf": 0, "ga": 0, "form": [], "cs": 0, "btts": 0, "o25": 0,
            "hw": 0, "hd": 0, "hl": 0, "aw": 0, "ad": 0, "al": 0,
        })
        if norm_name == m["hn"]:
            t["form"] = t["form"]
    # filled below in a second pass

teams = {}
ordered = sorted(finished, key=lambda m: m["ko"])
form_tmp = defaultdict(list)
for m in ordered:
    for norm_name, display, is_home in ((m["hn"], m["h"], True), (m["an"], m["a"], False)):
        t = teams.setdefault(norm_name, {
            "n": display, "c": m["c"], "p": 0, "w": 0, "d": 0, "l": 0,
            "gf": 0, "ga": 0, "cs": 0, "btts": 0, "o25": 0,
            "hw": 0, "hd": 0, "hl": 0, "aw": 0, "ad": 0, "al": 0,
            "form": [], "scored": 0, "conceded": 0,
        })
        hg, ag = m["hg"], m["ag"]
        mgf, mga = (hg, ag) if is_home else (ag, hg)
        t["p"] += 1; t["gf"] += mgf; t["ga"] += mga
        if mgf > mga:
            t["w"] += 1; res = "W"
            t["hw" if is_home else "aw"] += 1
        elif mgf == mga:
            t["d"] += 1; res = "D"
            t["hd" if is_home else "ad"] += 1
        else:
            t["l"] += 1; res = "L"
            t["hl" if is_home else "al"] += 1
        if mga == 0: t["cs"] += 1
        if mgf > 0 and mga > 0: t["btts"] += 1
        if hg + ag > 2: t["o25"] += 1
        if mgf > 0: t["scored"] += 1
        form_tmp[norm_name].append((m["ko"], res))

for k, t in teams.items():
    t["form"] = [r for _, r in form_tmp[k]][-10:]
    t["ppg"] = round((t["w"] * 3 + t["d"]) / max(1, t["p"]), 2)
    t["gd"] = t["gf"] - t["ga"]

# ----------------------------------------------------------------------------
# write documents
# ----------------------------------------------------------------------------
def write(name, obj):
    p = os.path.join(OUT, name)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, separators=(",", ":"), ensure_ascii=False)
    return os.path.getsize(p)


comp_list = []
for code, c in sorted(comps.items(), key=lambda kv: (kv[1]["continent"], kv[1]["country"], kv[1]["name"])):
    if c["results"] + c["upcoming"] == 0:
        continue
    comp_list.append({
        "id": code, "name": c["name"], "country": c["country"],
        "continent": c["continent"], "tier": c["tier"], "kind": c["kind"],
        "providers": c["providers"], "results": c["results"],
        "upcoming": c["upcoming"], "teams": len(c["teams"]),
    })

results_out = [{
    "id": m["id"], "c": m["c"], "ko": m["ko"], "h": m["h"], "a": m["a"],
    "hn": m["hn"], "an": m["an"], "hg": m["hg"], "ag": m["ag"],
    "hthg": m.get("hthg"), "htag": m.get("htag"),
    "hx": m.get("hx"), "ax": m.get("ax"),
    "hs": m.get("hs"), "as": m.get("as_"),
    "hc": m.get("hc"), "ac": m.get("ac"),
    "hy": m.get("hy"), "ay": m.get("ay"), "hr": m.get("hr"), "ar": m.get("ar"),
    "cl": (m.get("odds_close") or {}),
} for m in sorted(finished, key=lambda x: x["ko"], reverse=True) if
    datetime.fromisoformat(m["ko"]) >= NOW - timedelta(days=730)]

# ---- odds history book: priced matches from the last 60 days -------------
since = NOW - timedelta(days=60)
hist = [m for m in finished if datetime.fromisoformat(m["ko"]) >= since]
book = {}
edge_scan = []
for m in hist:
    o = build_odds(m)
    if not o:
        continue
    book[m["id"]] = {
        "ko": m["ko"], "c": m["c"], "cn": comps.get(m["c"], {}).get("name", m["c"]),
        "co": comps.get(m["c"], {}).get("country", "—"),
        "h": m["h"], "a": m["a"], "hg": m["hg"], "ag": m["ag"], "mk": o,
    }
    mm = model_for(m)
    probs = {"1X2": {"H": mm["p"]["h"], "D": mm["p"]["d"], "A": mm["p"]["a"]},
             "OU25": {"O": mm["p"]["over"].get("2.5", 0), "U": 1 - mm["p"]["over"].get("2.5", 0)}}
    for mk in o:
        if mk["k"] not in probs:
            continue
        for row in mk["selections"]:
            p = probs[mk["k"]].get(row["sel"])
            if not p:
                continue
            ev = p * row["best"][1] - 1
            if 0.02 < ev <= 0.35 and p >= 0.08 and mm["sample"] >= 10:
                won = None
                if mk["k"] == "1X2":
                    won = (m["hg"] > m["ag"]) if row["sel"] == "H" else ((m["hg"] == m["ag"]) if row["sel"] == "D" else (m["ag"] > m["hg"]))
                elif mk["k"] == "OU25":
                    won = (m["hg"] + m["ag"] > 2.5) if row["sel"] == "O" else (m["hg"] + m["ag"] < 2.5)
                edge_scan.append({
                    "id": m["id"], "ko": m["ko"], "c": m["c"], "cn": book[m["id"]]["cn"],
                    "co": book[m["id"]]["co"], "h": m["h"], "a": m["a"],
                    "market": mk["k"], "label": mk["label"], "sel": row["sel"],
                    "odds": row["best"][1], "book": row["best"][0],
                    "p": round(p, 4), "ev": round(ev, 4), "implied": row["implied"],
                    "conf": mm["conf"], "won": won,
                    "score": f"{m['hg']}-{m['ag']}",
                })
edge_scan.sort(key=lambda v: -v["ev"])

# ---- honest calibration over ALL priced selections in the window ----
cal_n = cal_wins = 0
cal_stake = cal_ret = 0.0
brier_model = 0.0
brier_market = 0.0
priced_all = 0
for m in hist:
    o = build_odds(m)
    if not o:
        continue
    mm = model_for(m)
    probs = {"1X2": {"H": mm["p"]["h"], "D": mm["p"]["d"], "A": mm["p"]["a"]},
             "OU25": {"O": mm["p"]["over"].get("2.5", 0), "U": 1 - mm["p"]["over"].get("2.5", 0)}}
    actual = {"1X2": {"H": 1.0 if m["hg"] > m["ag"] else 0.0,
                      "D": 1.0 if m["hg"] == m["ag"] else 0.0,
                      "A": 1.0 if m["ag"] > m["hg"] else 0.0},
              "OU25": {"O": 1.0 if m["hg"] + m["ag"] > 2.5 else 0.0,
                       "U": 1.0 if m["hg"] + m["ag"] < 2.5 else 0.0}}
    for mk in o:
        if mk["k"] not in probs:
            continue
        market_implied = {}
        for row in mk["selections"]:
            if row["implied"]:
                market_implied[row["sel"]] = 1.0 / row["best"][1]
        for row in mk["selections"]:
            p = probs[mk["k"]].get(row["sel"])
            if not p:
                continue
            won = actual[mk["k"]][row["sel"]] > 0
            cal_n += 1
            cal_wins += 1 if won else 0
            cal_stake += 1
            cal_ret += row["best"][1] if won else 0
            brier_model += (p - (1.0 if won else 0.0)) ** 2
            priced_all += 1
        for sel, mi in market_implied.items():
            brier_market += (mi - actual[mk["k"]][sel]) ** 2

calibration = {
    "window_days": 60,
    "selections": cal_n,
    "matches": len(book),
    "wins": cal_wins,
    "hit_rate": round(cal_wins / max(1, cal_n), 4),
    "stake": cal_stake,
    "return": round(cal_ret, 2),
    "roi": round((cal_ret - cal_stake) / max(1.0, cal_stake), 4),
    "brier_model": round(brier_model / max(1, priced_all), 4),
    "brier_market": round(brier_market / max(1, priced_all), 4),
    "edge_sample": len(edge_scan),
    "note": ("Every priced selection in the window, settled at the best available price — no filtering. "
             "The edge table above is an in-sample subset: it is where the model disagreed with the closing "
             "line, and disagreement is not proof of value."),
}

sizes = {}
sizes["competitions.json"] = write("competitions.json", comp_list)
sizes["fixtures.json"] = write("fixtures.json", fixtures)
sizes["odds.json"] = write("odds.json", odds_index)
sizes["results.json"] = write("results.json", results_out)
sizes["teams.json"] = write("teams.json", teams)
sizes["streaks.json"] = write("streaks.json", streaks[:6000])
sizes["value.json"] = write("value.json", value)
sizes["soonest.json"] = write("soonest.json", soonest)
sizes["oddsbook.json"] = write("oddsbook.json", book)
sizes["edgescan.json"] = write("edgescan.json", edge_scan[:800])
sizes["calibration.json"] = write("calibration.json", calibration)

with open(os.path.join(RAW, "_manifest.json")) as fh:
    manifest = json.load(fh)

provider_status = [
    {"name": "football-data.co.uk", "role": "Historical results + opening/closing bookmaker prices",
     "licence": "Free, attribution requested", "status": "CONNECTED",
     "key_required": False, "covers": "22 European divisions + 16 leagues in the Americas, Africa & Asia"},
    {"name": "fixturedownload.com", "role": "Season fixture calendars & results",
     "licence": "Free public CSV feed", "status": "CONNECTED",
     "key_required": False, "covers": "25 global competitions incl. UEFA, MLS, NWSL, A-League, World Cup"},
    {"name": "API-Football (api-sports.io)", "role": "Worldwide fixtures, live scores, 1000+ competitions, full market odds",
     "licence": "Free plan: 100 requests/day", "status": "NOT CONFIGURED",
     "key_required": True, "env": "APIFOOTBALL_KEY",
     "covers": "Enables Africa/Asia/Oceania domestic leagues, live in-play centre and non-1X2 markets"},
    {"name": "The Odds API", "role": "Multi-bookmaker prices for BTTS, handicaps, totals, player props",
     "licence": "Free plan: 500 credits/month", "status": "NOT CONFIGURED",
     "key_required": True, "env": "ODDS_API_KEY",
     "covers": "Fills market categories the free result archives do not price"},
    {"name": "football-data.org", "role": "Competitions, standings, lineups",
     "licence": "Free plan: 10 requests/minute, 12 competitions", "status": "NOT CONFIGURED",
     "key_required": True, "env": "FOOTBALLDATA_ORG_KEY",
     "covers": "Standings + squads for the top-12 competitions"},
]

market_registry = [
    {"k": "1X2", "label": "Match result (1X2 / 1X / X2 / 12 / DNB)", "available": True,
     "source": "football-data.co.uk closing & opening prices", "books": ["Bet365", "Betfair Exchange", "BetVictor", "Bet&Win", "Pinnacle", "Sportingbet", "Betfair Sportsbook"]},
    {"k": "OU25", "label": "Total goals 2.5", "available": True,
     "source": "football-data.co.uk", "books": ["Bet365", "Betfair Sportsbook"]},
    {"k": "AH", "label": "Asian handicap (main line)", "available": True,
     "source": "football-data.co.uk", "books": ["Bet365"]},
    {"k": "BTTS", "label": "Both teams to score", "available": False, "requires": "The Odds API / API-Football key"},
    {"k": "CS", "label": "Correct score", "available": False, "requires": "The Odds API key"},
    {"k": "HT", "label": "Half-time markets", "available": False, "requires": "The Odds API key"},
    {"k": "CORNERS", "label": "Corners", "available": False, "requires": "Paid odds feed"},
    {"k": "CARDS", "label": "Cards", "available": False, "requires": "Paid odds feed"},
    {"k": "PLAYER", "label": "Player props (shots, goals, cards)", "available": False, "requires": "Paid odds feed"},
]

meta = {
    "app": "Omega Global Football Intelligence 4.1",
    "generatedAt": NOW.isoformat(timespec="seconds"),
    "displayTimezone": TZ_DISPLAY,
    "refDate": ref_date.isoformat(timespec="seconds"),
    "counts": {
        "matches": len(matches), "finished": len(finished), "fixtures": len(fixtures),
        "streaks": len(streaks), "competitions": len(comp_list), "teams": len(teams),
        "withOdds": sum(1 for f in fixtures if f["has_odds"]),
        "value": len(value),
        "pricedHistory": len(book),
        "edgeScan": len(edge_scan),
    },
    "coverage": {
        "continents": sorted({c["continent"] for c in comp_list}),
        "countries": len({c["country"] for c in comp_list}),
        "bookmakers": sorted({b for od in odds_index.values() for mk in od for r in mk["selections"] for b in r["prices"]}),
        "marketFamilies": 3,
    },
    "providers": provider_status,
    "markets": market_registry,
    "feeds": {"total": manifest.get("total"), "ok": manifest.get("ok"),
              "failed": manifest.get("failed", [])},
    "files": sizes,
}
sizes["meta.json"] = write("meta.json", meta)

print("\n--- documents ---")
for k, v in sizes.items():
    print(f"{k:22} {v/1024:>9.1f} KB")
print(f"\nfixtures {len(fixtures)} | results {len(results_out)} | streaks {len(streaks)} | "
      f"odds {len(odds_index)} | value {len(value)} | comps {len(comp_list)} | teams {len(teams)}")
