#!/usr/bin/env python3
"""Ω MSI 3.0 — canonical SQLite store.

Every row that reaches the dashboard comes through here. There is no demo
table, no seeded universe: if a table is empty the UI says DATA UNAVAILABLE.
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB_PATH = os.environ.get("OMEGA_DB") or os.path.join(ROOT, "data", "omega.db")

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS competitions (
  id TEXT PRIMARY KEY,
  sport TEXT NOT NULL,
  name TEXT NOT NULL,
  country TEXT,
  continent TEXT,
  provider TEXT NOT NULL,
  source_url TEXT,
  tier INTEGER,
  kind TEXT,
  updated_at TEXT
);

CREATE TABLE IF NOT EXISTS teams (
  id TEXT PRIMARY KEY,
  sport TEXT NOT NULL,
  name TEXT NOT NULL,
  name_norm TEXT NOT NULL,
  competition_id TEXT,
  country TEXT,
  provider TEXT,
  updated_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_teams_norm ON teams(sport, name_norm);

CREATE TABLE IF NOT EXISTS matches (
  id TEXT PRIMARY KEY,
  sport TEXT NOT NULL,
  competition_id TEXT,
  season TEXT,
  round TEXT,
  home_id TEXT,
  away_id TEXT,
  home_name TEXT NOT NULL,
  away_name TEXT NOT NULL,
  kickoff_utc TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'SCHEDULED',
  home_score INTEGER,
  away_score INTEGER,
  venue TEXT,
  provider TEXT NOT NULL,
  source_url TEXT,
  provenance TEXT NOT NULL DEFAULT 'VERIFIED',
  ingested_at TEXT,
  updated_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_matches_kick ON matches(sport, kickoff_utc);
CREATE INDEX IF NOT EXISTS idx_matches_status ON matches(sport, status);

CREATE TABLE IF NOT EXISTS odds_snapshots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  match_id TEXT NOT NULL,
  provider TEXT NOT NULL,
  market TEXT NOT NULL,
  line REAL,
  home_price REAL,
  draw_price REAL,
  away_price REAL,
  over_price REAL,
  under_price REAL,
  captured_at TEXT NOT NULL,
  source TEXT
);
CREATE INDEX IF NOT EXISTS idx_odds_match ON odds_snapshots(match_id, captured_at);
CREATE UNIQUE INDEX IF NOT EXISTS idx_odds_unique
  ON odds_snapshots(match_id, provider, market, line, captured_at);

CREATE TABLE IF NOT EXISTS predictions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  match_id TEXT NOT NULL UNIQUE,
  sport TEXT NOT NULL,
  model_version TEXT NOT NULL,
  generated_at TEXT NOT NULL,
  p_home REAL,
  p_draw REAL,
  p_away REAL,
  exp_home REAL,
  exp_away REAL,
  p_over REAL,
  p_under REAL,
  line REAL,
  p_btts REAL,
  confidence TEXT,
  sample_size INTEGER,
  inputs_json TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  is_backtest INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS prediction_results (
  prediction_id INTEGER PRIMARY KEY,
  match_id TEXT NOT NULL,
  home_score INTEGER NOT NULL,
  away_score INTEGER NOT NULL,
  settled_at TEXT NOT NULL,
  outcome TEXT NOT NULL,
  correct_1x2 INTEGER,
  brier REAL,
  log_loss REAL,
  over_correct INTEGER,
  detail_json TEXT,
  is_backtest INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS sync_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  provider TEXT,
  sport TEXT,
  status TEXT,
  rows_in INTEGER DEFAULT 0,
  rows_written INTEGER DEFAULT 0,
  rows_rejected INTEGER DEFAULT 0,
  errors TEXT,
  duration_ms INTEGER
);

CREATE TABLE IF NOT EXISTS source_errors (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at TEXT NOT NULL,
  provider TEXT NOT NULL,
  endpoint TEXT,
  http_status INTEGER,
  message TEXT,
  detail TEXT
);

CREATE TABLE IF NOT EXISTS provider_status (
  provider TEXT PRIMARY KEY,
  sport TEXT,
  state TEXT NOT NULL DEFAULT 'UNKNOWN',
  key_required INTEGER NOT NULL DEFAULT 0,
  key_present INTEGER NOT NULL DEFAULT 0,
  last_attempt TEXT,
  last_success TEXT,
  last_error TEXT,
  notes TEXT
);

CREATE TABLE IF NOT EXISTS meta_kv (
  k TEXT PRIMARY KEY,
  v TEXT
);
"""


def utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _migrate(conn: sqlite3.Connection) -> None:
    """Add columns introduced after a database was first created."""
    for table, col, ddl in (
        ("predictions", "is_backtest", "INTEGER NOT NULL DEFAULT 0"),
        ("prediction_results", "is_backtest", "INTEGER NOT NULL DEFAULT 0"),
    ):
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
        if col not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")


def connect(path: str | None = None) -> sqlite3.Connection:
    p = path or DB_PATH
    os.makedirs(os.path.dirname(p), exist_ok=True)
    conn = sqlite3.connect(p, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    _migrate(conn)
    return conn


@contextmanager
def session(path: str | None = None):
    conn = connect(path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def log_error(conn, provider, endpoint, http_status, message, detail=None):
    conn.execute(
        "INSERT INTO source_errors(at, provider, endpoint, http_status, message, detail) VALUES (?,?,?,?,?,?)",
        (utcnow(), provider, endpoint, http_status, str(message)[:500], (detail or "")[:1000]),
    )


def set_provider(conn, provider, **kw):
    row = conn.execute("SELECT provider FROM provider_status WHERE provider=?", (provider,)).fetchone()
    if not row:
        conn.execute("INSERT INTO provider_status(provider, sport, state) VALUES (?,?,?)",
                     (provider, kw.get("sport"), kw.get("state", "UNKNOWN")))
    cols = [k for k in ("sport", "state", "key_required", "key_present",
                        "last_attempt", "last_success", "last_error", "notes") if k in kw]
    if cols:
        conn.execute(
            "UPDATE provider_status SET " + ", ".join(f"{c}=?" for c in cols) + " WHERE provider=?",
            [kw[c] for c in cols] + [provider],
        )
