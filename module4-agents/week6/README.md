# Mission Control: Week 6 Lab Code

Module 4 (Agentic AI Core), Week 6. Until now, a person typed the command that started every
run. This week Mission Control starts itself. A **CrewAI Flow** wraps the Week 5 crew and
approval gate: a cheap code check decides whether the crew is needed at all, and every run
ends in a clear status. A small **FastAPI** server is the door. **n8n**, running locally in
Docker, is the trigger and routing layer: a schedule or a telemetry alarm starts the run, n8n
emails the approval request to the engineer, sends the decision back, and reports the result.

**Prerequisites:** your Module 2 Daily Planet AI Desk on port 8000 (as in Weeks 2 to 5),
**Docker Desktop** (Mac or Windows) or Docker Engine (Linux), and a Gmail account with
**2-Step Verification** switched on (for an app password).

## Setup (Mac, Linux and Windows)

1. In this folder, run `uv sync` (adds FastAPI and uvicorn). In the `servers` folder, run
   `uv sync` too (unchanged).
2. Copy `.env.example` to `.env`. Paste your OpenAI key, and make your own `ALARM_KEY`:
   `uv run python -c "import secrets; print(secrets.token_urlsafe(24))"`. Never share or commit `.env`.
3. Start n8n (one line; on Windows PowerShell, put it all on one line as shown):
   ```
   docker run -d --name n8n -p 127.0.0.1:5678:5678 --add-host=host.docker.internal:host-gateway -e GENERIC_TIMEZONE=Asia/Kolkata -e TZ=Asia/Kolkata -v n8n_data:/home/node/.n8n n8nio/n8n:2.48.6
   ```
   Open http://localhost:5678 and create your owner account. Without the two timezone
   settings, n8n uses New York time, and a "6 a.m." schedule runs in the afternoon in India.
4. Start Mission Control's door, in its own terminal: `uv run uvicorn api:api --port 8100`.
   (Linux only: add `--host 0.0.0.0`, so n8n inside Docker can reach it.)
5. Gmail app password: Google Account → Security → 2-Step Verification → App passwords.
   In n8n, create an **SMTP** credential named `Gmail SMTP`: host `smtp.gmail.com`, port `465`,
   SSL/TLS on, user = your Gmail address, password = the 16-character app password.
6. In n8n, create a **Header Auth** credential named `Telemetry alarm key`: name `X-Alarm-Key`,
   value = your `ALARM_KEY` from `.env`.
7. Import the two workflows from the `n8n` folder (Workflows → Import from file). In every
   email node, replace `you@example.com` with your own address, and pick the two credentials.
   Then publish them.

## Files

| File | What it is | Lab |
|---|---|---|
| `flow.py` | `IncidentFlow(Flow[AlertState])`: receive the event, triage in code, then all clear, ask a human, or run the Week 5 graph; `resume()` for the decision | 21A |
| `mission_graph.py` | The Week 5 graph, plus three fields (`alarm`, `source`, `update`); a drill never sends a command | 21A |
| `api.py` | The HTTP door: `GET /fleet-check`, `POST /events` (replies 202), `POST /incidents/{id}/decision`, `GET /incidents/{id}/log` | 21B, 21C |
| `send_alarm.py` | Stands in for the telemetry system: sends one alarm to n8n's webhook, with the secret header | 21C |
| `n8n/daily_health_check.json` | Schedule at 6:00 IST → fleet check → daily summary email | 21B |
| `n8n/mission_control_trigger.json` | Telemetry alarm → Start Mission Control → wait → ask the engineer → send the decision → report | 21C |
| `test_flow.py` | Tests for the Flow and the API (no model calls, no n8n) | 21A |
| `data/mission_log.jsonl` | Made when you run the lab: one line per step of every run | 21A to 21C |
| Everything else | Unchanged from Week 5 | |

## Commands

```
uv run pytest
uv run python flow.py ODY-3                        # an engineer starts a run by hand
uv run python flow.py ODY-6                        # no telemetry: a human is asked, nothing investigated
uv run python flow.py decide <incident ID> reject --by "your name, flight operations"
uv run python flow.py plot                         # draw the Flow in your browser
uv run uvicorn api:api --port 8100
uv run python send_alarm.py ODY-3 --source drill   # a drill through n8n: the whole path, nothing sent
uv run python send_alarm.py ODY-1 --no-key         # check the webhook refuses a caller without the secret
```

## Notes

- The approval email's buttons point at `http://localhost:5678`, so open the email on the
  same computer that runs n8n. In production, the approver would log in instead.
- A drill (`--source drill`) runs every step, including the approval, and `execute` records the
  command it would have sent, and sends nothing.
- The same alarm twice, while the first is still open, returns the same incident. No second crew.
- To start again from a clean state, delete `data/checkpoints.sqlite`, `data/commands.jsonl`,
  `data/outbox.jsonl` and `data/mission_log.jsonl`. To remove n8n completely:
  `docker rm -f n8n` and `docker volume rm n8n_data`.
- Agent output varies from run to run. Your wording, incident IDs and times will differ from
  the recording.
