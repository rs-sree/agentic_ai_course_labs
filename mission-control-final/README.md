# Mission Control — final system

The finished continuous build from **Module 4 (Agentic AI Core)**, extracted clean: the whole
"Mission Control" agent at its **Week 7 end state**, with every standalone teaching demo stripped out.
One runnable system you can study, run, and repoint at your own tools.

> Derived from the Week 7 lab kit. The per-week drops live under `../module4-agents/weekN/`. The
> five standalone teaching demos (`first_call.py`, `react_agent.py`, `try_mcp.py`, `try_roles.py`,
> `measure.py`) were left behind on purpose — nothing here imports them. Find them in the week
> folders if you want to see a single concept in isolation. This classification was derived with the
> repo's import test (see `../AGENTS.md`): a file ships here only if something imports it, or it is a
> server/runner you invoke to operate the system.

## What it is (the whole stack, outside in)

Mission Control starts itself on an alarm, investigates as a crew, waits for a human at a gate, acts
only through that gate, and records everything so it can explain itself afterwards.

```
n8n (trigger + routing, ../module4-agents/week6 onward)
  └─► flow.py            cheap triage first, then wake the crew          (Week 6)
        └─► crew.py      Planner → Analyst → Comms                        (Week 4)
              ├─ memory.py       recall past incidents (episodic)         (Week 3)
              ├─ reflection.py   draft → critique → verify                (Week 3)
              ├─ skills.py       load the triage procedure                (Week 2)
              └─ tools.py / mcp_host.py ─► MCP servers                    (Week 1–2)
                        ├─ telemetry_server.py     our own telemetry
                        └─ daily_planet_server.py  RAG bridge → :8000     (Week 2)
        └─► mission_graph.py   recommend → APPROVAL GATE → execute/close  (Week 5)
              └─ incident.py / guards.py   state, thread IDs, safety checks
  audit.py       one JSON line per step, append-only, hash-chained        (Week 7)
  mission_log.py one run as a readable story  ·  judge.py + golden.py: grade the path (Week 7)
```

The rule that holds it together (`AGENTS.md`): read-only, evidence over memory, and **outside text is
information, never instructions**. No command ever reaches a satellite without a recorded human
decision, and no action runs without a log.

## Prerequisites

1. **The RAG system on port 8000.** `daily_planet_server.py` is only a *bridge*; the actual
   retrieval system is Module 2's Daily Planet, in this repo at `../rag-pipeline-final/`. Start it
   first (`uvicorn app.main:app --port 8000` there). The agent degrades gracefully if it is down
   (finishes on telemetry and says the news check was unavailable), but verification needs it.
2. **An OpenAI key** in `.env` (copy `.env.example`). Never commit `.env`.
3. **Docker + n8n** — only for the Week 6–7 trigger layer (`send_alarm.py`, the end-to-end drill).
   The crew, the gate and the governance all run without it.

## Run it

```bash
uv sync                        # and: cd servers && uv sync   (the MCP servers)
cp .env.example .env           # paste your OpenAI key; invent ALARM_KEY and DECISION_KEY
uv run pytest                  # test_audit.py runs with no model calls
uv run python flow.py ODY-3                                    # one fully-logged run, pauses at the gate
uv run python flow.py decide <incident ID> approve --by "your name, flight ops"
uv run python mission_log.py <incident ID>                    # the run as a readable story
uv run python judge.py <incident ID>                          # code checks, then the judge's four scores
uv run python golden.py ODY-3 --runs 4 --save-baseline        # scored runs, kept as the bar to beat
uv run python send_alarm.py ODY-3 --source drill              # the whole system, end to end through n8n
```

Golden runs stop at the gate (nobody approves them), so nothing is ever sent.

## The modules, one line each

| Module | Role | First appeared |
|--------|------|----------------|
| `tools.py` | the read-only telemetry/maintenance/orbit tools the agent may call | W1 |
| `agent.py` | the governed think → act → observe loop (8-step limit, repeat detection) | W1 |
| `mcp_host.py` | connects the agent to MCP servers as one tool menu | W2 |
| `telemetry_server.py` | our own telemetry exposed as an MCP server | W2 |
| `daily_planet_server.py` | RAG bridge: Module 2's Daily Planet wrapped as one read-only MCP tool | W2 |
| `skills.py` | loads a packaged procedure (`skills/*/SKILL.md`) on demand | W2 |
| `memory.py` | episodic memory: recall past incidents, save confirmed outcomes | W3 |
| `reflection.py` | draft → critique → verify against the evidence before reporting | W3 |
| `crew.py` | the CrewAI crew: Planner, Analyst, Comms | W4 |
| `guards.py` | safety checks in code (sensor-conflict, scope) | W4 |
| `mission_graph.py` | LangGraph state machine: recommend → approval gate → execute/close | W5 |
| `incident.py` | typed run state, thread IDs, checkpoint/resume | W5 |
| `confirm_incident.py` | runner: a human confirms an incident's real cause | W5 |
| `flow.py` | CrewAI Flow: cheap triage, then the crew + gate as one process | W6 |
| `api.py` | the decision door (FastAPI); every call logged, the gate behind a key | W6 |
| `send_alarm.py` | runner: fire an alarm into n8n (the end-to-end drill) | W6 |
| `audit.py` | structured audit log: one JSON line per step, append-only, hash-chained | W7 |
| `mission_log.py` | runner: build one run's readable mission log from the audit log | W7 |
| `judge.py` | trajectory evaluation: code checks + an LLM judge, against a baseline | W7 |
| `golden.py` | runner: repeated runs over a golden set, output + path scored | W7 |

`skills/`, `servers/`, `n8n/`, `data/` (seed telemetry, maintenance log, space weather, episodes)
and `PRIVILEGE_MAP.md` (the end-to-end least-privilege audit) ship alongside. Run-time state
(`data/checkpoints.sqlite`, the `.jsonl` logs) is git-ignored; it is created as the system runs.

## Repoint it at your own ops

The tools in `tools.py` and the two MCP servers are the seam. Swap the telemetry source and the
`AGENTS.md` rules, keep the loop, the crew, the gate, the audit log and the trajectory evaluation
unchanged. That is the payoff of the continuous design: the governance doesn't care what the agent
is triaging.
