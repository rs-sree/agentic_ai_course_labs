"""Mission Control, Week 7: the mission log. One run, from the audit log, as a readable record.

    uv run python mission_log.py <incident ID>

The audit log is every event from every run. The mission log filters it by one incident ID and tells
that run's story in order: the trigger, the triage, the checks each agent made, the critic's verdict,
the recommendation, what the engineer was shown and decided, and what was sent. Times are shown in IST
for people; the log itself stays in UTC.
"""
import sys
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

import audit

IST = ZoneInfo("Asia/Kolkata")
WHO = {"Mission Control Planner": "Planner", "Mission Control Analyst": "Analyst", "Mission Control Comms": "Comms"}


def when(entry):
    return datetime.fromisoformat(entry["ts"]).astimezone(IST).strftime("%H:%M:%S")


def describe(e):
    """One line per step: who acted, and what happened."""
    step = e["step"]
    if step == "trigger":
        return "trigger", f"{e['alarm']} alarm on {e['satellite']}, source {e['source']}"
    if step == "triage":
        return "triage", f"{e['result']} ({e.get('battery_temp_c')} C, limit {e.get('normal_max_c')} C), in code"
    if step == "tool_call":
        args = e["args"] if isinstance(e["args"], dict) else {}
        detail = ", ".join(f"{k}={v}" for k, v in args.items() if k != "situation")
        return WHO.get(e["agent"], e["agent"]), f"{e['tool']}({detail})   [task: {e['task']}]"
    if step == "critic":
        verdict = "passed" if e["passed"] else "failed: " + "; ".join(e["issues"])
        return "critic", f"{verdict} (revision {e['revision']})"
    if step == "investigate":
        return "findings", f"cause: {e['cause']} (confidence {e['confidence']}, {len(e['claims'])} claims)"
    if step == "recommend":
        a = e["action"]
        text = f"{a['manoeuvre']}, {a['turn_deg']} degrees, {a['orbits']} orbits, heater {a['heater']}"
        return "recommend", text + (f", then roll back to {a['rollback_to']}" if a["rollback_to"] else "") + \
            (f". BLOCKED by code: {e['blocked']}" if e.get("blocked") else "")
    if step == "status":
        return "status", e["status"] + (f" (request {e['shown']} shown)" if e.get("shown") else "")
    if step == "approval_gate":
        return "gate", f"{e['decision']} by {e['by']}" + (f": {e['reason']}" if e.get("reason") else "") + \
            f" (request {e['shown']})"
    if step == "execute":
        return "execute", f"{e['command_id']}" + (" DRILL, nothing sent" if e.get("drill") else
                                                   (" sent" if e.get("sent") else " already sent, ignored"))
    if step == "close":
        return "close", f"{e['decision']}, command {e.get('command_id') or 'none'}"
    details = {k: v for k, v in e.items() if k not in ("ts", "incident_id", "step")}
    return step, ", ".join(f"{k}={v}" for k, v in details.items())


def mission_log(incident_id):
    entries = audit.read(incident_id)
    if not entries:
        return f"No log lines for {incident_id}."
    steps = [e for e in entries if e["step"] != "model_call"]       # model calls are summed, not listed
    lines = [f"MISSION LOG: {incident_id}   (times in IST)", ""]
    lines += [f"{when(e)}  {who:<9} {what}" for who, what, e in ((*describe(e), e) for e in steps)]
    calls = Counter(e["agent"] for e in entries if e["step"] == "model_call")
    tools = [e for e in entries if e["step"] == "tool_call"]
    tokens = next((e["tokens"] for e in entries if e["step"] == "investigate"), None)
    lines += ["", f"Tool calls: {len(tools)}.  Model calls: "
              + ", ".join(f"{WHO.get(a, a)} {n}" for a, n in calls.items())
              + (f".  Crew tokens: {tokens:,}" if tokens else "")]
    return "\n".join(lines)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):  # Windows terminals: print model text safely
        sys.stdout.reconfigure(encoding="utf-8")
    print(mission_log(sys.argv[1]))
