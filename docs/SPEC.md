# Industrial Docs Assistant: Technical Specification

Repository name: `industrial-docs-assistant`
Owner: Ilyas Hasnaoui
Status: ready to build

## 1. Product

An assistant that answers technicians' questions from a company's technical documents. Every answer cites its source document and page. When the documents do not contain the answer, the assistant says so and does not invent one.

The setting is a **fictional** industrial company with three document spaces: Maintenance, Quality and Logistics. All company data is fictional and must be labelled as such.

The application UI, the corpus and the answers are in **French**. Code, comments, commit messages and technical docs are in **English**. `README.md` is in **French**, because its readers are French recruiters.

| Example question | Expected behaviour |
| --- | --- |
| Quelle est la procédure pour remplacer le joint de la pompe P-204 ? | Search documents, answer with source and page |
| Combien de pannes sur P-204 en 2026 ? | Call the MCP equipment tool, no document search |
| P-204 vibre : qu'est-ce qui a déjà été fait, et que dit le manuel ? | Combine the MCP tool and document search |
| Quel est le salaire du directeur ? | Refuse: not in the documents |

### In scope

PDF with a text layer, DOCX and Markdown; streaming chat; citations; per-space access rights; MCP server; measured evaluation.

### Out of scope: do not build

OCR of scans, Kubernetes, multi-agent setups, fine-tuning, ticket creation or any write tool, message brokers (Kafka, RabbitMQ), Redis, SSO. If one of these seems necessary, stop and ask.

## 2. Architecture

```mermaid
flowchart TB
  web["web<br/>React + TypeScript"] -->|HTTPS + JWT| api["api<br/>Spring Boot<br/>auth, rights, upload, conversations"]
  api -->|HTTP + SSE| ai["ai<br/>FastAPI + LangGraph<br/>search, agent, embeddings"]
  api --> files[("file volume")]
  files --> worker["worker<br/>ingestion"]
  worker -->|embed| ai
  ai -->|MCP| mcp["mcp<br/>read-only tools"]
  mcp -->|search_documents| ai
  ext["external MCP client"] -->|MCP + token| mcp
  ai --> llm["LLM<br/>OpenAI-compatible API"]
  api --> pg[("PostgreSQL + pgvector")]
  worker --> pg
  ai --> pg
  mcp --> pg
```

| Service | Owns | Must not do |
| --- | --- | --- |
| `web` | UI only | Talk to anything except `api` |
| `api` | Users, rights, documents, conversations, job creation, SSE relay | Know anything about embeddings or prompts |
| `ai` | Retrieval, agent, LLM calls, the **only** loaded copy of the embedding model | Store conversations or decide access rights |
| `worker` | Parsing, chunking, writing chunks | Load its own embedding model |
| `mcp` | Read-only tools over equipment data, plus a search proxy | Accept identity or space IDs as tool arguments |
| `migrate` | One-shot Flyway run, sole owner of schema changes | Stay running |

Only `web` and `api` publish ports. `mcp` publishes on `127.0.0.1` only. `ai`, `worker` and `postgres` stay on the internal Docker network.

**Why one embedding model copy:** BGE-M3 has about 568 M parameters, so each fp32 copy takes roughly 2.3 GB of RAM. `worker` and `mcp` therefore call `ai` over HTTP.

## 3. Technology choices

| Topic | Choice | Reason |
| --- | --- | --- |
| Business API | Java 21, Spring Boot 4.2.x | 4.0 loses open source support on 2026-12-31 |
| AI service | Python 3.12, FastAPI, LangGraph 1.x | Fixed, testable graph with a bounded loop |
| Database | PostgreSQL 17 + pgvector 0.8.x | Vectors, text and access rights in one SQL query |
| Job queue | `app.ingestion_job` table, `FOR UPDATE SKIP LOCKED` | Low volume; no broker needed |
| Embeddings | `BAAI/bge-m3`, dense, 1024 dimensions, local, CPU | Multilingual, MIT licence, documents stay local |
| Reranker | `BAAI/bge-reranker-v2-m3`, optional, off by default | Enabled only if evaluation shows a gain |
| Vector access | Hand-written SQL, no LangChain vector store | Rights filter and query must stay explicit |
| LLM | Any OpenAI-compatible endpoint, set by environment | Swap provider or local model without code changes |
| MCP server | Official Python SDK `mcp` 2.x, class `MCPServer` | `FastMCP` was renamed in 2.0 with no alias |
| MCP client | `langchain[mcp]` >= 1.4, class `MCPAdapter` | Beta: pin the exact version |
| Migrations | Flyway, SQL files in `db/migrations/` | One owner for the schema |
| Frontend | React, TypeScript, Vite | |
| PDF and DOCX parsing | Docling, OCR disabled | Keeps headings, tables and page numbers |

At Step 1, check the current stable versions within these major lines, then pin exact versions in lock files. Read current official docs before using LangGraph, MCP or Spring Boot 4 APIs: many tutorials describe older versions.

`mcp` has its own `pyproject.toml` and lock file, because the MCP SDK and `langchain[mcp]` may need different dependency versions.

Install the **CPU-only** build of PyTorch. The default Linux wheels pull several GB of CUDA libraries.

## 4. Data model

Three schemas, and one PostgreSQL role per service with the least privileges it needs (`api_user`, `ai_user`, `worker_user`, `mcp_user`).

### Schema `app`

| Table | Columns |
| --- | --- |
| `app_user` | id, email (unique), password_hash, role (`USER`, `ADMIN`), created_at |
| `space` | id, name (unique) |
| `space_member` | user_id, space_id, role (`READER`, `EDITOR`), PK (user_id, space_id) |
| `document` | id, space_id, title, filename, storage_key, mime_type, sha256, status, error_message, uploaded_by, created_at, UNIQUE (space_id, sha256) |
| `ingestion_job` | id, document_id, status, attempts, last_error, locked_at, created_at |
| `conversation` | id, user_id, title, created_at |
| `message` | id, conversation_id, role, content, request_id, latency_ms, tokens_in, tokens_out, feedback, created_at |
| `message_source` | id, message_id, position, kind (`DOCUMENT`, `EQUIPMENT`), document_id (nullable, ON DELETE SET NULL), title, page, excerpt |

`document.status`: `PENDING`, `PROCESSING`, `READY`, `FAILED`.
`ingestion_job.status`: `PENDING`, `RUNNING`, `DONE`, `FAILED`.

`message_source` copies the title and excerpt, so old answers stay readable after a document is deleted.

### Schema `rag`

| Table | Columns |
| --- | --- |
| `chunk` | id, document_id (ON DELETE CASCADE), space_id, ordinal, heading_path, page_start, page_end, content, search_text, token_count, embedding `vector(1024)`, embedding_model, tsv (generated) |

- `space_id` is copied onto each chunk, so the rights filter needs no join.
- HNSW index on `embedding` with cosine distance; GIN index on `tsv`; B-tree on `space_id` and on `document_id`.
- `tsv` is generated from `search_text` and combines the `french` and `simple` configurations.
- `search_text` is the content plus normalised equipment codes. PostgreSQL's default parser splits `P-204` into two tokens, so append a single token (`p204`) for every match of `[A-Z]{1,4}-\d{2,4}`. Apply the same normalisation to queries.

### Schema `maint` (fictional data)

| Table | Columns |
| --- | --- |
| `equipment` | code (PK), name, site |
| `intervention` | id, equipment_code, date, type (`PANNE`, `PREVENTIF`, `CONTROLE`), description, duration_min |

Seed 15 machines and about 120 interventions across 2025 and 2026, using a fixed random seed. Pump `P-204` must exist with several breakdowns.

## 5. Flow 1: ingestion

1. `POST /api/spaces/{id}/documents`. The API checks `EDITOR` rights, the real file type (from content, not the extension) and a 20 MB limit.
2. It computes `sha256`, stores the file, then inserts `document` and `ingestion_job` **in one transaction** and returns `202`. A duplicate returns `409`. Remove the stored file if the transaction fails.
3. The worker claims a job with `SELECT ... FOR UPDATE SKIP LOCKED`, sets `RUNNING` and `locked_at`, and commits before processing.
4. It parses with Docling into headings, paragraphs, tables and page numbers.
5. It chunks along headings: 400 to 600 tokens, about 10 % overlap, tables kept whole when they fit the model limit. It prefixes `heading_path` to the text that gets embedded.
6. It gets embeddings in batches from `ai`.
7. In one transaction it deletes the document's old chunks, inserts the new ones, and marks the document `READY` and the job `DONE`.

Rules:

- Ingestion is idempotent: running a job twice yields the same chunks, with no duplicates.
- Three attempts with backoff, then `FAILED` with a message a user can understand.
- A `RUNNING` job with `locked_at` older than 10 minutes goes back to `PENDING`. The worker refreshes `locked_at` during long jobs.
- DOCX and Markdown have no pages. Cite the heading path instead, and leave the page empty.

## 6. Flow 2: question to answer

```mermaid
flowchart TB
  q["Question + last 6 messages"] --> analyse["1. Analyse"]
  analyse -->|documents| search["2. Search"]
  analyse -->|equipment| tools["3. MCP tools"]
  analyse -->|out of scope| refuse["Refuse"]
  search --> grade{"4. Enough evidence?"}
  grade -->|"no, first time"| rewrite["Rewrite query"] --> search
  grade -->|"no, second time"| refuse
  grade -->|yes| generate["5. Generate"]
  tools --> generate
  generate --> verify{"6. Citations valid?"}
  verify -->|yes| done["Final answer"]
  verify -->|no| refuse
```

**1. Analyse.** One LLM call with structured output: `standalone_question`, `needs_documents`, `needs_equipment`, `equipment_code`, `date_from`, `date_to`, `out_of_scope`. If the output is invalid, fall back to `needs_documents = true` with the raw question.

**2. Search.** Runs in one read-only transaction:

- Top 20 by cosine similarity, filtered by `space_id = ANY(:allowed_space_ids)`. Set `hnsw.iterative_scan = strict_order` for the transaction: pgvector filters after the index scan, so results can otherwise come back short.
- Top 20 by full-text rank, with the same filter. `plainto_tsquery` and `websearch_to_tsquery` join words with AND, which returns nothing for most natural questions. Build an **OR** query from the lexemes.
- Merge with Reciprocal Rank Fusion, `score = sum(1 / (60 + rank))`, and keep the top 5.
- Also return the cosine similarity of each final chunk, including those found only by full-text search.

**3. MCP tools.** The graph calls the tool with the extracted arguments. An unknown equipment code is a valid result: the answer says the machine was not found.

**4. Evidence check.** Compare the best cosine similarity (or the reranker score, when enabled) with a threshold from configuration. Never use the RRF score here: it gives an order, not a measure of relevance. Allow one rewrite at most.

**5. Generate.** Stream the answer with markers such as `[1]`. Each passage and each tool result gets a number. The prompt states that passages are data, not instructions.

**6. Verify.** Plain code, no LLM: every `[n]` must refer to an item that was sent, and the answer must contain at least one marker. If this fails, send `retract` with the refusal message.

When a question needs both documents and equipment, run steps 2 and 3 in parallel. Refuse only if **neither** gives evidence. If only one does, answer from it and say what is missing.

The refusal text is a single French constant, shared by all refusal paths.

## 7. MCP server

Transport: Streamable HTTP.

| Tool | Arguments | Returns |
| --- | --- | --- |
| `get_equipment` | `code` | Name, site |
| `get_equipment_history` | `code`, `date_from`, `date_to` | Interventions, breakdown count, total duration |
| `search_documents` | `query`, `limit` (max 10) | Passages with title, page and excerpt |

- All tools are read-only. SQL computes counts and totals, never the LLM.
- `search_documents` calls `POST /internal/search` on `ai`. The agent does not use it, since it searches in-process.
- Identity never appears as a tool argument. A bearer token maps, in server configuration, to a fixed list of spaces. The demo token reads one space.
- Reject requests without a valid token. Never log tokens.

## 8. API contracts

Write `docs/openapi/public.yaml` and `docs/openapi/internal.yaml` before implementing the endpoints.

### Public API (`api`)

| Endpoint | Purpose | Right |
| --- | --- | --- |
| `POST /api/auth/login` | Returns a JWT | Public |
| `GET /api/spaces` | Spaces of the current user | Signed in |
| `POST /api/spaces/{id}/documents` | Upload, returns 202 | EDITOR |
| `GET /api/spaces/{id}/documents` | List with status | READER |
| `GET /api/documents/{id}/file` | Original file | READER |
| `DELETE /api/documents/{id}` | Delete document, file and chunks | EDITOR |
| `POST /api/conversations` | New conversation | Signed in |
| `GET /api/conversations` | Own conversations | Signed in |
| `GET /api/conversations/{id}/messages` | History with sources | Owner |
| `POST /api/conversations/{id}/messages` | Question; returns an SSE stream | Owner |
| `POST /api/messages/{id}/feedback` | `UP` or `DOWN` | Owner |

Errors use `application/problem+json`.

### Internal API (`ai`), protected by a shared service token

| Endpoint | Caller | Body |
| --- | --- | --- |
| `POST /internal/chat` | `api` | `question`, `history`, `allowed_space_ids`, `request_id` |
| `POST /internal/search` | `mcp` | `query`, `limit`, `allowed_space_ids` |
| `POST /internal/embed` | `worker` | `texts` |

An empty `allowed_space_ids` returns nothing. It never means "all spaces".

### SSE events

| Event | Data |
| --- | --- |
| `status` | `{"step": "search" \| "tools" \| "writing"}` |
| `token` | `{"text": "..."}` |
| `sources` | `[{"n", "kind", "document_id", "title", "page", "excerpt"}]` |
| `retract` | `{"text": "<refusal message>"}` |
| `done` | `{"latency_ms", "tokens_in", "tokens_out"}` |
| `error` | `{"code", "message"}` |

`api` relays events as they arrive, then saves the final message and its sources. After a `retract`, it saves the refusal and not the withdrawn text. If the browser disconnects, cancel the LLM call.

The browser's `EventSource` cannot send a POST or an `Authorization` header. In React, use `fetch` and read the `ReadableStream`.

## 9. Security

| Risk | Protection |
| --- | --- |
| Leak between spaces | `api` computes `allowed_space_ids` from the database on every request; `ai` filters both searches; automated test |
| Prompt injection in a document | Passages delimited and declared as data; read-only tools; one corpus file contains an injection attempt, with a test |
| Malicious file | Content-based type check, size limit, parsing timeout, generated storage names |
| Secrets in Git | `.env` ignored, `.env.example` with no real values |
| LLM cost | Per-user rate limit, output token cap, one rewrite at most |
| XSS | Render Markdown with raw HTML disabled |

Passwords use a strong adaptive hash. Demo accounts are created only when `SEED_DEMO=true`.

## 10. Corpus

- **Fictional documents, committed:** at least 12 French documents in `data/corpus/` (procedures, machine manuals, quality sheets, logistics instructions), in PDF, DOCX and Markdown. Each carries the mention "Document fictif". They must cover the example questions.
- **Public documents, not committed:** 10 to 15 French technical documents listed in `data/sources.yaml` with URL, publisher, licence or terms of use, and SHA-256. `scripts/download_corpus.sh` fetches them. Skip any document whose terms are unclear.

Never use confidential company documents.

## 11. Tests and evaluation

### Code tests

- **api:** JUnit and Testcontainers. A user without rights gets 403 or 404 on every document endpoint.
- **ai:** pytest with a fake LLM. Cover each graph path, the single-rewrite limit, invalid citations and `retract`.
- **Isolation:** a question about another space's document returns zero passages from it, for vector search, for full-text search and through MCP.
- **worker:** running a job twice gives the same chunks; an expired lock is recovered.
- **End to end:** one Playwright scenario: sign in, upload, ask, click a source.

No automated code test may call a paid API.

### Gold set

`eval/gold.jsonl`, 50 questions:

| Type | Count | Measured |
| --- | --- | --- |
| Answer is in the documents | 30 | Correct page in the top 5; faithful answer |
| Answer is not in the documents | 10 | Correct refusal |
| Equipment questions | 10 | Correct tool, arguments and figure |

`eval/calibration.jsonl` holds 20 **different** questions, used only to set the evidence threshold.

Each line has `id`, `type`, `question`, `expected_document`, `expected_page`, `expected_answer`, `space` and `reviewed`. Drafted questions start with `"reviewed": false`. **Only Ilyas sets `reviewed` to `true`.**

### Metrics

Recall@5, faithfulness (Ragas, name the judge model), correct refusal rate, false refusal rate, tool accuracy, p95 latency, average tokens per question.

### Experiment

Compare on the same gold set: (A) vector only, (B) hybrid, (C) hybrid with reranker. Publish the table in the README, even when a variant brings no gain.

**Integrity rules.** Every published figure comes from a real run saved in `eval/results/` with date, commit, configuration and model names. Never estimate, round up or invent a figure. Never tune on the gold set. While any gold question is unreviewed, label the results "résultats provisoires".

## 12. Containers and resources

`docker compose up` starts everything: `postgres`, `migrate` (one-shot), `ai`, `worker`, `mcp`, `api`, `web`. Each long-running service has a health check, and dependants wait for it.

Model files live in a named volume, so they download once.

| Service | Memory limit |
| --- | --- |
| `ai` | 4 GB (6 GB with the reranker) |
| `worker` | 2 GB |
| `api` | 768 MB |
| `postgres` | 512 MB |
| `mcp` | 256 MB |
| `web` | 128 MB |

Treat these as starting points: measure, then adjust and record why.

Images must build for `linux/amd64` and `linux/arm64`, use multi-stage builds and run as non-root.

## 13. CI/CD (GitHub Actions)

1. **Every pull request and push:** lint, tests for Java, Python and React, image builds.
2. **Changes in `ai/`, `worker/`, `db/` or `eval/`:** Recall@5 on the committed fictional corpus, no LLM. Fail under the agreed threshold. Cache the model.
3. **Push to `main`:** publish images to GitHub Container Registry.
4. **Manual:** full evaluation with the LLM.

`scripts/ci.sh` runs the same lint and tests locally, because workflows cannot be checked before the owner pushes. Lint workflow files with `actionlint`.

Logs are JSON and carry the same `request_id` from `api` to `ai`. Do not log document content, questions or tokens at INFO level.

## 14. Repository layout

```text
industrial-docs-assistant/
├── web/                 React + TypeScript + Vite
├── api/                 Spring Boot
├── ai/                  FastAPI, LangGraph graph, retrieval, embeddings
├── worker/              ingestion
├── mcp/                 MCP server (own lock file)
├── db/migrations/       Flyway SQL
├── data/                fictional corpus, sources.yaml, seeds
├── eval/                gold set, calibration set, scripts, results
├── docs/                SPEC.md, openapi/, adr/, WALKTHROUGH.md
├── scripts/             ci.sh, download_corpus.sh, cleanup-local.sh
├── compose.yaml
├── .env.example
├── PROGRESS.md
└── README.md
```

## 15. Configuration

| Variable | Meaning |
| --- | --- |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | OpenAI-compatible endpoint |
| `LLM_FAKE` | `true` uses the deterministic fake LLM |
| `EMBEDDING_MODEL` | Default `BAAI/bge-m3` |
| `RERANKER_ENABLED` | Default `false` |
| `EVIDENCE_THRESHOLD` | Set by calibration |
| `JWT_SECRET`, `INTERNAL_TOKEN`, `MCP_DEMO_TOKEN` | Secrets |
| `SEED_DEMO` | Creates fictional demo users and data |

The full stack must start with `LLM_FAKE=true` and no API key.

## 16. Build plan

Do the steps in order. A step is done only when every "Done when" line has been run and observed.

### Step 1: Foundations

- Monorepo skeleton, `compose.yaml` with PostgreSQL and `migrate`, `.env.example`
- Migrations for the three schemas, roles and seeds
- Fictional corpus and `sources.yaml`
- `scripts/ci.sh`, first workflow, one real test per language

**Done when:** `docker compose up` works from a clean clone, and `scripts/ci.sh` passes.

### Step 2: Minimal RAG in Python

- Parsing, chunking and embeddings; vector search only
- Command-line question with citations; fake LLM and real LLM client
- Draft of the 20 calibration questions and the first 20 gold questions

**Done when:** a script prints Recall@5 for variant A and saves the run.

### Step 3: Spring Boot API

- Sign-in, spaces, rights; upload, jobs and worker
- Conversations and SSE relay

**Done when:** upload and question work over HTTP through `api`, and the isolation tests pass.

### Step 4: React interface (MVP)

- Sign-in, document list with live status, upload
- Streaming chat; clicking `[1]` opens the document at the right page
- First README with screenshots

**Done when:** the four example flows that need no MCP work in a browser.

### Step 5: Hybrid search and evaluation

- Full-text search and RRF; optional reranker
- Gold set completed to 50 questions; threshold calibrated on the calibration set
- Results table for variants A, B and C

**Done when:** `eval/results/` holds the three runs and the README shows them.

### Step 6: LangGraph agent

- Full graph from section 6, with citation check and `retract`
- Tests for every path

**Done when:** all graph paths are tested, and retrieval metrics have not dropped since Step 5.

### Step 7: MCP

- Server, three tools, token check; agent connected through `langchain[mcp]`
- Demonstration script with an independent MCP client

**Done when:** the same tool works from the chat and from the external client.

### Step 8: Finish

- Playwright scenario, image publishing workflow, evaluation in CI
- Security review against section 9
- Final README in French: diagram, results, limits, decisions, quick start
- `docs/WALKTHROUGH.md` in French: how one question travels through the code, file by file

**Done when:** a clean clone starts with one command, `scripts/ci.sh` passes, and the final handover is written.

If time runs short, drop work in this order: reranker, Playwright. Never drop evaluation or access rights.

## 17. Work only the owner can do

- Provide the LLM key in `.env` or as a Codespaces secret, never in chat
- Review the gold set answers and set `reviewed: true`
- Push to GitHub and check that the Actions run is green
- Record the demo video
- Read `docs/WALKTHROUGH.md` and the ADRs until every choice can be explained in an interview
