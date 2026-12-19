"""Tests for the tools. Run with: uv run pytest"""
from tools import get_telemetry_status, run_tool


def test_ody3_reading():
    reading = get_telemetry_status("ODY-3")
    assert reading["battery_temp_c"] == 41.0
    assert reading["heater"] == "ON"


def test_unknown_satellite_is_an_error_not_a_crash():
    assert "error" in get_telemetry_status("ODY-9")


def test_bad_arguments_come_back_as_an_error():
    assert "error" in run_tool("get_telemetry_status", '{"sat": "ODY-3"}')
