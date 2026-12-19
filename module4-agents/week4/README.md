# Mission Control: Week 4 Lab Code

Module 4 (Agentic AI Core), Week 4. The single agent becomes a crew of three, built with
the open-source CrewAI library: a **Planner** that scopes the incident and recommends a
response, an **Analyst** that investigates with the Week 2 tools and the Week 3 critic, and
**Comms**, which writes for engineers and customers. None of them can act on a satellite,
and our code checks what Comms writes. You also measure what the crew costs, per agent.

**Prerequisite:** your Module 2 Daily Planet AI Desk (Week 6 version) running locally on
port 8000, as in Weeks 2 and 3, with the practice poisoned article removed.

## Setup (Mac, Linux and Windows)

1. Install uv (one time):
   - Mac/Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`
   - Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
2. In this folder, run `uv sync`. uv installs Python 3.12 if you don't have it, and the exact
   package versions in `uv.lock`.
3. In the `servers` folder, run `uv sync` too (see "Two environments" below).
4. Copy `.env.example` to `.env` and paste your own OpenAI key. Never share or commit `.env`.

No activate step is needed: `uv run` uses the right environment on every platform.

## Two environments, and why

CrewAI needs older versions of two packages than Weeks 1 to 3 used (`openai` below 3 and
`mcp` below 2). So this week has two uv projects:

- **This folder**: the crew (Python 3.12, CrewAI, `openai` 2.54).
- **`servers/`**: exactly the Week 3 setup (`mcp` 2.3, `openai` 3.37). The Week 2 MCP servers
  run from it, unchanged. The crew's MCP client talks to them without any problem: that's
  what a protocol is for. The client and the server don't need the same version.

The Week 3 single agent still runs, in the servers environment:
`uv run --project servers python mission_agent.py`

## Files

| File | What it is | Lab |
|---|---|---|
| `crew.py` | The crew: three agents, four tasks, Week 2 guards around every tool, the Week 3 critic as a guardrail, and the code check on what Comms writes | 19A, 19B |
| `try_roles.py` | Runs one role on its own task, with a fixed input | 19A |
| `measure.py` | Tokens, calls, seconds and dollars per agent and per run, sequential or hierarchical | 19C |
| `skills/thermal-response/SKILL.md` | New: the Planner's playbook of responses it may recommend | 19B |
| `guards.py` | Week 2's guards, moved into their own file so the agent and the crew share them | 19A |
| `test_crew.py` | Tests for the Comms check and the tool scope (no model calls) | 19B |
| `data/telemetry.json`, `data/maintenance_log.json` | Now include attitude, the next ground-station pass, and the previous software version | 19B |
| `reflection.py` | Week 3's critic; now also records its token usage | 19C |
| `servers/` | The Week 3 environment, for the MCP servers | 19A |
| Everything else | Unchanged from Week 3 | |

## Commands

```
uv run pytest
uv run python try_roles.py planner
uv run python try_roles.py analyst
uv run python try_roles.py comms
uv run python crew.py
uv run python measure.py
uv run python measure.py hierarchical
```

## Notes

- Every agent uses `OPENAI_MODEL` (default `gpt-6-luna`); the critic uses `CRITIC_MODEL`.
- Delegation is **off** for every agent. Switching it on lets one role hand its job to
  another, which blurs the roles and raises the cost (Lab 19A).
- `measure.py` uses gpt-6-luna's standard price, checked on 19 November 2026. Prices change:
  check your provider's current price list before you trust any total.
- A whole crew run costs well under one US cent. The hierarchical process costs about three
  times as much for the same findings.
- Agent output varies from run to run. Your exact wording, tool calls and token totals will
  differ a little from the recording.
