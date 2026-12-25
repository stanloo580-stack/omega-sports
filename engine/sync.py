#!/usr/bin/env python3
"""MSI 3.0 sync orchestrator.

    providers → validation → normalisation → SQLite → model → predictions → settle → documents

Run once (`python3 -m engine.sync`) or loop (`--loop 1800`).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from engine import db, net, providers, providers_keyed, store
    from engine import predict as predict_mod
    from engine.registry import ESPN_SOCCER, ESPN_SPORTS
else:
    from . import db, net, providers, providers_keyed, store
    from . import predict as predict_mod
    from .registry import ESPN_SOCCER, ESPN_SPORTS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def _d(delta: int) -> str:
    return (datetime.now(timezone.utc).date() + timedelta(days=delta)).strftime("%Y%m%d")


def refresh_raw_football(conn) -> dict:
    """Re-download football-data.co.uk + fixturedownload feeds."""
    script = os.path.join(ROOT, "pipeline", "fetch_sources.py")
    run = store.Run(conn, "football-data.co.uk", "football")
    if not os.path.exists(script):
        run.error("pipeline/fetch_sources.py missing")
        run.finish("FAILED")
        return {"status": "FAILED"}
    try:
        p = subprocess.run([sys.executable, script], capture_output=True, text=True, timeout=900)
        if p.returncode != 0:
            run.error(f"fetch_sources exit {p.returncode}: {p.stderr[-300:]}")
            run.finish("FAILED")
            return {"status": "FAILED"}
        run.finish("OK")
        return {"status": "OK"}
    except Exception as e:
        run.error(str(e))
        run.finish("FAILED")
        return {"status": "FAILED"}


def sync_espn_football(conn, days_ahead: int = 7) -> dict:
    total = 0
    for league, (name, country, continent) in ESPN_SOCCER.items():
        for delta in range(0, days_ahead + 1):
            res = providers.fetch_espn_scores(
                conn, "football", league, _d(delta),
                country=country, continent=continent, comp_name=name)
            total += res.get("written", 0)
    return {"written": total}


def sync_espn_other(conn, history_days: int = 45, days_ahead: int = 7) -> dict:
    total = 0
    for sport, (league, name, country, continent) in ESPN_SPORTS.items():
        for delta in range(-history_days, days_ahead + 1):
            res = providers.fetch_espn_scores(
                conn, sport, league, _d(delta),
                country=country, continent=continent, comp_name=name)
            total += res.get("written", 0)
    return {"written": total}


def run_once(args) -> dict:
    conn = db.connect()
    started = db.utcnow()
    summary = {"started": started, "steps": {}}

    # 1. football raw feeds (historical results + prices + calendars)
    if not args.skip_raw:
        summary["steps"]["football_raw"] = refresh_raw_football(conn)
    summary["steps"]["football_csv"] = providers.import_football_csv(conn)
    summary["steps"]["fixturedownload"] = providers.import_fixturedownload(conn)

    # 2. ESPN: football fixtures + live prices
    if not args.skip_espn:
        summary["steps"]["espn_football"] = sync_espn_football(conn, args.days_ahead)
        summary["steps"]["espn_other"] = sync_espn_other(conn, args.history_days, args.days_ahead)

    # 3. NHL official API (schedule + results)
    if not args.skip_nhl:
        summary["steps"]["nhl"] = providers.fetch_nhl(conn, days_back=min(args.history_days, 30),
                                                      days_ahead=args.days_ahead)

    # 4. keyed providers (complete adapters; KEY_MISSING when no credential)
    summary["steps"]["football_data_org"] = providers_keyed.sync_football_data_org(conn)
    summary["steps"]["api_football"] = providers_keyed.sync_api_football(conn)
    summary["steps"]["the_odds_api"] = providers_keyed.sync_the_odds_api(conn)

    # 5. predictions + settlement
    summary["steps"]["predictions"] = predict_mod.predict_upcoming(conn)
    summary["steps"]["settled"] = predict_mod.settle(conn)
    summary["steps"]["calibration"] = predict_mod.calibration(conn)

    conn.execute("INSERT OR REPLACE INTO meta_kv(k, v) VALUES ('last_sync', ?)", (db.utcnow(),))
    conn.commit()
    conn.close()
    summary["finished"] = db.utcnow()
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days-ahead", type=int, default=7)
    ap.add_argument("--history-days", type=int, default=45)
    ap.add_argument("--skip-raw", action="store_true")
    ap.add_argument("--skip-espn", action="store_true")
    ap.add_argument("--skip-nhl", action="store_true")
    ap.add_argument("--loop", type=int, default=0, help="repeat every N seconds")
    ap.add_argument("--export", action="store_true", default=True)
    args = ap.parse_args()

    while True:
        t0 = time.time()
        summary = run_once(args)
        if args.export:
            try:
                from . import export
                summary["export"] = export.export_all()
            except Exception as e:
                summary["export"] = {"error": str(e)}
        print(json.dumps(summary, indent=1, default=str)[:4000])
        print(f"sync finished in {time.time() - t0:.1f}s")
        if not args.loop:
            break
        time.sleep(args.loop)


if __name__ == "__main__":
    main()
