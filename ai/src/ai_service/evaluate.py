"""Retrieval evaluation: Recall@5 on the answerable questions of a question file.

python -m ai_service.evaluate --questions /eval/gold.jsonl --variant A --out /eval/results
"""

import argparse
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

from ai_service.config import Settings
from ai_service.remote import remote_search
from ai_service.spaces import SPACE_IDS


def is_hit(question: dict, passages: list[dict]) -> bool:
    page = question["expected_page"]
    return any(
        p["filename"] == question["expected_document"]
        and (page is None or (p["page_start"] or 0) <= page <= (p["page_end"] or 0))
        for p in passages
    )


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


VARIANTS = {"A": "vector", "B": "hybrid", "C": "rerank"}


def p95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[max(0, -(-95 * len(ordered) // 100) - 1)]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", type=Path, default=Path("/eval/gold.jsonl"))
    parser.add_argument("--variant", choices=list(VARIANTS), default="A")
    parser.add_argument("--out", type=Path, default=Path("/eval/results"))
    parser.add_argument("--min-recall", type=float)
    args = parser.parse_args()
    settings = Settings()

    questions = load(args.questions)
    details = []
    for q in (q for q in questions if q["type"] == "document"):
        mode = VARIANTS[args.variant]
        start = time.perf_counter()
        passages = remote_search(settings, q["question"], [SPACE_IDS[q["space"]]], 5, mode)
        elapsed_ms = (time.perf_counter() - start) * 1000
        details.append(
            {
                "id": q["id"],
                "hit": is_hit(q, passages),
                "search_ms": round(elapsed_ms, 1),
                "top": [
                    [p["filename"], p["page_start"], round(p["similarity"], 4)] for p in passages
                ],
            }
        )
    hits = sum(d["hit"] for d in details)
    recall = hits / len(details)
    unreviewed = sum(not q["reviewed"] for q in questions)
    now = datetime.now(UTC)
    run = {
        "date": now.isoformat(timespec="seconds"),
        "commit": os.environ.get("GIT_COMMIT", "unknown"),
        "variant": args.variant,
        "status": "résultats provisoires" if unreviewed else "revu",
        "config": {
            "top_k": 5,
            "search_mode": VARIANTS[args.variant],
            "embedding_model": settings.embedding_model,
            "reranker_model": settings.reranker_model if args.variant == "C" else None,
        },
        "p95_search_ms": p95([d["search_ms"] for d in details]),
        "questions_file": args.questions.name,
        "answerable_questions": len(details),
        "unreviewed_questions": unreviewed,
        "hits": hits,
        "recall_at_5": recall,
        "details": details,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    target = args.out / f"{now:%Y%m%dT%H%M%SZ}-retrieval-{args.variant}.json"
    target.write_text(json.dumps(run, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Recall@5 (variant {args.variant}): {hits}/{len(details)} = {recall:.3f}")
    print(f"saved {target}")
    if args.min_recall is not None and recall < args.min_recall:
        raise SystemExit(f"Recall@5 is below the threshold {args.min_recall}")


if __name__ == "__main__":
    main()
