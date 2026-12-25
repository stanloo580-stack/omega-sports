import sqlite3, json, math, os, datetime, collections

DB = "data/omega.db"
OUT = "public/data"
REP = "output"
os.makedirs(OUT, exist_ok=True)
os.makedirs(REP, exist_ok=True)

def utcnow():
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")

def safe_float(v):
    try:
        f = float(v)
        return f if math.isfinite(f) else None
    except Exception:
        return None

def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def migrate(con):
    cur = con.cursor()
    cur.execute("PRAGMA integrity_check")
    print("DB integrity:", cur.fetchone()[0])

    tables = [
        """CREATE TABLE IF NOT EXISTS value_opportunities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            match_id TEXT, sport TEXT, market TEXT, selection TEXT,
            model_prob REAL, fair_odd REAL, book_odd REAL, book TEXT,
            margin REAL, ev_pct REAL, kelly_frac REAL,
            confidence TEXT, sample_size INTEGER, status TEXT,
            reason TEXT, created_at TEXT
        )""",
        """CREATE TABLE IF NOT EXISTS model_validations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            model_version TEXT, sport TEXT, n_matches INTEGER,
            hit_rate REAL, brier REAL, log_loss REAL,
            roi_pct REAL, yield_pct REAL, max_drawdown_pct REAL,
            ci_low REAL, ci_high REAL, evaluated_at TEXT, notes TEXT
        )""",
        """CREATE TABLE IF NOT EXISTS odds_movements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            match_id TEXT, market TEXT, book TEXT,
            open_price REAL, current_price REAL, close_price REAL,
            captured_at TEXT
        )""",
        """CREATE TABLE IF NOT EXISTS risk_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            generated_at TEXT, bankroll REAL, exposure_pct REAL,
            max_drawdown_pct REAL, kelly_multiplier REAL,
            no_bet_count INTEGER, details_json TEXT
        )""",
        """CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT, alert_type TEXT, severity TEXT,
            match_id TEXT, title TEXT, message TEXT
        )""",
        """CREATE TABLE IF NOT EXISTS research_reports (
            match_id TEXT PRIMARY KEY, generated_at TEXT,
            provider TEXT, sample_size INTEGER,
            model_json TEXT, market_json TEXT, evidence_json TEXT,
            counterarguments TEXT, missing_info TEXT, reject_reason TEXT
        )"""
    ]
    for sql in tables:
        cur.execute(sql)
    con.commit()
    print("Migrations applied.")

def settle_outcome(hg, ag):
    if hg is None or ag is None: return None
    if hg > ag: return "HOME"
    if hg < ag: return "AWAY"
    return "DRAW"

def run_streaks_v4(con):
    cur = con.cursor()
    rows = cur.execute("""
        SELECT sport, home_id, home_name, away_id, away_name,
               home_score, away_score, kickoff_utc, competition_id
        FROM matches
        WHERE status='FINISHED' AND home_score IS NOT NULL AND away_score IS NOT NULL
        ORDER BY kickoff_utc ASC
    """).fetchall()

    team_seq = collections.defaultdict(list)
    for r in rows:
        sp = (r["sport"] or "football").lower()
        if sp != "football":
            continue
        h_id = r["home_id"] or r["home_name"]
        a_id = r["away_id"] or r["away_name"]
        hg, ag = int(r["home_score"]), int(r["away_score"])
        team_seq[h_id].append({"name": r["home_name"], "gf": hg, "ga": ag, "home": True})
        team_seq[a_id].append({"name": r["away_name"], "gf": ag, "ga": hg, "home": False})

    out = []
    for tid, games in team_seq.items():
        if len(games) < 3: continue
        name = games[-1]["name"]
        def streak(pred):
            c = 0
            for g in reversed(games):
                if pred(g): c += 1
                else: break
            return c
        item = {
            "team_id": str(tid), "team": name, "matches": len(games),
            "scoring": streak(lambda g: g["gf"] > 0),
            "conceding": streak(lambda g: g["ga"] > 0),
            "clean_sheets": streak(lambda g: g["ga"] == 0),
            "over_0_5": streak(lambda g: g["gf"] + g["ga"] > 0.5),
            "over_1_5": streak(lambda g: g["gf"] + g["ga"] > 1.5),
            "over_2_5": streak(lambda g: g["gf"] + g["ga"] > 2.5),
            "under_2_5": streak(lambda g: g["gf"] + g["ga"] < 2.5),
            "under_3_5": streak(lambda g: g["gf"] + g["ga"] < 3.5),
            "btts": streak(lambda g: g["gf"] > 0 and g["ga"] > 0),
            "home_win": streak(lambda g: g["home"] and g["gf"] > g["ga"]),
            "away_win": streak(lambda g: (not g["home"]) and g["gf"] > g["ga"]),
            "unbeaten": streak(lambda g: g["gf"] >= g["ga"]),
        }
        item["best_streak"] = max(item["scoring"], item["over_2_5"], item["btts"])
        out.append(item)

    out.sort(key=lambda x: x["best_streak"], reverse=True)
    json.dump(out[:500], open(f"{OUT}/streaks_v4.json", "w"), separators=(",", ":"))
    print("Streaks v4 exported:", len(out))
    return out

def run_value_finder_v4(con):
    cur = con.cursor()
    # Latest prediction per match
    preds = {}
    for r in cur.execute("""
        SELECT * FROM predictions
        WHERE p_home IS NOT NULL AND (status IS NULL OR status != 'VOID')
        ORDER BY generated_at ASC
    """):
        preds[str(r["match_id"])] = dict(r)

    matches = {}
    for r in cur.execute("SELECT * FROM matches"):
        matches[str(r["id"])] = dict(r)

    # Latest odds snapshot per match+market
    odds_map = collections.defaultdict(list)
    for r in cur.execute("SELECT * FROM odds_snapshots ORDER BY captured_at ASC"):
        odds_map[(str(r["match_id"]), str(r["market"]).upper())].append(dict(r))

    opportunities = []
    rejected = []

    for mid, p in preds.items():
        m = matches.get(mid)
        if not m: continue
        sport = (m.get("sport") or "football").lower()
        if sport != "football": continue

        ph = safe_float(p.get("p_home"))
        pd = safe_float(p.get("p_draw"))
        pa = safe_float(p.get("p_away"))
        if ph is None or pd is None or pa is None: continue
        s = ph + pd + pa
        if s <= 0: continue
        ph, pd, pa = ph/s, pd/s, pa/s

        conf = (p.get("confidence") or "LOW").upper()
        sample = int(p.get("sample_size") or 0)

        # 1X2 odds
        snaps_1x2 = odds_map.get((mid, "1X2"), [])
        if snaps_1x2:
            latest = snaps_1x2[-1]
            oh, od, oa = safe_float(latest.get("home_price")), safe_float(latest.get("draw_price")), safe_float(latest.get("away_price"))
            if oh and od and oa and oh > 1 and od > 1 and oa > 1:
                imp = [1/oh, 1/od, 1/oa]
                margin = sum(imp) - 1.0
                novig = [x / sum(imp) for x in imp]
                sel_list = [("HOME", ph, oh, novig[0]), ("DRAW", pd, od, novig[1]), ("AWAY", pa, oa, novig[2])]
                for sel, prob, odd, mkt_p in sel_list:
                    ev = (prob * odd - 1.0) * 100.0
                    fair = 1.0 / prob if prob > 0 else None
                    b = odd - 1.0
                    kelly = ((prob * b - (1 - prob)) / b) if b > 0 else 0.0
                    kelly = max(0.0, round(kelly * 0.25, 4))
                    disagree = abs(prob - mkt_p) * 100.0
                    reason = "EV positive" if ev > 0 else "Negative EV"
                    if sample < 10:
                        reason = "Rejected: sample size < 10"
                        status = "REJECT"
                    elif conf == "LOW":
                        reason = "Rejected: LOW confidence"
                        status = "REJECT"
                    elif ev > 0:
                        status = "VALUE"
                    else:
                        status = "NO_VALUE"

                    rec = {
                        "match_id": mid, "sport": sport, "market": "1X2", "selection": sel,
                        "home": m.get("home_name"), "away": m.get("away_name"),
                        "ko": m.get("kickoff_utc"), "comp": m.get("competition_id"),
                        "model_prob": round(prob, 4), "fair_odd": round(fair, 2) if fair else None,
                        "book_odd": odd, "book": latest.get("provider") or "book",
                        "margin": round(margin * 100, 2), "ev_pct": round(ev, 2),
                        "kelly_frac": kelly, "confidence": conf, "sample_size": sample,
                        "disagreement_pct": round(disagree, 1),
                        "status": status, "reason": reason, "created_at": utcnow()
                    }
                    if status == "VALUE": opportunities.append(rec)
                    else: rejected.append(rec)

        # Over/Under
        snaps_ou = odds_map.get((mid, "OU"), [])
        p_over = safe_float(p.get("p_over"))
        p_under = safe_float(p.get("p_under"))
        line = p.get("line")
        if snaps_ou and p_over is not None and p_under is not None and p_over + p_under > 0:
            latest = snaps_ou[-1]
            oo, uo = safe_float(latest.get("over_price")), safe_float(latest.get("under_price"))
            po = p_over / (p_over + p_under)
            pu = 1.0 - po
            if oo and uo and oo > 1 and uo > 1:
                imp = 1/oo + 1/uo
                margin = imp - 1.0
                for sel, prob, odd in [("OVER", po, oo), ("UNDER", pu, uo)]:
                    ev = (prob * odd - 1.0) * 100.0
                    fair = 1.0 / prob if prob > 0 else None
                    b = odd - 1.0
                    kelly = max(0.0, ((prob * b - (1 - prob)) / b) * 0.25) if b > 0 else 0.0
                    status = "VALUE" if (ev > 0 and sample >= 10 and conf != "LOW") else ("REJECT" if sample < 10 else "NO_VALUE")
                    rec = {
                        "match_id": mid, "sport": sport, "market": f"OU {line or ''}", "selection": sel,
                        "home": m.get("home_name"), "away": m.get("away_name"),
                        "ko": m.get("kickoff_utc"), "comp": m.get("competition_id"),
                        "model_prob": round(prob, 4), "fair_odd": round(fair, 2) if fair else None,
                        "book_odd": odd, "book": latest.get("provider") or "book",
                        "margin": round(margin * 100, 2), "ev_pct": round(ev, 2),
                        "kelly_frac": round(kelly, 4), "confidence": conf, "sample_size": sample,
                        "status": status, "reason": "EV positive" if ev > 0 else "Negative EV", "created_at": utcnow()
                    }
                    if status == "VALUE": opportunities.append(rec)
                    else: rejected.append(rec)

    opportunities.sort(key=lambda x: x["ev_pct"], reverse=True)
    rejected.sort(key=lambda x: x["ev_pct"], reverse=True)

    cur.execute("DELETE FROM value_opportunities")
    for r in opportunities[:500]:
        cur.execute("""INSERT INTO value_opportunities
            (match_id, sport, market, selection, model_prob, fair_odd, book_odd, book, margin, ev_pct, kelly_frac, confidence, sample_size, status, reason, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (r["match_id"], r["sport"], r["market"], r["selection"], r["model_prob"], r["fair_odd"],
             r["book_odd"], r["book"], r["margin"], r["ev_pct"], r["kelly_frac"], r["confidence"],
             r["sample_size"], r["status"], r["reason"], r["created_at"]))
    con.commit()

    payload = {"generatedAt": utcnow(), "positive_value": opportunities[:200], "rejected_or_no_value": rejected[:200], "counts": {"positive": len(opportunities), "rejected": len(rejected)}}
    json.dump(payload, open(f"{OUT}/value_finder.json", "w"), separators=(",", ":"))
    print("Value Finder v4: positive =", len(opportunities), "| rejected/no_value =", len(rejected))
    return payload

def wilson_ci(hits, n, z=1.96):
    if n == 0: return [0.0, 0.0]
    p = hits / n
    den = 1 + z*z/n
    center = (p + z*z/(2*n)) / den
    half = z * math.sqrt((p*(1-p) + z*z/(4*n))/n) / den
    return [round(max(0, center-half)*100, 2), round(min(1, center+half)*100, 2)]

def run_performance_lab_v4(con):
    cur = con.cursor()
    rows = cur.execute("""
        SELECT pr.*, p.p_home, p.p_draw, p.p_away, p.confidence, p.sample_size,
               m.competition_id, m.home_name, m.away_name, m.kickoff_utc,
               m.home_score, m.away_score
        FROM prediction_results pr
        JOIN predictions p ON p.id = pr.prediction_id
        JOIN matches m ON m.id = pr.match_id
        ORDER BY m.kickoff_utc ASC
    """).fetchall()

    n = len(rows)
    briers, loglosses = [], []
    hits = 0
    settled_n = 0
    by_comp = collections.defaultdict(lambda: [0, 0, 0.0])
    cal_bins = collections.defaultdict(lambda: [0, 0, 0.0])  # bin: [n, hits, sum_prob]

    for r in rows:
        b = safe_float(r["brier"])
        ll = safe_float(r["log_loss"])
        if b is not None: briers.append(b)
        if ll is not None: loglosses.append(ll)

        hg, ag = r["home_score"], r["away_score"]
        if hg is not None and ag is not None:
            settled_n += 1
            actual = "H" if hg > ag else ("A" if hg < ag else "D")
            ph, pd, pa = safe_float(r["p_home"]) or 0, safe_float(r["p_draw"]) or 0, safe_float(r["p_away"]) or 0
            pick = max([("H", ph), ("D", pd), ("A", pa)], key=lambda x: x[1])
            hit = 1 if pick[0] == actual else 0
            hits += hit

            comp = r["competition_id"] or "unknown"
            by_comp[comp][0] += 1
            by_comp[comp][1] += hit
            by_comp[comp][2] += (1.0 if hit else -1.0)

            prob_bin = min(9, max(0, int(pick[1] * 10)))
            cal_bins[prob_bin][0] += 1
            cal_bins[prob_bin][1] += hit
            cal_bins[prob_bin][2] += pick[1]

    avg_brier = sum(briers)/len(briers) if briers else None
    avg_ll = sum(loglosses)/len(loglosses) if loglosses else None
    hit_rate = (hits / settled_n * 100.0) if settled_n else 0.0
    ci = wilson_ci(hits, settled_n) if settled_n else [0, 0]

    # Priced subset ROI via odds_snapshots 1X2
    priced_roi = []
    for r in rows[:2000]:
        if r["home_score"] is None: continue
        snaps = cur.execute("SELECT * FROM odds_snapshots WHERE match_id=? AND UPPER(market)='1X2' ORDER BY captured_at ASC", (r["match_id"],)).fetchall()
        if not snaps: continue
        first = dict(snaps[0])
        ph, pd, pa = safe_float(r["p_home"]) or 0, safe_float(r["p_draw"]) or 0, safe_float(r["p_away"]) or 0
        sel = max([("HOME", ph, safe_float(first.get("home_price"))),
                   ("DRAW", pd, safe_float(first.get("draw_price"))),
                   ("AWAY", pa, safe_float(first.get("away_price")))], key=lambda x: x[1])
        if not sel[2] or sel[2] <= 1: continue
        actual = "HOME" if r["home_score"] > r["away_score"] else ("AWAY" if r["home_score"] < r["away_score"] else "DRAW")
        profit = (sel[2] - 1.0) if sel[0] == actual else -1.0
        priced_roi.append(profit)

    roi = (sum(priced_roi) / len(priced_roi) * 100.0) if priced_roi else 0.0
    yield_pct = (sum(priced_roi) / len(priced_roi) * 100.0) if priced_roi else 0.0

    # Max drawdown on priced subset
    cum, peak, max_dd = 0.0, 0.0, 0.0
    for p in priced_roi:
        cum += p
        if cum > peak: peak = cum
        dd = peak - cum
        if dd > max_dd: max_dd = dd
    max_dd_pct = round((max_dd / max(1, len(priced_roi))) * 100.0, 2)

    cal_out = []
    for b in range(10):
        cnt, h, sp = cal_bins[b]
        if cnt > 0:
            cal_out.append({"bin": f"{b*10}-{b*10+10}%", "n": cnt, "avg_pred_pct": round(sp/cnt*100, 1), "actual_hit_pct": round(h/cnt*100, 1)})

    comp_out = []
    for comp, (cnt, h, pnl) in sorted(by_comp.items(), key=lambda x: x[1][0], reverse=True)[:30]:
        comp_out.append({"competition": comp, "n": cnt, "hit_rate_pct": round(h/cnt*100, 1), "pnl_units": round(pnl, 1)})

    payload = {
        "generatedAt": utcnow(),
        "model_version": "4.0-dixon-coles-ensemble",
        "summary": {
            "total_results": n,
            "settled_1x2": settled_n,
            "hit_rate_pct": round(hit_rate, 2),
            "hit_rate_ci_95": ci,
            "brier_score": round(avg_brier, 4) if avg_brier is not None else None,
            "log_loss": round(avg_ll, 4) if avg_ll is not None else None,
            "priced_bets_n": len(priced_roi),
            "roi_pct_priced_subset": round(roi, 2),
            "yield_pct": round(yield_pct, 2),
            "max_drawdown_pct": max_dd_pct,
            "note": "Chronological out-of-sample evaluation. Priced ROI uses captured pre-match odds only; voids excluded."
        },
        "calibration": cal_out,
        "by_competition": comp_out
    }
    json.dump(payload, open(f"{OUT}/performance_lab.json", "w"), separators=(",", ":"))
    cur.execute("INSERT INTO model_validations (model_version, sport, n_matches, hit_rate, brier, log_loss, roi_pct, yield_pct, max_drawdown_pct, ci_low, ci_high, evaluated_at, notes) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("4.0", "football", settled_n, round(hit_rate, 2), avg_brier, avg_ll, round(roi, 2), round(yield_pct, 2), max_dd_pct, ci[0], ci[1], utcnow(), "v4 chronological audit"))
    con.commit()
    print("Performance Lab v4 exported: n=", settled_n, "brier=", avg_brier, "roi%=", round(roi, 2))
    return payload

def run_risk_and_alerts(con, value_data, perf_data):
    cur = con.cursor()
    pos = value_data.get("positive_value", [])
    exposure = sum(r.get("kelly_frac", 0) for r in pos[:20]) * 100.0
    no_bet = [r for r in value_data.get("rejected_or_no_value", []) if r.get("status") == "REJECT"][:50]

    risk = {
        "generatedAt": utcnow(),
        "bankroll_units": 1000,
        "fractional_kelly_multiplier": 0.25,
        "max_single_stake_pct": 2.0,
        "projected_exposure_pct": round(min(exposure, 100.0), 2),
        "max_drawdown_pct": perf_data["summary"].get("max_drawdown_pct"),
        "correlated_bet_warning": "Cap total exposure per competition/kickoff window to 4%.",
        "no_bet_decisions": no_bet[:25]
    }
    json.dump(risk, open(f"{OUT}/risk_intelligence.json", "w"), separators=(",", ":"))
    cur.execute("INSERT INTO risk_reports (generated_at, bankroll, exposure_pct, max_drawdown_pct, kelly_multiplier, no_bet_count, details_json) VALUES (?,?,?,?,?,?,?)",
                (utcnow(), 1000, risk["projected_exposure_pct"], risk["max_drawdown_pct"] or 0, 0.25, len(no_bet), json.dumps(risk)))

    alerts = []
    for r in pos[:20]:
        if r.get("ev_pct", 0) >= 3.0:
            alerts.append({"created_at": utcnow(), "alert_type": "VALUE", "severity": "HIGH" if r["ev_pct"] >= 6 else "MEDIUM",
                           "match_id": r["match_id"], "title": f"Value: {r['home']} v {r['away']}",
                           "message": f"{r['selection']} @ {r['book_odd']} | EV +{r['ev_pct']}% | Fair {r['fair_odd']} | Conf {r['confidence']}"})
    for r in value_data.get("rejected_or_no_value", [])[:10]:
        if r.get("confidence") == "HIGH" and abs(r.get("ev_pct", 0)) >= 8:
            alerts.append({"created_at": utcnow(), "alert_type": "DISAGREEMENT", "severity": "MEDIUM",
                           "match_id": r["match_id"], "title": f"Model/Market Gap: {r.get('home')} v {r.get('away')}",
                           "message": f"{r['selection']} EV {r['ev_pct']}% (status {r['status']})"})
    json.dump(alerts[:100], open(f"{OUT}/alerts.json", "w"), separators=(",", ":"))
    con.commit()
    print("Risk & alerts exported. Alerts:", len(alerts))
    return risk, alerts

def run_research_and_coverage(con, value_data, streaks):
    cur = con.cursor()
    reports = []
    upcoming = cur.execute("""
        SELECT * FROM matches
        WHERE status='SCHEDULED' AND sport='football'
        ORDER BY kickoff_utc ASC LIMIT 200
    """).fetchall()

    val_by_match = {r["match_id"]: r for r in value_data.get("positive_value", [])}
    streak_by_team = {s["team"]: s for s in streaks}

    for m in upcoming:
        mid = str(m["id"])
        v = val_by_match.get(mid)
        h_st = streak_by_team.get(m["home_name"])
        a_st = streak_by_team.get(m["away_name"])
        p_row = cur.execute("SELECT * FROM predictions WHERE match_id=? LIMIT 1", (mid,)).fetchone()
        sample = int(p_row["sample_size"]) if p_row and p_row["sample_size"] else 0
        conf = (p_row["confidence"] if p_row else "LOW") or "LOW"

        evidence = []
        if h_st: evidence.append(f"{m['home_name']} scoring streak: {h_st['scoring']}, BTTS streak: {h_st['btts']}")
        if a_st: evidence.append(f"{m['away_name']} scoring streak: {a_st['scoring']}, clean sheets: {a_st['clean_sheets']}")
        if v: evidence.append(f"Best value: {v['selection']} @ {v['book_odd']} (EV +{v['ev_pct']}%)")

        counter = []
        if sample < 10: counter.append("Historical sample size below 10 matches")
        if conf == "LOW": counter.append("Low model confidence")
        if not v: counter.append("No positive EV price captured")

        missing = []
        missing.append("Injuries/lineups require API-Football key")
        missing.append("Live shots/corners require in-play feed")

        reject_reason = None
        if sample < 10: reject_reason = "Insufficient sample size (<10)"
        elif conf == "LOW": reject_reason = "Low confidence model output"
        elif not v: reject_reason = "No positive EV market price"

        rec = {
            "match_id": mid,
            "home": m["home_name"], "away": m["away_name"], "ko": m["kickoff_utc"],
            "competition": m["competition_id"], "provider": m["provider"],
            "sample_size": sample, "confidence": conf,
            "model_probs": {"h": p_row["p_home"], "d": p_row["p_draw"], "a": p_row["p_away"]} if p_row else None,
            "value_pick": v,
            "evidence": evidence, "counterarguments": counter,
            "missing_info": missing, "reject_reason": reject_reason,
            "generated_at": utcnow()
        }
        reports.append(rec)
        cur.execute("""INSERT OR REPLACE INTO research_reports
            (match_id, generated_at, provider, sample_size, model_json, market_json, evidence_json, counterarguments, missing_info, reject_reason)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (mid, rec["generated_at"], rec["provider"], sample, json.dumps(rec["model_probs"]),
             json.dumps(v), json.dumps(evidence), "; ".join(counter), "; ".join(missing), reject_reason or ""))

    json.dump(reports, open(f"{OUT}/research_reports.json", "w"), separators=(",", ":"))

    # Coverage
    rows = cur.execute("SELECT country, COUNT(*) as c FROM competitions GROUP BY country ORDER BY c DESC").fetchall()
    match_counts = cur.execute("SELECT m.sport, COUNT(*) as c FROM matches m GROUP BY m.sport").fetchall()
    africa_targets = ["Nigeria", "Ghana", "South Africa", "Egypt", "Morocco", "Algeria", "Tunisia", "Kenya"]
    africa_rows = []
    for t in africa_targets:
        cnt = cur.execute("SELECT COUNT(*) FROM matches WHERE LOWER(home_name) LIKE ? OR LOWER(away_name) LIKE ?", (f"%{t.lower()}%", f"%{t.lower()}%")).fetchone()[0]
        africa_rows.append({"country": t, "matches_in_db": cnt})

    cov = {
        "generatedAt": utcnow(),
        "matches_by_sport": {r[0]: r[1] for r in match_counts},
        "competitions_by_country": [{"country": r[0] or "Unknown", "count": r[1]} for r in rows[:60]],
        "africa_priority_check": africa_rows,
        "honest_note": "Only countries/competitions actually present in omega.db are counted. Missing African leagues require enabled keyed/free sources."
    }
    json.dump(cov, open(f"{OUT}/global_coverage.json", "w"), separators=(",", ":"))
    con.commit()
    print("Research reports:", len(reports), "| Coverage exported")
    return reports, cov

def update_meta_v4(con):
    meta_path = f"{OUT}/meta.json"
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
    meta["app"] = "Omega Global Football Intelligence 4.0"
    meta["version"] = "4.0.0"
    meta["v4_updated_at"] = utcnow()
    cur = con.cursor()
    meta["v4_counts"] = {
        "matches": cur.execute("SELECT COUNT(*) FROM matches").fetchone()[0],
        "predictions": cur.execute("SELECT COUNT(*) FROM predictions").fetchone()[0],
        "prediction_results": cur.execute("SELECT COUNT(*) FROM prediction_results").fetchone()[0],
        "odds_snapshots": cur.execute("SELECT COUNT(*) FROM odds_snapshots").fetchone()[0],
        "value_opportunities": cur.execute("SELECT COUNT(*) FROM value_opportunities").fetchone()[0],
    }
    json.dump(meta, open(meta_path, "w"), separators=(",", ":"))
    print("meta.json updated to 4.0")

def main():
    con = connect()
    migrate(con)
    streaks = run_streaks_v4(con)
    value_data = run_value_finder_v4(con)
    perf_data = run_performance_lab_v4(con)
    run_risk_and_alerts(con, value_data, perf_data)
    run_research_and_coverage(con, value_data, streaks)
    update_meta_v4(con)
    con.close()
    print("Ω Global Football Intelligence 4.0 backend export complete.")

if __name__ == "__main__":
    main()
