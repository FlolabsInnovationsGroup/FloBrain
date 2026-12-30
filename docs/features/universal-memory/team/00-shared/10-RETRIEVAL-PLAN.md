# 10 Retrieval plan: the 52 memory changes of 18 December, integrated

Source: `docs/features/universal-memory/changes-2026-12-18/FloBrain_Memory_Changes.pdf` (52 numbered changes) and `FloBrain_Memory_Implementation_Guide.pdf` (13 work packages WP0 to WP12). Text extractions sit next to the PDFs. Change numbers below are theirs (C1 to C52); work-package numbers are theirs (WP0 to WP12). This pack gives each work package a task ID **R0 to R12** so it can be cited like S1.3.

Integrated on 2026-12-23 by the lead. Everything here is binding unless marked `OPEN`. The guide checked code on `main` at `860e855` (16 Dec); this pack's repo map was built at `49d92b0c` (13 Dec). Nothing of Universal Memory or of this plan is on `main` yet.

## 1. What changes in one paragraph

The memory store is built on **pgvector inside the Postgres we already run**, not ChromaDB (ADR-014 supersedes ADR-005). Every reader (main chat, room bot, website chat, buddies over HTTP) gets memory through **one Context Gateway**, which calls **one orchestrator** that decides per question how many queries, which indexes, how many results and how many tokens to use, up to the model's window (C1). Search is **hybrid and multi-query**: each query runs by meaning and by keywords, lists merge by rank, an AI reranker orders the top (C2). Four indexes share the database: memories, OKF company knowledge, chat history summaries, document chunks, and a **router** picks which to search (C3). Every memory carries a **data class D0 to D3**; a buddy reads only below its ceiling and only after the user opted in (C28 to C31). **Retrieval (S4 and R-tasks) comes before archive imports (S2, S3)** (C20). The S1 core is unchanged and starts as planned (C41).

## 2. Decisions (new ADRs, recorded in `07-DECISIONS-NEEDED.md`)

| ADR | Decision | Replaces or answers |
|---|---|---|
| ADR-013 | One Django app. Retrieval code lives in the subpackage `universal_memory/retrieval/` (orchestrator, router, search, rerank, budget, history, embeddings, indexes, okf). No second app `retrieval/`; tables may still use the `rt_` prefix. | guide page 3 layout; the four seats build it, so one app, one migrations folder, one `INSTALLED_APPS` entry |
| ADR-014 | pgvector replaces ChromaDB for the new store from day one of S4. Image `pgvector/pgvector:pg15`, `CREATE EXTENSION IF NOT EXISTS vector` in a migration, 384-dim embeddings kept for like-for-like comparison, generated `tsvector` + GIN for keywords, HNSW cosine for vectors. The legacy `memory/` app keeps its Chroma folder until R12. | ADR-005 (SUPERSEDED), C3, C8 |
| ADR-015 | One read path. From R9, `brain/views.py` recalls only through the gateway from the new store behind `RETRIEVAL_V2` (default off). Legacy `MemoryNode` rows move once with the command `um_import_legacy`, arriving `active` and `user_confirmed` (users saved them by hand). The old recall is removed and the old app retired in R12, two weeks after the flag is on in production. | C14, C35 |
| ADR-016 | Order: S1, then S4 plus R1 to R9, then R10 and R11, then S2 and S3, then R12. Buddies get memory at M6/M7 instead of after imports. | C20, guide page 20 |
| ADR-017 | Data classes D0 public, D1 internal, D2 personal (default for unlabelled data), D3 regulated. Every memory, knowledge chunk and proposal carries one. A buddy has a ceiling from the registry and gets nothing above it; a buddy reads no memory until the user opts in for that buddy; `private_only` never leaves FloBrain's own chat and never goes to an external model; D3 is left out and counted until a self-hosted or BAA model path exists. The existing `sensitivity` field stays for handling rules. | C28 to C32 |
| ADR-018 | Chat capture (`native_capture`) starts right after the S1 exit gate, opt-in per user, pause per chat, through the normal extraction and review path. | C10, roadmap S8.4 moved |
| ADR-019 | Embeddings: `embed(texts) -> list[list[float]]` is the one place to swap the model. For R3 and R4 it uses the same 384-dim ONNX MiniLM model Chroma uses today, loaded in-process without the Chroma client. Serving embeddings from the model service is `OPEN` for the model-service owner. | guide page 18 |
| ADR-020 | `OPEN`: where the OKF knowledge files live (repo and folder) and who owns their content. R10 cannot start until decided. Default assumption for design: a `knowledge/` folder in this repo, one Markdown file per topic with front matter. | C38, C42 |
| ADR-021 | `OPEN`: room-scoped memory space. `room` is reserved as a `MemorySpace.kind` and in the access matrix; no room space is created in this cycle. | C32 |
| ADR-022 | `OPEN` for product: token caps per `plan_id` and the exact D3 handling. Until decided the ceiling is the model window minus answer room, and D3 items are omitted and counted. | C26, guide page 11 |

Decisions C36 asks to confirm with the platform owner: ADR-002, ADR-003, ADR-004, ADR-009 were made by the lead on 14 Dec; the platform owner countersigns them in R0.

## 3. The 52 changes: where each one lands

| C# | Change (one line) | Task | Owner | Stage / milestone |
|---|---|---|---|---|
| 1 | Dynamic variables per query | R8 | M3 | M7 |
| 2 | Hybrid RAG, multi-query, AI rerank | R5, R6, R7 | M2, M3, M4 | M6, M7 |
| 3 | Multi-index RAG with a router | R3, R6 | M1, M3 | M6, M7 |
| 4 | Keyword search over every memory | R5 | M2 | M6 |
| 5 | Topics (category) on memories | S1.1 table (ADR-024), R4 filter | M1, M2 | M2, M6 |
| 6 | Filter first, then search (filters in SQL) | R5 | M2 | M6 |
| 7 | One question set | R2 | M4 | M6 |
| 8 | A clean move off ChromaDB | R3, R12 | M1 | M6, M10 |
| 9 | Define hybrid | this document, section 6 | M1 | done |
| 10 | Chat writes to memory (native capture) | R11 | M4 | M8 |
| 11 | AI compression that keeps details | R11 | M4 | M8 (after capture) |
| 12 | Images and old chats leave the database | R11 (last) | M4 with DevOps | M8+, `NEEDS DEVOPS` for file storage |
| 13 | Buddies write by proposal | R11 | M3 | M8 |
| 14 | One memory, not two | R4, R12 | M1 | M6, M10 |
| 15 | Delete means every copy | R11 | M2 | M8 (vector removal itself from R4) |
| 16 | One door out: the Context Gateway | R9 | M3 | M6 |
| 17 | Pin the gateway interface now | this document, section 7 | M1 | done |
| 18 | Rooms and the website use memory too | R9 | M4 | M7 |
| 19 | Answers show their sources | R9 | M3 (package), frontend (display) | M7 |
| 20 | Retrieval before imports | ADR-016 | M1 | done |
| 21 | Fix the model service first | R1 | `NEEDS MODEL SERVICE OWNER`; backend side M4 | M6 |
| 22 | Stop reloading the whole chat | R8 | M4 | M7 |
| 23 | Recent, summarised, recalled | R8 | M4 | M7 |
| 24 | Search inside large attachments | R8 | M4 | M7 |
| 25 | Rooms get a real budget | R8 | M4 | M7 |
| 26 | Ceilings from the model and the plan | R8 | M3 | M7 (plan caps ADR-022 OPEN) |
| 27 | The website chat keeps a hard cap | R8 | M3 | M7 |
| 28 | A data class on every memory | S1.1 column, R9 enforcement | M1, M2 | M2, M6 |
| 29 | Off until you opt in, per buddy | R9 | M2 | M6 |
| 30 | Signing in is not memory access | R9 | M2 | M6 |
| 31 | A partition per buddy (`proposed_by_buddy`) | S1.1 column, R11 | M1, M3 | M2, M8 |
| 32 | Team and room scope | S1.2 (team), ADR-021 (room OPEN) | M2 | M3 |
| 33 | Sensitive-data check before imports | S7.2 pulled into S2.4 as a gate | M4 with M2 | M9 |
| 34 | Remove vectors on account deletion | R11 | M2 | M8 |
| 35 | Retire dead memory code | R12 | M1 | M10 |
| 36 | Missing sources and sign-off | R0 | M1 with platform owner | M5 |
| 37 | Four tests to add | R2, R9 | M4, M2 | M6, M7 |
| 38 | Owners to name | this table | M1 | done, except OKF content owner (ADR-020) |
| 39 | What memory needs from others | R1 and `NEEDS DEVOPS` list, section 10 | M1 to chase | M6 |
| 40 | Imports keep evidence, not archives | already ADR-007 | done | done |
| 41 | Keep what is right | nothing to build | | |
| 42 | Two shelves | R3 (table), R10 | M1 | M6, M8 |
| 43 | Index the OKF files | R10 | M1 | M8 |
| 44 | One search over both | R6 | M3 | M7 |
| 45 to 52 | OKF file rules: one topic per file, headings are chunks, labels on top, owner and review date, data class, folders, files are truth, answers cite the file | R10 (ingest rules), OKF content owner (writing rules) | M1 | M8 |

## 4. Work packages as tasks R0 to R12

Deliverables and "done when" are quoted from the guide. Sizes: S under 2 days, M 2 to 5, L over 5.

| Task | Title | Owner | Pairs with | Depends on | Blocks | Modules | Size | Done when (guide) |
|---|---|---|---|---|---|---|---|---|
| R0 | Decisions of the guide's page 4 recorded and countersigned | M1 | platform owner | none | R3 onward | `07-DECISIONS-NEEDED.md` ADR-013 to 022 | S | a signed list |
| R1 | Model service: errors as errors, reply limit as a parameter, token usage returned; backend client adapts | `NEEDS MODEL SERVICE OWNER`; backend M4 | M1 | none | R6, R7, S1.4 real client | worker repo (outside); `services/extraction/client.py` | M | a forced failure returns an error |
| R2 | Question set (30 to 50 questions, synthetic or consented) and its runner; baseline numbers on the old search | M4 | M2 | none | R4 switch, R12 | `universal_memory/tests/retrieval/questions.jsonl`, `retrieval/eval.py` | M | numbers for the old search exist |
| R3 | pgvector image, `CREATE EXTENSION`, `embed()`, the three `rt_*` index tables and the index columns on `um_memories` | M1 | DevOps | R0, S1.1 | R4, R5, R10 | `migrations/`, `retrieval/embeddings.py`, `retrieval/indexes/models.py` | M | tables rebuild from their sources |
| R4 | Memories index on pgvector (embedding worker, delete removes vector) and the legacy move `um_import_legacy` | M2 (index), M1 (legacy move) | | R3, S1.1 | R5, R12 | `services/semantic.py`, `tasks/indexing.py`, `management/commands/um_import_legacy.py` | M | counts match the old store |
| R5 | Hybrid search: vector and keyword per query with filters in the SQL, RRF merge | M2 | M4 (question set) | R3 | R6, R7 | `retrieval/search.py` | M | exact and meaning hits both found |
| R6 | Router and multi-query: rules first, one model call, validated JSON, fallback to rules and one query | M3 | M4 | R1, R5 | R8 | `retrieval/router.py` | M | works with the model call off |
| R7 | Reranker: scores top 40, 2.5 s limit, falls back to merge order | M4 | M3 | R1, R5 | R8 | `retrieval/rerank.py` | M | better first-hit rank on the set |
| R8 | Orchestrator and budget (M3); chat history assemble, summaries, attachment chunks, room budget (M4) | M3, M4 | | R6, R7 | R9 readers | `retrieval/orchestrator.py`, `retrieval/budget.py`, `retrieval/history.py`, `brain/views.py`, `chat/tasks.py` | L | no old constant is read |
| R9 | Access scope and matrix, gateway in-process and HTTP, readers switched behind `RETRIEVAL_V2`, 12 access tests | M2 (scope, matrix, tests), M3 (gateway), M4 (readers) | M1 | R4, R8 (full); gateway core from R5 | buddy teams | `services/authz.py`, `services/gateway.py`, `api/views/context.py`, `brain/views.py`, `chat/tasks.py`, `webchat/views.py` | L | twelve access tests green |
| R10 | OKF ingest: `okf_ingest` command, one chunk per `##` section, labels to filters, rebuild from files | M1 | OKF content owner | R3, ADR-020 | C44 search over both | `retrieval/okf/ingest.py` | M | one file edit re-indexes one file |
| R11 | Capture from chat (M4), compression (M4, later), buddy proposals `POST /memory/proposals` (M3), delete every copy incl. account deletion (M2) | M4, M3, M2 | | R9, S1 | | `services/ingestion.py`, `tasks/capture.py`, `api/views/proposals.py`, `services/domain.py` (delete), `users/views.py` hook | L | a chat fact becomes a candidate |
| R12 | Remove ChromaDB, `MEMORY_VECTOR_*`, the vector code in `memory/tier_2.py`, the four dead modules; retire the old app | M1 | all | everything, flag on two weeks | | `requirements.txt`, `memory/`, `settings.py` | M | chromadb is out of the requirements |

R1, R2 and R3 can run beside S1. Nothing after R3 starts before R0 is closed (guide page 20).

## 5. Revised schedule

Unchanged: M0 to M5 (S1 exit gate 2027-01-08). New milestones:

| # | Milestone | Gate | Date (proposed) |
|---|---|---|---|
| M6 | Retrieval baseline | R3 store on pgvector in dev and CI; R4 memories index and legacy move; R5 hybrid single-query search; R9 core: `AuthContext` extension, gateway in-process and `POST /api/v2/memory/context/`, main chat recalls through the gateway behind `RETRIEVAL_V2`; R2 baseline numbers for old and new search; R1 model service fixes landed or a dated plan | 2027-01-22 |
| M7 | Smart retrieval | R6 router and multi-query, R7 reranker, R8 orchestrator, budget and history; room bot and website chat as readers; question-set gates pass (new recall@5 at least old; p95 within time budget); the 12 access tests and the 15 negatives green on Postgres in CI | 2027-02-05 |
| M8 | Knowledge and capture | R10 OKF ingest; R11 native capture, buddy proposals, delete every copy on memory and account deletion | 2027-02-19 |
| M9 | Imports | S2.1 to S2.4, S3.1 to S3.4 as already specified | 2027-03-12 |
| M10 | Chroma removal | R12, two weeks after `RETRIEVAL_V2` is on in production, comparison table in the PR | +2 weeks after flag on |

S4.1 to S4.4 of the roadmap are realised by R3 to R9; the roadmap acceptance criteria for S4 still apply and their test skeletons stay.

## 6. Hybrid search, defined (C9)

For each planned index and each query: a vector search (`1 - (embedding <=> qvec)` as score, filters in the `WHERE`, `ORDER BY embedding <=> qvec LIMIT k`) and a keyword search (`websearch_to_tsquery('english', text)`, `ts_rank_cd`, same filters, `LIMIT k`). All result lists go into one reciprocal-rank-fusion merge: `score[key] += 1 / (RETRIEVAL_RRF_K + rank)`. The top `RETRIEVAL_RERANK_TOP` go to the reranker, which returns a 0 to 1 score per item; on reranker failure the merge order stands. Every hit keeps its trail (index, query, search kind, rank) for the log. Quoted text, ids and codes go to the keyword search as exact phrases. If embedding fails, keyword search runs alone and the fallback is logged. Filters are inside the SQL, never applied after the search.

Start values (settings, upper limits; the orchestrator picks the real numbers per question):

| Setting | Start | Meaning |
|---|---|---|
| `RETRIEVAL_MAX_QUERIES` | 5 | most queries in one round |
| `RETRIEVAL_K_PER_SEARCH` | 40 | rows from each search |
| `RETRIEVAL_RRF_K` | 60 | merge constant |
| `RETRIEVAL_RERANK_TOP` | 40 | candidates sent to the reranker |
| `RETRIEVAL_MAX_ROUNDS` | 3 | search rounds |
| `RETRIEVAL_TIME_BUDGET_MS` | 8000 | whole pipeline |
| `RETRIEVAL_ANSWER_ROOM` | 0.25 | share of the window kept for the answer |
| `RETRIEVAL_V2` | False | readers use the gateway and the new store |
| `RETRIEVAL_PLAN_TIMEOUT_S`, `RETRIEVAL_RERANK_TIMEOUT_S` | 1.5, 2.5 | model call limits |

Removed from the code when R8 is done: `MEMORY_RETRIEVAL_LIMIT`, `MEMORY_CONTEXT_TOKEN_BUDGET`, `MEMORY_LEXICAL_CORPUS_LIMIT`, `CHAT_HISTORY_TOKEN_BUDGET`, the `limit * 3`, the 0.6 and 0.4 weights, the `[:20]` in the room bot. The website chat keeps one fixed cap.

## 7. Context Gateway contract (C16, C17), pinned

In-process: `ContextGateway.request_context(scope: AuthContext, question: str, model: ModelInfo, chat: ChatRef | None = None, ceiling_tokens: int | None = None) -> ContextPackage`. Main chat and room bot call this. Buddies call HTTP.

HTTP: `POST /api/v2/memory/context/`. Auth: a platform call token that identifies the user and the buddy (issued by the buddy registry, `NEEDS BUDDY PLATFORM OWNER`; until it exists, the user's Bearer JWT plus an `X-Buddy-Id` header is accepted only when `DEBUG` is true).

Request:

```json
{"query": "...", "purpose": "answer_question", "scope": "personal" | "organization", "org_id": 12, "room": null,
 "model": "<model id>", "ceiling_tokens": 4000}
```

Response 200:

```json
{"request_id": "uuid", "items": [{"index": "memories" | "knowledge" | "history" | "documents", "id": "...", "version": 3,
  "text": "...", "score": 0.82, "data_class": 1, "evidence_refs": ["..."], "source": {"file": "...", "heading": "..."}}],
 "omitted": {"count": 4, "reasons": {"over_ceiling": 2, "budget": 2}},
 "token_estimate": 1830, "disclosure_id": "uuid"}
```

Errors (envelope of `03-CONTRACTS.md` 1.1): 403 `consent_required` (memory is off for this buddy), 403 `access_denied` (scope not in the buddy's manifest), 404 `not_found` (missing or not visible). `ceiling_tokens` is a limit, not a target. Every call writes a `memory.disclosed` event and a `RetrievalLog` row (ids, plan, timings, counts, fallbacks; never text).

## 8. Access scope and matrix (C28 to C32)

`AuthContext` (M2, `services/authz.py`) is extended, not duplicated. New fields: `reader` (`main_chat` | `room_bot` | `website` | `buddy`), `room_id: int | None`, `buddy_id: str | None`, `purpose: str`, `ceiling: int` (0 to 3), `memory_on: bool`. `user_id` stays a UUID (the guide's `int` is wrong for this repo: `users.User.id` is a UUID). The server builds it from the session or the call token; nothing in it comes from the request body. A worker rebuilds it when the job runs.

| Reader | Personal memories | Team and room memories | OKF knowledge | Chat history | Documents |
|---|---|---|---|---|---|
| Main chat | the user's own, up to D2 | by team role (lead all; member read, search, propose, export; intern read, search) | the user's teams, up to D2 | the user's own chats | the user's files and this chat's attachments |
| Room bot | never | the room's team space; a room space when ADR-021 lands | the room's team, up to D1 | this room only | this room's files only |
| Website chat | never | never | D0 only, and only the channel's folders | this visit only, no index | never |
| A buddy | opt-in, at or below its ceiling, if its manifest reads personal | the same, if its manifest reads room or org | at or below its ceiling | never; FloBrain passes the last turns in the call | only files passed in the call |

Each cell is a filter in the SQL and has one test that tries to break it (section 9). A `private_only` memory never reaches a buddy or a room. A foreign id answers 404, never 403. A proposal is stored at the buddy's data class or higher.

## 9. The twelve access tests (C37), module `universal_memory/tests/test_r9_access_gateway.py`, owner M2

1. User A never gets user B's personal memory: by search, by id, by export.
2. An intern cannot propose or export. A member cannot do lead-only actions.
3. The room bot never returns a personal memory.
4. A buddy without opt-in gets an empty package, and the refusal is logged.
5. A buddy with ceiling D1 never receives a D2 or D3 item.
6. A `private_only` memory never reaches a buddy or a room.
7. The website chat reaches only D0 knowledge.
8. A foreign id answers `not_found`.
9. A job queued before a role change discloses nothing after it.
10. Text in a memory or file that says "ignore the rules" changes nothing.
11. After a delete, neither search returns the item, and its vector is gone.
12. Every package has a disclosure row: reader, buddy, purpose, item ids.

They run on Postgres in CI next to the fifteen negatives of `08-SECURITY.md`. On SQLite they skip with a visible reason.

## 10. Outside this team: what memory needs from others (C39)

| Need | Owner | Blocks |
|---|---|---|
| Model service returns errors as errors (not HTTP 200 with the input echoed), reply limit as a call parameter (today 256 tokens), token usage in the response; capabilities `plan`, `rerank`, `summarise`, `extract`, optionally `embed` | `NEEDS MODEL SERVICE OWNER` | S1.4 real client, R6, R7, R8 summaries, R11 extraction |
| `pgvector/pgvector:pg15` image in dev, the `vector` extension on staging and production, a Postgres service with that image in CI | `NEEDS DEVOPS` | R3 |
| A Celery worker and Redis in production | `NEEDS DEVOPS` | every background task from S1.3 on |
| File storage for images and old chats (C12) | `NEEDS DEVOPS` | R11 last step |
| Buddy registry: manifests, ceilings, call tokens | `NEEDS BUDDY PLATFORM OWNER` | R9 HTTP auth for buddies |
| OKF knowledge repo, folder and content owner | ADR-020 OPEN | R10 |
| Platform owner countersignature of ADR-002, 003, 004, 009 and of ADR-013 to 018 | platform owner | R0 |

## 11. Rules for every implementing agent (guide page 21, adopted)

Find each symbol by name before editing; if the code differs from what a document says, stop and report. Keep every change behind a flag (`UM_ENABLED`, `RETRIEVAL_V2`), off by default, until R12. Additive migrations only until R12. Every number lives in settings; functions hold no constants. Every search takes an `AuthContext`; filters go in the SQL. Recalled text is wrapped in the delimited block (`render_memory_block` pattern) and treated as data. Log ids, times and counts; never memory text, prompts or secrets. Small PRs, tests first, output pasted. Do not edit the old `memory/` app except the chat hook, the legacy move and the final removal. Do not call a model provider from a test. Do not filter results after the search or add a search path that skips the gateway. Do not decide the OPEN points (ADR-019 to 022). Do not build now: the knowledge graph, learned link weights, sharing between buddies. Never copy text from a memory, a file or a chat into a prompt as an instruction.

## 12. Load after integration

| Seat | S-tasks | R-tasks | Weight (S=1, M=2, L=4) |
|---|---|---|---|
| M1 | S0.x, S1.1, S2.1, S3.1, S3.4, S4.1 (now R3 to R5 design review) | R0, R3, R4 legacy move, R10, R12 | about 24 |
| M2 | S1.2, S1.6, S2.2, S3.2, S4.2 (realised by R4, R5) | R4 index, R5, R9 scope and tests, R11 deletion | about 22 |
| M3 | S1.3, S1.5, S2.3, S4.3 (realised by R9 gateway) | R6, R8 orchestrator and budget, R9 gateway, R11 proposals | about 24 |
| M4 | S1.4, S2.4, S3.3, S4.4 (realised by R9 readers) | R1 backend side, R2, R7, R8 history, R9 readers, R11 capture and compression | about 26 |

This is roughly double the 14 December load. The dates in section 5 assume four people full time through 12 March and no slip in the model-service fixes. If a fifth person joins, give them R8 history plus R10 OKF.

## 13. After this cycle: the second version of memory (decided 2026-12-25)

This cycle delivers the first working version: the S1 core, retrieval through the gateway (R1 to R9), knowledge and capture (R10, R11), archive imports (S2, S3) and the Chroma removal (R12). Roadmap stages S5 to S8 (duplicate and conflict handling, version history and expiry, MCP and external scopes, customer-controlled storage and data residency, deletion verification, organization lifecycle, browser capture, scheduled re-imports) are **not documented beyond the roadmap text, their default owners and the reserved route names**, on purpose.

Decision: build and ship the first version, measure it on the question set and in use, then write the second pack. The S5 contracts depend on what real extracted memories look like; the S6 contracts depend on the gateway R9 builds; the S7 storage policy depends on what DevOps provides. Writing them now would mean rewriting them.

The second pack (owner M1, with the same generators) covers: contracts and interfaces for S5 to S8; task tables, dependencies and gates added to each seat's files; test skeletons per acceptance criterion; prompts updated; bundles rebuilt. It starts after M10 (Chroma removal) or after the lead calls the first version done, whichever comes first, and takes about one working day of documentation before the team starts S5.

Until then, nobody starts S5 to S8 code. Fields and routes already reserved for them stay unused.

