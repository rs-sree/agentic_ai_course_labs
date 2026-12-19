# Mission Control: privilege map

One row per part. Five questions each: what can it read, what can it change, who can call it, what secret
does it hold, and what is the worst misuse. Add a row before any new part goes live. Review every quarter.

| Part | Reads | Changes | Who can call it | Secret | Worst misuse | Control |
|---|---|---|---|---|---|---|
| Planner | Confirmed past incidents (`recall_incidents`) | Nothing | The crew | None | A wrong hint | Hints only: the Analyst tests them with our own readings |
| Analyst | Telemetry, maintenance log, space weather, Daily Planet, past incidents | Nothing | The crew | None | A wrong cause | Read-only tools, scoped to one satellite; the critic checks the findings |
| Comms | The findings and the recommendation | Nothing | The crew | None | A wrong word to customers | No tools; code checks every line; customer notes pass a gate |
| Telemetry server (MCP) | Satellite readings | Nothing | Mission Control only (stdio) | None | Wrong readings | Read-only; separate environment |
| Daily Planet bridge (MCP) | Public newsroom articles | Nothing | Mission Control only (stdio) | None | Planted instructions | `public` role only; results labelled untrusted |
| Memory (`episodes.json`) | Past incidents | Drafts new, unconfirmed records | The crew; `confirm_incident.py` | None | A false lesson | Only confirmed records are recalled; a person confirms |
| `POST /events` | The event | Starts a run (costs tokens) | Anything that reaches port 8100 | None | Runs started all night | Bound to this laptop; one open incident per alarm; n8n is the only intended caller |
| `POST /incidents/{id}/decision` | The decision | **Resumes the gate: can approve a manoeuvre** | Only callers with `X-Decision-Key` | `DECISION_KEY` | A manoeuvre nobody really approved | Secret header; refusals logged; only a waiting run resumes. Production: a real login, a role check, single-use approvals that match the request shown |
| `GET /incidents/{id}/log` | One incident's log, including the approver's email | Nothing | Anything that reaches port 8100 | None | Personal data read | Bound to this laptop. Production: a login, and only a few readers |
| Execute (graph node) | The approved action | Sends a command | Only the graph, only after the gate | None | A command sent twice | One command ID per incident; a drill sends nothing |
| n8n | Alarms, the schedule, replies to emails | Emails people; calls Mission Control | Webhook callers with `X-Alarm-Key`; editors with the owner login | Gmail app password, alarm key, decision key | Approval requests sent to the wrong person | Strong owner password; few editors; workflow files reviewed like code |
| Checkpoints (`checkpoints.sqlite`) | Paused runs and their evidence | What the gate will show | Only the graph's code | None | A changed request at the gate | The gate's log line carries a fingerprint of the request shown |
| Audit log (`mission_log.jsonl`) | Every step of every run | Only adds lines | Mission Control's code | None | A deleted or edited record | Append only, secrets removed. Production: write-once storage, kept apart, fingerprint chain |
| `.env` | All the keys | Nothing | Whoever can read the file | OpenAI key, alarm key, decision key | Every key stolen at once | Never shown, never committed. Production: one key per service, spending limits, a secrets manager |
