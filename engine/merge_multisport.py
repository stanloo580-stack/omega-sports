import json, datetime

base = "public/data"
fixtures = json.load(open(f"{base}/fixtures.json"))
ms = json.load(open(f"{base}/multisport.json"))
items = ms.get("items", []) if isinstance(ms, dict) else ms

def norm(it):
    return {
        "id": it.get("id") or f"{it.get('sport','')}:{it.get('home_name','')}:{it.get('away_name','')}:{it.get('kickoff_utc','')}",
        "c": it.get("competition_id") or "",
        "cn": it.get("competition_name") or str(it.get("sport","")).title(),
        "co": it.get("country") or "",
        "ct": "", "ko": it.get("kickoff_utc") or "",
        "h": "", "a": "",
        "hn": it.get("home_name") or "",
        "an": it.get("away_name") or "",
        "st": it.get("status") or "SCHEDULED",
        "hg": it.get("home_score"), "ag": it.get("away_score"),
        "rd": "", "vn": "", "sp": it.get("sport") or "", "prov": "omega-db",
    }

existing = {f.get("id") for f in fixtures}
for it in items:
    if it.get("sport") == "football": continue
    nf = norm(it)
    if nf["ko"] and nf["id"] not in existing:
        fixtures.append(nf); existing.add(nf["id"])

json.dump(fixtures, open(f"{base}/fixtures.json","w"), separators=(",",":"))

soonest = json.load(open(f"{base}/soonest.json"))
sids = {f.get("id") for f in soonest}
for it in items:
    if it.get("sport") == "football": continue
    if str(it.get("status","")).upper() != "SCHEDULED": continue
    nf = norm(it)
    if nf["ko"] and nf["id"] not in sids:
        soonest.append(nf); sids.add(nf["id"])
soonest.sort(key=lambda x: str(x.get("ko") or ""))
json.dump(soonest, open(f"{base}/soonest.json","w"), separators=(",",":"))

meta = json.load(open(f"{base}/meta.json"))
meta.setdefault("counts", {})["fixtures"] = len(fixtures)
meta["generatedAt"] = datetime.datetime.utcnow().isoformat() + "Z"
json.dump(meta, open(f"{base}/meta.json","w"), separators=(",",":"))
print("Merged multisport. Total fixtures:", len(fixtures))
