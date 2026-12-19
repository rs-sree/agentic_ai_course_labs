"""Run an incident through the graph, and decide it, from the terminal.

    uv run python incident.py run                      # start, pause at the gate, decide here, finish
    uv run python incident.py start                    # start and pause; this program then ends
    uv run python incident.py decide ODY3-2026-11-20-0247 approve --by "Priya, flight operations"
    uv run python incident.py decide ODY3-2026-11-20-0247 reject "confirm the change ticket first"
    uv run python incident.py history ODY3-2026-11-20-0247  # every checkpoint the thread saved
    uv run python incident.py pending                  # who is still waiting, and who must be alerted
"""
import argparse
import sys
from datetime import datetime, timezone

from langgraph.types import Command

from mission_graph import app, notify

TIMEOUT_MINUTES = 30   # no answer by then: no action, and the next person on the rota is alerted


def config(incident_id):
    return {"configurable": {"thread_id": incident_id}}   # one thread per incident


def new_incident_id(satellite):
    """Made once, when the alert arrives, and used as the thread ID everywhere: satellite, date and time (UTC)."""
    now = datetime.now(timezone.utc)
    incident_id = f"{satellite.replace('-', '')}-{now:%Y-%m-%d-%H%M}"
    if app.get_state(config(incident_id)).values:        # two alarms in one minute: add the seconds
        incident_id = f"{incident_id}{now:%S}"
    return incident_id


def show_request(payload):
    """The approval request, built from the fields in state, not from a model's prose."""
    a = payload["action"]
    print(f"\n=== APPROVAL NEEDED: {payload['incident']} ===")
    if a.get("blocked"):
        print(f"Nothing to approve: our code blocked the proposal ({'; '.join(a['blocked'])}).")
    else:
        print(f"Action:  {a['satellite']} only: turn {a['turn_deg']} degrees to the {a['manoeuvre']} "
              f"for {a['orbits']} orbits, heater {a['heater']}.")
        if a["rollback_to"]:
            print(f"Then:    roll back the heater software to {a['rollback_to']} at the next ground-station pass.")
        print(f"Cost:    customer imaging pauses for about {a['imaging_pause_hours']:g} hours.")
        print(f"Risk:    {a['main_risk']}")
        print(f"Undo:    {a['undo']}")
    print(f"If nobody answers in {TIMEOUT_MINUTES} minutes: nothing is sent, and the duty manager is alerted.")
    print("Evidence:")
    for n, claim in enumerate(payload["evidence"], 1):
        print(f"  {n}. [{claim['status']}] {claim['claim']}")


def start(satellite):
    incident_id = new_incident_id(satellite)
    print(f"Incident {incident_id}: investigating {satellite}")
    result = app.invoke({"incident_id": incident_id, "satellite": satellite}, config(incident_id))
    payload = result["__interrupt__"][0].value
    show_request(payload)
    # The request goes out once, from here, after the graph has safely paused.
    notify("on-call flight engineer", f"Approval needed for {incident_id}", incident_id)
    return incident_id


def decide(incident_id, choice, by, reason=""):
    paused = app.get_state(config(incident_id))
    if not paused.next:
        print(f"No paused run found for {incident_id}. Nothing was resumed.")
        return
    print(f"Resuming {incident_id} at '{paused.next[0]}' with: {choice}")
    app.invoke(Command(resume={"choice": choice, "by": by, "reason": reason}), config(incident_id))


def history(incident_id):
    for snap in app.get_state_history(config(incident_id)):
        step = snap.metadata.get("step")
        print(f"step {step:>2}  next: {', '.join(snap.next) or '(finished)':<14} "
              f"decision: {snap.values.get('decision', '-')}")


def pending(timeout=TIMEOUT_MINUTES):
    """Every incident paused at the gate. Silence is never approval: past the limit, escalate."""
    threads = {c.config["configurable"]["thread_id"] for c in app.checkpointer.list(None)}
    for incident_id in sorted(threads):
        state = app.get_state(config(incident_id))
        if state.next != ("approval_gate",):
            continue
        waited = (datetime.now(timezone.utc) - datetime.fromisoformat(state.created_at)).total_seconds() / 60
        print(f"{incident_id}: waiting {waited:.0f} min for a decision")
        if waited >= timeout:
            notify("duty manager", f"ESCALATION: {incident_id} has waited {waited:.0f} min. Nothing was sent.",
                   incident_id)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):  # Windows terminals: print model text safely
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["run", "start", "decide", "history", "pending"])
    p.add_argument("args", nargs="*")
    p.add_argument("--by", default="on-call flight engineer")
    p.add_argument("--timeout", type=float, default=TIMEOUT_MINUTES)
    a = p.parse_args()
    if a.command == "run":
        incident_id = start(a.args[0] if a.args else "ODY-3")
        choice = input("\nDecision (approve / reject): ").strip().lower()
        reason = input("Reason: ").strip() if choice != "approve" else ""
        decide(incident_id, choice, a.by, reason)
    elif a.command == "start":
        start(a.args[0] if a.args else "ODY-3")
    elif a.command == "decide":
        decide(a.args[0], a.args[1], a.by, " ".join(a.args[2:]))
    elif a.command == "history":
        history(a.args[0])
    else:
        pending(a.timeout)
