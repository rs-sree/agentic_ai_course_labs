"""The RAG bridge: Module 2's Daily Planet AI Desk, wrapped as one MCP tool.

One endpoint (/ask), read-only, always as the public role. A failure comes
back as an observation, so the agent can finish on telemetry alone.
"""
import logging
import os
import re

import httpx
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer

load_dotenv()  # Week 3 fix: the server runs as its own process, so it reads .env itself
DAILY_PLANET_URL = os.getenv("DAILY_PLANET_URL", "http://127.0.0.1:8000")
logging.getLogger("httpx").setLevel(logging.WARNING)  # keep the agent's screen clean

mcp = MCPServer("daily-planet-bridge")


# Least privilege: no role parameter, so the model can't ask for more access.
# The description names no roles either: don't advertise a door you don't want used.
@mcp.tool()
def ask_daily_planet(question: str) -> dict:
    """Ask the Daily Planet news archive one factual question about reported events, such as space weather or incidents at other satellite operators. Returns an answer, the cited sources with excerpts, and a confidence of "high" or "low" (low means unknown, not no). Read-only. Knows nothing about Orbital Dynamics' own telemetry. Keep questions under 1000 characters."""
    if len(question) > 1000:
        return {"error": "Question too long. Keep it under 1000 characters."}
    try:
        reply = httpx.post(f"{DAILY_PLANET_URL}/ask",
                           json={"question": question, "role": "public"},  # public, set in our code
                           timeout=30)
        reply.raise_for_status()
    except httpx.HTTPError as exc:
        return {"error": f"Daily Planet unavailable ({type(exc).__name__}). "
                         "Finish on telemetry only, and say the news check was unavailable."}
    answer = reply.json()
    # Pass on only the sources the answer actually cites, like [1].
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", answer["answer"])}
    answer["sources"] = [s for i, s in enumerate(answer["sources"], start=1) if i in cited]
    return answer


if __name__ == "__main__":
    mcp.run()
