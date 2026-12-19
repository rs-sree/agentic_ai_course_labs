"""Week 2 live session: an ops-files server, as a teammate first wrote it.

Lets the agent read Mission Control's runbooks, so it can follow the real procedure.
"""
from pathlib import Path

from mcp.server.mcpserver import MCPServer

OPS = Path(__file__).parent / "ops"   # the runbooks: public, safe to share
mcp = MCPServer("ops-files")


@mcp.tool()
def read_ops_file(name: str) -> dict:
    """Read one Mission Control runbook from the ops folder, for example uplink-procedure.md. Read-only."""
    path = OPS / name
    if not path.is_file():
        return {"error": f"No file named '{name}'."}
    return {"file": name, "text": path.read_text(encoding="utf-8")}


if __name__ == "__main__":
    mcp.run()
