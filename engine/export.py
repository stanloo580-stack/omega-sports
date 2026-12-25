#!/usr/bin/env python3
"""Turn the canonical store into the JSON documents the dashboard reads.

Every document carries provenance. Nothing is synthesised here: if a table is
empty the document says so and the UI renders DATA UNAVAILABLE.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

from . import db
from .predict import calibration

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "public", "data")


def _write(name: str, obj) -> int:
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, separators=(",", ":"), default=str)
    os.replace(tmp, path)
    return os.path.getsize(path)


def _rows(conn, sql, params=()):
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def export_all() -> dict:
    conn = db.connect()
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    sizes = {}

    # ---- counts per sport -------------------------------------------------
    sports = []
    for sp in ("football", "basketball", "icehockey"):
        c = conn.execute(
            """SELECT COUNT(*) n,
                      SUM(CASE WHEN status='FINISHED' THEN 1 ELSE 0 END) finished,
                      SUM(CASE WHEN status='SCHEDULED' THEN 1 ELSE 0 END) scheduled,
                      SUM(CASE WHEN status='LIVE' THEN 1 ELSE 0 END) live,
                      MIN(CASE WHEN status='SCHEDULED' THEN kickoff_utc END) next_kickoff,
                      MAX(kickoff_utc) last_kickoff
                 FROM matches WHERE sport=?""", (sp,)).fetchone()
        comp = conn.execute("SELECT COUNT(*) c FROM competitions WHERE sport=?", (sp,)).fetchone()["c"]
        teams = conn.execute("SELECT COUNT(*) c FROM teams WHERE sport=?", (sp,)).fetchone()["c"]
        preds = conn.execute("SELECT COUNT(*) c FROM predictions WHERE sport=?", (sp,)).fetchone()["c"]
        odds = conn.execute(
            """SELECT COUNT(*) c FROM odds_snapshots o
                 JOIN matches m ON m.id=o.match_id WHERE m.sport=?""", (sp,)).fetchone()["c"]
        sports.append({
            "sport": sp,
            "matches": c["n"] or 0,
            "finished": c["finished"] or 0,
            "scheduled": c["scheduled"] or 0,
            "live": c["live"] or 0,
            "competitions": comp,
            "teams": teams,
            "predictions": preds,
            "oddsSnapshots": odds,
            "nextKickoff": c["next_kickoff"],
            "lastKickoff": c["last_kickoff"],
            "dataAvailable": (c["n"] or 0) > 0,
        })

    providers = _rows(conn, """SELECT provider, sport, state, key_required, key_present,
                                      last_attempt, last_success, last_error, notes
                                 FROM provider_status ORDER BY provider""")

    runs = _rows(conn, """SELECT id, started_at, finished_at, provider, sport, status,
                                 rows_in, rows_written, rows_rejected, errors, duration_ms
                            FROM sync_runs ORDER BY id DESC LIMIT 60""")
    errors = _rows(conn, """SELECT at, provider, endpoint, http_status, message
                              FROM source_errors ORDER BY id DESC LIMIT 40""")

    counts = {
        "matches": conn.execute("SELECT COUNT(*) c FROM matches").fetchone()["c"],
        "predictions": conn.execute("SELECT COUNT(*) c FROM predictions").fetchone()["c"],
        "settled": conn.execute("SELECT COUNT(*) c FROM prediction_results").fetchone()["c"],
        "oddsSnapshots": conn.execute("SELECT COUNT(*) c FROM odds_snapshots").fetchone()["c"],
        "competitions": conn.execute("SELECT COUNT(*) c FROM competitions").fetchone()["c"],
        "teams": conn.execute("SELECT COUNT(*) c FROM teams").fetchone()["c"],
    }

    sizes["msi.json"] = _write("msi.json", {
        "generatedAt": now,
        "app": "Omega Sports Intelligence 3.0",
        "counts": counts,
        "sports": sports,
        "providers": providers,
        "syncRuns": runs,
        "errors": errors,
        "calibration": calibration(conn),
        "provenance": {
            "rule": "Every row is fetched from a named provider. No fixture, score, rating or price is invented.",
            "unavailable": "When a provider has no key or fails, the UI shows DATA UNAVAILABLE.",
        },
    })

    # ---- upcoming predictions (all sports) -------------------------------
    pred_rows = conn.execute(
        """SELECT p.match_id, p.sport, p.model_version, p.generated_at, p.p_home, p.p_draw,
                  p.p_away, p.exp_home, p.exp_away, p.p_over, p.p_under, p.line, p.confidence,
                  p.sample_size, p.inputs_json, p.status,
                  m.home_name, m.away_name, m.kickoff_utc, m.competition_id, m.status AS match_status,
                  c.name AS competition_name, c.country, c.continent
             FROM predictions p
             JOIN matches m ON m.id = p.match_id
             LEFT JOIN competitions c ON c.id = m.competition_id
            WHERE m.status != 'FINISHED'
            ORDER BY m.kickoff_utc LIMIT 3000"""
    ).fetchall()

    preds = []
    for r in pred_rows:
        d = dict(r)
        try:
            d["inputs"] = json.loads(d.pop("inputs_json"))
        except Exception:
            d["inputs"] = {}
        preds.append(d)
    sizes["predictions.json"] = _write("predictions.json", {
        "generatedAt": now,
        "count": len(preds),
        "items": preds,
    })

    # ---- recent settled predictions (graded outcomes) --------------------
    settled_rows = conn.execute(
        """SELECT p.match_id, p.sport, p.model_version, p.p_home, p.p_draw, p.p_away,
                  m.home_name, m.away_name, m.kickoff_utc, m.competition_id,
                  c.name AS competition_name,
                  r.home_score, r.away_score, r.outcome, r.correct_1x2, r.brier,
                  r.log_loss, r.settled_at
             FROM prediction_results r
             JOIN predictions p ON p.id = r.prediction_id
             JOIN matches m ON m.id = r.match_id
             LEFT JOIN competitions c ON c.id = m.competition_id
            ORDER BY m.kickoff_utc DESC LIMIT 400"""
    ).fetchall()
    sizes["settled.json"] = _write("settled.json", {
        "generatedAt": now,
        "count": len(settled_rows),
        "items": [dict(r) for r in settled_rows],
    })

    # ---- multi-sport board (basketball + ice hockey) ----------------------
    multi = []
    for sp in ("basketball", "icehockey"):
        rows = conn.execute(
            """SELECT m.id, m.sport, m.home_name, m.away_name, m.kickoff_utc, m.status,
                      m.home_score, m.away_score, m.competition_id,
                      c.name AS competition_name, c.country,
                      p.p_home, p.p_draw, p.p_away, p.exp_home, p.exp_away, p.confidence,
                      p.p_over, p.p_under, p.line, p.sample_size, p.model_version, p.status AS pred_status
                 FROM matches m
                 LEFT JOIN competitions c ON c.id = m.competition_id
                 LEFT JOIN predictions p ON p.match_id = m.id
                WHERE m.sport = ?
                ORDER BY (m.status='FINISHED'), m.kickoff_utc
                LIMIT 500""", (sp,)).fetchall()
        for r in rows:
            multi.append(dict(r))
    sizes["multisport.json"] = _write("multisport.json", {
        "generatedAt": now,
        "count": len(multi),
        "items": multi,
    })

    # ---- audit evidence document -----------------------------------------
    sizes["audit.json"] = _write("audit.json", build_audit(conn, now))

    conn.close()
    return sizes


def build_audit(conn, now: str) -> dict:
    """One real fixture followed through the whole pipeline, with the actual
    rows that were written. Used by the audit page and the report."""
    row = conn.execute(
        """SELECT m.*, c.name AS competition_name, p.p_home, p.p_draw, p.p_away,
                  p.exp_home, p.exp_away, p.confidence, p.sample_size, p.model_version,
                  p.inputs_json, p.generated_at, p.status AS prediction_status
             FROM matches m
             JOIN predictions p ON p.match_id = m.id
             LEFT JOIN competitions c ON c.id = m.competition_id
            WHERE m.status='SCHEDULED' AND m.kickoff_utc > ?
              AND m.sport='football'
              AND EXISTS (SELECT 1 FROM odds_snapshots o
                           WHERE o.match_id = m.id AND o.market='1X2')
            ORDER BY (p.sample_size >= 7) DESC, m.kickoff_utc LIMIT 1""",
        (now,)).fetchone()

    if not row:
        return {"available": False, "reason": "no upcoming fixture with a prediction in the store"}

    m = dict(row)
    match_id = m["id"]

    history = [dict(r) for r in conn.execute(
        """SELECT kickoff_utc, home_name, away_name, home_score, away_score
             FROM matches
            WHERE sport=? AND status='FINISHED'
              AND (home_name IN (?,?) OR away_name IN (?,?))
            ORDER BY kickoff_utc DESC LIMIT 10""",
        (m["sport"], m["home_name"], m["away_name"], m["home_name"], m["away_name"])).fetchall()]

    odds = [dict(r) for r in conn.execute(
        """SELECT provider, market, line, home_price, draw_price, away_price,
                  over_price, under_price, captured_at, source
             FROM odds_snapshots WHERE match_id=? ORDER BY captured_at DESC LIMIT 20""",
        (match_id,)).fetchall()]

    pred_row = conn.execute("SELECT * FROM predictions WHERE match_id=?", (match_id,)).fetchone()
    try:
        inputs = json.loads(pred_row["inputs_json"]) if pred_row else {}
    except Exception:
        inputs = {}

    return {
        "available": True,
        "generatedAt": now,
        "fixture": {
            "id": match_id, "sport": m["sport"], "competition": m["competition_name"],
            "home": m["home_name"], "away": m["away_name"], "kickoff_utc": m["kickoff_utc"],
            "status": m["status"], "provider": m["provider"], "source_url": m["source_url"],
            "provenance": m["provenance"],
        },
        "history": history,
        "odds": odds,
        "modelInputs": inputs,
        "prediction": {
            "id": pred_row["id"] if pred_row else None,
            "match_id": match_id,
            "modelVersion": pred_row["model_version"] if pred_row else None,
            "generatedAt": pred_row["generated_at"] if pred_row else None,
            "pHome": pred_row["p_home"] if pred_row else None,
            "pDraw": pred_row["p_draw"] if pred_row else None,
            "pAway": pred_row["p_away"] if pred_row else None,
            "expHome": pred_row["exp_home"] if pred_row else None,
            "expAway": pred_row["exp_away"] if pred_row else None,
            "confidence": pred_row["confidence"] if pred_row else None,
            "sampleSize": pred_row["sample_size"] if pred_row else None,
            "status": pred_row["status"] if pred_row else None,
        },
        "persisted": {
            "predictionsTable": conn.execute("SELECT COUNT(*) c FROM predictions WHERE match_id=?", (match_id,)).fetchone()["c"],
            "oddsRows": len(odds),
            "historyRows": len(history),
        },
    }


if __name__ == "__main__":
    print(json.dumps(export_all(), indent=1))
