#!/usr/bin/env bash
# Long-running worker: sync every N seconds. Survives crashes via the outer loop.
set -u
cd "$(dirname "$0")/.."
INTERVAL="${1:-1800}"
while true; do
  /usr/bin/python3 -m engine.sync --days-ahead 7 --history-days 45 \
      >> /var/log/omega-sync.log 2>&1 || true
  sleep "$INTERVAL"
done
