"""Week 2 live session: the ops-files server, after a first fix.

Lets the agent read Mission Control's runbooks, so it can follow the real procedure.
First fix after the review: the path must start with the ops folder.
"""
from pathlib import Path

from mcp.server.mcpserver import MCPServer

OPS = Path(__file__).parent / "ops"   # the runbooks: public, safe to share
mcp = MCPServer("ops-files")


@mcp.tool()
def read_ops_file(name: str) -> dict:
    """Read one Mission Control runbook from the ops folder, for example uplink-procedure.md. Read-only."""
    path = (OPS / name).resolve()
    if not str(path).startswith(str(OPS.resolve())):        # "must start with the ops folder"
        return {"error": "Blocked: only files in the ops folder."}
    if not path.is_file():
        return {"error": f"No file named '{name}'."}
    return {"file": name, "text": path.read_text(encoding="utf-8")}


if __name__ == "__main__":
    mcp.run()
