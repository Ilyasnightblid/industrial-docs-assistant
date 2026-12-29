"""Choose EVIDENCE_THRESHOLD from the calibration questions only, never from the gold set.

python -m ai_service.calibrate --out /eval/results
"""

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from ai_service.config import Settings
from ai_service.evaluate import VARIANTS, load
from ai_service.remote import remote_search
from ai_service.spaces import SPACE_IDS


def best_threshold(answerable: list[float], unanswerable: list[float]) -> tuple[float, float]:
    """The cut that best separates the two groups (balanced accuracy).

    Candidates are the middles between consecutive scores, to keep a margin on both sides.
    """
    scores = sorted(set(answerable + unanswerable))
    cuts = [(a + b) / 2 for a, b in zip(scores, scores[1:], strict=False)] or scores

    def accuracy(cut: float) -> float:
        kept = sum(s >= cut for s in answerable) / len(answerable)
        refused = sum(s < cut for s in unanswerable) / len(unanswerable)
        return (kept + refused) / 2

    cut = max(cuts, key=accuracy)
    return cut, accuracy(cut)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", type=Path, default=Path("/eval/calibration.jsonl"))
    parser.add_argument("--variant", choices=list(VARIANTS), default="B")
    parser.add_argument("--out", type=Path, default=Path("/eval/results"))
    args = parser.parse_args()
    settings = Settings()
    scores: dict[bool, list[float]] = {True: [], False: []}
    details = []
    for q in load(args.questions):
        passages = remote_search(
            settings, q["question"], [SPACE_IDS[q["space"]]], 5, VARIANTS[args.variant]
        )
        key = "rerank_score" if args.variant == "C" else "similarity"
        best = max((p[key] for p in passages), default=0.0)
        answerable = q["type"] == "document"
        scores[answerable].append(best)
        details.append({"id": q["id"], "answerable": answerable, "best": round(best, 4)})
    threshold, accuracy = best_threshold(scores[True], scores[False])
    now = datetime.now(UTC)
    run = {
        "date": now.isoformat(timespec="seconds"),
        "commit": os.environ.get("GIT_COMMIT", "unknown"),
        "variant": args.variant,
        "config": {"embedding_model": settings.embedding_model},
        "threshold": round(threshold, 4),
        "balanced_accuracy_on_calibration": round(accuracy, 3),
        "details": details,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    target = args.out / f"{now:%Y%m%dT%H%M%SZ}-calibration-{args.variant}.json"
    target.write_text(json.dumps(run, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"threshold {threshold:.4f} (balanced accuracy {accuracy:.3f}), saved {target}")


if __name__ == "__main__":
    main()
