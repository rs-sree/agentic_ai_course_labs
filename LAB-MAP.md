# Lab Map — teaching demos vs. the continuous build

Every week mixes two kinds of files. Knowing which is which tells you what to *study and keep*
(the continuous system) versus what to *run once and understand* (the demos).

- **Continuous lab** — the product, built up across weeks. The `rag/` package, the `app/` API,
  and the `build_*.py` runners. Files accumulate and get extended; nothing is thrown away.
- **Teaching demo** — a standalone script that proves one concept on real data. It *imports* the
  core package but nothing imports it. Run it, see the idea, move on.
- **Pipeline runner** — part of the continuous system, but a script you *invoke* (not a module):
  `build_chunks.py`, `build_index.py`, `search.py`, `build_secure_index.py`.

---

## Module 0 — AI Workbench

| Week | Continuous build | Teaching demos |
|------|------------------|----------------|
| W1 | — (nothing carried forward yet) | `hello_ai.py`, `prompt_experiment.py`, `workbench_cli.py` |
| W2 | `app/` (FastAPI service begins) | — |
| W3 | `backend/` + `frontend/` + `docker-compose.yml` (service productionized) | `agent_teaser.py` |

**The continuous thread:** Week 1 is pure teaching (first calls, prompt experiments). The actual
product starts at Week 2 as a FastAPI service and becomes a Dockerized backend+Streamlit app in
Week 3. `agent_teaser.py` is a one-off taste of the agent loop, not part of the workbench.

---

## Module 2 — RAG ("The Daily Planet AI Desk")

### The continuous build (study + keep)

The core `rag/` package, growing each week:

| Week | New core modules | Capability added |
|------|------------------|------------------|
| W2 | `chunk, embed, ingest, vector_store, qdrant_store` | chunk → embed → vector search |
| W3 | `+ bm25_store, hybrid, reranker` | keyword + hybrid search, reranking |
| W4 | `+ generate, answer` | grounded, cited answers / honest refusal |
| W5 | `+ access, reindex` (+ `qdrant_store` returns) | access control, incremental re-index |
| W6 | `+ judge, metrics` (+ `access` gains `filter_chunks_by_role`) | retrieval + faithfulness evaluation; `/ask` now role-gated |

Carried-forward API `app/`: **W2** (adds `POST /search`) → **W3 pauses** (demo-only week) →
**W4** (extends the W2 service with `POST /ask`) → **W5** (same service) → **W6** (`/ask` gains a
`role` field; `answer_question` filters by role before reranking — fails closed to `public`).

Pipeline runners present every week: `build_chunks.py`, `build_index.py`
(+ `build_secure_index.py` in W5).

> **W6 note:** `judge.py` and `metrics.py` live in the `rag/` package (reusable library, so they
> ship in `rag-pipeline-final/`), but on the serving path only the `access` extension runs — the
> eval modules are exercised by Week 6's `run_eval.py` / `traced_answer.py`, which stay demos.

### The teaching demos (run once, understand, move on)

| Week | Demo scripts | The one idea each proves |
|------|--------------|--------------------------|
| W2 | `search.py` | query → top-k nearest chunks (the online path) |
| W2 | `qdrant_demo.py` | same search on a real vector DB + metadata filter |
| W3 | `bm25_search.py` | vector search *misses* an exact docket number; BM25 catches it |
| W3 | `hybrid_search.py` | vector-only vs keyword-only vs hybrid on opposite query types |
| W3 | `tune_hybrid.py` | weighting keyword vs semantic trust can re-break a ranking |
| W3 | `rerank_search.py` | retrieve broadly, then rerank precisely |
| W4 | `grounded_answer.py` | naive prompt hallucinates; grounded prompt doesn't |
| W4 | `cite_answer.py` | a real multi-source cited answer |
| W4 | `honest_fallback.py` | answerable vs fabricated question, side by side |
| W5 | `access_control.py` | an embargoed source is invisible to a `public` query |
| W5 | `add_new_document.py` | incremental add without a full rebuild |
| W5 | `update_existing_document.py` | update one doc's chunks in place |
| W5 | `pinecone_demo.py` | the same pipeline on a managed vector DB |
| W6 | `run_eval.py` (+ `eval_set.py`) | score retrieval + faithfulness on a golden set, not on vibes |
| W6 | `regression_check.py` | fail the build if quality drops below a saved baseline |
| W6 | `traced_answer.py` | every retrieve/rerank/generate step as an inspectable Langfuse trace |

---

## Module 4 — Agentic AI Core ("Mission Control")

The agent track. The "continuous build" here is the agent itself: the read-only tools, the standing
rules in `AGENTS.md`, and the governed loop that later weeks extend into a crew, a gate, a trigger and
a governance layer. The same import test applies. The distilled end state is
`mission-control-final/` (Week 7, demos stripped), mirroring `rag-pipeline-final/` for Module 2.

### The continuous build (study + keep)

| Week | New core | Capability added |
|------|----------|------------------|
| W1 | `tools.py`, `AGENTS.md`, `agent.py` (+ `data/`) | read-only tools; a governed think → act → observe loop (8-step limit, repeat detection); `AGENTS.md` as standing context |
| W2 | `+ mcp_host.py`, `telemetry_server.py`, `daily_planet_server.py`, `skills.py` | MCP as the tool/data plug; the RAG bridge to the Daily Planet (`:8000`); skills; least-privilege tool scoping |
| W3 | `+ memory.py`, `reflection.py` | episodic memory (recall + save confirmed outcomes); draft → critique → verify |
| W4 | `+ crew.py`, `guards.py` | the CrewAI crew (Planner, Analyst, Comms); safety guards enforced in code |
| W5 | `+ mission_graph.py`, `incident.py` | LangGraph state machine with a no-skip approval gate; thread IDs, checkpoint/resume |
| W6 | `+ flow.py`, `api.py` | CrewAI Flow (cheap triage + router); the decision door (FastAPI); n8n as the trigger layer |
| W7 | `+ audit.py`, `mission_log.py`, `judge.py` | append-only hash-chained audit log; readable mission log; trajectory evaluation (code checks + an LLM judge vs a baseline) |

Carried-forward runners (invoke to operate, kept in the final): `mission_agent.py` (W2, the direct
CLI run), `confirm_incident.py` (W5), `send_alarm.py` (W6), `golden.py` (W7), plus the two MCP
servers run as processes. Tests grow alongside: `test_tools` (W1), `test_guards` (W2),
`test_memory` (W3), `test_crew` (W4), `test_graph` (W5), `test_flow` + `test_audit` (W6–W7).

### The teaching demos (run once, understand, move on)

| Week | Demo script | The one idea it proves |
|------|-------------|------------------------|
| W1 | `first_call.py` | one tool, one round trip tied by `call_id` — a tool call, not yet an agent |
| W1 | `react_agent.py` | plan first, then make each step visible as Thought → Action → Observation |
| W2 | `try_mcp.py` | connect to an MCP server and list the tools it offers |
| W4 | `try_roles.py` | the crew's three roles, each answering in turn |
| W4 | `measure.py` | token and cost per agent and per step across one crew run |

---

## How to use this split

- **To learn the system:** read the `rag/` package in week order — that's the real codebase, and
  it's small. Everything else is scaffolding around it.
- **To understand a concept:** run the matching demo for that week. Each is self-contained and
  prints a before/after you can actually see.
- **To review fast:** the demos *are* your flashcards. One script = one idea. If you can predict
  what each one prints before running it, you know the module.
