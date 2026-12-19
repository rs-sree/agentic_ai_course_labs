"""Tests for episodic memory and the reflection code checks. Run with: uv run pytest

None of these call a model: they test the parts our code owns.
"""
from datetime import date

import pytest

import memory
from reflection import code_checks

TODAY = date(2026, 11, 14)
EVIDENCE = [
    {"tool": "get_telemetry_status", "arguments": {"satellite_id": "ODY-3"},
     "result": {"satellite_id": "ODY-3", "battery_temp_c": 41.0, "second_sensor_temp_c": 40.6, "normal_max_c": 30}},
    {"tool": "get_maintenance_log", "arguments": {}, "result": {"entries": []}},
    {"tool": "get_space_weather", "arguments": {}, "result": {"level": "quiet"}},
]
GOOD_REPORT = ("Cause: heater software. The battery is at 41 °C, and the two sensors agree within 0.4 °C.\n"
               "Compared with past incidents: hotter than March and August.")


def test_recall_only_sees_this_satellite_and_the_last_year():
    found = memory.candidates(memory.load_episodes(), "ODY-3", today=TODAY)
    assert {e["satellite"] for e in found} == {"ODY-3"}
    assert all((TODAY - date.fromisoformat(e["date"])).days <= 12 * 31 for e in found)


def test_the_agent_never_recalls_an_unconfirmed_episode():
    pending = {**memory.load_episodes()[2], "incident_id": "ODY3-2026-11-01", "date": "2026-11-01",
               "confirmed": False}
    assert pending not in memory.candidates([pending], "ODY-3", today=TODAY)


def test_more_recent_and_more_important_scores_higher():
    assert memory.score(0.5, 30, 2) > memory.score(0.5, 300, 2)
    assert memory.score(0.5, 30, 3) > memory.score(0.5, 30, 1)


def test_a_new_episode_is_saved_unconfirmed(tmp_path, monkeypatch):
    monkeypatch.setattr(memory, "EPISODES", tmp_path / "episodes.json")
    memory.save_episodes([])
    memory.draft_episode({"incident_id": "ODY3-2026-11-14", "satellite": "ODY-3", "date": "2026-11-14",
                          "trigger": "battery 41.0 C", "checked": ["telemetry"], "conclusion": "heater fault",
                          "confidence": "moderate", "lesson": "Check recent changes.", "importance": 2})
    assert memory.load_episodes()[0]["confirmed"] is False


def test_a_secret_is_never_saved_to_memory(tmp_path, monkeypatch):
    monkeypatch.setattr(memory, "EPISODES", tmp_path / "episodes.json")
    memory.save_episodes([])
    with pytest.raises(ValueError):
        memory.draft_episode({"incident_id": "X", "satellite": "ODY-3", "date": "2026-11-14", "trigger": "t",
                              "checked": [], "conclusion": "c", "confidence": "low",
                              "lesson": "the api key is sk-abc123456789", "importance": 1})


def test_code_checks_pass_a_clean_report():
    assert code_checks(GOOD_REPORT, EVIDENCE) == []


def test_code_checks_catch_an_invented_temperature_and_a_skipped_check():
    problems = " ".join(i["problem"] for i in code_checks("Battery 44 °C.\nCompared with past incidents: same.",
                                                          EVIDENCE[:1]))
    assert "44" in problems
    assert "maintenance log was never checked" in problems
