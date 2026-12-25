#!/usr/bin/env python3
"""Prediction models — one per sport, each built on that sport's own scoring
process. Inputs are always rows that exist in the store; nothing is simulated.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import datetime, timezone

VERSION_FOOTBALL = "omega-fb-dc-3.0"
VERSION_BASKETBALL = "omega-bb-margin-3.0"
VERSION_HOCKEY = "omega-ih-poisson-3.0"

SOCCER_LINES = (0.5, 1.5, 2.5, 3.5, 4.5)


def _days(iso: str) -> float:
    try:
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - dt).total_seconds() / 86400.0
    except Exception:
        return 9999.0


def _load_finished(conn, sport: str, days: int = 540, before: str | None = None):
    cutoff = datetime.now(timezone.utc).timestamp() - days * 86400
    rows = conn.execute(
        """SELECT id, competition_id, home_name, away_name, kickoff_utc,
                  home_score, away_score
             FROM matches
            WHERE sport=? AND status='FINISHED' AND home_score IS NOT NULL
              AND away_score IS NOT NULL""",
        (sport,),
    ).fetchall()
    out = []
    for r in rows:
        try:
            ts = datetime.fromisoformat(r["kickoff_utc"]).timestamp()
        except Exception:
            continue
        if ts >= cutoff:
            if before:
                try:
                    if ts >= datetime.fromisoformat(before).timestamp():
                        continue
                except Exception:
                    pass
            out.append(r)
    return out


# ---------------------------------------------------------------------------
# Football — Dixon-Coles bivariate Poisson (same family as 4.1, refit from DB)
# ---------------------------------------------------------------------------
class FootballModel:
    version = VERSION_FOOTBALL

    def __init__(self, conn, before: str | None = None):
        self.conn = conn
        self.before = before
        self.gf = defaultdict(float)
        self.ga = defaultdict(float)
        self.w = defaultdict(float)
        self.league_goals = defaultdict(lambda: [0.0, 0])
        self.ref = datetime.now(timezone.utc)
        self.n_fit = 0
        self._fit()

    def _fit(self):
        rows = _load_finished(self.conn, "football", 540, self.before)
        self.n_fit = len(rows)
        if not rows:
            return
        for r in rows:
            days = max(0.0, _days(r["kickoff_utc"]))
            w = math.exp(-days / 260.0)
            c = r["competition_id"] or "unknown"
            self.league_goals[c][0] += r["home_score"] + r["away_score"]
            self.league_goals[c][1] += 1
            h, a = r["home_name"], r["away_name"]
            self.gf[h] += r["home_score"] * w
            self.ga[h] += r["away_score"] * w
            self.w[h] += w
            self.gf[a] += r["away_score"] * w
            self.ga[a] += r["home_score"] * w
            self.w[a] += w

    def league_avg(self, comp):
        g, n = self.league_goals.get(comp, (0, 0))
        return (g / n) if n else 2.6

    def strengths(self, team, comp):
        w = self.w.get(team, 0.0)
        if w < 3:
            return 1.0, 1.0, int(w)
        lam = self.league_avg(comp)
        att = (self.gf[team] / w) / (lam / 2)
        dfn = (self.ga[team] / w) / (lam / 2)
        return max(0.45, min(2.4, att)), max(0.45, min(2.4, dfn)), int(w)

    @staticmethod
    def _poisson(k, lam):
        return math.exp(-lam) * lam ** k / math.factorial(k)

    @classmethod
    def _matrix(cls, lh, la, rho=-0.045, maxg=9):
        mat = [[0.0] * (maxg + 1) for _ in range(maxg + 1)]
        for i in range(maxg + 1):
            for j in range(maxg + 1):
                p = cls._poisson(i, lh) * cls._poisson(j, la)
                if i <= 1 and j <= 1:
                    if i == 0 and j == 0:
                        p *= 1 - lh * la * rho
                    elif i == 0 and j == 1:
                        p *= 1 + lh * rho
                    elif i == 1 and j == 0:
                        p *= 1 + la * rho
                    else:
                        p *= 1 - rho
                mat[i][j] = max(0.0, p)
        tot = sum(sum(row) for row in mat) or 1.0
        return [[v / tot for v in row] for row in mat]

    def predict(self, match):
        comp = match["competition_id"]
        lam = self.league_avg(comp)
        ah, dh, nh = self.strengths(match["home_name"], comp)
        aa, da, na = self.strengths(match["away_name"], comp)
        lh = max(0.18, min(4.6, (lam / 2) * ah * da * 1.10))
        la = max(0.18, min(4.6, (lam / 2) * aa * dh))
        mat = self._matrix(lh, la)
        ph = pd_ = pa = 0.0
        over = {l: 0.0 for l in SOCCER_LINES}
        btts = 0.0
        for i, row in enumerate(mat):
            for j, p in enumerate(row):
                if i > j:
                    ph += p
                elif i == j:
                    pd_ += p
                else:
                    pa += p
                for l in SOCCER_LINES:
                    if i + j > l:
                        over[l] += p
                if i > 0 and j > 0:
                    btts += p
        sample = min(nh, na)
        conf = "HIGH" if sample >= 14 else "MEDIUM" if sample >= 7 else "LOW" if sample >= 3 else "INSUFFICIENT"
        return {
            "p_home": ph, "p_draw": pd_, "p_away": pa,
            "exp_home": lh, "exp_away": la,
            "p_over": over[2.5], "p_under": 1 - over[2.5], "line": 2.5,
            "p_btts": btts, "confidence": conf, "sample_size": sample,
            "inputs": {
                "model": self.version, "fitted_matches": self.n_fit,
                "league_avg_goals": round(lam, 4),
                "home_attack": round(ah, 4), "home_defence": round(dh, 4), "home_sample": nh,
                "away_attack": round(aa, 4), "away_defence": round(da, 4), "away_sample": na,
                "lambda_home": round(lh, 4), "lambda_away": round(la, 4),
                "home_advantage": 1.10, "rho": -0.045,
            },
        }


# ---------------------------------------------------------------------------
# Basketball — normal margin model (points are not Poisson)
# ---------------------------------------------------------------------------
class BasketballModel:
    version = VERSION_BASKETBALL
    SIGMA_MARGIN = 11.5
    SIGMA_TOTAL = 15.0
    HOME_ADV = 2.4  # points

    def __init__(self, conn, before: str | None = None):
        self.conn = conn
        self.before = before
        self.pf = defaultdict(float)
        self.pa = defaultdict(float)
        self.w = defaultdict(float)
        self.league = [0.0, 0]  # points, games
        self.n_fit = 0
        self._fit()

    def _fit(self):
        rows = _load_finished(self.conn, "basketball", 400, self.before)
        self.n_fit = len(rows)
        for r in rows:
            days = max(0.0, _days(r["kickoff_utc"]))
            w = math.exp(-days / 90.0)
            h, a = r["home_name"], r["away_name"]
            self.pf[h] += r["home_score"] * w
            self.pa[h] += r["away_score"] * w
            self.w[h] += w
            self.pf[a] += r["away_score"] * w
            self.pa[a] += r["home_score"] * w
            self.w[a] += w
            self.league[0] += (r["home_score"] + r["away_score"]) * w
            self.league[1] += 2 * w

    def avg(self):
        return (self.league[0] / self.league[1]) if self.league[1] else 110.0

    def rates(self, team):
        w = self.w.get(team, 0.0)
        if w < 3:
            return None, None, int(w)
        return self.pf[team] / w, self.pa[team] / w, int(w)

    def predict(self, match):
        avg = self.avg()
        oh, dh, nh = self.rates(match["home_name"])
        oa, da, na = self.rates(match["away_name"])
        sample = min(nh, na)
        if oh is None or oa is None:
            # league-average prior with reduced confidence — never a fake edge
            oh = dh = oa = da = avg
            conf = "INSUFFICIENT"
        else:
            conf = "HIGH" if sample >= 12 else "MEDIUM" if sample >= 6 else "LOW"

        exp_home = (oh * da / avg) + self.HOME_ADV / 2
        exp_away = (oa * dh / avg) - self.HOME_ADV / 2
        margin = exp_home - exp_away
        total = exp_home + exp_away

        p_home = 0.5 * (1 + math.erf(margin / (self.SIGMA_MARGIN * math.sqrt(2))))
        p_away = 1 - p_home
        p_over = 0.5 * (1 - math.erf((match.get("line") or 0) / (self.SIGMA_TOTAL * math.sqrt(2)))) if match.get("line") else None

        return {
            "p_home": p_home, "p_draw": 0.0, "p_away": p_away,
            "exp_home": exp_home, "exp_away": exp_away,
            "p_over": None, "p_under": None, "line": None, "p_btts": None,
            "confidence": conf, "sample_size": sample,
            "inputs": {
                "model": self.version, "fitted_matches": self.n_fit,
                "league_avg_points": round(avg, 2),
                "home_points_for": round(oh, 2), "home_points_against": round(dh, 2), "home_sample": nh,
                "away_points_for": round(oa, 2), "away_points_against": round(da, 2), "away_sample": na,
                "expected_margin": round(margin, 2), "expected_total": round(total, 2),
                "sigma_margin": self.SIGMA_MARGIN, "home_advantage": self.HOME_ADV,
            },
        }


# ---------------------------------------------------------------------------
# Ice hockey — Poisson goals, low-scoring, 60-minute draw is a real outcome
# ---------------------------------------------------------------------------
class HockeyModel:
    version = VERSION_HOCKEY
    HOME_ADV = 1.06

    def __init__(self, conn, before: str | None = None):
        self.conn = conn
        self.before = before
        self.gf = defaultdict(float)
        self.ga = defaultdict(float)
        self.w = defaultdict(float)
        self.league = [0.0, 0]
        self.n_fit = 0
        self._fit()

    def _fit(self):
        rows = _load_finished(self.conn, "icehockey", 400, self.before)
        self.n_fit = len(rows)
        for r in rows:
            days = max(0.0, _days(r["kickoff_utc"]))
            w = math.exp(-days / 120.0)
            h, a = r["home_name"], r["away_name"]
            self.gf[h] += r["home_score"] * w
            self.ga[h] += r["away_score"] * w
            self.w[h] += w
            self.gf[a] += r["away_score"] * w
            self.ga[a] += r["home_score"] * w
            self.w[a] += w
            self.league[0] += (r["home_score"] + r["away_score"]) * w
            self.league[1] += 2 * w

    def avg(self):
        return (self.league[0] / self.league[1]) if self.league[1] else 6.0

    def rates(self, team):
        w = self.w.get(team, 0.0)
        if w < 3:
            return None, None, int(w)
        return self.gf[team] / w, self.ga[team] / w, int(w)

    @staticmethod
    def _poisson(k, lam):
        return math.exp(-lam) * lam ** k / math.factorial(k)

    def predict(self, match):
        avg = self.avg()
        gf_h, ga_h, nh = self.rates(match["home_name"])
        gf_a, ga_a, na = self.rates(match["away_name"])
        sample = min(nh, na)
        if gf_h is None or gf_a is None:
            gf_h = ga_h = gf_a = ga_a = avg / 2
            conf = "INSUFFICIENT"
        else:
            conf = "HIGH" if sample >= 12 else "MEDIUM" if sample >= 6 else "LOW"

        lh = max(0.6, min(5.5, (gf_h * ga_a / (avg / 2)) * self.HOME_ADV))
        la = max(0.6, min(5.5, (gf_a * ga_h / (avg / 2))))
        mat = [[self._poisson(i, lh) * self._poisson(j, la) for j in range(9)] for i in range(9)]
        tot = sum(sum(r) for r in mat) or 1.0
        ph = pd_ = pa = 0.0
        over55 = 0.0
        for i in range(9):
            for j in range(9):
                p = mat[i][j] / tot
                if i > j:
                    ph += p
                elif i == j:
                    pd_ += p
                else:
                    pa += p
                if i + j > 5.5:
                    over55 += p
        return {
            "p_home": ph, "p_draw": pd_, "p_away": pa,
            "exp_home": lh, "exp_away": la,
            "p_over": over55, "p_under": 1 - over55, "line": 5.5, "p_btts": None,
            "confidence": conf, "sample_size": sample,
            "inputs": {
                "model": self.version, "fitted_matches": self.n_fit,
                "league_avg_goals": round(avg, 3),
                "home_goals_for": round(gf_h, 3), "home_goals_against": round(ga_h, 3), "home_sample": nh,
                "away_goals_for": round(gf_a, 3), "away_goals_against": round(ga_a, 3), "away_sample": na,
                "lambda_home": round(lh, 3), "lambda_away": round(la, 3),
                "home_advantage": self.HOME_ADV,
            },
        }


def model_for_sport(conn, sport: str, before: str | None = None):
    if sport == "football":
        return FootballModel(conn, before)
    if sport == "basketball":
        return BasketballModel(conn, before)
    if sport == "icehockey":
        return HockeyModel(conn, before)
    raise ValueError(f"no model for sport {sport}")
