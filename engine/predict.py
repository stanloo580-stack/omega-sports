#!/usr/bin/env python3
"""Generate predictions from verified inputs, persist them, and grade them
automatically once a reliable result exists.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone

from . import db
from .models import model_for_sport


def _now():
    return datetime.now(timezone.utc)


def market_probs(conn, match_id: str, sport: str):
    """De-vigged consensus of the latest real 1X2 quotes for this match."""
    rows = conn.execute(
        """SELECT provider, home_price, draw_price, away_price, captured_at
             FROM odds_snapshots
            WHERE match_id=? AND market='1X2'
            ORDER BY captured_at DESC""",
        (match_id,),
    ).fetchall()
    latest = {}
    for r in rows:
        if r["provider"] in latest:
            continue
        latest[r["provider"]] = r
    if not latest:
        return None

    acc = {"home": 0.0, "draw": 0.0, "away": 0.0}
    n = 0
    for prov, r in latest.items():
        h, d, a = r["home_price"], r["draw_price"], r["away_price"]
        inv = []
        if h:
            inv.append(("home", 1 / h))
        if d:
            inv.append(("draw", 1 / d))
        if a:
            inv.append(("away", 1 / a))
        if len(inv) < (3 if sport == "football" else 2):
            continue
        s = sum(v for _, v in inv)
        for k, v in inv:
            acc[k] += v / s
        n += 1
    if not n:
        return None
    return {
        "home": acc["home"] / n,
        "draw": acc["draw"] / n,
        "away": acc["away"] / n,
        "books": n,
        "providers": sorted(latest.keys()),
    }


def _blend(model_p, mkt_p, weight):
    out = {}
    for k in ("home", "draw", "away"):
        mp = model_p.get(k) or 0.0
        kp = (mkt_p or {}).get(k)
        out[k] = (weight * mp + (1 - weight) * kp) if kp is not None else mp
    s = sum(out.values()) or 1.0
    return {k: v / s for k, v in out.items()}


def predict_upcoming(conn, *, horizon_days: int = 21, limit_per_sport: int = 4000) -> dict:
    now = _now().isoformat()
    stats = {}
    for sport in ("football", "basketball", "icehockey"):
        model = model_for_sport(conn, sport)
        rows = conn.execute(
            """SELECT id, sport, competition_id, home_name, away_name, kickoff_utc, status
                 FROM matches
                WHERE sport=? AND status='SCHEDULED' AND kickoff_utc > ?
                ORDER BY kickoff_utc LIMIT ?""",
            (sport, now, limit_per_sport),
        ).fetchall()

        written = 0
        for m in rows:
            try:
                pred = model.predict(dict(m))
                mkt = market_probs(conn, m["id"], sport)
                if mkt:
                    w = 0.75 if pred["sample_size"] >= 7 else 0.6
                    blended = _blend(
                        {"home": pred["p_home"], "draw": pred["p_draw"], "away": pred["p_away"]},
                        mkt, w)
                else:
                    w = 1.0
                    blended = {"home": pred["p_home"], "draw": pred["p_draw"], "away": pred["p_away"]}

                inputs = dict(pred["inputs"])
                inputs["market"] = mkt
                inputs["market_weight"] = w
                inputs["model_probs"] = {
                    "home": round(pred["p_home"], 5),
                    "draw": round(pred["p_draw"], 5),
                    "away": round(pred["p_away"], 5),
                }
                inputs["kickoff_utc"] = m["kickoff_utc"]
                inputs["home"] = m["home_name"]
                inputs["away"] = m["away_name"]
                inputs["competition"] = m["competition_id"]

                conn.execute(
                    """INSERT INTO predictions
                         (match_id, sport, model_version, generated_at, p_home, p_draw, p_away,
                          exp_home, exp_away, p_over, p_under, line, p_btts, confidence,
                          sample_size, inputs_json, status)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'pending')
                       ON CONFLICT(match_id) DO UPDATE SET
                         model_version=excluded.model_version, generated_at=excluded.generated_at,
                         p_home=excluded.p_home, p_draw=excluded.p_draw, p_away=excluded.p_away,
                         exp_home=excluded.exp_home, exp_away=excluded.exp_away,
                         p_over=excluded.p_over, p_under=excluded.p_under, line=excluded.line,
                         p_btts=excluded.p_btts, confidence=excluded.confidence,
                         sample_size=excluded.sample_size, inputs_json=excluded.inputs_json""",
                    (m["id"], sport, model.version, now,
                     blended["home"], blended["draw"], blended["away"],
                     pred["exp_home"], pred["exp_away"], pred["p_over"], pred["p_under"],
                     pred["line"], pred["p_btts"], pred["confidence"], pred["sample_size"],
                     json.dumps(inputs, default=str)),
                )
                written += 1
            except Exception as e:
                db.log_error(conn, "prediction", m["id"], None, str(e))
        stats[sport] = written
    return stats


def settle(conn) -> dict:
    """Grade every pending prediction whose match now has a final score."""
    rows = conn.execute(
        """SELECT p.id AS pid, p.match_id, p.sport, p.p_home, p.p_draw, p.p_away,
                  p.p_over, p.p_under, p.line,
                  m.home_score, m.away_score, m.kickoff_utc
             FROM predictions p
             JOIN matches m ON m.id = p.match_id
            WHERE p.status='pending' AND m.status='FINISHED'
              AND m.home_score IS NOT NULL AND m.away_score IS NOT NULL"""
    ).fetchall()

    settled = 0
    for r in rows:
        hs, as_ = r["home_score"], r["away_score"]
        outcome = "home" if hs > as_ else "away" if as_ > hs else "draw"
        probs = {"home": r["p_home"] or 0.0, "draw": r["p_draw"] or 0.0, "away": r["p_away"] or 0.0}
        y = {k: (1.0 if k == outcome else 0.0) for k in probs}
        brier = sum((probs[k] - y[k]) ** 2 for k in probs)
        p_out = max(1e-9, min(1 - 1e-9, probs.get(outcome) or 0.0))
        log_loss = -math.log(p_out)
        correct = 1 if (max(probs, key=probs.get) == outcome) else 0

        over_correct = None
        if r["p_over"] is not None and r["line"] is not None:
            over = 1 if (hs + as_) > r["line"] else 0
            over_correct = 1 if ((r["p_over"] >= 0.5) == bool(over)) else 0

        conn.execute(
            """INSERT OR REPLACE INTO prediction_results
                 (prediction_id, match_id, home_score, away_score, settled_at,
                  outcome, correct_1x2, brier, log_loss, over_correct, detail_json)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (r["pid"], r["match_id"], hs, as_, db.utcnow(), outcome, correct,
             round(brier, 6), round(log_loss, 6), over_correct,
             json.dumps({"probs": probs, "score": f"{hs}-{as_}"})),
        )
        conn.execute("UPDATE predictions SET status='settled' WHERE id=?", (r["pid"],))
        settled += 1
    return {"settled": settled}


def calibration(conn) -> dict:
    row = conn.execute(
        """SELECT COUNT(*) n, AVG(brier) brier, AVG(log_loss) ll, AVG(correct_1x2) hit
             FROM prediction_results"""
    ).fetchone()
    if not row or not row["n"]:
        return {"settled": 0, "brier": None, "log_loss": None, "hit_rate": None}
    return {
        "settled": row["n"],
        "brier": round(row["brier"], 4) if row["brier"] is not None else None,
        "log_loss": round(row["ll"], 4) if row["ll"] is not None else None,
        "hit_rate": round(row["hit"], 4) if row["hit"] is not None else None,
    }
