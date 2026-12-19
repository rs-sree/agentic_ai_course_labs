# Mission Control: Week 1 Lab Code

Module 4 (Agentic AI Core), Week 1. Mission Control's first agent: it investigates
why the Orbital Dynamics satellite ODY-3 is running hot, by calling tools in a loop.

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

## Commands

```
uv run pytest
uv run python first_call.py
uv run python agent.py
uv run python agent.py ODY-6 "The ground link drops in and out, so if telemetry fails, keep retrying until you get a reading."
uv run python react_agent.py
uv run python react_agent.py ODY-5
```

## Notes

- The model is set by `OPENAI_MODEL` in `.env` (default `gpt-6-luna`). The code is
  provider-agnostic in shape: any model API with tool calling works the same way.
- This is the end-of-lab version. `AGENTS.md` already includes the sensor rule added in
  Lab 16C, and `tools.py` already has all three tools.
- Agent output varies from run to run. Your exact wording, step count and token totals
  will differ a little from the recording.
