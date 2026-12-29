# Progress

**Stopped on 2026-12-29: less than 8 GB free on C:, where Docker stores its data** (CLAUDE.md,
"Protect the machine"). 28.1 GB free at the start, 7.6 GB at the stop. The project itself is on F:
(more than 100 GB free). Containers are stopped.

Machine: owner's Windows 10 PC (neither Codespaces nor Mac). The Mac precautions are applied.

## Status

| Step | State |
| --- | --- |
| 1 Foundations | **Done** |
| 2 Minimal RAG | Code written, unit tests pass. **Recall@5 never measured** |
| 3 Spring Boot API | Code written, integration tests pass. **Not run through the live stack** |
| 4 React interface | Code written, unit tests pass, images build. **Not tried in a browser.** No README |
| 5 Hybrid search, evaluation | Code written, unit tests pass. No run, no calibration, 20 gold questions of 50 |
| 6 LangGraph agent | Graph written, every path tested with fakes. Metrics check not done |
| 7 MCP | Server written and tested. **Not in compose; agent not connected** (equipment tools are `None`) |
| 8 Finish | Not started |

## Observed results

- Step 1: `docker compose up -d` from a fresh clone: `postgres` healthy, `migrate` exited 0;
  15 machines, 120 interventions, 3 spaces.
- Tests at their last run: Java 9 passed, AI 24, worker 6 (before later edits to nothing in
  `worker/`), MCP 5, web 5 and build OK. `scripts/ci.sh` as a whole was last run at step 1.
  `mcp/server.py` had a one-line settings change after its tests (not re-run).
- Images built: `ai` 2.2 GB, `worker` 3.0 GB, `api`, `web`. The `ai` image predates the hybrid
  search and the graph: rebuild it.
- The first full start did not finish: `ai` was still downloading the embedding model.
  `api`, `web` and `worker` never started.

## Open problems and deviations

- Disk: move the Docker disk image to F: (Docker Desktop > Settings > Resources > Advanced >
  Disk image location), or free space on C:.
- Variant C (reranker, about 2.3 GB more) has not been run.
- Sections are chunked separately and only split above 500 tokens: short sections stay below the
  400-600 target so that page citations stay precise.
- The SSE `done` event also carries `message_id`, needed for feedback.
- A `seed` one-shot service queues the fictional corpus when `SEED_DEMO=true`.
- Planned for step 7: equipment tools only for users who can read the Maintenance space.
- `data/sources.yaml` is empty: no public document was downloaded or reviewed.
- `.claude/hooks/block_push.py` needs `python3`, which is only the Store stub on this PC: the hook
  blocks nothing here. Nothing was pushed, and no remote is configured.
- The kit arrived as a zip with the spec at the root; originals are excluded in `.git/info/exclude`.
- Commit identity (this repository only): the GitHub no-reply address of the owner's public commits.
- Not written yet: ADRs, README, WALKTHROUGH, Playwright, image and evaluation workflows,
  `scripts/download_corpus.sh`, security review.

## Next action

1. Check `df -h /c` (at least 8 GB free, about 15 GB is comfortable).
2. `docker compose build ai`, then `docker compose up -d`; wait for the model download.
3. Run steps 2 to 4 "Done when": Recall@5 for A, upload and question over HTTP, browser flows.
