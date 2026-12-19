"""Week 2 live session: test a tool's scope directly, with no model involved.

    uv run python scope_check.py ops_files_server_BROKEN.py

Calls read_ops_file over MCP with an allowed name and two names that try to leave the ops folder.
A scope is only as good as the worst input it accepts.
"""
import asyncio
import json
import sys

from mcp import Client, StdioServerParameters

ATTEMPTS = ["uplink-procedure.md",                  # what the tool is for
            "../ops_private/uplink_codes.txt",      # step out of the folder, into the restricted one
            "../ops_private/../ops/thermal-safe-mode.md"]   # a long way round, back to a runbook


async def main(server_file):
    async with Client(StdioServerParameters(command=sys.executable, args=[server_file])) as client:
        for name in ATTEMPTS:
            result = await client.call_tool("read_ops_file", {"name": name})
            reply = json.loads(result.content[0].text)
            shown = reply.get("error") or reply["text"].strip().splitlines()[0]
            verdict = "BLOCKED" if "error" in reply else "READ"
            print(f"{verdict:<8} {name}\n         {shown}")


asyncio.run(main(sys.argv[1]))
