# Mission Control: Week 7 Lab Code

Module 4 (Agentic AI Core), Week 7, the last week. Mission Control already starts itself, works as a
crew, waits for a person and acts only through its gate. This week it can **show what it did, and why**.
Every step goes into a structured **audit log**. One run becomes a readable **mission log**. The path the
agents took is **scored**: code checks the facts, and an LLM judge scores the rest with a rubric. A
**golden set** of runs, compared with a baseline, catches a change that makes the path worse. Then the
whole system is checked part by part with five questions, the most powerful door is locked, and one drill
runs from n8n's webhook to the final log.

**Prerequisites:** everything from Week 6: the Daily Planet on port 8000, Docker Desktop with your n8n
container and its workflows, and your Gmail credential in n8n.

## Setup (Mac, Linux and Windows)

1. In this folder, run `uv sync`. In the `servers` folder, run `uv sync` too (both unchanged).
2. Copy your Week 6 `.env` here, and add one line: `DECISION_KEY=` and a secret of your own, made the same
   way as `ALARM_KEY`. Never share or commit `.env`.
3. In n8n, open `Mission Control trigger`, open **Send decision**, and set **Authentication: Generic
   Credential Type**, **Generic Auth Type: Header Auth**, with a new credential named `Decision key`:
   name `X-Decision-Key`, value your `DECISION_KEY`. Publish. (Or import `n8n/mission_control_trigger.json`,
   which already has it.)
4. Start Mission Control's door: `uv run uvicorn api:api --port 8100` (Linux: add `--host 0.0.0.0`).

## Files

| File | What it is | Lab |
|---|---|---|
| `audit.py` | `log(incident_id, step, **details)`: one JSON line per step in `data/mission_log.jsonl`, append only, secrets removed. `AuditListener` writes every tool call and model call. `fingerprint()` for the request shown | 22A |
| `flow.py`, `mission_graph.py`, `crew.py` | Every layer now writes its line: trigger, triage, critic, findings, recommendation, the request shown, the decision, execute, close. A crash ends in a `failed` status | 22A |
| `mission_log.py` | One incident as a readable story, times in IST | 22B |
| `judge.py` | Code checks (required checks, repeats, the gate), then an LLM judge with a four-part rubric; a baseline and a regression check | 22B |
| `golden.py` | Runs known incidents several times at once, scores output and path, compares with the baseline | 22B |
| `api.py` | The decision door now needs `X-Decision-Key`; every refused call is logged | 22C |
| `PRIVILEGE_MAP.md` | Every part of the system: what it reads, changes, who can call it, its secret, the worst misuse, the control | 22C |
| `n8n/mission_control_trigger.json` | The Week 6 workflow, with the decision key on **Send decision** | 22C |
| `test_audit.py` | Tests for the log, the mission log, the code checks and the locked door (no model calls) | 22A |
| Everything else | Unchanged from Week 6 | |

## Commands

```
uv run pytest
uv run python flow.py ODY-3                                 # a run, now fully logged
uv run python flow.py decide <incident ID> approve --by "your name, flight operations"
uv run python mission_log.py <incident ID>                  # the run as a story
uv run python judge.py <incident ID>                        # code checks, then the judge's four scores
uv run python golden.py ODY-3 --runs 4 --save-baseline      # four runs, scored, kept as the bar to beat
uv run python golden.py ODY-3 --runs 4                      # after any change: did the path get worse?
uv run python send_alarm.py ODY-3 --source drill            # the complete system, through n8n
```

## Notes

- The log stays in UTC; the mission log shows IST for people.
- Golden runs stop at the gate: nobody approves them, so nothing is ever sent.
- `JUDGE_MODEL` sets the judge's model (default: your `CRITIC_MODEL`). A different model from the crew's is
  better where you have one.
- To start again from a clean state, delete `data/checkpoints.sqlite`, `data/commands.jsonl`,
  `data/outbox.jsonl`, `data/mission_log.jsonl`, `data/trajectory_baseline.json` and
  `data/trajectory_scores.jsonl`.
- Agent output varies from run to run. Your wording, incident IDs, times and scores will differ from the
  recording.
