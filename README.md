# Ω Sports Intelligence 3.0

Football, basketball and ice-hockey intelligence terminal. Real fixtures, real results,
real bookmaker prices, a database that records every prediction before kickoff, and
automatic grading when the result arrives.

## Architecture

```
engine/                     the production pipeline (Python, stdlib only)
  db.py                     SQLite schema + store access
  net.py                    HTTP with rate limits, retry/backoff, cache, error capture
  providers.py              football-data.co.uk, fixturedownload, ESPN, NHL
  providers_keyed.py        football-data.org, API-Football, The Odds API (key-gated)
  normalize.py              validation + normalisation
  models.py                 one model per sport (football DC / basketball margin / hockey Poisson)
  predict.py                predictions + market blend + automatic settlement
  backtest.py               as-of grading on real finished matches
  sync.py                   orchestrator: providers → store → model → predictions → documents
  export.py                 database → public/data/*.json (incl. audit evidence)
  selftest.py               error-state probe + store integrity checks
pipeline/                   legacy feed downloader (64 football feeds) + 4.1 document builder
public/data/*.json          documents the dashboard reads
src/                        React + TypeScript terminal (Vite)
scheduler/                  cron / systemd / loop for unattended refresh
data/omega.db               the canonical store (not shipped in the source zip)
```

## Commands

```bash
pnpm install
pnpm build                                        # production build → dist/

python3 -m engine.sync --days-ahead 7 --history-days 45   # full pipeline
python3 -m engine.backtest                        # as-of grading on real results
python3 -m engine.selftest                        # error-state + store checks
python3 -m engine.export                          # rebuild documents only
```

## Providers

| Provider | Key | Supplies |
|---|---|---|
| football-data.co.uk | none | results + opening/closing prices, 38 divisions |
| fixturedownload.com | none | 25 competition fixture calendars |
| ESPN public API | none | football (29 leagues), NBA, NHL — fixtures, results, DraftKings prices |
| NHL official API | none | NHL schedule, scores, standings |
| football-data.org | `FOOTBALLDATA_ORG_KEY` | competition matches, standings |
| API-Football | `APIFOOTBALL_KEY` | worldwide fixtures, live status, lineups |
| The Odds API | `ODDS_API_KEY` | multi-bookmaker h2h + totals + props |

Without a key the provider is recorded as `KEY_MISSING` and the UI shows DATA UNAVAILABLE.

## Scheduling

```cron
*/30 * * * * cd /opt/omega && /usr/bin/python3 -m engine.sync >> /var/log/omega-sync.log 2>&1
```

See `scheduler/` for systemd units and a crash-safe loop.

## Honesty rule

No fixture, score, rating or price on the dashboard is invented. Every row carries the
provider it came from; missing data is shown as missing.
