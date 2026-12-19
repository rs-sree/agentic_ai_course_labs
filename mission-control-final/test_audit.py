"""Tests for the Week 7 audit log, mission log, trajectory checks and the locked decision door (no model calls).

Run with: uv run pytest
"""
import json

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

import api
import audit
import crew
import flow
import incident
import mission_graph
from flow import start_incident
from judge import code_checks
from mission_graph import graph
from mission_log import mission_log
from test_graph import ACTION, FINDINGS, crew_result


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    app = graph.compile(checkpointer=InMemorySaver())
    for module in (flow, api, incident):
        monkeypatch.setattr(module, "app", app)
    monkeypatch.setattr(crew, "run_crew", crew_result(ACTION))
    monkeypatch.setattr(crew, "findings_of", lambda r: FINDINGS)
    monkeypatch.setattr(mission_graph, "COMMANDS", tmp_path / "commands.jsonl")
    monkeypatch.setattr(mission_graph, "OUTBOX", tmp_path / "outbox.jsonl")
    monkeypatch.setattr(audit, "LOG", tmp_path / "mission_log.jsonl")
    monkeypatch.setattr(api, "DECISION_KEY", "test-decision-key")


def steps_of(incident_id):
    return [e["step"] for e in audit.read(incident_id)]


def test_the_log_only_ever_grows():
    audit.log("T-1", "trigger", source="manual")
    audit.log("T-1", "triage", result="healthy")
    assert steps_of("T-1") == ["trigger", "triage"]


def test_a_secret_never_reaches_the_log():
    audit.log("T-2", "tool_call", result="the key is sk-proj-abcdefghijklmnop1234 and ALARM_KEY=hunter2")
    text = audit.LOG.read_text()
    assert "sk-proj" not in text and "hunter2" not in text and "[REMOVED]" in text


def test_every_layer_writes_its_line_in_order():
    start_incident("ODY-3", incident_id="T-run")
    flow.resume("T-run", "approve", "Priya")
    assert steps_of("T-run") == ["trigger", "triage", "investigate", "recommend", "status",
                                 "approval_gate", "execute", "close"]


def test_the_gate_records_the_request_the_engineer_was_shown():
    start_incident("ODY-3", incident_id="T-shown")
    flow.resume("T-shown", "reject", "Priya")
    lines = audit.read("T-shown")
    paused = next(e for e in lines if e["step"] == "status")
    gate = next(e for e in lines if e["step"] == "approval_gate")
    assert paused["shown"] == gate["shown"]          # the decision was made on exactly this request


def test_the_mission_log_tells_one_run_in_order():
    start_incident("ODY-3", incident_id="T-story")
    flow.resume("T-story", "approve", "Priya")
    text = mission_log("T-story")
    assert text.index("trigger") < text.index("gate") < text.index("execute")


def test_code_finds_a_repeated_call_and_an_execute_without_approval():
    call = {"step": "tool_call", "tool": "get_telemetry_status", "args": {"satellite_id": "ODY-3"}, "task": "x"}
    facts = code_checks([call, call, {"step": "execute", "command_id": "CMD-1"}])
    assert len(facts["repeats"]) == 1 and facts["gate_ok"] is False


def test_the_decision_door_refuses_a_caller_without_the_key():
    start_incident("ODY-3", incident_id="T-door")
    reply = TestClient(api.api).post("/incidents/T-door/decision", json={"choice": "approve", "by": "anyone"})
    assert reply.status_code == 401
    assert flow.waiting_request("T-door") is not None            # still waiting: nothing was approved
    assert "decision_refused" in steps_of("T-door")


def test_the_decision_door_accepts_n8n_with_the_key():
    start_incident("ODY-3", source="drill", incident_id="T-key")
    reply = TestClient(api.api).post("/incidents/T-key/decision", json={"choice": "approve", "by": "Priya"},
                                     headers={"X-Decision-Key": "test-decision-key"})
    assert reply.json()["status"] == "done"
    assert json.loads(audit.LOG.read_text().splitlines()[-1])["step"] == "close"
