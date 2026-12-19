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
"""
import argparse
import sys
from typing import Literal

from crewai.flow.flow import Flow, listen, router, start
from langgraph.types import Command
from pydantic import BaseModel

from incident import config, new_incident_id
from mission_graph import DATA, app, append, notify
from tools import get_telemetry_status

LOG = DATA / "mission_log.jsonl"   # one line per step: what started each run, and how it ended


def log(incident_id, step, **details):
    append(LOG, {"incident_id": incident_id, "step": step, **details})
    print(f"  [{step}] " + ", ".join(f"{k}={v}" for k, v in details.items()))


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


class IncidentFlow(Flow[AlertState]):
    @start()
    def receive_event(self):
        log(self.state.incident_id, "trigger", source=self.state.source, satellite=self.state.satellite,
            alarm=self.state.alarm)

    @router(receive_event)
    def triage(self) -> Literal["investigate", "healthy", "no_data"]:
        result = check_reading(get_telemetry_status(self.state.satellite))
        log(self.state.incident_id, "triage", result=result)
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
        result = app.invoke({"incident_id": self.state.incident_id, "satellite": self.state.satellite,
                             "alarm": self.state.alarm, "source": self.state.source},
                            config(self.state.incident_id))  # thread ID = incident ID, as in Week 5
        if "__interrupt__" in result:
            self.state.status = "awaiting_approval"
            self.state.proposed_action = describe(result["proposed_action"])
            self.state.update = result["update"]


def start_incident(satellite, alarm="battery temperature", source="manual", incident_id=None):
    """Start one run. It ends healthy, needs_human or awaiting_approval; it never waits here."""
    incident_id = incident_id or new_incident_id(satellite)
    flow = IncidentFlow(suppress_flow_events=True)
    flow.kickoff(inputs={"incident_id": incident_id, "satellite": satellite, "alarm": alarm, "source": source})
    log(incident_id, "status", status=flow.state.status, flow_run=flow.state.id)
    return flow.state


def resume(incident_id, choice, by):
    """The decision arrives, maybe hours later, maybe from another program: resume the paused graph."""
    if app.get_state(config(incident_id)).next != ("approval_gate",):
        return {"incident_id": incident_id, "status": "not_waiting"}   # never start a fresh run by mistake
    result = app.invoke(Command(resume={"choice": choice, "by": by}), config(incident_id))
    log(incident_id, "decision", choice=choice, by=by, command_id=result.get("command_id"))
    return {"incident_id": incident_id, "status": "done", "decision": result.get("decision"), "by": by,
            "command_id": result.get("command_id")}


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):  # Windows terminals: print model text safely
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("args", nargs="+")
    p.add_argument("--source", default="manual")
    p.add_argument("--by", default="on-call flight engineer")
    a = p.parse_args()
    if a.args[0] == "plot":
        print(IncidentFlow().plot("incident_flow.html"))
    elif a.args[0] == "decide":
        print(resume(a.args[1], a.args[2], a.by))
    else:
        state = start_incident(a.args[0], source=a.source)
        print(f"\n{state.incident_id}: {state.status}")
        if state.proposed_action:
            print(f"Proposed: {state.proposed_action}\nUpdate:\n{state.update}")
