#!/usr/bin/env bash
# Lint and test everything in containers. Same commands locally and in GitHub Actions.
# Usage: scripts/ci.sh [python|java|web]   (default: all)
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export MSYS_NO_PATHCONV=1
root="$(pwd -W 2>/dev/null || pwd)"
target="${1:-all}"

python_checks() {
  for project in ai worker mcp; do
    [ -f "$project/pyproject.toml" ] || continue
    echo "== python: $project"
    # The project is copied so that no virtualenv or cache lands in the working tree.
    docker run --rm -v "$root/$project:/src:ro" -v ida-uv-cache:/root/.cache/uv \
      -e UV_LINK_MODE=copy ghcr.io/astral-sh/uv:0.14.0-python3.12-trixie-slim \
      sh -ec "cp -r /src /work && cd /work && uv sync --frozen -q && uv run ruff check . \
        && uv run ruff format --check . && uv run pytest -q"
  done
}

java_checks() {
  echo "== java: api"
  # The Docker socket lets Testcontainers start a throwaway PostgreSQL.
  docker run --rm -v "$root/api:/src:ro" -v "$root/db:/db:ro" -v ida-m2:/root/.m2 \
    -v /var/run/docker.sock:/var/run/docker.sock \
    -e TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal \
    --add-host host.docker.internal:host-gateway \
    maven:3.9-eclipse-temurin-21 \
    sh -ec "mkdir /work && cp -r /src /work/api && cp -r /db /work/db && cd /work/api && mvn -B -ntp verify"
}

web_checks() {
  echo "== web"
  docker run --rm -v "$root/web:/src:ro" -v ida-npm:/root/.npm node:24-alpine \
    sh -ec "mkdir /work && cd /src && tar --exclude=node_modules --exclude=dist -cf - . | tar -xf - -C /work \
      && cd /work && npm ci --no-audit --no-fund && npm run lint && npm test && npm run build"
}

case "$target" in
  python) python_checks ;;
  java) java_checks ;;
  web) web_checks ;;
  all) python_checks; java_checks; web_checks ;;
  *) echo "unknown target: $target" >&2; exit 2 ;;
esac
echo "== OK"
