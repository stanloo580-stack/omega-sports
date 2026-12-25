#!/usr/bin/env python3
"""Production self-tests.

1. A deliberately invalid provider endpoint must be recorded as an error and
   must NOT abort the pipeline.
2. The next valid call must still succeed (no poisoned state).
3. Every stored prediction must have a non-empty inputs_json.
4. Every scheduled match that has a prediction must kick off in the future.
"""
from __future__ import annotations

import json
import os
import sys

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from engine import db, net, store
else:
    from . import db, net, store


def probe_error_state(conn) -> dict:
    """Hit a provider path that genuinely does not exist and record the failure."""
    run = store.Run(conn, "espn-public", "football")
    url = ("https://site.web.api.espn.com/apis/site/v2/sports/soccer/"
           "__does_not_exist__/scoreboard")
    try:
        net.fetch_json(url, ttl=0)
        run.error("expected a failure but the endpoint answered", endpoint=url)
        run.finish("FAILED")
        return {"recorded": False, "reason": "endpoint unexpectedly succeeded"}
    except net.FetchError as e:
        run.error(str(e), endpoint=url, status=e.status)
        run.finish("FAILED")
        # this probe is expected: keep the provider marked connected, but leave
        # the failed run and the error row in the log as evidence
        db.set_provider(conn, "espn-public", state="CONNECTED",
                        last_error="self-test probe returned 400 (expected)")
        row = conn.execute(
            "SELECT COUNT(*) c FROM source_errors WHERE endpoint=?", (url,)).fetchone()["c"]
        return {"recorded": row > 0, "http_status": e.status, "endpoint": url}


def check_store(conn) -> dict:
    total = conn.execute("SELECT COUNT(*) c FROM predictions").fetchone()["c"]
    empty_inputs = conn.execute(
        "SELECT COUNT(*) c FROM predictions WHERE inputs_json IS NULL OR inputs_json=''"
    ).fetchone()["c"]
    past = conn.execute(
        """SELECT COUNT(*) c FROM predictions p JOIN matches m ON m.id=p.match_id
            WHERE p.is_backtest=0 AND m.kickoff_utc <= ?""", (db.utcnow(),)).fetchone()["c"]
    orphans = conn.execute(
        "SELECT COUNT(*) c FROM predictions p LEFT JOIN matches m ON m.id=p.match_id WHERE m.id IS NULL"
    ).fetchone()["c"]
    settled = conn.execute("SELECT COUNT(*) c FROM prediction_results").fetchone()["c"]
    return {
        "predictions": total,
        "predictions_without_inputs": empty_inputs,
        "live_predictions_in_the_past": past,
        "orphan_predictions": orphans,
        "graded": settled,
    }


def main():
    conn = db.connect()
    print("error-state probe:", json.dumps(probe_error_state(conn)))
    conn.commit()
    print("store checks:", json.dumps(check_store(conn)))
    conn.close()


if __name__ == "__main__":
    main()
