"""Mission Control's telemetry, served over MCP.

The same three read-only tools from Week 1, now behind a standard protocol.
Any MCP host can list them and call them without importing our Python.
"""
from mcp.server.mcpserver import MCPServer

import tools

mcp = MCPServer("mission-telemetry")


@mcp.tool()
def get_telemetry_status(satellite_id: str) -> dict:
    """Get the latest telemetry for one satellite: battery temperature, heater state and whether it is in sunlight. Read-only."""
    return tools.get_telemetry_status(satellite_id)


@mcp.tool()
def get_maintenance_log(satellite_id: str, days: int) -> dict:
    """List recent changes made to one satellite (software updates, calibrations, inspections), newest first. Use this to check whether a recent change could explain an anomaly. Read-only."""
    return tools.get_maintenance_log(satellite_id, days)


@mcp.tool()
def get_space_weather() -> dict:
    """Get current space weather (geomagnetic activity and solar flares) affecting all satellites. Use this to rule outside causes in or out. Read-only."""
    return tools.get_space_weather()


if __name__ == "__main__":
    mcp.run()
