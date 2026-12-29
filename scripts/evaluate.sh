#!/usr/bin/env bash
# Run an evaluation inside the running ai container and copy the result to eval/results/.
# Usage: scripts/evaluate.sh retrieval A|B|C [options]
#        scripts/evaluate.sh calibrate A|B|C
#        scripts/evaluate.sh answers
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export MSYS_NO_PATHCONV=1

kind="${1:?retrieval, calibrate or answers}"
case "$kind" in
  retrieval) command=(ai_service.evaluate --variant "${2:?A, B or C}" "${@:3}") ;;
  calibrate) command=(ai_service.calibrate --variant "${2:?A, B or C}") ;;
  answers) command=(ai_service.answers) ;;
  *) echo "unknown evaluation: $kind" >&2; exit 2 ;;
esac

commit="$(git rev-parse --short HEAD)"
# A run on modified code must say so.
[ -z "$(git status --porcelain -- ai worker db data)" ] || commit="$commit-dirty"

# docker cp writes as root, so the clean-up and the ownership change need root too.
docker compose exec -T -u 0 ai rm -rf /tmp/eval
docker compose cp eval ai:/tmp/eval
docker compose exec -T -u 0 ai sh -c "rm -rf /tmp/eval/results && chown -R app /tmp/eval"
status=0
docker compose exec -T -e GIT_COMMIT="$commit" ai \
  python -m "${command[@]}" --out /tmp/eval/results \
  --questions "/tmp/eval/$([ "$kind" = calibrate ] && echo calibration || echo gold).jsonl" \
  || status=$?
mkdir -p eval/results
docker compose cp ai:/tmp/eval/results/. eval/results/
exit "$status"
