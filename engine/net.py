#!/usr/bin/env python3
"""HTTP layer for the MSI pipeline.

One place for: polite rate limiting per host, retry with exponential backoff,
honest failure recording (never a silent empty result), and a small response
cache so a re-run does not re-hit a provider for data fetched seconds ago.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(HERE, "cache")
os.makedirs(CACHE_DIR, exist_ok=True)

UA = "OmegaSportsIntelligence/3.0 (+research terminal; contact: operator)"
DEFAULT_TIMEOUT = 25
_last_hit: dict[str, float] = defaultdict(float)
_min_gap = {
    "api.football-data.org": 6.5,   # free tier: 10 requests/minute
    "v3.football.api-sports.io": 1.0,
    "api.the-odds-api.com": 1.0,
    "site.web.api.espn.com": 0.4,
    "api-web.nhle.com": 0.4,
    "www.football-data.co.uk": 0.3,
    "www.fixturedownload.com": 0.3,
}


class FetchError(Exception):
    def __init__(self, message, status=None, retryable=True):
        super().__init__(message)
        self.status = status
        self.retryable = retryable


def _host(url: str) -> str:
    try:
        return url.split("://", 1)[1].split("/", 1)[0]
    except Exception:
        return ""


def _cache_path(url: str, headers: dict) -> str:
    key = url + "|" + json.dumps(sorted((headers or {}).items()))
    h = hashlib.sha1(key.encode()).hexdigest()
    return os.path.join(CACHE_DIR, h + ".json")


def fetch(url: str, headers: dict | None = None, *, timeout: int = DEFAULT_TIMEOUT,
          retries: int = 3, ttl: int = 0, label: str | None = None) -> tuple[bytes, dict]:
    """Return (body, info). Raises FetchError when the provider genuinely failed.

    ttl > 0 enables the on-disk cache (seconds). ttl == 0 always hits the network.
    """
    headers = headers or {}
    host = _host(url)
    cpath = _cache_path(url, headers)

    if ttl > 0 and os.path.exists(cpath):
        age = time.time() - os.path.getmtime(cpath)
        if age <= ttl:
            with open(cpath, "rb") as f:
                return f.read(), {"cached": True, "status": 200, "age_s": int(age)}

    last_err: FetchError | None = None
    for attempt in range(retries):
        gap = _min_gap.get(host, 0.2)
        wait = gap - (time.time() - _last_hit[host])
        if wait > 0:
            time.sleep(wait)
        _last_hit[host] = time.time()

        req = urllib.request.Request(url, headers={
            "User-Agent": UA,
            "Accept": "application/json, text/csv, */*",
            **headers,
        })
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read()
                info = {"status": resp.status, "cached": False, "age_s": 0,
                        "bytes": len(body), "url": url, "label": label}
                if ttl > 0:
                    with open(cpath, "wb") as f:
                        f.write(body)
                return body, info
        except urllib.error.HTTPError as e:
            body = b""
            try:
                body = e.read()
            except Exception:
                pass
            retryable = e.code in (408, 429, 500, 502, 503, 504)
            last_err = FetchError(
                f"HTTP {e.code}: {body[:200].decode('utf-8', 'replace')}",
                status=e.code, retryable=retryable,
            )
            if not retryable:
                break
            ra = e.headers.get("Retry-After") if e.headers else None
            sleep = float(ra) if ra and ra.isdigit() else min(30, 2 ** attempt * 2)
            time.sleep(sleep)
        except Exception as e:  # timeout, DNS, reset
            last_err = FetchError(f"{type(e).__name__}: {e}", status=None, retryable=True)
            time.sleep(min(20, 2 ** attempt))

    raise last_err or FetchError("unknown failure")


def fetch_json(url: str, headers: dict | None = None, **kw):
    body, info = fetch(url, headers, **kw)
    try:
        return json.loads(body.decode("utf-8", "replace")), info
    except Exception as e:
        raise FetchError(f"invalid JSON from {url}: {e}", status=info.get("status"))


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()
