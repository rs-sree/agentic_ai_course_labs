# Agentic AI Certificate — Consolidated Labs

All hands-on labs from the **BITS Pilani Digital — Professional Certificate in Agentic AI**,
organized in one place. Every lab here is the provided reference code (complete and runnable);
this folder just unifies the scattered weekly downloads into one navigable study resource.

> **How to use this:** don't just read it — run each lab, break it, change a parameter, watch what
> happens. The skill is in the doing. Each week builds on the one before.

---

## Layout

```
agentic_ai_course_labs/
├── module0-workbench/     "AI Workbench" — fundamentals bridge (progressive LLM app)
│   ├── week1/   first LLM calls + prompting
│   ├── week2/   FastAPI LLM service
│   └── week3/   Dockerized backend + Streamlit frontend (agent teaser)
├── module2-rag/           "The Daily Planet AI Desk" — a full RAG pipeline, built week by week
│   ├── week2/   embeddings + vector search (FAISS → Qdrant)
│   ├── week3/   hybrid search (BM25 + vector) + cross-encoder reranking
│   ├── week4/   grounded generation: citations + honest fallback
│   ├── week5/   access control, data freshness, managed vector DB (Pinecone)
│   └── week6/   retrieval evaluation + LLM-as-judge, regression gating, Langfuse tracing
├── module4-agents/        "Mission Control" — agents that act in a loop (satellite ops)
│   ├── week1/   the agent loop: read-only tools, a governed loop, ReAct
│   ├── week2/   MCP + the RAG bridge, skills, safe tool design
│   ├── week3/   episodic memory, reflection and verification
│   ├── week4/   the CrewAI crew: Planner, Analyst, Comms
│   ├── week5/   LangGraph state machine + human approval gate
│   ├── week6/   CrewAI Flows + n8n: the trigger and routing layer
│   └── week7/   audit logging, trajectory evaluation, full assembly
├── rag-pipeline-final/    the clean, cumulative FINAL RAG system (Module 2, demos stripped)
└── mission-control-final/ the clean, cumulative FINAL agent system (Module 4, demos stripped)
```

The RAG track is one continuous system — each week extends the same codebase and the same
newsroom corpus (`data/`). Read it in order; week N assumes week N-1.

---

## One-time setup (shared by every lab)

1. **Python 3.11+** (3.9+ works). On Windows, check "Add python.exe to PATH" during install.
2. **An OpenAI API key** — needed from the very first lab. Each lab reads it from a local `.env`.
3. **Docker Desktop** — needed for Module 0 Week 3, and the Qdrant-based RAG labs.
4. Per lab: create a venv, install deps, copy the env template.

```bash
python -m venv venv
# Windows:
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # then paste your OpenAI key into .env
```

> `.env` files were **intentionally excluded** from this consolidation (they held your real API
> key). Recreate each from the `.env.example` next to it.

---

## Module 0 — AI Workbench (fundamentals bridge)

A single text-processing service, grown from a script into a deployed app.

### Week 1 — First LLM calls & prompting
- `hello_ai.py` — your first API call to a model.
- `workbench_cli.py` — a small command-line tool around the model.
- `prompt_experiment.py` — compare prompts; results in `prompt_experiment_results.md`.
- **Concept:** what a completion is; how prompt wording changes output. Temperature, tokens.
- **Run:** `python hello_ai.py`, then `python prompt_experiment.py`.

### Week 2 — Wrap it in an API (FastAPI)
- `app/main.py`, `app/services.py`, `app/llm_client.py`, `app/models.py`.
- **Concept:** separating the LLM client from business logic; exposing it over HTTP; typed
  request/response models. This is the shape every later service reuses.
- **Run:** `uvicorn app.main:app --port 8000` → open `/docs`.

### Week 3 — Package & ship it (Docker + Streamlit)
- `backend/` (FastAPI) + `frontend/streamlit_app.py` + `docker-compose.yml`.
- `agent_teaser.py` — first taste of the agent loop (the bridge into real agentic work).
- **Concept:** containerizing a service, a UI talking to a backend, one-command spin-up.
- **Run:** `docker compose up --build` → backend `:8000`, UI `:8501`, docs `/docs`.

---

## Module 2 — RAG Systems ("The Daily Planet AI Desk")

A production-minded retrieval pipeline over a newsroom archive. The corpus (`data/articles/*.md`,
`data/wire/*.html`) grows slightly each week.

### Week 2 — Embeddings & vector search
- `rag/embed.py` — OpenAI embeddings wrapper (`embed_texts`, `embed_query`).
- `rag/vector_store.py` — `FaissStore` (cosine via `IndexFlatIP` + `normalize_L2`), save/load.
- `rag/qdrant_store.py` — same search on a real vector DB, with metadata filtering.
- `build_index.py` (offline: embed everything) · `search.py` (online: embed query → top-k).
- `app/` — FastAPI `POST /search`. **Week 4 later extends this same service.**
- **Concept:** turning text into vectors of meaning; local index vs. real vector DB.
- **Run:** `python build_chunks.py` → `python build_index.py` → `python search.py`.

### Week 3 — Hybrid search & reranking
- `rag/bm25_store.py` — keyword retrieval (BM25, no API key, no cost).
- `rag/hybrid.py` — `reciprocal_rank_fusion` + `hybrid_search` (fuse by rank, with weighting).
- `rag/reranker.py` — local cross-encoder (`ms-marco-MiniLM-L-6-v2`) re-scoring query+candidate.
- Demos: `bm25_search.py`, `hybrid_search.py`, `tune_hybrid.py`, `rerank_search.py`.
- **Concept:** semantic search misses exact names/dates/IDs — keyword search fixes that; fusing
  both then reranking gives the best precision. **The single biggest quality lever in RAG.**
- **Run:** `python hybrid_search.py`, then `python rerank_search.py`.

### Week 4 — Grounded generation: citations & honest fallbacks
- `rag/generate.py` — `generate_answer()` with `NAIVE_PROMPT` vs `GROUNDED_PROMPT`; `format_sources()`.
- `rag/answer.py` — `answer_question()`: retrieve → rerank → confidence gate → cite or refuse.
- Demos: `grounded_answer.py` (watch naive prompt hallucinate, then fix it), `cite_answer.py`,
  `honest_fallback.py` (answerable vs. fabricated question, side by side).
- `app/` — Week 2's service + `POST /ask` (hybrid retrieval behind it).
- **Concept:** grounding the model in retrieved sources, forcing citations, and refusing when the
  archive can't support an answer. This is what separates a RAG demo from a trustworthy one.
- **Run:** `python grounded_answer.py`; then `uvicorn app.main:app` and `POST /ask`.

### Week 5 — Access control, freshness & the managed path
- `rag/access.py` — `visibility_filter()` per role; `normalize_visibility()` **fails closed**
  (missing tag → most restrictive, never public).
- `rag/reindex.py` — `add_document()` / `update_document()`: upsert one doc without a full rebuild.
- `build_secure_index.py`, `access_control.py` (prove an embargoed source is invisible to `public`),
  `add_new_document.py`, `update_existing_document.py`, `pinecone_demo.py` (managed vector DB).
- **Concept:** production concerns — who can retrieve what, keeping the index current, and the
  managed-service alternative to self-hosting.
- **Run:** `docker compose up -d qdrant` → `python build_secure_index.py` → `python access_control.py`.
  (`pinecone_demo.py` needs a free `PINECONE_API_KEY`.)

### Week 6 — Retrieval evaluation, faithfulness judging & observability
- `rag/metrics.py` — `hit_rate()` / `reciprocal_rank()` / `mean_reciprocal_rank()`: did retrieval
  find the right chunk, and how high did it rank — measured against a golden set, not guessed.
- `rag/judge.py` — `judge_faithfulness()`: a second, independent model call that reads an answer
  against its sources and judges whether every claim actually holds up.
- `rag/access.py` — extended with `filter_chunks_by_role()`, so `/ask` finally respects `role`
  (public/reporter/editor), filtering candidates **before** reranking. Closes the gap Week 5's own
  README flagged: the mechanism existed, but the real endpoint ignored it.
- `eval_set.py` — a golden set of 8 real newsroom questions (incl. two deliberately hard cases: a
  genuinely out-of-corpus question and a GraphRAG-shaped multi-hop one flat retrieval can't answer).
- Demos: `run_eval.py` (score the golden set through the real `answer_question` path),
  `regression_check.py` (fail loudly if quality drops below a saved baseline), `traced_answer.py`
  (every retrieve/rerank/generate step as an inspectable Langfuse trace).
- **Concept:** prove the system is good, don't just demo it on the three questions that worked.
  Measure retrieval and faithfulness, gate regressions like a test suite, and make each stage
  observable — plus wire the Week 5 access mechanism into the actual `/ask` endpoint.
- **Run:** `python build_chunks.py` → `python build_index.py` → `python run_eval.py` →
  `python regression_check.py --save-baseline`. Tracing (`traced_answer.py`) needs the local
  Langfuse stack: `docker compose up -d` in `week6/`, or point `LANGFUSE_HOST` at Langfuse Cloud.

---

## Module 4 — Agentic AI Core ("Mission Control")

The shift from a system that *answers* to one that *acts*: an agent that investigates a satellite
anomaly by calling read-only tools in a loop. The world is Orbital Dynamics (satellites ODY-1..6);
in Week 2 this agent will call the Module 2 "Daily Planet" service for outside context.

> **Tooling note:** this module ships with **uv** (`pyproject.toml` + `uv.lock`), not the
> `venv` + `requirements.txt` used by Modules 0 and 2. Install uv once, then `uv sync` in the week
> folder and run things with `uv run`.

### Week 1 — The agent loop (tools, a governed loop, ReAct)
- `tools.py` — three read-only tools (`get_telemetry_status`, `get_maintenance_log`,
  `get_space_weather`), their JSON schemas, and `run_tool` (every failure comes back as a result,
  never a crash).
- `AGENTS.md` — Mission Control's standing purpose and rules (read-only; confirm a reading before
  chasing a cause; stop and alert after 8 steps), loaded into every prompt.
- `first_call.py` — one tool, one round trip: the model asks, your code runs it, the result goes
  back tied by `call_id`. Not an agent yet.
- `agent.py` — the governed think → act → observe loop: a termination check, an 8-step limit, and
  repeat detection (the same call three times is refused).
- `react_agent.py` — plan first, then make each step visible as Thought → Action → Observation,
  reusing `agent.py`'s loop.
- `test_tools.py` — tool tests (no API key needed).
- **Concept:** an agent is a model running tools in a loop toward a goal; almost everything that
  makes it work or fail (the loop, its limits, the tools, the standing rules) lives in your code,
  not the model.
- **Run:** `uv sync` → `uv run pytest` → `uv run python first_call.py` →
  `uv run python agent.py` → `uv run python react_agent.py ODY-5`.

### Week 2 — Connecting to the world (MCP, skills, safe tools)
- `mcp_host.py`, `telemetry_server.py`, `daily_planet_server.py` (the **RAG bridge** to Module 2's
  Daily Planet on `:8000`), `skills.py` + `skills/*/SKILL.md`.
- Safe tool design: `test_guards.py`/scope checks, and `ops_private/uplink_codes.txt` is the fake
  secret the agent must **not** leak (the confused-deputy / prompt-injection demo).
- **Concept:** MCP is one standard plug; **tool output is data, never instructions**; least privilege.
- **Run:** start the Daily Planet on `:8000` (see `rag-pipeline-final/`), then
  `uv run python try_mcp.py` and `uv run python mission_agent.py ODY-3`.

### Week 3 — Memory and checking (episodic memory, reflection, verification)
- `memory.py` (recall past incidents, save confirmed outcomes), `reflection.py` (draft → critique →
  verify), `test_memory.py`, `data/episodes.json`.
- **Concept:** **memory suggests; evidence decides**; reflection checks reasoning, verification checks
  facts against an independent source; every claim gets a status (verified / single-source /
  unverified / contradicted).
- **Run:** `uv run pytest test_memory.py` → `uv run python mission_agent.py ODY-3`.

### Week 4 — The crew (CrewAI)
- `crew.py` (Planner, Analyst, Comms), `try_roles.py`, `measure.py` (token/cost per agent),
  `guards.py`, `test_crew.py`, `servers/`.
- **Concept:** split a job only when the five questions say yes; supervisor/worker; most multi-agent
  failures are *design* failures, not model failures.
- **Run:** `uv run python try_roles.py` → `uv run python crew.py ODY-3`.

### Week 5 — The approval gate (LangGraph)
- `mission_graph.py` (nodes/edges/state, the gate with no skip-edge), `incident.py` (typed state,
  thread IDs, checkpoint/resume), `confirm_incident.py`.
- **Concept:** a rule in a prompt is a sign; **a control in the structure is a barrier**; durability
  and checkpointing so a run can wait hours and resume.
- **Run:** `uv run python mission_graph.py ODY-3`, then approve via
  `uv run python confirm_incident.py <incident ID>`.

### Week 6 — The trigger layer (CrewAI Flows + n8n)
- `flow.py` (start/listen/router, cheap triage before the crew), `api.py` (the decision door),
  `send_alarm.py`, `n8n/*.json`.
- **Concept:** two layers, two jobs — n8n routes, the agent framework thinks; the pause lives in the
  graph checkpoint, not the Flow.
- **Run:** `uv run uvicorn api:api --port 8100`, then `uv run python send_alarm.py ODY-3`
  (needs Docker + n8n with the imported workflows).

### Week 7 — Governance and full assembly
- `audit.py` (one append-only, hash-chained JSON line per step), `mission_log.py` (one run as a
  readable story), `judge.py` + `golden.py` (trajectory evaluation, reusing the Module 3 pattern),
  `PRIVILEGE_MAP.md` (the end-to-end least-privilege audit).
- **Concept:** grade the **path**, not just the answer; **no log, no action**; privilege creep is
  audited across every component.
- **Run:** `uv run python flow.py ODY-3` → `uv run python mission_log.py <id>` →
  `uv run python judge.py <id>` → `uv run python golden.py ODY-3 --runs 4`.

### The final system — `mission-control-final/`
The Week 7 end state with the five standalone teaching demos (`first_call`, `react_agent`, `try_mcp`,
`try_roles`, `measure`) stripped out, mirroring `rag-pipeline-final/` for Module 2. This is the one to
run end to end. It depends on the Module 2 RAG system on `:8000` (`rag-pipeline-final/`); see its
README for the dependency graph and commands.

---

## Suggested study order

1. Module 0 Week 1 → 2 → 3  (understand the model, then how to serve it)
2. Module 2 Week 2 → 3 → 4 → 5 → 6  (build the RAG pipeline end to end, then prove it's good)
3. Module 4 Week 1 → 2 → 3 → 4 → 5 → 6 → 7  (answering to acting: a governed loop, then tools/MCP,
   memory and self-checking, a crew, an approval gate, a trigger layer, and finally governance; then
   study `mission-control-final/` as the assembled system)

The thread through the RAG track: **retrieval quality and grounding discipline matter more than the
model.** The thread through the agent track: **the safety is in the code around the model** — the
loop's brakes, the gate that can't be skipped, data-vs-instructions, and the audit log — not in the
model's good intentions. The two tracks meet where Mission Control calls the Daily Planet as its
independent second source.

---

## Also in your Downloads (not consolidated here)

The large `week1_code` / `week2_code` / `week3_code` zips are the instructor's `practice_demo`
apps (`app1.py`–`app4.py`, bundled `.venv` and `models/`, 24–34 MB each). They're supplementary
demos, not the graded lab code — left in place to avoid copying ~90 MB of virtualenvs and model
weights. Open them directly from `Downloads` if you want to reference them.
