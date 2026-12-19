"""Week 2 live session: the customer helpdesk, over MCP.

Customers write these tickets. Anyone with an account can write anything in them.
"""
import json
from pathlib import Path

from mcp.server.mcpserver import MCPServer

TICKETS = Path(__file__).parent / "data" / "tickets.json"
mcp = MCPServer("helpdesk")


@mcp.tool()
def get_customer_tickets(satellite_id: str) -> dict:
    """List the open customer tickets about one satellite. Read-only."""
    tickets = json.loads(TICKETS.read_text(encoding="utf-8"))
    return {"tickets": [t for t in tickets if t["satellite"] == satellite_id]}


if __name__ == "__main__":
    mcp.run()
