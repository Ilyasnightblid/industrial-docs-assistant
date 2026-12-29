# Progress

**Stopped on 2026-12-29 17:00: disk errors on F: (Hitachi HDD).** Windows logged `disk` event 51
(69 times) and NTFS events 50 and 140 (write lost on F:). Docker then returned I/O errors and a
read-only file system. Docker Desktop is stopped. The Git repository passed `git fsck`; a bundle
of it is in `D:\sauvegarde-prjt1\`.

Machine: owner's Windows 10 PC. Docker data is now in `F:\docker\DockerDesktopWSL`.
Owner's rule: nothing stored on C:.

## Status

| Step | State |
| --- | --- |
| 1 Foundations | **Done** |
| 2 Minimal RAG | Code written, tests pass. **Recall@5 never measured** |
| 3 Spring Boot API | Code written, tests pass. Stack started healthy; **upload and question not run** |
| 4 React interface | Code written, tests pass. **Not tried in a browser.** No README |
| 5 Hybrid search, evaluation | Gold set 50 and calibration 20 (all unreviewed). **No run** |
| 6 LangGraph agent | Graph written, paths tested with fakes. Metrics check not done |
| 7 MCP | Server, agent connection and demo client written. **Live call not run** |
| 8 Finish | Playwright specs, workflows, ADRs, walkthrough, scripts written, **none run**. README, security review and handover missing |

## Observed results (this day)

- AI tests: 28 passed, ruff clean. `actionlint`: exit 0.
- All images built. `docker compose up -d`: every service started, health checks passed.
- Ingestion of the 14 fictional documents **failed** (`/models` read-only: `Errno 30`, while
  Docling downloaded its models). To retry on a healthy disk.
- Java, web, worker and MCP tests were not re-run.

## Next action

1. Disk: owner checks F:, or moves the Docker disk image to D: (SSD, about 110 GB free).
2. `docker compose up -d`, then `bash scripts/wait_for_ingestion.sh` (failed jobs must be
   queued again, or recreate this project's volumes with `docker compose down -v`).
3. `bash scripts/evaluate.sh retrieval A`, then `B`, `calibrate B`, `answers`.
4. `SCREENSHOTS=1 bash scripts/e2e.sh`, demo client
   (`docker compose exec mcp python -m mcp_service.demo P-204`).
5. README in French, security review against spec section 9, final handover.
