"""Mission Control, Week 7: the audit log.

One structured line per event, from every layer: the trigger, the triage, every tool call and model call
by agent, the critic's verdict, the approval request, the decision, the command and the close. Every line
carries the incident ID, so one run's whole story can be pulled out later, in order.

    from audit import log
    log(incident_id, "execute", command_id="CMD-...")

The file is only ever appended to. Secrets are removed before a line is written. Long outputs are kept
short. In production, the storage itself would refuse edits, and the log would live apart from Mission
Control.
"""
import hashlib
import json
import re
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path

from crewai.events import BaseEventListener, LLMCallCompletedEvent, ToolUsageFinishedEvent

LOG = Path(__file__).parent / "data" / "mission_log.jsonl"
current_incident = ContextVar("current_incident", default="none")   # which run the crew is working on
SECRET = re.compile(r"sk-[A-Za-z0-9_-]{12,}|(?i:(api_key|password|alarm_key|decision_key)\W{0,3}[:=]\W{0,3})\S+")
QUIET = {"tool_call", "model_call"}       # written to the log, but not printed: the crew prints its own


def short(value, limit=200):
    """Long outputs stay short in the log. The full text lives with the incident, not here."""
    text = value if isinstance(value, str) else json.dumps(value, default=str)
    return text if len(text) <= limit else text[:limit] + " ..."


def fingerprint(value):
    """A short code calculated from the exact text. Change one character, and it changes."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()[:12]


def log(incident_id, step, **details):
    entry = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "incident_id": incident_id, "step": step, **details}
    line = SECRET.sub("[REMOVED]", json.dumps(entry, default=str))    # never secrets
    with LOG.open("a", encoding="utf-8") as f:                          # "a": append, never overwrite
        f.write(line + "\n")
    if step not in QUIET:
        print(f"  [{step}] " + ", ".join(f"{k}={short(v, 80)}" for k, v in details.items()))


def read(incident_id):
    """Every line for one incident, in the order it was written."""
    if not LOG.exists():
        return []
    lines = (json.loads(line) for line in LOG.read_text(encoding="utf-8").splitlines() if line.strip())
    return [line for line in lines if line["incident_id"] == incident_id]


class AuditListener(BaseEventListener):
    """CrewAI announces every tool call and model call on its event bus. One listener writes them all."""

    def setup_listeners(self, bus):
        @bus.on(ToolUsageFinishedEvent)
        def on_tool(source, event):
            log(current_incident.get(), "tool_call", agent=event.agent_role, task=event.task_name,
                tool=event.tool_name, args=event.tool_args, result=short(event.output))

        @bus.on(LLMCallCompletedEvent)
        def on_model(source, event):
            usage = event.usage or {}
            log(current_incident.get(), "model_call", agent=event.agent_role, task=event.task_name,
                tokens=usage.get("total_tokens"))


audit_listener = AuditListener()   # created once: from now on, every crew run is recorded
