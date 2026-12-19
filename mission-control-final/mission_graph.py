"""Mission Control, Week 5: the approval gate, as an explicit state machine.

The Week 4 crew investigates and recommends. Our code checks the proposed
action. Then the graph stops at the gate and waits for a human, for as long as
it takes. Only an approval reaches execute, and execute is plain code: no model
can send a command to a satellite.

Week 6: the Flow passes in the alarm and where the run came from. A drill runs
the whole path, and execute sends nothing.

Week 7: every node writes what it did to the audit log. The gate records what the
engineer was shown, and execute runs only after the gate's line is written.
"""
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

import crew
from audit import fingerprint, log

DATA = Path(__file__).parent / "data"
COMMANDS = DATA / "commands.jsonl"   # stands in for the satellite's command system
OUTBOX = DATA / "outbox.jsonl"       # messages sent to people
DB = DATA / "checkpoints.sqlite"     # where paused runs are saved, so they survive a restart
LIMITS = {"turn_deg": (0, 30), "orbits": (0, 3)}   # the safe range for a thermal-safe turn


class MissionState(TypedDict, total=False):
    incident_id: str
    satellite: str
    alarm: str                # Week 6: from the event
    source: str               # Week 6: "n8n", "schedule", "manual" or "drill"
    findings: list
    update: str               # Week 6: the engineer summary, after our code checks
    recommendation: dict      # what the crew proposed, before our checks
    proposed_action: dict     # what the human is asked to approve
    decision: str
    decided_by: str
    reason: str
    command_id: str


def append(path, record):
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), **record}) + "\n")


def notify(to, text, incident_id):
    """Send a message to a person. Here: one line in the outbox."""
    append(OUTBOX, {"to": to, "incident_id": incident_id, "text": text})
    print(f"  MESSAGE to {to}: {text}")


# ---------------------------------------------------------------- the nodes

def engineer_update(update, findings):
    """The Comms summary for engineers, with each line's status from the findings. Held back if our checks fail."""
    problems = crew.check_update(update, findings)
    if problems:
        return "Update held back by our code checks: " + " ".join(problems)
    return "\n".join(f"- [{findings.claims[line.finding - 1].status}] {line.text}" for line in update.engineer_summary)


def run_crew(state: MissionState):
    """investigate: the Week 4 crew, unchanged. It reads; it never acts."""
    _, result, _ = crew.run_crew(state["satellite"], state.get("alarm", "battery temperature"))
    findings = crew.findings_of(result)
    log(state["incident_id"], "investigate", cause=findings.likely_cause, confidence=findings.confidence,
        claims=[f"[{c.status}] {c.claim}" for c in findings.claims], tokens=result.token_usage.total_tokens)
    return {"findings": [c.model_dump() for c in findings.claims],
            "recommendation": result.tasks_output[2].pydantic.model_dump(),
            "update": engineer_update(result.tasks_output[3].pydantic, findings)}


def check_action(action, satellite):
    """Code, not a model, decides whether a proposed action is allowed at all."""
    problems = []
    if action["satellite"] != satellite:
        problems.append(f"the action targets {action['satellite']}, but this incident is {satellite}")
    for field, (low, high) in LIMITS.items():
        if not low <= action[field] <= high:
            problems.append(f"{field} {action[field]} is outside the safe range {low} to {high}")
    return problems


def recommend_action(state: MissionState):
    """recommend: take the crew's proposal, check it in code, and build the request from these fields."""
    action = dict(state["recommendation"])
    version = re.search(r"v\d+(\.\d+)*", action["rollback_to"])     # keep the version only, e.g. "v2.3"
    action["rollback_to"] = version.group(0) if version else ""
    problems = check_action(action, state["satellite"])
    for p in problems:
        print(f"  BLOCKED BY CODE: {p}")
    if problems:   # never ask a human to approve something our own rules forbid
        action = {**action, "manoeuvre": "none", "turn_deg": 0, "orbits": 0, "heater": "unchanged",
                  "blocked": problems}
    log(state["incident_id"], "recommend", action={k: action[k] for k in
        ("satellite", "manoeuvre", "turn_deg", "orbits", "heater", "rollback_to")}, blocked=problems or None)
    return {"proposed_action": action}


def approval_gate(state: MissionState):
    request = {
        "incident": state["incident_id"],
        "action": state["proposed_action"],
        "evidence": state["findings"],
    }
    answer = interrupt(request)
    # Only after the human answers. If this line can't be written, the run stops here: no log, no action.
    log(state["incident_id"], "approval_gate", decision=answer["choice"], by=answer.get("by", "unknown"),
        reason=answer.get("reason", ""), shown=fingerprint(request))
    return {"decision": answer["choice"], "decided_by": answer.get("by", "unknown"),
            "reason": answer.get("reason", "")}


def route_decision(state: MissionState):
    action = state.get("proposed_action", {})
    if action.get("blocked") or action.get("manoeuvre") == "none":   # nothing allowed, or nothing to send
        return "reject"
    return "approve" if state["decision"] == "approve" else "reject"   # anything else is not an approval


def send_command(state: MissionState):
    """execute: plain code behind the gate. One command ID per incident, so a repeat is ignored."""
    command_id = f"CMD-{state['incident_id']}"
    if state.get("source") == "drill":    # Week 6: a drill tests the whole path, and never reaches the satellite
        print(f"  DRILL: {command_id} recorded, nothing sent")
        log(state["incident_id"], "execute", command_id=command_id, drill=True, sent=False)
        return {"command_id": command_id}
    sent = COMMANDS.exists() and any(json.loads(line)["command_id"] == command_id
                                     for line in COMMANDS.read_text(encoding="utf-8").splitlines())
    if sent:
        print(f"  DUPLICATE IGNORED: {command_id} was already sent")
    else:
        append(COMMANDS, {"command_id": command_id, "action": state["proposed_action"],
                          "approved_by": state["decided_by"]})
        print(f"  COMMAND SENT: {command_id}")
    log(state["incident_id"], "execute", command_id=command_id, drill=False, sent=not sent)
    return {"command_id": command_id}


def close_incident(state: MissionState):
    outcome = (f"approved by {state['decided_by']}, command {state.get('command_id')}"
               if state["decision"] == "approve" else
               f"rejected by {state['decided_by']}: {state['reason'] or 'no reason given'}. Nothing was sent")
    print(f"  CLOSED {state['incident_id']}: {outcome}")
    log(state["incident_id"], "close", decision=state["decision"], command_id=state.get("command_id"))
    return {}


# ---------------------------------------------------------------- the graph

graph = StateGraph(MissionState)
graph.add_node("investigate", run_crew)
graph.add_node("recommend", recommend_action)
graph.add_node("approval_gate", approval_gate)
graph.add_node("execute", send_command)
graph.add_node("close", close_incident)

graph.add_edge(START, "investigate")
graph.add_edge("investigate", "recommend")
graph.add_edge("recommend", "approval_gate")
graph.add_conditional_edges("approval_gate", route_decision,
                            {"approve": "execute", "reject": "close"})
graph.add_edge("execute", "close")
graph.add_edge("close", END)

# app = graph.compile(checkpointer=InMemorySaver())       # in memory: lost when the program stops
app = graph.compile(checkpointer=SqliteSaver(sqlite3.connect(DB, check_same_thread=False)))
