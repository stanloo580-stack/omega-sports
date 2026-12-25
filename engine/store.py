#!/usr/bin/env python3
"""Write path into the canonical store."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

from . import db
from .normalize import norm_name, slug, valid_match, odds_sane


def team_id(sport: str, name: str) -> str:
    return f"{sport}:{slug(name)}"


def comp_id(sport: str, provider: str, code: str) -> str:
    return f"{sport}:{provider}:{slug(code)}"


def match_id(sport: str, provider: str, native_id: str) -> str:
    return f"{sport}:{provider}:{native_id}"


def ensure_competition(conn, *, sport, provider, code, name, country=None, continent=None,
                       tier=None, kind=None, source_url=None):
    cid = comp_id(sport, provider, code)
    conn.execute(
        """INSERT INTO competitions(id, sport, name, country, continent, provider, source_url, tier, kind, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(id) DO UPDATE SET name=excluded.name, country=excluded.country,
             continent=excluded.continent, tier=excluded.tier, kind=excluded.kind,
             source_url=excluded.source_url, updated_at=excluded.updated_at""",
        (cid, sport, name, country, continent, provider, source_url, tier, kind, db.utcnow()),
    )
    return cid


def ensure_team(conn, *, sport, name, provider, competition_id=None, country=None):
    tid = team_id(sport, name)
    conn.execute(
        """INSERT INTO teams(id, sport, name, name_norm, competition_id, country, provider, updated_at)
           VALUES (?,?,?,?,?,?,?,?)
           ON CONFLICT(id) DO UPDATE SET name=excluded.name, updated_at=excluded.updated_at""",
        (tid, sport, name, norm_name(name), competition_id, country, provider, db.utcnow()),
    )
    return tid


def upsert_match(conn, m: dict) -> tuple[bool, str]:
    ok, why = valid_match(m)
    if not ok:
        return False, why

    hid = ensure_team(conn, sport=m["sport"], name=m["home_name"], provider=m["provider"],
                      competition_id=m.get("competition_id"), country=m.get("country"))
    aid = ensure_team(conn, sport=m["sport"], name=m["away_name"], provider=m["provider"],
                      competition_id=m.get("competition_id"), country=m.get("country"))
    now = db.utcnow()

    row = conn.execute("SELECT id, status, home_score, away_score, provenance FROM matches WHERE id=?",
                       (m["id"],)).fetchone()
    if row:
        # never downgrade a finished score back to scheduled
        status = m.get("status") or row["status"]
        hs, as_ = m.get("home_score"), m.get("away_score")
        if row["status"] == "FINISHED" and status != "FINISHED":
            status = "FINISHED"
            if hs is None:
                hs, as_ = row["home_score"], row["away_score"]
        conn.execute(
            """UPDATE matches SET competition_id=COALESCE(?,competition_id), season=COALESCE(?,season),
                 round=COALESCE(?,round), home_id=?, away_id=?, home_name=?, away_name=?,
                 kickoff_utc=?, status=?, home_score=?, away_score=?, venue=COALESCE(?,venue),
                 source_url=COALESCE(?,source_url), updated_at=? WHERE id=?""",
            (m.get("competition_id"), m.get("season"), m.get("round"), hid, aid,
             m["home_name"], m["away_name"], m["kickoff_utc"], status, hs, as_,
             m.get("venue"), m.get("source_url"), now, m["id"]),
        )
    else:
        conn.execute(
            """INSERT INTO matches(id, sport, competition_id, season, round, home_id, away_id,
                 home_name, away_name, kickoff_utc, status, home_score, away_score, venue,
                 provider, source_url, provenance, ingested_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (m["id"], m["sport"], m.get("competition_id"), m.get("season"), m.get("round"),
             hid, aid, m["home_name"], m["away_name"], m["kickoff_utc"], m.get("status") or "SCHEDULED",
             m.get("home_score"), m.get("away_score"), m.get("venue"), m["provider"],
             m.get("source_url"), "VERIFIED", now, now),
        )
    return True, ""


def add_odds(conn, match_id: str, provider: str, market: str, *, line=None,
             home=None, draw=None, away=None, over=None, under=None,
             captured_at=None, source=None) -> bool:
    if not odds_sane(home, draw, away, over, under):
        return False
    conn.execute(
        """INSERT OR REPLACE INTO odds_snapshots
             (match_id, provider, market, line, home_price, draw_price, away_price,
              over_price, under_price, captured_at, source)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (match_id, provider, market, line, home, draw, away, over, under,
         captured_at or db.utcnow(), source),
    )
    return True


class Run:
    """Records a sync attempt and always leaves a trace, success or not."""

    def __init__(self, conn, provider, sport=None):
        self.conn = conn
        self.provider = provider
        self.sport = sport
        self.started = db.utcnow()
        self.t0 = datetime.now(timezone.utc)
        self.rows_in = 0
        self.rows_written = 0
        self.rows_rejected = 0
        self.errors: list[str] = []
        cur = conn.execute(
            "INSERT INTO sync_runs(started_at, provider, sport, status) VALUES (?,?,?,?)",
            (self.started, provider, sport, "RUNNING"),
        )
        self.id = cur.lastrowid

    def reject(self, why: str):
        self.rows_rejected += 1
        if len(self.errors) < 20:
            self.errors.append(why)

    def error(self, msg: str, endpoint=None, status=None):
        self.errors.append(msg[:300])
        db.log_error(self.conn, self.provider, endpoint, status, msg)

    def finish(self, status: str):
        dur = int((datetime.now(timezone.utc) - self.t0).total_seconds() * 1000)
        self.conn.execute(
            """UPDATE sync_runs SET finished_at=?, status=?, rows_in=?, rows_written=?,
                 rows_rejected=?, errors=?, duration_ms=? WHERE id=?""",
            (db.utcnow(), status, self.rows_in, self.rows_written, self.rows_rejected,
             json.dumps(self.errors[:20]), dur, self.id),
        )
        now = db.utcnow()
        if status == "OK":
            db.set_provider(self.conn, self.provider, state="CONNECTED", last_attempt=now,
                            last_success=now, last_error=None)
        elif status == "EMPTY":
            db.set_provider(self.conn, self.provider, state="CONNECTED", last_attempt=now,
                            last_success=now, last_error=None)
        else:
            db.set_provider(self.conn, self.provider, state="FAILED", last_attempt=now,
                            last_error=self.errors[0] if self.errors else status)
