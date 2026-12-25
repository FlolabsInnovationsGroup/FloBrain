# Group-chat message

Paste the text below the line into the team chat. Replace `@M1` to `@M4` with real names.

---

Universal Memory backend: updated pack, and we start. Here is exactly how.

WHAT HAS BEEN DONE

I turned the 61-page roadmap ("FLOBRAIN UNIVERSAL MEMORY", v1.0, stages S0 to S8) into a team pack, and I inventoried the whole Django backend file by file so the plan is based on the code, not on the docs (several docs are stale: they still say PRs target `development` and that the backend is FastAPI; neither is true).

On 18 December we received a second set of documents: "FloBrain Memory: the changes" (52 change requests) and an implementation guide. I have integrated all 52 into the pack. In short: the new store is built on pgvector inside our Postgres instead of ChromaDB; every reader (main chat, room bot, website chat, buddies over HTTP) gets memory through one Context Gateway; an orchestrator sets per question how many queries, results and tokens to use; search is hybrid and multi-query with an AI reranker; four indexes (memories, company knowledge files, chat history, documents) with a router; a data class D0 to D3 on every memory with per-buddy ceilings and opt-in; chat capture right after the first gate; retrieval before archive imports. The S1 core is unchanged and starts as planned. The 52 changes are tasks R0 to R12 in 00-shared/10-RETRIEVAL-PLAN.md, each with an owner.

Each of you gets a zip with everything you need, nothing from the other seats:

- 00-START-HERE-<you>-HANDOFF.md: what you own, reading order, setup steps, the exact prompt to paste into Claude Code, and the loop you follow until your tasks are done.
- docs/features/universal-memory/team/00-shared/: repo map, team plan, the retrieval plan (10-RETRIEVAL-PLAN.md), contracts (routes, models, job states, candidate schema, gateway API, pgvector tables), the Python interfaces between us, conventions, environment setup, decisions, security, test plan, a team STATE.md, and a CLAUDE.md for the backend.
- docs/features/universal-memory/team/<your seat>/: your brief (roadmap and retrieval tasks with deliverables and acceptance criteria word for word), the files you own, your dependencies, your definition of done, your prompt, your STATE.md.
- docs/features/universal-memory/: the roadmap (PDF and text) and the two 18 December documents (PDF and text) so your agent can read the sources itself.
- flobrain-core/backend/universal_memory/tests/: 128 test skeletons, one per acceptance criterion (roadmap and guide), all skipped today. The suite is green. Progress = skips turning into passes.

Important: the six companion files the roadmap mentions (PRD v1.2, OpenAPI, SQL schema, provider registry, backlog, test catalog) are still not available. The contracts in 03-CONTRACTS.md were derived from the roadmap, the guide and the code; I have reviewed and approved them (task S0.2), so they are binding. If a companion file arrives it wins and I will announce the differences.

HOW TO START (everyone, today)

1. Clone FlolabsInnovationsGroup/FloBrain and branch from main exactly as it is on GitHub now (it has none of this yet):
   git fetch origin
   git checkout -b feat/memory-<your-task-id>-<desc> origin/main
   (your handoff gives you the exact branch name)
2. Extract your zip at the root of the clone (the folder with flobrain-core/, flobrain-website/, docs/). The paths inside mirror the repo, so everything lands in place.
3. Set up the environment with 00-shared/06-ENV-SETUP.md (under an hour, SQLite, no Docker needed in week one) and run:
   python manage.py test universal_memory -v 2
   You must see OK with every skeleton skipped and one test passing.
4. Open Claude Code at the repo root on your branch and paste the prompt at the end of your handoff. It will read the pack, propose a plan for your first PR, and wait for your approval. Approve, then let it work in small slices with tests.

WHO DOES WHAT

- @M1 (me): lead, models, migrations, the single canonical write service, contracts, the pgvector store and embed(), the legacy move, storage/quarantine, adapter interface, company knowledge ingest, and the final ChromaDB removal. Tasks S0.1 to S0.3, S1.1, R0, R3, R4 (legacy move), R10, S2.1, S3.1, S3.4, R12. I review every migration and every shared-file PR the same day.
- @M2: authorization (AuthContext with readers, buddy ceilings and opt-in; scoped querysets; personal vs org), list/search/export, the memories index on pgvector, hybrid search with the rank merge, the access matrix and the twelve access tests, delete-every-copy, the ChatGPT and Claude adapters, and security review of every sensitive PR. Tasks S1.2, S1.6, R4, R5, R9, R11, S2.2, S3.2.
- @M3: import API and the job state machine, candidate review and approval, the router and multi-query, the orchestrator and budget, the Context Gateway (in-process and HTTP), buddy proposals, resumable batches. Tasks S1.3, S1.5, R6, R8, R9, R11, S2.3.
- @M4: extraction service (schema, chunking, evidence validation, model client hardened against the model service's current behaviour), the question set and its runner, the reranker, chat history (recent turns, summaries, attachment chunks, room budget), switching the main chat, room bot and website chat to the gateway, chat capture and compression, the Gemini adapter and the archive pipeline, plus QA/DevEx: test plan, fakes and factories, E2E flows, CI gates including the Postgres service with pgvector. Tasks S1.4, R1, R2, R7, R8, R9, R11, S2.4, S3.3.

Three things need people outside the four of us, and I am chasing them: the model service must return errors as errors, accept a reply limit per call and return token usage (today it caps replies at 256 tokens and returns HTTP 200 with the input echoed on failure; this blocks extraction, planning and reranking); DevOps must provide the pgvector image and extension in dev, CI, staging and production; the platform owner must say where the company knowledge files live and who owns them. Details in 10-RETRIEVAL-PLAN.md section 10.

HOW WE WORK TOGETHER

1. Branches: everyone branches from origin/main and every PR targets main. Everything stays dark behind two flags, UM_ENABLED (routes) and RETRIEVAL_V2 (readers use the gateway and the new store), both default off, so merging early is safe. Rebase on origin/main every morning.
2. The pack files you extracted are untracked in your clone. Commit them with your first PR. We all hold identical copies, so git merges them without conflict. Only I edit 00-shared/*; you edit only your own seat folder and the files listed in your FILES-I-OWN.md.
3. Parallel from day one: nobody waits for my models. You code against the signatures in 04-INTERFACES.md and test against the fakes described there, then swap in the real thing when my models PR merges.
4. Every PR: under 400 lines of non-test code, one approval (two including me for shared files like settings, urls, models, migrations, docker-compose, CI), the PR body template from 05-CONVENTIONS.md, and the actual test output pasted. A PR without pasted test output does not get reviewed. "Returns 200" is not done; the acceptance-criterion test passing is done.
5. Tests: you may un-skip only the skeletons your seat owns, in the PR that implements the behaviour. Nothing in tests touches the network, Mongo, S3 or the model service. CI runs on every PR to main; search and access tests run on the CI Postgres service and skip visibly on SQLite.
6. Security: @M2 reviews every PR touching auth, permissions, deletion, model calls or the gateway with the checklist in 08-SECURITY.md. The backend assigns owner, space, sensitivity and data class; no request body is ever trusted for those. Every search takes an AuthContext and its filters live in the SQL. No reader searches an index itself; it calls the gateway.
7. Numbers: every limit is a setting (RETRIEVAL_*); a function with a constant inside is sent back. The orchestrator decides per question.
8. Claude Code: at the start of every session it reads your STATE.md and 00-shared/STATE.md; before you stop, it updates your STATE.md and you commit it with the code. That file is our memory across sessions and across people. Plan first, approve, then code.
9. Daily: 10 minutes, each of us reads the "Next steps" from our STATE.md. Blockers go into 07-DECISIONS-NEEDED.md the same day.
10. Shared files (flobrain/settings.py, flobrain/urls.py, universal_memory/models/*, migrations, users/, teams/, brain/, the old memory/ app, docker-compose.yml, CI): describe what you need in your PR or in 07-DECISIONS-NEEDED.md; I ship it within a day. Do not edit them yourself, except the reader switches that are explicitly M4's.

TIMELINE (S0 to S4 plus the retrieval tasks this cycle; imports after)

- Scaffold PR merged to main first (app registered, routes behind the flag, backend CLAUDE.md, the pack and skeletons). Your first PRs open the same day against fakes. Models merged two days later; everyone switches to real models.
- Thu 8 Jan: S1 exit gate. "Submit text -> job -> extract -> review -> approve -> store -> retrieve -> export" passes against real Postgres and a Celery worker.
- Thu 22 Jan: retrieval baseline. pgvector store, memories index and legacy move, hybrid search, AuthContext extension and gateway, main chat reads the new store behind RETRIEVAL_V2, question-set baseline numbers.
- Thu 5 Feb: smart retrieval. Router and multi-query, reranker, orchestrator with dynamic budgets and chat history, room bot and website chat as readers; the question-set gates pass; the twelve access tests and the fifteen negatives are green on Postgres in CI.
- Thu 19 Feb: knowledge and capture. Company knowledge ingest, chat capture, buddy proposals, delete-every-copy.
- Thu 12 Mar: imports. ChatGPT archives, Claude and Gemini adapters, provider registry.
- Two weeks after RETRIEVAL_V2 is on in production: ChromaDB and the dead code removed, old app retired.

DECISIONS: eighteen architecture decisions are made and written in 07-DECISIONS-NEEDED.md, so nobody waits on me: trunk-based branching from main (ADR-001); a new app universal_memory with a retrieval subpackage (ADR-002, 013); extraction and the model client behind a protocol with fakes in tests (ADR-003); Teams are the organizations (ADR-004); pgvector replaces ChromaDB (ADR-014, replacing ADR-005); Idempotency-Key header (ADR-006); raw uploads and pasted text are not kept after a job finishes (ADR-007); error envelope {detail, code, errors} (ADR-008); scope and dates (ADR-009, 016); UM_ENABLED and RETRIEVAL_V2 flags (ADR-010, 015); a Team with a memory space cannot be cascade-deleted (ADR-011); manual creation goes through the same job and candidate path (ADR-012); one read path with a legacy move and a retirement date for the old app (ADR-015); data classes D0 to D3 with buddy ceilings and opt-in (ADR-017); chat capture right after the S1 gate (ADR-018). Four are open and owned outside the team: where embeddings run (model service), the company knowledge repo and owner, room-scoped memory, and plan caps with D3 handling. If you find evidence against a decision, propose reopening it in that file; do not deviate silently.

Questions in this chat, decisions in the repo.
