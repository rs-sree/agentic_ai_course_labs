"""Week 2 live session: a brand-new MCP server, built in class.

Orbital Dynamics' ground-station schedule: when can we next talk to a satellite?
Any MCP host can use it, without importing a line of this file.
"""
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("ground-station")

NEXT_PASS = {"ODY-1": 2, "ODY-2": 7, "ODY-3": 5, "ODY-4": 1, "ODY-5": 3, "ODY-6": 9}   # hours from now


@mcp.tool()
def get_next_pass(satellite_id: str) -> dict:
    """Get the next ground-station pass for one satellite: which station, and how many hours from now. A command or software update can only be sent during a pass. Read-only."""
    if satellite_id not in NEXT_PASS:
        return {"error": f"Unknown satellite '{satellite_id}'. Valid IDs are ODY-1 to ODY-6."}
    return {"satellite_id": satellite_id, "station": "Pune", "hours_from_now": NEXT_PASS[satellite_id],
            "duration_minutes": 11}


if __name__ == "__main__":
    mcp.run()
