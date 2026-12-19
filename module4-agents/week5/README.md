# Mission Control: Week 5 Lab Code

Module 4 (Agentic AI Core), Week 5. The Week 4 crew ends with a recommendation to move a
real satellite, and nobody to approve it. This week the most sensitive step becomes an
explicit LangGraph state machine: the crew investigates and recommends, our code checks
the proposed action, and the graph **pauses at an approval gate** until a human decides,
for as long as it takes. Only an approval reaches `execute`, which is plain code. No model
can send a command to a satellite.

**Prerequisite:** your Module 2 Daily Planet AI Desk running locally on port 8000, as in
Weeks 2 to 4.

## Setup (Mac, Linux and Windows)

1. In this folder, run `uv sync`. This adds LangGraph and its SQLite checkpointer to the
   Week 4 crew.
2. In the `servers` folder, run `uv sync` too (unchanged from Week 4).
3. Copy `.env.example` to `.env` and paste your own OpenAI key. Never share or commit `.env`.

## Files

| File | What it is | Lab |
|---|---|---|
| `mission_graph.py` | The state machine: `MissionState`, five nodes (investigate, recommend, approval_gate, execute, close), the edges, and the checkpointer | 20A, 20B, 20C |
| `incident.py` | Run an incident and decide it from the terminal: `run`, `start`, `decide`, `history`, `pending` | 20A, 20B, 20C |
| `test_graph.py` | Tests for the graph, with the crew replaced by fixed findings (no model calls) | 20C |
| `crew.py` | The Week 4 crew, with one change: the recommendation now arrives as fields (`Action`) | 20A |
| `skills/thermal-response/SKILL.md` | The playbook now names the turn: 15 degrees | 20A |
| `data/commands.jsonl`, `data/outbox.jsonl`, `data/checkpoints.sqlite` | Made when you run the lab: commands "sent", messages to people, saved checkpoints | 20B, 20C |
| Everything else | Unchanged from Week 4 | |

## Commands

```
uv run pytest
uv run python incident.py run
uv run python incident.py start
uv run python incident.py decide <incident ID> approve --by "your name, flight operations"
uv run python incident.py decide <incident ID> reject the reason, in plain words
uv run python incident.py history <incident ID>
uv run python incident.py pending
```

## Notes

- The incident ID is made once, from the satellite, the date and the time in UTC (for example
  `ODY3-2026-11-20-0247`), and used as the thread ID everywhere. Two alarms never share a
  thread.
- `mission_graph.py` ends with the SQLite checkpointer, so a paused approval survives a
  restart. The in-memory line above it is what the lab starts with.
- To start the lab again from a clean state, delete `data/checkpoints.sqlite`,
  `data/commands.jsonl` and `data/outbox.jsonl`.
- `execute` uses one command ID per incident, so if it ever runs twice, the second send is
  ignored.
- Agent output varies from run to run. Your wording and token totals will differ a little
  from the recording.
