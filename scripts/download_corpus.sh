#!/usr/bin/env bash
# Download the public documents listed in data/sources.yaml into data/public/ (never committed).
# A file whose SHA-256 does not match the list is deleted.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mkdir -p data/public

sources="$(awk '$1=="-" && $2=="url:" {url=$3} $1=="sha256:" && url!="" {print url, $2; url=""}' \
  data/sources.yaml)"
if [ -z "$sources" ]; then
  echo "data/sources.yaml lists no document yet."
  exit 0
fi

while read -r url sum; do
  file="data/public/$(basename "${url%%\?*}")"
  echo "== $url"
  curl --fail --location --silent --show-error --proto '=https' -o "$file" "$url"
  if ! echo "$sum  $file" | sha256sum --check --quiet -; then
    rm -f "$file"
    echo "checksum mismatch, file removed" >&2
    exit 1
  fi
done <<<"$sources"
