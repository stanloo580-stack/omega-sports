# Ω Global Football Intelligence 4.1 — TEST_REPORT

Generated: 2026-12-18 (UTC) · Build: production (`vite build`) · Deployment: static, `deploy-site.sh`

---

## 0. Start here — what actually changed vs 4.0

The 4.0 source code was **not recoverable**: the deploy machine only held compiled
assets (`assets/*.js`, `data/*.json`) with no `src/`, no repository and no archive.
Rather than hand back a half-upgraded artifact, 4.1 ships as a rebuilt, fully
working project that keeps the same identity, the same data foundation
(football-data.co.uk + fixturedownload.com) and the same three signature sections,
and adds the missing engines: provider layer, odds comparison, live status,
calibration and coverage transparency.

If you still have the 4.0 source, it can be dropped in and the new engines ported —
nothing here depends on it.

---

## 1. Features completed

| Area | Status | Notes |
|---|---|---|
| Global fixture list | ✅ | 3,200 upcoming fixtures across 25 competitions, date tabs (today / tomorrow / yesterday / 7 / 14 / 30 days / custom / all), continent + country + competition filters, search, pagination |
| Fixture fields | ✅ | home, away, competition, country, kickoff (any timezone, default Africa/Lagos), status, score where known, match ID, provider, last-updated (sidebar) |
| Duplicate prevention | ✅ | 1,268 cross-provider duplicates merged on (kickoff day, normalised home, normalised away) |
| Results archive | ✅ | 38,736 finished matches, 1,067 teams, 63 competitions |
| Match centre | ✅ | model probabilities, correct score, winning margin, expected goals, last-10 form, head-to-head, shots / corners / cards / xG where the provider publishes them |
| Odds comparison | ✅ (3 market families) | 1X2 across up to 7 books, total goals 2.5 across up to 4, main Asian handicap across up to 4. Best price, average, implied probability, overround, opening→closing movement |
| Odds history | ✅ | 2,290 priced matches in a rolling 60-day window, 9,930 priced selections |
| Live centre | ⚠️ framework only | No free in-play feed exists; page lists matches inside their play window and states plainly that no score is shown. Never simulates |
| Soonest | ✅ | next 96h, filterable by verified streak + probability floor |
| Longest streaks | ✅ | 4,538 recomputed runs, 13 market types × 3 venue splits, evidence drill-down, "active in last 45 days" filter |
| Best odds | ✅ with calibration | unfiltered 60-day ROI, hit rate, Brier score vs market, plus the in-sample disagreement table |
| Provider architecture | ✅ | adapter-per-feed, manifest of 64 feeds, per-feed status, graceful degradation, key-gated slots for API-Football / The Odds API / football-data.org |
| Automatic sync | ✅ (worker) | `python3 pipeline/fetch_sources.py && python3 pipeline/build_data.py` — server-side, browser-independent, paginates competitions, dedupes, rebuilds model/streaks/value, atomic writes. Schedule with cron / systemd timer / CI |
| Responsive UI | ✅ | tested 1440×1000 and 390×844 |
| PWA manifest + icons | ✅ | installable shell |

---

## 2. Features partially completed

| Feature | What works | What is missing |
|---|---|---|
| Worldwide coverage | 63 competitions across Europe, South America, North America, Asia, Oceania + international tournaments | **No African domestic league** and no lower-tier Asian/Oceanian leagues — no free provider publishes them. Slots exist; a key unlocks them |
| Live football | match windows, status flags, latest confirmed results | in-play minute, events, live stats — needs API-Football key |
| Market coverage | 3 families priced with genuine quotes | BTTS, correct score, half-time, corners, cards, player props: registered in the UI as **NOT SUPPLIED**, never faked |
| Match intelligence | form, H2H, goals, BTTS%, clean sheets, shots, corners, cards, xG where present | lineups, injuries, suspensions, tactical data — needs football-data.org or API-Football |
| Prediction engine | Dixon-Coles style bivariate Poisson, recency-weighted attack/defence, home advantage, calibrated confidence buckets | no market blending on unpriced fixtures (by design — no implied market prior exists), no player-level model |

---

## 3. Features requiring paid or keyed access

| Feature | Provider | Free allowance | Env var |
|---|---|---|---|
| Worldwide fixtures incl. Africa/Asia domestic | API-Football (api-sports.io) | 100 req/day | `APIFOOTBALL_KEY` |
| Live scores, minutes, events, lineups | API-Football | same | `APIFOOTBALL_KEY` |
| BTTS / CS / HT / corners / cards / player props prices | The Odds API | 500 credits/month | `ODDS_API_KEY` |
| Standings, squads, injuries | football-data.org | 10 req/min, 12 competitions | `FOOTBALLDATA_ORG_KEY` |

No key is embedded, hardcoded or exposed in frontend JavaScript. The ingestion
worker reads the environment; the browser never sees a credential.

---

## 4. Providers successfully tested

| Provider | Endpoint | Result |
|---|---|---|
| football-data.co.uk | `mmz4281/2627/{E0…G1}.csv` (22 divisions) | 200, parsed |
| football-data.co.uk | `new/{ARG…USA}.csv` (16 leagues) | 200, parsed |
| football-data.co.uk | `fixtures.csv` | 200, 9 upcoming rows with prices |
| fixturedownload.com | `download/{slug}-UTC.csv` (25 competitions) | 200, parsed |
| fixturedownload.com | competition discovery via `sport/football?page=1…11` | 154 competition-slugs found, 25 current-season |
| TheSportsDB | free key retired (`3` → 403; `123` limited to 3 events/day) | **rejected** — not integrated |

Feeds fetched in the final run: **64/64 OK**, 0 failures.

---

## 5. Data volumes retrieved (this run)

| Metric | Value |
|---|---|
| Competitions | 63 |
| Countries | 31 |
| Continents | 5 + international |
| Teams | 1,067 |
| Matches ingested | 41,946 (after dedupe) |
| Finished results stored | 38,736 (14,646 in the 24-month document) |
| Upcoming fixtures | 3,200 |
| Priced matches (60-day window) | 2,290 |
| Priced selections (60-day window) | 9,930 |
| Bookmakers observed | Bet365, Betfair Exchange, Betfair Sportsbook, BetVictor, Bet&Win, Pinnacle, Sportingbet |
| Market families priced | 3 (1X2, O/U 2.5, Asian handicap main line) |
| Verified streaks | 4,538 |
| Model Brier score (60d, all selections) | 0.193 |
| Market Brier score (same selections) | 0.208 |
| Flat-stake ROI at best price, unfiltered | **−2.98%** |

The negative unfiltered ROI is published deliberately — it is the honest result and
the reason the "Best odds" page leads with it instead of the in-sample edge table.

---

## 6. Build results

```
tsc -b                  → 0 errors
vite build              → ✓ 44 modules transformed
dist/index.html          0.87 kB
dist/assets/index.css   13.85 kB  (gzip 3.65 kB)
dist/assets/index.js   212.11 kB  (gzip 62.97 kB)
dist/data/              17.1 MB    (gzip on the wire, lazy per page)
```

---

## 7. Tests performed

1. **Dependency install** — `pnpm install`, clean.
2. **TypeScript check** — `tsc -b`, 0 errors.
3. **Production build** — `vite build`, 0 warnings after chunk-size guard.
4. **Fixture ingestion** — 64 feeds fetched, 25 competition calendars parsed, 3,200 fixtures produced.
5. **Odds ingestion** — opening and closing snapshots parsed; 2,290 matches carry prices; movement deltas computed (verified: B365 away 7.00 → 5.25, −25.0%).
6. **Duplicate prevention** — 1,268 merged; audit shows 0 duplicate (day, home, away) keys.
7. **Date/timezone handling** — all storage UTC; display defaults to Africa/Lagos with 22 selectable zones; date grouping verified across midnight boundaries.
8. **Model output sanity** — probabilities sum to 1 per market; over/under pairs complement; correct-score grid normalised.
9. **Streak integrity** — spot-checked Silkeborg (88 away over-0.5), Orlando City (84), San Lorenzo (78): run boundaries verified against the raw result rows.
10. **Route rendering** — dashboard, fixtures, match, odds, live, soonest, streaks, value, coverage all render with live data (headless Chrome, DOM assertions).
11. **Mobile responsiveness** — 390×844 checked; sidebar collapses to bottom nav, fixture rows reflow, tables scroll.
12. **Empty and error states** — fixture-not-found, no-fixtures-in-window, no-prices-for-fixture, feed-failure banner.

Not tested because the capability does not exist in this deployment: live scoring,
paid market ingestion, and any provider behind a key.

---

## 8. Remaining limitations (plain language)

1. **Upcoming fixtures are Europe-heavy** — 3,003 of 3,200. South America, North America and Asia appear in the results archive but their seasons are between fixtures right now, and no free feed carries African domestic calendars at all.
2. **Pre-match prices are scarce.** Football-data.co.uk publishes a full price history for *finished* matches and only a handful of upcoming ones. The odds centre is therefore strongest as a comparison and movement tool, not as a live market wall.
3. **Live centre is a framework.** It shows what is in its play window and refuses to invent scores.
4. **Model is a research model, not a betting system.** −2.98% ROI at best price over 9,930 selections.
5. **Automation is a worker, not a daemon.** On this host the site is static; the sync runs wherever you schedule it. Instructions in README.

---

## 9. Exact installation and startup

```bash
# 1. dependencies
pnpm install

# 2. refresh every provider feed and rebuild every document
python3 pipeline/fetch_sources.py     # 64 feeds → pipeline/raw/
python3 pipeline/build_data.py        # raw → public/data/*.json

# 3. develop
pnpm dev

# 4. production build
pnpm build          # → dist/  (includes dist/data/)

# 5. schedule the sync (any host, no browser needed)
#    cron, every 30 minutes:
*/30 * * * * cd /path/to/omegafi41 && python3 pipeline/fetch_sources.py && python3 pipeline/build_data.py && pnpm build
```

Optional keys (export before step 2; never commit them):

```bash
export APIFOOTBALL_KEY=...        # worldwide fixtures + live scores
export ODDS_API_KEY=...           # BTTS / CS / HT / corners / cards / props
export FOOTBALLDATA_ORG_KEY=...   # standings, squads, injuries
```

---

## 10. Document store

| File | Size | Purpose |
|---|---|---|
| `fixtures.json` | 3.1 MB | upcoming fixtures + model (paged in the UI) |
| `results.json` | 6.7 MB | 24 months of results, loaded only by the match page |
| `oddsbook.json` | 2.8 MB | 60-day price archive, loaded only by the odds centre |
| `streaks.json` | 2.5 MB | 4,538 verified runs |
| `edgescan.json` | 0.24 MB | model-vs-market disagreements |
| `soonest.json` | 0.12 MB | 96-hour opportunity board |
| `teams.json` | 0.26 MB | per-team season profiles |
| `competitions.json` | 11 KB | competition registry + coverage counts |
| `calibration.json` | 0.4 KB | unfiltered model performance |
| `meta.json` | 3 KB | provenance, provider status, market registry, feed manifest |

---

## 11. Honesty statement

No fixture is hardcoded. No price is invented. No endpoint is fabricated. No market
is shown as available unless a provider actually supplies it. Where the free tier
stops, the interface says so and names the key that would extend it.
