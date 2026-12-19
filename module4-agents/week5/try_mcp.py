"""Talk to an MCP server directly, with no model involved: list its tools, call one."""
import asyncio
import sys

from mcp import Client, StdioServerParameters


async def main():
    server = StdioServerParameters(command=sys.executable, args=["telemetry_server.py"])
    async with Client(server) as client:
        listing = await client.list_tools()
        for tool in listing.tools:
            print(f"Tool: {tool.name}\n  {tool.description}\n  Input: {tool.input_schema['properties']}")

        result = await client.call_tool("get_telemetry_status", {"satellite_id": "ODY-3"})
        print(f"\nCall result:\n{result.content[0].text}")


asyncio.run(main())
