#!/usr/bin/env python3
"""As-of backtest: fit only on matches before the cutoff, predict matches that
kicked off after it, then grade them with the same settle() used in production.

This is how the settlement path gets exercised on real data before any live
fixture has finished.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from engine import db
    from engine import predict as predict_mod
    from engine.models import model_for_sport
else:
    from . import db
    from . import predict as predict_mod
    from .models import model_for_sport


def run_backtest(conn, days: int = 45, step_days: int = 7) -> dict:
    now = datetime.now(timezone.utc)
    written = 0
    cutoffs = []
    c = now - timedelta(days=days)
    while c < now:
        cutoffs.append(c)
        c += timedelta(days=step_days)

    for sport in ("football", "basketball", "icehockey"):
        for cutoff in cutoffs:
            cutoff_iso = cutoff.isoformat()
            end_iso = (cutoff + timedelta(days=step_days)).isoformat()
            model = model_for_sport(conn, sport, before=cutoff_iso)

            rows = conn.execute(
                """SELECT id, sport, competition_id, home_name, away_name, kickoff_utc
                     FROM matches
                    WHERE sport=? AND status='FINISHED'
                      AND kickoff_utc >= ? AND kickoff_utc < ?""",
                (sport, cutoff_iso, end_iso)).fetchall()

            for m in rows:
                try:
                    pred = model.predict(dict(m))
                    inputs = dict(pred["inputs"])
                    inputs["backtest"] = True
                    inputs["fit_cutoff"] = cutoff_iso
                    inputs["kickoff_utc"] = m["kickoff_utc"]
                    inputs["home"] = m["home_name"]
                    inputs["away"] = m["away_name"]
                    inputs["competition"] = m["competition_id"]
                    inputs["market"] = None
                    conn.execute(
                        """INSERT INTO predictions
                             (match_id, sport, model_version, generated_at, p_home, p_draw, p_away,
                              exp_home, exp_away, p_over, p_under, line, p_btts, confidence,
                              sample_size, inputs_json, status, is_backtest)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'pending',1)
                           ON CONFLICT(match_id) DO NOTHING""",
                        (m["id"], sport, model.version, cutoff_iso,
                         pred["p_home"], pred["p_draw"], pred["p_away"],
                         pred["exp_home"], pred["exp_away"], pred["p_over"], pred["p_under"],
                         pred["line"], pred["p_btts"], pred["confidence"], pred["sample_size"],
                         json.dumps(inputs, default=str)),
                    )
                    written += 1
                except Exception as e:
                    db.log_error(conn, "backtest", m["id"], None, str(e))

    settled = predict_mod.settle(conn)
    return {"backtest_predictions": written, "settled": settled}


def calibration_by_sport(conn) -> list[dict]:
    rows = conn.execute(
        """SELECT p.sport,
                  COUNT(*) n,
                  AVG(r.brier) brier,
                  AVG(r.log_loss) log_loss,
                  AVG(r.correct_1x2) hit_rate
             FROM prediction_results r
             JOIN predictions p ON p.id = r.prediction_id
            GROUP BY p.sport"""
    ).fetchall()
    return [{
        "sport": r["sport"],
        "settled": r["n"],
        "brier": round(r["brier"], 4) if r["brier"] is not None else None,
        "log_loss": round(r["log_loss"], 4) if r["log_loss"] is not None else None,
        "hit_rate": round(r["hit_rate"], 4) if r["hit_rate"] is not None else None,
    } for r in rows]


if __name__ == "__main__":
    conn = db.connect()
    print(run_backtest(conn))
    conn.commit()
    for row in calibration_by_sport(conn):
        print(row)
