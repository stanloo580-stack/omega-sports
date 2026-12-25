#!/usr/bin/env python3
"""Ω Global Football Intelligence 4.1 — source fetcher.

Pulls every feed we can legitimately obtain at zero cost and drops the raw
payloads into pipeline/raw/ together with a provenance manifest.

Providers
  1. football-data.co.uk   results + opening/closing bookmaker prices (22 divisions,
                           plus 16 non-European leagues)  — free, attribution requested.
  2. football-data.co.uk/fixtures.csv   upcoming fixtures for the same divisions,
                           again with real pre-match prices.
  3. fixturedownload.com   full fixture calendars / results for 25 global
                           competitions (UCL, UEL, MLS, NWSL, A-League, WSL, WC ...).

Nothing here invents data. If a feed fails it is recorded as FAILED in the
manifest and the build step degrades gracefully.
"""
from __future__ import annotations

import csv
import io
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

RAW = os.path.join(os.path.dirname(__file__), "raw")
os.makedirs(RAW, exist_ok=True)

UA = "OmegaFootballIntelligence/4.1 (+research terminal; contact: operator)"

MAIN_DIVISIONS = [
    "E0", "E1", "E2", "E3", "EC",
    "SC0", "SC1", "SC2", "SC3",
    "D1", "D2", "I1", "I2", "SP1", "SP2", "F1", "F2",
    "N1", "B1", "P1", "T1", "G1",
]

EXTRA_LEAGUES = [
    "ARG", "AUT", "BRA", "CHN", "DNK", "FIN", "IRL", "JPN",
    "MEX", "NOR", "POL", "ROU", "RUS", "SWE", "SWZ", "USA",
]

FIXTUREDOWNLOAD = [
    "epl-2026", "championship-2026", "efl-league-one-2026", "efl-league-two-2026",
    "la-liga-2026", "serie-a-2026", "bundesliga-2026", "ligue-1-2026", "ligue-2-2026",
    "eredivisie-2026", "primeira-liga-2026", "super-lig-2026", "scottish-premiership-2026",
    "champions-league-2026", "europa-league-2026", "conference-league-2026",
    "mls-2026", "nwsl-2026", "wsl-2026",
    "aleague-men-2026", "aleague-women-2026", "australia-cup-2026",
    "fifa-world-cup-2026", "nations-league-2026", "afc-asian-cup-2027",
]

SEASON = "2627"


def get(url: str, retries: int = 3) -> bytes | None:
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=45) as r:
                return r.read()
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError):
            time.sleep(1.5 * (attempt + 1))
    return None


def save(name: str, data: bytes | None) -> dict:
    if data is None:
        return {"file": name, "status": "FAILED", "bytes": 0}
    with open(os.path.join(RAW, name), "wb") as fh:
        fh.write(data)
    return {"file": name, "status": "OK", "bytes": len(data)}


def main() -> None:
    jobs: list[tuple[str, str]] = []
    for div in MAIN_DIVISIONS:
        jobs.append((f"main_{div}.csv",
                     f"https://www.football-data.co.uk/mmz4281/{SEASON}/{div}.csv"))
    for lg in EXTRA_LEAGUES:
        jobs.append((f"extra_{lg}.csv", f"https://www.football-data.co.uk/new/{lg}.csv"))
    jobs.append(("fixtures_upcoming.csv", "https://www.football-data.co.uk/fixtures.csv"))
    for comp in FIXTUREDOWNLOAD:
        jobs.append((f"fdf_{comp}.csv",
                     f"https://fixturedownload.com/download/{comp}-UTC.csv"))

    results = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [(name, url, pool.submit(get, url)) for name, url in jobs]
        for name, url, fut in futures:
            payload = fut.result()
            rec = save(name, payload)
            rec["url"] = url
            rec["fetched_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            results.append(rec)
            print(f"{rec['status']:6} {name:34} {rec['bytes']:>9,}")

    ok = sum(1 for r in results if r["status"] == "OK")
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "season": SEASON,
        "total": len(results),
        "ok": ok,
        "failed": [r["file"] for r in results if r["status"] != "OK"],
        "files": results,
    }
    with open(os.path.join(RAW, "_manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1)
    print(f"\nmanifest: {ok}/{len(results)} feeds ok")


if __name__ == "__main__":
    main()
