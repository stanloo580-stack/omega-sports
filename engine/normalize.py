#!/usr/bin/env python3
"""Normalisation + validation. Pure functions, unit-testable."""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone

SUFFIXES = {
    "fc", "afc", "cf", "sc", "ac", "as", "ssc", "cd", "ca", "club", "de", "the",
    "fk", "bk", "if", "sk", "sv", "vfb", "tsv", "spvgg", "ss", "us", "ogc", "osc",
    "rc", "rcd", "ud", "sd", "real", "sporting", "athletic", "city", "united",
    "utd", "town", "county", "rovers", "wanderers", "albion", "hotspur",
}


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def norm_name(name: str) -> str:
    s = strip_accents(str(name or "")).lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    parts = [p for p in s.split() if p]
    return " ".join(parts)


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", norm_name(s)).strip("-")


def parse_dt(date_str: str, time_str: str | None = None) -> str | None:
    """football-data.co.uk style dd/mm/yyyy [+ HH:MM] -> ISO UTC."""
    if not date_str:
        return None
    date_str = date_str.strip()
    t = (time_str or "").strip()
    # ISO-8601 with an explicit offset (ESPN / NHL / keyed APIs)
    try:
        iso = date_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()
    except ValueError:
        pass
    for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%SZ",
                "%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%MZ", "%Y-%m-%d"):
        try:
            raw = f"{date_str} {t}".strip() if (" " not in date_str and t) else date_str
            dt = datetime.strptime(raw, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat()
        except ValueError:
            continue
    return None


def to_float(v):
    if v is None:
        return None
    s = str(v).strip()
    if not s or s in ("-", "NA", "N/A", "null", "None"):
        return None
    try:
        f = float(s)
        return f if f == f else None
    except ValueError:
        return None


def to_int(v):
    f = to_float(v)
    return int(f) if f is not None else None


def valid_match(m: dict) -> tuple[bool, str]:
    """Reject rows that would corrupt the store or mislead the model."""
    if not m.get("home_name") or not m.get("away_name"):
        return False, "missing team name"
    if norm_name(m["home_name"]) == norm_name(m["away_name"]):
        return False, "home equals away"
    if not m.get("kickoff_utc"):
        return False, "missing or unparseable kickoff"
    try:
        dt = datetime.fromisoformat(m["kickoff_utc"])
    except Exception:
        return False, "kickoff not ISO"
    if dt.year < 2000 or dt.year > 2100:
        return False, "kickoff year out of range"
    hs, as_ = m.get("home_score"), m.get("away_score")
    if (hs is None) != (as_ is None):
        return False, "half a scoreline"
    max_score = {"basketball": 260, "icehockey": 40}.get(m.get("sport"), 30)
    if hs is not None and (hs < 0 or as_ < 0 or hs > max_score or as_ > max_score):
        return False, "score out of range"
    if m.get("status") == "FINISHED" and hs is None:
        return False, "finished without a score"
    return True, ""


def odds_sane(h, d, a, over=None, under=None) -> bool:
    vals = [x for x in (h, d, a, over, under) if x is not None]
    if not vals:
        return False
    if any(v < 1.01 or v > 500 for v in vals):
        return False
    if h and d and a and (1 / h + 1 / d + 1 / a) < 1.0:
        return False  # impossible book
    for pair in ((over, under),):
        p = [x for x in pair if x is not None]
        if len(p) == 2 and (1 / p[0] + 1 / p[1]) < 1.0:
            return False
    return True
