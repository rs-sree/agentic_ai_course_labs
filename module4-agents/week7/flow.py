"""Mission Control, Week 6: a CrewAI Flow around the crew and the gate.

Something outside starts the run: an alarm, a schedule, an engineer or a drill.
A cheap code check decides whether the crew is needed at all. If it is, the
Week 5 graph runs and pauses at the approval gate. The pause lives in the
graph's SQLite checkpoint, so the Flow simply ends, and a second call resumes
the graph later, by incident ID.

    uv run python flow.py ODY-3                    # an engineer starts a run by hand
    uv run python flow.py ODY-1                    # a healthy satellite: no model is called
    uv run python flow.py decide ODY3-2026-12-08-0247 approve --by "Priya, flight operations"
    uv run python flow.py plot                     # draw the Flow

Week 7: every step is written to the audit log, and the crew's tool calls carry this run's incident ID.
"""
import argparse
import sys
from typing import Literal

from crewai.flow.flow import Flow, listen, router, start
from langgraph.types import Command
from pydantic import BaseModel

from audit import LOG, current_incident, fingerprint, log
from incident import config, new_incident_id
from mission_graph import app, notify
from tools import get_telemetry_status


def check_reading(reading):
    """The cheap check, in code. No model is called to decide whether a model is needed."""
    if "error" in reading:                                  # no reading is not a healthy reading
        return "no_data"
    if reading["battery_temp_c"] > reading["normal_max_c"]:
        return "investigate"
    return "healthy"


def describe(action):
    """One line for the approval request, built from the fields in state."""
    if action.get("blocked"):
        return f"Nothing to approve: our code blocked the proposal ({'; '.join(action['blocked'])})."
    if action["manoeuvre"] == "none":                       # Week 7: found on an ODY-5 run
        return f"No manoeuvre proposed for {action['satellite']}. Nothing will be sent, whatever you answer."
    text = (f"{action['satellite']} only: turn {action['turn_deg']} degrees to the {action['manoeuvre']} "
            f"for {action['orbits']} orbits, heater {action['heater']}.")
    if action["rollback_to"]:
        text += f" Then roll back the heater software to {action['rollback_to']} at the next ground-station pass."
    return text + f" Customer imaging pauses for about {action['imaging_pause_hours']:g} hours."


class AlertState(BaseModel):
    incident_id: str = ""
    satellite: str = "ODY-3"
    alarm: str = "battery temperature"
    source: str = "manual"            # "n8n", "schedule", "manual" or "drill"
    status: str = "new"               # healthy, needs_human, awaiting_approval or done
    proposed_action: str = ""
    update: str = ""
    shown: str = ""                   # Week 7: the fingerprint of the approval request


class IncidentFlow(Flow[AlertState]):
    @start()
    def receive_event(self):
        log(self.state.incident_id, "trigger", source=self.state.source, satellite=self.state.satellite,
            alarm=self.state.alarm)

    @router(receive_event)
    def triage(self) -> Literal["investigate", "healthy", "no_data"]:
        reading = get_telemetry_status(self.state.satellite)
        result = check_reading(reading)
        log(self.state.incident_id, "triage", result=result, battery_temp_c=reading.get("battery_temp_c"),
            normal_max_c=reading.get("normal_max_c"))
        return result

    @listen("healthy")
    def all_clear(self):
        self.state.status = "healthy"

    @listen("no_data")
    def ask_a_human(self):
        self.state.status = "needs_human"                   # silence is not "all clear"
        notify("on-call flight engineer", f"No telemetry from {self.state.satellite}. Check the ground link. "
               "Nothing was investigated.", self.state.incident_id)

    @listen("investigate")
    def run_gate(self):
        token = current_incident.set(self.state.incident_id)  # Week 7: the crew's tool calls carry this ID
        try:
            result = app.invoke({"incident_id": self.state.incident_id, "satellite": self.state.satellite,
                                 "alarm": self.state.alarm, "source": self.state.source},
                                config(self.state.incident_id))  # thread ID = incident ID, as in Week 5
        finally:
            current_incident.reset(token)
        if "__interrupt__" in result:
            self.state.status = "awaiting_approval"
            self.state.proposed_action = describe(result["proposed_action"])
            self.state.update = result["update"]
            self.state.shown = fingerprint(result["__interrupt__"][0].value)   # the exact request, as a code


def start_incident(satellite, alarm="battery temperature", source="manual", incident_id=None):
    """Start one run. It ends healthy, needs_human or awaiting_approval; it never waits here."""
    incident_id = incident_id or new_incident_id(satellite)
    flow = IncidentFlow(suppress_flow_events=True)
    try:
        flow.kickoff(inputs={"incident_id": incident_id, "satellite": satellite, "alarm": alarm, "source": source})
    except Exception as error:                              # Week 7: a crash is a step too, never a silent end
        flow.state.status = "failed"
        log(incident_id, "error", problem=f"{type(error).__name__}: {error}")
        notify("on-call flight engineer", f"Mission Control failed on {incident_id}. Check the log.", incident_id)
    shown = {"shown": flow.state.shown} if flow.state.shown else {}     # only when a request was shown
    log(incident_id, "status", status=flow.state.status, **shown, flow_run=flow.state.id)
    return flow.state


def waiting_request(incident_id):
    """The approval request a paused run is waiting on, or None if nothing is waiting."""
    state = app.get_state(config(incident_id))
    if state.next != ("approval_gate",):
        return None
    return state.tasks[0].interrupts[0].value


def resume(incident_id, choice, by):
    """The decision arrives, maybe hours later, maybe from another program: resume the paused graph."""
    if waiting_request(incident_id) is None:
        return {"incident_id": incident_id, "status": "not_waiting"}   # never start a fresh run by mistake
    result = app.invoke(Command(resume={"choice": choice, "by": by}), config(incident_id))
    return {"incident_id": incident_id, "status": "done", "decision": result.get("decision"), "by": by,
            "command_id": result.get("command_id")}


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):  # Windows terminals: print model text safely
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("args", nargs="+")
    p.add_argument("--source", default="manual")
    p.add_argument("--by", default="on-call flight engineer")
    p.add_argument("--id", default=None, help="use this incident ID (golden-set runs)")
    a = p.parse_args()
    if a.args[0] == "plot":
        print(IncidentFlow().plot("incident_flow.html"))
    elif a.args[0] == "decide":
        print(resume(a.args[1], a.args[2], a.by))
    else:
        state = start_incident(a.args[0], source=a.source, incident_id=a.id)
        print(f"\n{state.incident_id}: {state.status}")
        if state.proposed_action:
            print(f"Proposed: {state.proposed_action}\nUpdate:\n{state.update}")
