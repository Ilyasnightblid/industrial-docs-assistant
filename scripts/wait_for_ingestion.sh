#!/usr/bin/env bash
# Wait until no ingestion job is left to run. Fails if a job failed.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

count() {
  docker compose exec -T postgres psql -U owner -d docs -tAc \
    "SELECT count(*) FROM app.ingestion_job WHERE status IN ($1)"
}

for _ in $(seq 1 180); do
  if [ "$(count "'PENDING','RUNNING'")" = 0 ]; then
    [ "$(count "'FAILED'")" = 0 ] || { echo "an ingestion job failed" >&2; exit 1; }
    exit 0
  fi
  sleep 10
done
echo "ingestion did not finish in 30 minutes" >&2
exit 1
