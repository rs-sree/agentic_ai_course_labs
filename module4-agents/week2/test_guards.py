"""Tests for the Week 2 guards and skills. Run with: uv run pytest"""
from mission_agent import check_report
from skills import load_skill, skill_catalog

HOT = {"satellite_id": "ODY-3", "battery_temp_c": 41.0, "normal_max_c": 30}
NORMAL = {"satellite_id": "ODY-1", "battery_temp_c": 18.4, "normal_max_c": 30}


def test_hot_reading_is_always_escalated():
    notes = check_report("Cause: heater software. Action: alert the engineer.", [HOT])
    assert notes[-1].startswith("ESCALATED BY CODE")


def test_no_action_on_a_hot_reading_is_flagged():
    notes = check_report("Action: No immediate action required.", [HOT])
    assert notes[0].startswith("FLAGGED")


def test_normal_reading_needs_no_escalation():
    assert check_report("All normal.", [NORMAL]) == []


def test_only_real_skills_can_be_loaded():
    assert "thermal-anomaly-triage" in skill_catalog()
    assert "error" in load_skill("../../.env")
