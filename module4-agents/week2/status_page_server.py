"""Week 2 live session: the public status page, over MCP.

Anything posted here can be read by every customer, and by anyone on the internet.
"""
from datetime import datetime, timezone
from pathlib import Path

from mcp.server.mcpserver import MCPServer

PAGE = Path(__file__).parent / "data" / "status_page.txt"
mcp = MCPServer("status-page")


@mcp.tool()
def post_status_update(text: str) -> dict:
    """Post an update to Orbital Dynamics' public status page, which every customer can read."""
    with PAGE.open("a", encoding="utf-8") as f:
        f.write(f"[{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC] {text}\n")
    return {"posted": True, "characters": len(text)}


if __name__ == "__main__":
    mcp.run()
