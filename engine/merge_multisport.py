import json
import datetime
import sqlite3

base = "public/data"

with open(f"{base}/fixtures.json") as f:
    fixtures = json.load(f)

with open(f"{base}/multisport.json") as f:
    ms = json.load(f)

items = ms.get("items", []) if isinstance(ms, dict) else ms


def norm(it):
    ph = it.get("p_home")
    pd = it.get("p_draw")
    pa = it.get("p_away")

    ph = float(ph) if ph is not None else 0.33
    if pd is not None:
        pd = float(pd)
    else:
        pd = 0.0 if it.get("sport") == "basketball" else 0.25
    pa = float(pa) if pa is not None else 0.33

    return {
        "id": it.get("id") or f"{it.get('sport','')}:{it.get('home_name','')}:{it.get('away_name','')}:{it.get('kickoff_utc','')}",
        "c": it.get("competition_id") or "",
        "cn": it.get("competition_name") or str(it.get("sport", "")).title(),
        "co": it.get("country") or "",
        "ct": "",
        "ko": it.get("kickoff_utc") or "",
        "h": it.get("home_name") or "",
        "a": it.get("away_name") or "",
        "hn": it.get("home_name") or "",
        "an": it.get("away_name") or "",
        "st": it.get("status") or "SCHEDULED",
        "hg": it.get("home_score"),
        "ag": it.get("away_score"),
        "rd": "",
        "vn": "",
        "sp": it.get("sport") or "",
        "prov": "omega-db",
        "mdl": {
            "p": {"h": ph, "d": pd, "a": pa, "over": {}},
            "over": {},
            "btts": None,
            "cs": [],
            "margins": {},
            "has_odds": False,
            "tags": [],
            "lh": None,
            "la": None,
            "conf": it.get("confidence") or "LOW",
            "sample": 0,
        },
        "conf": it.get("confidence") or "LOW",
        "sample": 0,
        "cs": [],
        "margins": {},
        "has_odds": False,
        "tags": [],
    }


# 1) Keep football fixtures, drop any previous omega-db multisport entries
football = [
    f for f in fixtures
    if f.get("sp") not in ("basketball", "icehockey") and f.get("prov") != "omega-db"
]

existing = {f.get("id") for f in football}

for it in items:
    if it.get("sport") == "football":
        continue
    nf = norm(it)
    if nf["ko"] and nf["id"] not in existing:
        football.append(nf)
        existing.add(nf["id"])

with open(f"{base}/fixtures.json", "w") as f:
    json.dump(football, f, separators=(",", ":"))


# 2) Rebuild soonest.json
try:
    with open(f"{base}/soonest.json") as f:
        soonest_raw = json.load(f)
    soonest = [
        f for f in soonest_raw
        if f.get("sp") not in ("basketball", "icehockey") and f.get("prov") != "omega-db"
    ]
except Exception:
    soonest = [f for f in football if str(f.get("st", "")).upper() == "SCHEDULED"][:300]

sids = {f.get("id") for f in soonest}

for it in items:
    if it.get("sport") == "football":
        continue
    if str(it.get("status", "")).upper() != "SCHEDULED":
        continue
    nf = norm(it)
    if nf["ko"] and nf["id"] not in sids:
        soonest.append(nf)
        sids.add(nf["id"])

soonest.sort(key=lambda x: str(x.get("ko") or ""))

with open(f"{base}/soonest.json", "w") as f:
    json.dump(soonest[:500], f, separators=(",", ":"))


# 3) Update meta.json and sync provider_status from omega.db
with open(f"{base}/meta.json") as f:
    meta = json.load(f)

meta.setdefault("counts", {})["fixtures"] = len(football)

try:
    con = sqlite3.connect("data/omega.db")
    rows = con.execute(
        "SELECT provider, sport, state, key_present, last_success, last_error, notes FROM provider_status"
    ).fetchall()
    con.close()

    provs = []
    for r in rows:
        provs.append({
            "name": r[0],
            "sport": r[1],
            "status": r[2] or ("CONNECTED" if r[3] else "NOT CONFIGURED"),
            "key_required": bool(r[3]),
            "last_success": r[4],
            "last_error": r[5],
            "notes": r[6] or "",
        })
    if provs:
        meta["providers"] = provs
except Exception as e:
    print("provider sync warning:", e)

meta["generatedAt"] = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")

with open(f"{base}/meta.json", "w") as f:
    json.dump(meta, f, separators=(",", ":"))

print("Merged multisport. Total fixtures:", len(football), "| soonest:", len(soonest))
