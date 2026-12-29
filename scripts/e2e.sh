#!/usr/bin/env bash
# End-to-end tests in a browser, against the running stack (docker compose up -d).
# SCREENSHOTS=1 also refreshes docs/screenshots/.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export MSYS_NO_PATHCONV=1
root="$(pwd -W 2>/dev/null || pwd)"
mkdir -p docs/screenshots
# The browser shares the network of `web`: Chromium forces HTTPS on the host name "web".

docker run --rm --network "container:$(docker compose ps -q web)" \
  -e BASE_URL=http://localhost:8080 -e DEMO_PASSWORD="${DEMO_PASSWORD:-demo-local-only}" \
  -e SCREENSHOTS="${SCREENSHOTS:+/shots}" \
  -v "$root/e2e:/src:ro" -v "$root/docs/screenshots:/shots" \
  mcr.microsoft.com/playwright:v1.66.1-noble \
  sh -ec "cp -r /src /work && cd /work && npm install --no-audit --no-fund --silent && npx playwright test"
