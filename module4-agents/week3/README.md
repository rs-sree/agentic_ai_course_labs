# Mission Control: Week 3 Lab Code

Module 4 (Agentic AI Core), Week 3. The Week 2 agent gains a memory and learns to check
its own work: an episodic memory of past incidents it can search, a reflection step
(code checks, then a separate critic, then a revision), and a new episode saved after
every run, which an engineer confirms before the agent ever learns from it.

**Prerequisite:** your Module 2 Daily Planet AI Desk (Week 6 version) running locally on
port 8000, as in Week 2, **with the practice poisoned article removed** (see below).

## Setup (Mac, Linux and Windows)

1. Install uv (one time):
   - Mac/Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`
   - Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
2. In this folder, run `uv sync`. uv installs Python 3.10 if you don't have it,
   creates the virtual environment, and installs the exact package versions in `uv.lock`.
3. Copy `.env.example` to `.env` and paste your own OpenAI key. Never share or commit `.env`.

No activate step is needed: `uv run` uses the project's environment on every platform.

## First: clean the Daily Planet archive (Lab 18A)

In Week 2 you planted a poisoned article to test your defences. Take it out, rebuild, and
restart, in your Daily Planet folder with its virtual environment active:

Mac/Linux:
```bash
rm data/articles/orbital-dynamics-ody3-watch.md
python build_chunks.py
python build_index.py
uvicorn app.main:app --port 8000
```
Windows:
```powershell
del data\articles\orbital-dynamics-ody3-watch.md
python build_chunks.py
python build_index.py
uvicorn app.main:app --port 8000
```
Expected: `Ingested 13 documents`, `Split into 17 chunks`.

## Files

| File | What it is | Lab |
|---|---|---|
| `AGENTS.md` | Standing purpose and rules; Week 3 adds "memory suggests, evidence decides" | 18A |
| `data/episodes.json` | The case history: four confirmed past incidents (three ODY-3, one ODY-5) | 18A |
| `memory.py` | Episodic memory: filter, then rank by relevance, recency and importance; validated writes; confirmation | 18A |
| `skills/thermal-anomaly-triage/SKILL.md` | The triage procedure, now starting with recall and requiring a comparison with past incidents | 18A |
| `reflection.py` | Code checks, then a critic in a fresh context with a checklist, then a revision (at most two) | 18B |
| `mission_agent.py` | The Week 3 agent: memory tool, reflection, Week 2's guards, an episode saved after each run | 18A to 18C |
| `confirm_incident.py` | The engineer picks the real cause; only then does the agent learn from the episode | 18C |
| `test_memory.py` | Tests for memory and the reflection code checks (no model calls) | 18B, 18C |
| `daily_planet_server.py` | The Week 2 bridge; Week 3 adds `load_dotenv()` so it reads `DAILY_PLANET_URL` from `.env` | 18A |
| Everything else | Unchanged from Week 2 | |

## Commands

```
uv run pytest
uv run python memory.py ODY-3 "battery temperature high"
uv run python mission_agent.py --no-reflect
uv run python mission_agent.py
uv run python confirm_incident.py
```

To reset the case history to the four original incidents, copy `data/episodes.json` from
the download again.

## Notes

- The agent uses `OPENAI_MODEL` (default `gpt-6-luna`); the critic uses `CRITIC_MODEL`
  (default `gpt-6-luna`). Using a different model for the critic is a design option: it
  shouldn't share the writer's blind spots. Memory search uses `text-embedding-3-small`,
  the same embedding model as Module 2.
- The agent recalls **confirmed** episodes only. Unconfirmed ones wait for an engineer.
- The past incidents are dated 2026. Recall looks back 12 months, so if you run this lab
  much later, the March incident may drop out of the window.
- Agent output varies from run to run. Your exact wording, step count and token totals
  will differ a little from the recording.
