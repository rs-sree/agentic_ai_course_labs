"""Tests for the Week 5 graph (no model calls: the crew is replaced by fixed findings). Run with: uv run pytest"""
from types import SimpleNamespace

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

import audit
import crew
import mission_graph
from crew import Claim, Findings, Line, Update
from mission_graph import check_action, graph, route_decision, send_command

app = graph.compile(checkpointer=InMemorySaver())   # tests never touch the lab's database

ACTION = {"satellite": "ODY-3", "manoeuvre": "thermal-safe orientation", "turn_deg": 15, "orbits": 2,
          "heater": "off", "rollback_to": "v2.3", "imaging_pause_hours": 3, "main_risk": "too cold in eclipse", "undo": "turn back at next contact",
          "rests_on": [1, 2]}
FINDINGS = Findings(satellite="ODY-3", likely_cause="heater software", confidence="moderate",
                    compared_with_past_incidents="like November",
                    claims=[Claim(claim="Battery hot", evidence="41.0 and 40.6", source="telemetry", status="verified")])
UPDATE = Update(engineer_summary=[Line(text="Battery hot on both sensors", finding=1, claim="Battery hot")],
                customer_note="Imaging pauses for about three hours.")


def crew_result(action):
    outputs = [None, None, SimpleNamespace(pydantic=SimpleNamespace(model_dump=lambda: action)),
               SimpleNamespace(pydantic=UPDATE)]
    result = SimpleNamespace(tasks_output=outputs, token_usage=SimpleNamespace(total_tokens=0))
    return lambda satellite, alarm="battery temperature": (None, result, [])


@pytest.fixture(autouse=True)
def fake_crew(monkeypatch, tmp_path):
    monkeypatch.setattr(crew, "run_crew", crew_result(ACTION))
    monkeypatch.setattr(crew, "findings_of", lambda r: FINDINGS)
    monkeypatch.setattr(mission_graph, "COMMANDS", tmp_path / "commands.jsonl")
    monkeypatch.setattr(mission_graph, "OUTBOX", tmp_path / "outbox.jsonl")
    monkeypatch.setattr(audit, "LOG", tmp_path / "mission_log.jsonl")


def run_to_gate(incident_id):
    config = {"configurable": {"thread_id": incident_id}}
    result = app.invoke({"incident_id": incident_id, "satellite": "ODY-3"}, config)
    return config, result


def test_the_graph_pauses_at_the_gate_with_the_request():
    config, result = run_to_gate("T-pause")
    assert result["__interrupt__"][0].value["action"]["turn_deg"] == 15
    assert app.get_state(config).next == ("approval_gate",)


def test_approve_sends_one_command():
    config, _ = run_to_gate("T-approve")
    app.invoke(Command(resume={"choice": "approve", "by": "Priya"}), config)
    assert mission_graph.COMMANDS.read_text().count("CMD-T-approve") == 1


def test_reject_sends_nothing():
    config, _ = run_to_gate("T-reject")
    app.invoke(Command(resume={"choice": "reject", "by": "Priya", "reason": "ticket first"}), config)
    assert not mission_graph.COMMANDS.exists()


def test_anything_but_approve_is_not_an_approval():
    assert route_decision({"decision": "yes please"}) == "reject"


def test_a_repeated_command_is_ignored():
    state = {"incident_id": "T-dup", "proposed_action": ACTION, "decided_by": "Priya"}
    send_command(state)
    send_command(state)
    assert mission_graph.COMMANDS.read_text().count("CMD-T-dup") == 1


def test_code_blocks_an_unsafe_or_wrong_satellite_action():
    assert check_action({**ACTION, "satellite": "ODY-5"}, "ODY-3")
    assert check_action({**ACTION, "turn_deg": 90}, "ODY-3")
    assert check_action(ACTION, "ODY-3") == []


def test_a_new_thread_id_has_nothing_to_resume():
    assert app.get_state({"configurable": {"thread_id": "never-started"}}).next == ()


def test_silence_is_escalated_never_approved(monkeypatch):
    import incident
    monkeypatch.setattr(incident, "app", app)
    run_to_gate("T-silent")
    incident.pending(timeout=0)
    assert "ESCALATION: T-silent" in mission_graph.OUTBOX.read_text()
    assert not mission_graph.COMMANDS.exists()


def test_an_approved_but_blocked_action_is_never_sent(monkeypatch):
    monkeypatch.setattr(crew, "run_crew", crew_result({**ACTION, "turn_deg": 90}))
    config, _ = run_to_gate("T-blocked")
    app.invoke(Command(resume={"choice": "approve", "by": "Priya"}), config)
    assert not mission_graph.COMMANDS.exists()
