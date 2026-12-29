#!/usr/bin/env bash
# Deletes this project from THIS computer: containers, volumes, images, folder.
# Run it yourself, after pushing. It refuses to run if anything is not on GitHub.
set -euo pipefail

stop() { echo "STOP: $1" >&2; echo "Nothing was deleted." >&2; exit 1; }

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$root"

[ "$(git rev-parse --show-toplevel 2>/dev/null)" = "$root" ] || stop "this is not the root of a Git repository."
[ -f docs/SPEC.md ] && [ -f CLAUDE.md ] || stop "this does not look like the project folder."
[ "$root" != "$(cd "$HOME" && pwd -P)" ] || stop "refusing to delete the home folder."

git remote get-url origin >/dev/null 2>&1 || stop "no GitHub remote is configured."
[ -z "$(git status --porcelain)" ] || stop "some changes are not committed (see: git status)."
[ -z "$(git stash list)" ] || stop "there is stashed work (see: git stash list)."
git fetch --prune --quiet origin || stop "GitHub cannot be reached, so the push cannot be checked."
[ -n "$(git branch -r)" ] || stop "nothing has been pushed yet."
[ -z "$(git log HEAD --branches --tags --not --remotes --oneline)" ] || stop "some commits are not on GitHub. Run: git push"

name="$(basename "$root")"
echo "Everything is on GitHub: $(git remote get-url origin)"
echo
echo "This will permanently delete from this computer:"
echo "  - the folder $root (including .env and downloaded documents)"
echo "  - this project's Docker containers, volumes and images"
echo
read -r -p "Type the folder name ($name) to confirm: " answer
[ "$answer" = "$name" ] || stop "the name does not match."

if [ -f compose.yaml ]; then
  command -v docker >/dev/null && docker info >/dev/null 2>&1 \
    || stop "Docker is not running, so its data cannot be removed. Start Docker, then run this again."
  docker compose down --volumes --rmi all --remove-orphans
fi

cd /
rm -rf -- "$root"
echo "Done. $root is gone. The project is still on GitHub."
echo "To also free Docker's build cache (shared by all your projects): docker builder prune"
