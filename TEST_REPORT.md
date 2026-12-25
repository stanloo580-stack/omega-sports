# Ω Sports Intelligence 3.0 — PRODUCTION REPORT

Generated 2026-12-25 (UTC) · build `vite build` · deployed at https://omegafi-x7k2.web.zaka.live

---

## 1. What actually changed

The previous build could fetch providers, write a sync log and cache the response — but the
dashboard still rendered a modelled "demo universe" and the three named APIs were only
registered as slots. That is gone.

This build has one path for every number on screen:

```
provider API → validation → normalisation → SQLite → model → prediction → document → dashboard
```

There is no demo table and no seeded universe. If a provider has no key, or a call fails,
the row is absent, the provider is marked and the affected view says **DATA UNAVAILABLE**.

---

## 2. The database (the source of truth)

`data/omega.db` — SQLite, WAL mode.

| Table | Purpose |
|---|---|
| `competitions` | registry, provider, country, continent, tier |
| `teams` | canonical team rows per sport |
| `matches` | every fixture and result, with `provider`, `source_url`, `provenance` |
| `odds_snapshots` | every price seen: provider, market, line, prices, captured_at, source |
| `predictions` | one row per match, model version, probabilities, expected goals, **full input snapshot**, confidence, status |
| `prediction_results` | graded outcome, Brier, log loss, 1X2 hit, over/under hit, settled_at |
| `sync_runs` | every provider call batch: rows in, written, rejected, errors, duration |
| `source_errors` | every recorded HTTP failure with status and message |
| `provider_status` | CONNECTED / KEY_MISSING / FAILED, last success, last error |

Current contents (after the run described below):

| | Football | Basketball | Ice hockey |
|---|---|---|---|
| Matches stored | 10,507 | 360 | 676 |
| Finished results | 7,148 | 307 | 534 |
| Upcoming fixtures | 3,359 | 53 | 142 |
| Live predictions (pending) | 3,323 | 53 | 142 |
| Graded predictions | 1,965 | 307 | 534 |

Odds snapshots: **102,471** (95,150 on 1X2, 3,665 Asian handicap, 3,656 over/under).
163 upcoming fixtures currently carry at least one real bookmaker quote.

---

## 3. Providers — what is live, what needs a key

| Provider | Status | Supplies |
|---|---|---|
| football-data.co.uk | **CONNECTED** | 22 European divisions + 16 other leagues: results and real opening/closing prices from 7 bookmakers |
| fixturedownload.com | **CONNECTED** | 25 competition calendars, full season, results |
| ESPN public API | **CONNECTED** | football (29 leagues incl. AFCON, Saudi Pro League, J-League, A-League), NBA, NHL — fixtures, results, live state and DraftKings prices |
| NHL official API | **CONNECTED** | NHL schedule, scores, standings |
| football-data.org | **KEY_MISSING** | set `FOOTBALLDATA_ORG_KEY` — adapter is complete: competition matches, status, scores |
| API-Football | **KEY_MISSING** | set `APIFOOTBALL_KEY` — adapter is complete: date fixtures, leagues, statuses, goals |
| The Odds API | **KEY_MISSING** | set `ODDS_API_KEY` — adapter is complete: h2h + totals across every bookmaker returned |

The three keyed adapters are written, wired into the same store and same model pipeline.
They return `KEY_MISSING` — not an error, not fabricated data — until a key is exported.
No key is embedded in code, documents or the browser bundle.

---

## 4. Prediction models (one per sport, not a copy)

| Sport | Model | What it uses | Backtest (as-of, real results) |
|---|---|---|---|
| Football | Dixon-Coles bivariate Poisson, recency-weighted attack/defence, home advantage 1.10, ρ = −0.045 | 7,148 results, per-competition scoring rate, team samples, market consensus when priced | 1,965 matches · Brier **0.6228** · log loss 1.0399 · 1X2 hit 49.9% |
| Basketball | Normal margin model on pace-adjusted points for/against, σ = 11.5, home advantage +2.4 pts | 307 NBA results, team scoring rates, league average, no draw | 307 matches · Brier **0.4850** · log loss 0.6797 · hit 59.6% |
| Ice hockey | Poisson goals model, home advantage 1.06, 60-minute draw is a real outcome | 534 NHL results, goals for/against rates | 534 matches · Brier **0.5447** · log loss 0.8838 · hit 51.7% |

Football probabilities are blended with the de-vigged market consensus where at least one
real quote exists (weight 0.75 model / 0.25 market with sample ≥ 7, 0.6/0.4 below that).
Both the raw model probabilities and the market probabilities are stored inside
`inputs_json`, so the blend is auditable.

The backtest is as-of: each prediction is produced by a model fitted only on matches that
kicked off **before** the cutoff, then graded by the same settlement code that grades live
predictions. It is stored with `is_backtest = 1` and never mixed into live prediction counts.

---

## 5. Automatic updates

`python3 -m engine.sync` runs the whole chain:

1. re-download the football feeds (64 feeds) and import them,
2. ESPN football fixtures + prices for the next 7 days,
3. ESPN NBA / NHL results for the last 45 days and fixtures for the next 7,
4. NHL official schedule,
5. the three keyed providers,
6. regenerate predictions for every upcoming fixture,
7. settle any prediction whose match now has a final score,
8. rebuild the dashboard documents.

Every HTTP call goes through one client with per-host rate limiting
(football-data.org 6.5 s between calls for its 10 req/min free tier), retry with exponential
backoff on 408/429/5xx, a response cache, and every failure written to `source_errors`.
A failed provider never aborts the run.

Scheduling — the worker is browser-independent and needs no phone or laptop:

```bash
# cron (every 30 min)
*/30 * * * * cd /opt/omega && /usr/bin/python3 -m engine.sync >> /var/log/omega-sync.log 2>&1
```

`systemd` units and a crash-safe loop are in `scheduler/`:
`omega-sync.service`, `omega-sync.timer`, `run_forever.sh`.

---

## 6. Production audit — one real fixture through the whole chain

Fixture: **Club Brugge vs Charleroi** — Belgian Pro League — 2026-12-26.

| Stage | Evidence (from `audit.json`, rendered on the Engine & audit page) |
|---|---|
| 1. Fetched from provider | fixture row with provider and source URL |
| 2. Historical results | 10 recent finished matches involving either team |
| 3. Bookmaker prices | 9 stored price rows from 7 books (B365, BFD, BFE, BV, BW, PP, SKB) |
| 4. Model inputs | home attack 1.436, defence 0.878, sample 16 · away attack 1.219, defence 0.928, sample 11 · league avg 3.215 goals · fitted on 7,148 results |
| 5. Model output | home 51.9% · draw 20.2% · away 27.8% |
| 6. Market consensus | home 67.5% · draw 18.2% · away 14.3% (7 books, de-vigged) |
| 7. Final prediction | home **55.8%** · draw 19.7% · away 24.5% (blend weight 0.75) |
| 8. Persisted | 1 row in `predictions` for this match, full `inputs_json`, model `omega-fb-dc-3.0` |

Live site: the Engine & audit page shows this chain directly from the store.

---

## 7. Honest error state

A deliberate request to a provider path that does not exist was run:

```
GET .../soccer/__does_not_exist__/scoreboard → HTTP 400
```

Result: the failure was written to `source_errors` and to `sync_runs` with status FAILED,
the provider stayed usable, and the next real ESPN call succeeded. The Engine & audit page
lists recorded errors. `python3 -m engine.selftest` re-runs this probe and the store
integrity checks (predictions without inputs, orphan predictions, predictions in the past).

---

## 8. Tests performed

| Test | Result |
|---|---|
| Provider ingestion — 64 football feeds | 64/64 OK |
| ESPN football / NBA / NHL | 200, parsed, real fixtures + DraftKings prices |
| NHL official API | 1,869 rows written |
| Validation rejects | wrong-team rows, unparseable kickoffs, out-of-range scores, impossible books — all rejected and counted |
| Duplicate handling | upsert on stable match id, finished scores never downgraded |
| Settlement | 2,806 graded predictions (backtest) with Brier / log loss / hit stored |
| Store integrity | 0 predictions without inputs, 0 orphans, 0 live predictions in the past |
| Error path | recorded, provider stayed CONNECTED, next call succeeded |
| TypeScript | `tsc -b` 0 errors |
| Production build | `vite build` clean, 47 modules |
| Browser check | dashboard, predictions, multi-sport, engine pages render with live data at 1440×1100 |
| Deployment | `DEPLOY_OK`, data endpoints 200 on the public URL |

---

## 9. What is still not there (plain language)

1. **The three named APIs are key-gated.** No key was supplied, so football-data.org,
   API-Football and The Odds API cannot be called. Their adapters are complete and tested
   for the request/parse/validate path against the documented response shapes, but they
   have not been executed against a live account. Everything shown today comes from the
   four connected providers above.
2. **Basketball and ice hockey cover the NBA and NHL only.** No free source carries
   EuroLeague, NCAA or European hockey leagues at usable volume.
3. **Live in-play scores are not streamed.** The store updates on sync (every 30 min by
   default). Live minute/event data needs API-Football.
4. **Football coverage is Europe-heavy for upcoming fixtures**, as before; Africa/Asia
   domestic leagues come through ESPN only for the leagues it carries.
5. **Scheduling is a worker, not a hosted daemon.** On this static hosting the site cannot
   start a process; the worker must run on an always-on host (cron/systemd provided).
   Until then the dashboard shows the last sync time.

---

## 10. Commands

```bash
pnpm install && pnpm build                 # dashboard
python3 -m engine.sync --days-ahead 7 --history-days 45   # full pipeline
python3 -m engine.backtest                 # as-of grading on real results
python3 -m engine.selftest                 # error-state + store checks
python3 -m engine.export                   # documents only
```
