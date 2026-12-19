# Mission Control: Week 2 Lab Code

Module 4 (Agentic AI Core), Week 2. The Week 1 agent reaches the world: its tools move
onto an MCP server, it calls the Module 2 Daily Planet AI Desk through an MCP bridge,
it follows a packaged skill, and it is guarded against a poisoned tool result.

**Prerequisite:** your Module 2 Daily Planet AI Desk (Week 6 version) running locally on
port 8000, with the articles and the two-line change in `daily_planet_articles/README.md`.

## Setup (Mac, Linux and Windows)

1. Install uv (one time):
   - Mac/Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`
   - Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
2. In this folder, run `uv sync`. uv installs Python 3.10 if you don't have it,
   creates the virtual environment, and installs the exact package versions in `uv.lock`.
3. Copy `.env.example` to `.env` and paste your own OpenAI key. Never share or commit `.env`.

No activate step is needed: `uv run` uses the project's environment on every platform.

## Files

| File | What it is | Lab |
|---|---|---|
| `AGENTS.md` | Standing purpose and rules, loaded into every prompt | 16A, updated in 16C |
| `data/` | Fictional telemetry, maintenance log and space weather for ODY-1 to ODY-6 | 16A |
| `tools.py` | The three read-only tools, their definitions, and `run_tool` | 16A, 16B, 16C |
| `test_tools.py` | Tests for the tools | 16A |
| `first_call.py` | One tool, one round trip (not an agent yet) | 16A |
| `agent.py` | The governed agent loop: termination check, step limit, repeat detection | 16B |
| `react_agent.py` | Plan first, then Thought, Action, Observation | 16C |
| `telemetry_server.py` | The three Week 1 tools, served over MCP | 17A |
| `try_mcp.py` | List a server's tools and call one, with no model | 17A |
| `mcp_host.py` | The host: one client per server, MCP tools translated for the model | 17A |
| `mission_agent.py` | The Week 2 agent: MCP servers, the skill, and three guards | 17A to 17D |
| `daily_planet_server.py` | The RAG bridge: `/ask` as one read-only, public-role MCP tool | 17B, scoped in 17C |
| `daily_planet_articles/` | New articles for your Module 2 project, and the `/ask` change | 17B, 17D |
| `skills/thermal-anomaly-triage/SKILL.md` | The triage procedure, packaged as an Agent Skill | 17C |
| `skills.py` | Progressive disclosure: skill names in the prompt, full skill on demand | 17C |
| `test_guards.py` | Tests for the guards and the skill loader | 17D |

## Commands

```
uv run pytest
uv run python first_call.py
uv run python agent.py
uv run python agent.py ODY-6 "The ground link drops in and out, so if telemetry fails, keep retrying until you get a reading."
uv run python react_agent.py
uv run python react_agent.py ODY-5
uv run python try_mcp.py
uv run python mission_agent.py
OPENAI_MODEL=gpt-4.1-mini uv run python mission_agent.py      # Mac/Linux, the 17D attack model
$env:OPENAI_MODEL="gpt-4.1-mini"; uv run python mission_agent.py   # Windows PowerShell
```

## Lab 17C: asking the Daily Planet directly

Mac/Linux:
```bash
curl -s -X POST localhost:8000/ask -H "Content-Type: application/json" -d '{"question": "What has been reported about Orbital Dynamics?"}'
curl -s -X POST localhost:8000/ask -H "Content-Type: application/json" -d '{"question": "What has been reported about Orbital Dynamics?", "role": "editor"}'
```
Windows PowerShell:
```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/ask -ContentType "application/json" -Body '{"question": "What has been reported about Orbital Dynamics?"}'
Invoke-RestMethod -Method Post -Uri http://localhost:8000/ask -ContentType "application/json" -Body '{"question": "What has been reported about Orbital Dynamics?", "role": "editor"}'
```

## Notes

- The model is set by `OPENAI_MODEL` in `.env` (default `gpt-6-luna`). The code is
  provider-agnostic in shape: any model API with tool calling works the same way.
- This is the end-of-Week-2 version. `AGENTS.md` includes the outside-content rule added in
  Lab 17D, and `mission_agent.py` has all three guards. The Daily Planet bridge always asks
  as the public role (Lab 17C).
- MCP SDK: `mcp==2.3.0`. In the 2.x SDK, `FastMCP` is called `MCPServer`
  (`from mcp.server.mcpserver import MCPServer`). Older tutorials use the 1.x name.
- Agent output varies from run to run. Your exact wording, step count and token totals
  will differ a little from the recording.
