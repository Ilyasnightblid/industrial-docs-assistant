#!/usr/bin/env bash
# Regenerate data/corpus in a container, so nothing is installed on the host.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export MSYS_NO_PATHCONV=1
root="$(pwd -W 2>/dev/null || pwd)"
docker run --rm -v "$root/data:/data" python:3.12-slim \
  sh -c "pip install -q reportlab==5.2.0 python-docx==1.2.0 && python /data/make_corpus.py"
