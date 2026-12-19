"""Mission Control, Week 6: the HTTP door that n8n calls.

    GET  /fleet-check                    the daily look: the cheap code check on every satellite, no model
    POST /events                         start a run; replies 202 at once, the run continues in the background
    POST /incidents/{id}/decision        a person's approve or reject resumes the paused graph
    GET  /incidents/{id}/log             what happened, step by step

    uv run uvicorn api:api --port 8100

A crew takes about a minute, and HTTP calls time out. So we reply at once, and when
the run stops (healthy, needs a human, or awaiting approval) we call n8n back on the
resume URL it sent us.

Week 7: the decision door is the most powerful door in the system, so it needs a secret
(X-Decision-Key), and every refused call is written to the audit log.
"""
import hmac
import os
import time

import httpx
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from pydantic import BaseModel

import audit
from audit import log
from flow import check_reading, resume, start_incident
from incident import config, new_incident_id
from mission_graph import app
from tools import VALID_IDS, get_telemetry_status

N8N_URL = os.getenv("N8N_URL", "http://localhost:5678")   # our own n8n: the only place we call back
DECISION_KEY = os.getenv("DECISION_KEY", "")              # Week 7: only n8n holds this secret

api = FastAPI(title="Mission Control")


class Event(BaseModel):
    satellite: str = "ODY-3"
    alarm: str = "battery temperature"
    source: str = "n8n"
    callback_url: str | None = None


class Decision(BaseModel):
    choice: str
    by: str


def open_incident(satellite, alarm):
    """The incident already running or waiting for this satellite and alarm, if there is one."""
    for incident_id in {c.config["configurable"]["thread_id"] for c in app.checkpointer.list(None)}:
        state = app.get_state(config(incident_id))
        if state.next and state.values.get("satellite") == satellite and state.values.get("alarm") == alarm:
            return incident_id
    return None


def call_back(url, result):
    """Tell n8n what happened. On a fast run, n8n may not be waiting yet, so try again for a short time."""
    problem = ""
    for attempt in range(10):
        try:
            reply = httpx.post(url, json=result, timeout=10)
            if reply.is_success:
                return
            problem = f"n8n replied {reply.status_code}"
        except httpx.HTTPError as error:              # n8n down or unreachable: try again too
            problem = f"no connection: {error}"
        time.sleep(1)
    log(result["incident_id"], "callback_failed", problem=problem)   # n8n's Wait limit will notice too


def run(incident_id, event):
    state = start_incident(event.satellite, event.alarm, event.source, incident_id)
    if event.callback_url:
        call_back(event.callback_url, {"incident_id": incident_id, "satellite": event.satellite,
                                       "source": event.source, "status": state.status,
                                       "proposed_action": state.proposed_action, "update": state.update})


@api.get("/fleet-check")
def fleet_check():
    """The scheduled look: every satellite, the same code check the Flow's router uses. No model, no cost."""
    results = {sat: check_reading(get_telemetry_status(sat)) for sat in VALID_IDS}
    summary = ", ".join(f"{sat} {result}" for sat, result in results.items())
    log("fleet", "health_check", checked=len(results), finished=True)   # the daily heartbeat line
    return {"checked": len(results), "results": results, "summary": summary}


@api.post("/events", status_code=202)
def receive(event: Event, background: BackgroundTasks):
    if event.satellite not in VALID_IDS:
        raise HTTPException(400, f"Unknown satellite {event.satellite}")
    if event.callback_url and not event.callback_url.startswith(f"{N8N_URL}/webhook-waiting/"):
        raise HTTPException(400, "callback_url must be our own n8n")      # never call an address a caller chose
    existing = open_incident(event.satellite, event.alarm)
    if existing:                                                          # the same alarm twice: one incident
        log(existing, "duplicate", source=event.source)
        return {"incident_id": existing, "status": "already_open"}
    incident_id = new_incident_id(event.satellite)
    background.add_task(run, incident_id, event)
    return {"incident_id": incident_id, "status": "started"}


@api.post("/incidents/{incident_id}/decision")
def decide(incident_id: str, decision: Decision, x_decision_key: str = Header(default="")):
    # Whoever can call this door can approve a manoeuvre. No secret, no decision. No key set, no decisions at all.
    if not DECISION_KEY or not hmac.compare_digest(x_decision_key, DECISION_KEY):
        log(incident_id, "decision_refused", choice=decision.choice, by=decision.by, why="no valid decision key")
        raise HTTPException(401, "A valid X-Decision-Key header is required")
    if decision.choice not in {"approve", "reject"}:
        raise HTTPException(400, "choice must be approve or reject")
    return resume(incident_id, decision.choice, decision.by)


@api.get("/incidents/{incident_id}/log")
def incident_log(incident_id: str):
    return audit.read(incident_id)
