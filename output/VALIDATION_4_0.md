# Ω Global Football Intelligence 4.0 — Validation & Audit Report
Generated: 2026-12-25T23:07:20.562719+00:00

## 1. Chronological Out-of-Sample Validation (Real DB Records)
- Settled 1X2 predictions evaluated: 2806
- Hit rate: 51.32% (95% Wilson CI: 49.47% – 53.16%)
- Brier score: 0.5928
- Log loss: 0.9708
- Priced subset bets (captured odds only): 768
- ROI on priced subset: -3.52% | Yield: -3.52%
- Max drawdown: 7.4%

## 2. Value Finder 4.0 (Genuine Bookmaker Odds)
- Positive EV opportunities: 1753
- Rejected / No-value monitored: 4377
- Discipline rules: rejects sample < 10, LOW confidence, or EV <= 0.

## 3. Global Coverage 4.0 (Actual DB Counts)
- Matches by sport: {'basketball': 360, 'football': 10507, 'icehockey': 676}
- Africa priority matches in DB: [{'country': 'Nigeria', 'matches_in_db': 0}, {'country': 'Ghana', 'matches_in_db': 4}, {'country': 'South Africa', 'matches_in_db': 4}, {'country': 'Egypt', 'matches_in_db': 5}, {'country': 'Morocco', 'matches_in_db': 6}, {'country': 'Algeria', 'matches_in_db': 4}, {'country': 'Tunisia', 'matches_in_db': 3}, {'country': 'Kenya', 'matches_in_db': 0}]
- Note: Only countries/competitions actually present in omega.db are counted. Missing African leagues require enabled keyed/free sources.

## 4. Preserved Core Dashboard Features
- 🔥 SOONEST
- 🏆 LONGEST STREAKS
- 💎 BEST ODDS

## 5. Honest Limitations
- Positive EV is not proof of future profit; bookmaker margin and variance remain.
- Live in-play shots/corners/cards, confirmed lineups and injuries require an API-Football key.
- African league depth depends on enabled free/keyed feeds.
