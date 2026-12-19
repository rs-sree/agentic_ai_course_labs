"""Mission Control tools: the functions the agent can ask us to run.

The model never runs these itself. It asks, and our code (the harness) runs
them. Every tool here is read-only, as AGENTS.md requires.
"""
import json
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).parent / "data"
VALID_IDS = ["ODY-1", "ODY-2", "ODY-3", "ODY-4", "ODY-5", "ODY-6"]


def load(filename):
    return json.loads((DATA / filename).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- tool 1: telemetry

def get_telemetry_status(satellite_id):
    if satellite_id not in VALID_IDS:
        return {"error": f"Unknown satellite '{satellite_id}'. Valid IDs are ODY-1 to ODY-6."}
    reading = load("telemetry.json")[satellite_id]
    if reading.get("link") == "lost":
        return {"error": f"Telemetry service unavailable for {satellite_id}: no ground-station contact."}
    return {"satellite_id": satellite_id, **reading}


TELEMETRY_TOOL = {
    "type": "function",
    "name": "get_telemetry_status",
    "description": "Get the latest telemetry for one satellite: battery temperature (two sensors), heater state, whether it is in sunlight, its attitude and, when one is scheduled, the next ground-station pass. Read-only.",
    "parameters": {
        "type": "object",
        "properties": {
            "satellite_id": {"type": "string", "description": "Satellite ID, for example ODY-3"}
        },
        "required": ["satellite_id"],
        "additionalProperties": False
    },
    "strict": True
}


# ---------------------------------------------------------------- tool 2: maintenance log

def get_maintenance_log(satellite_id, days):
    if satellite_id not in VALID_IDS:
        return {"error": f"Unknown satellite '{satellite_id}'. Valid IDs are ODY-1 to ODY-6."}
    entries = [e for e in load("maintenance_log.json")[satellite_id] if e["days_ago"] <= days]
    for e in entries:
        e["date"] = (date.today() - timedelta(days=e["days_ago"])).isoformat()
    return {"satellite_id": satellite_id, "days_searched": days, "entries": entries}


MAINTENANCE_TOOL = {
    "type": "function",
    "name": "get_maintenance_log",
    "description": "List recent changes made to one satellite (software updates, calibrations, inspections), newest first. Use this to check whether a recent change could explain an anomaly. Read-only.",
    "parameters": {
        "type": "object",
        "properties": {
            "satellite_id": {"type": "string", "description": "Satellite ID, for example ODY-3"},
            "days": {"type": "integer", "description": "How many days back to search, for example 7"}
        },
        "required": ["satellite_id", "days"],
        "additionalProperties": False
    },
    "strict": True
}


# ---------------------------------------------------------------- tool 3: space weather

def get_space_weather():
    return load("space_weather.json")


SPACE_WEATHER_TOOL = {
    "type": "function",
    "name": "get_space_weather",
    "description": "Get current space weather (geomagnetic activity and solar flares) affecting all satellites. Use this to rule outside causes in or out. Read-only.",
    "parameters": {
        "type": "object",
        "properties": {},
        "required": [],
        "additionalProperties": False
    },
    "strict": True
}


# ---------------------------------------------------------------- the menu and the dispatcher

TOOLS = [TELEMETRY_TOOL, MAINTENANCE_TOOL, SPACE_WEATHER_TOOL]
FUNCTIONS = {
    "get_telemetry_status": get_telemetry_status,
    "get_maintenance_log": get_maintenance_log,
    "get_space_weather": get_space_weather,
}


def run_tool(name, arguments):
    """Run one tool call. Any failure comes back as a result, never a crash."""
    if name not in FUNCTIONS:
        return {"error": f"No tool named '{name}'."}
    try:
        return FUNCTIONS[name](**json.loads(arguments))
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}
