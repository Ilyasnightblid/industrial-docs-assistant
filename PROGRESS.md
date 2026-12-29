# Progress

State on 2026-12-29. Every figure below comes from a run on the owner's Windows PC.

| Step | State |
| --- | --- |
| 1 Foundations | Done |
| 2 Minimal RAG | Done: Recall@5 A = 30/30 |
| 3 Spring Boot API | Done: upload and question through `api` (browser scenario), isolation tests pass |
| 4 React interface | 3 of the 4 example flows pass in a browser; the combined one fails (below) |
| 5 Hybrid search, evaluation | A and B run, threshold 0.5562 calibrated. **C (reranker) not run** |
| 6 LangGraph agent | Paths tested with fakes; retrieval unchanged (B = 30/30) |
| 7 MCP | Demo client and chat both use the tools |
| 8 Finish | README, walkthrough, ADRs, workflows done. Workflows never run on GitHub |

## Results

- `scripts/ci.sh`: Java 9, AI 28, worker 6 (1 skipped), MCP 5, web 5. `actionlint` exit 0.
- Browser: 4 passed, 1 failed (`flow combine`).
- Answers (fake LLM): correct refusal 8/10, false refusal 1/30, tool accuracy 10/10.

## Open problems

- Combined question: with the fake LLM the whole question is searched, its best similarity (0.50)
  is under the threshold, so only equipment data is cited. Not tuned away on purpose.
- Gold and calibration questions are unreviewed: results stay provisional.
- Faithfulness, real-model latency and tokens need an LLM key.
- `eval.yml`, `publish.yml` and `full-eval.yml` are untested until they run on GitHub.
- `data/sources.yaml` is empty: no public document was reviewed or downloaded.
- Clean-clone start was checked at step 1 only.

## Next action

Owner: push, check the Actions tab, review the gold set, add an LLM key in `.env` and run
`bash scripts/evaluate.sh answers`.
