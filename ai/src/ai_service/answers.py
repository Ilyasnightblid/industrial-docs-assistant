"""Answer evaluation through /internal/chat: refusals, tool accuracy, latency and tokens.

python -m ai_service.answers --questions /eval/gold.jsonl --out /eval/results

With LLM_FAKE=true the answers are simulated: the run shows that the pipeline and the
threshold behave, not how good a real model is. Faithfulness is not measured here.
"""

import argparse
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

from ai_service.config import Settings
from ai_service.evaluate import load, p95
from ai_service.prompts import REFUSAL
from ai_service.spaces import SPACE_IDS


def read_events(text: str) -> dict:
    """Last data of each event name, which is all the metrics need."""
    events = {}
    for block in text.strip().split("\n\n"):
        name, data = block.split("\n", 1)
        events[name.removeprefix("event: ")] = json.loads(data.removeprefix("data: "))
    return events


def judge(question: dict, events: dict) -> dict:
    refused = events.get("retract", {}).get("text") == REFUSAL
    result = {"id": question["id"], "type": question["type"], "refused": refused}
    if "error" in events:
        result["error"] = events["error"]["code"]
    if question["type"] == "equipment":
        excerpts = [s["excerpt"] for s in events.get("sources", []) if s["kind"] == "EQUIPMENT"]
        found = json.loads(excerpts[0]) if excerpts else {}
        result["tool_ok"] = bool(excerpts) and all(
            found.get(key) == value for key, value in question["check"].items()
        )
    return result


def rate(rows: list[dict], key: str) -> float | None:
    return sum(r[key] for r in rows) / len(rows) if rows else None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", type=Path, default=Path("/eval/gold.jsonl"))
    parser.add_argument("--out", type=Path, default=Path("/eval/results"))
    args = parser.parse_args()
    settings = Settings()
    url = os.environ.get("AI_URL", "http://localhost:8000")
    questions = load(args.questions)
    details, latencies, tokens = [], [], []
    for q in questions:
        start = time.perf_counter()
        response = httpx.post(
            f"{url}/internal/chat",
            headers={"Authorization": f"Bearer {settings.internal_token}"},
            json={
                "question": q["question"],
                "allowed_space_ids": [SPACE_IDS[q["space"]]],
                "request_id": f"eval-{q['id']}",
            },
            timeout=600,
        )
        response.raise_for_status()
        latencies.append((time.perf_counter() - start) * 1000)
        events = read_events(response.text)
        done = events.get("done", {})
        tokens.append(done.get("tokens_in", 0) + done.get("tokens_out", 0))
        details.append(judge(q, events))

    by_type = {t: [d for d in details if d["type"] == t] for t in ("document", "out_of_scope")}
    equipment = [d for d in details if d["type"] == "equipment"]
    unreviewed = sum(not q["reviewed"] for q in questions)
    now = datetime.now(UTC)
    run = {
        "date": now.isoformat(timespec="seconds"),
        "commit": os.environ.get("GIT_COMMIT", "unknown"),
        "status": "résultats provisoires" if unreviewed else "revu",
        "config": {
            "llm": "fake" if settings.llm_fake else settings.llm_model,
            "embedding_model": settings.embedding_model,
            "search_mode": settings.search_mode,
            "reranker_enabled": settings.reranker_enabled,
            "evidence_threshold": settings.evidence_threshold,
        },
        "correct_refusal_rate": rate(by_type["out_of_scope"], "refused"),
        "false_refusal_rate": rate(by_type["document"], "refused"),
        "tool_accuracy": rate(equipment, "tool_ok"),
        "p95_latency_ms": round(p95(latencies), 1),
        "average_tokens": round(sum(tokens) / len(tokens), 1),
        "errors": sum("error" in d for d in details),
        "details": details,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    target = args.out / f"{now:%Y%m%dT%H%M%SZ}-answers.json"
    target.write_text(json.dumps(run, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {k: v for k, v in run.items() if k != "details"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"saved {target}")


if __name__ == "__main__":
    main()
