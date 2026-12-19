"""Tests for the Week 6 Flow and API (no model calls, no n8n). Run with: uv run pytest"""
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
from flow import check_reading, start_incident
from mission_graph import graph
from test_graph import ACTION, FINDINGS, crew_result


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    app = graph.compile(checkpointer=InMemorySaver())       # tests never touch the lab's database
    for module in (flow, api, incident):
        monkeypatch.setattr(module, "app", app)
    monkeypatch.setattr(crew, "run_crew", crew_result(ACTION))
    monkeypatch.setattr(crew, "findings_of", lambda r: FINDINGS)
    monkeypatch.setattr(mission_graph, "COMMANDS", tmp_path / "commands.jsonl")
    monkeypatch.setattr(mission_graph, "OUTBOX", tmp_path / "outbox.jsonl")
    monkeypatch.setattr(audit, "LOG", tmp_path / "mission_log.jsonl")
    monkeypatch.setattr(api, "DECISION_KEY", "test-decision-key")
    return app


def test_the_cheap_check_routes_every_kind_of_reading():
    assert check_reading({"battery_temp_c": 41.0, "normal_max_c": 30}) == "investigate"
    assert check_reading({"battery_temp_c": 18.4, "normal_max_c": 30}) == "healthy"


def test_no_reading_is_never_healthy():
    assert check_reading({"error": "Telemetry service unavailable for ODY-6"}) == "no_data"


def test_a_healthy_satellite_never_starts_the_crew(isolated, monkeypatch):
    monkeypatch.setattr(crew, "run_crew", lambda *a: pytest.fail("the crew ran for a healthy satellite"))
    state = start_incident("ODY-1", incident_id="T-healthy")
    assert state.status == "healthy"
    assert isolated.get_state(incident.config("T-healthy")).values == {}


def test_lost_telemetry_asks_a_human():
    state = start_incident("ODY-6", incident_id="T-nodata")
    assert state.status == "needs_human"
    assert "No telemetry from ODY-6" in mission_graph.OUTBOX.read_text()


def test_an_alarm_pauses_at_the_gate_with_a_request_built_from_fields():
    state = start_incident("ODY-3", incident_id="T-alarm")
    assert state.status == "awaiting_approval"
    assert "turn 15 degrees" in state.proposed_action and "[verified]" in state.update


def test_a_decision_with_nothing_waiting_starts_nothing():
    assert flow.resume("never-started", "approve", "Priya")["status"] == "not_waiting"


def test_a_drill_runs_the_whole_path_and_sends_nothing():
    start_incident("ODY-3", source="drill", incident_id="T-drill")
    assert flow.resume("T-drill", "approve", "Priya")["command_id"] == "CMD-T-drill"
    assert not mission_graph.COMMANDS.exists()


def test_events_reply_at_once_and_a_repeat_returns_the_same_incident():
    client = TestClient(api.api)
    first = client.post("/events", json={"satellite": "ODY-3"})
    assert first.status_code == 202
    again = client.post("/events", json={"satellite": "ODY-3"})
    assert again.json() == {"incident_id": first.json()["incident_id"], "status": "already_open"}


def test_callbacks_go_only_to_our_own_n8n():
    reply = TestClient(api.api).post("/events", json={"satellite": "ODY-3", "callback_url": "http://evil.example/x"})
    assert reply.status_code == 400


def test_a_callback_nobody_receives_is_logged_not_lost(monkeypatch):
    monkeypatch.setattr(api.time, "sleep", lambda s: None)
    api.call_back("http://localhost:1/webhook-waiting/1", {"incident_id": "T-cb"})   # nothing listens on port 1
    assert '"step": "callback_failed"' in audit.LOG.read_text()


def test_the_fleet_check_reads_every_satellite_without_a_model():
    body = TestClient(api.api).get("/fleet-check").json()
    assert body["checked"] == 6 and body["results"]["ODY-6"] == "no_data" and body["results"]["ODY-1"] == "healthy"


def test_only_approve_or_reject_is_accepted():
    reply = TestClient(api.api).post("/incidents/X/decision", json={"choice": "yes", "by": "Priya"},
                                     headers={"X-Decision-Key": "test-decision-key"})
    assert reply.status_code == 400


def test_the_log_shows_how_a_run_started_and_ended():
    start_incident("ODY-1", incident_id="T-log")
    steps = [json.loads(line)["step"] for line in audit.LOG.read_text().splitlines()]
    assert steps == ["trigger", "triage", "status"]
