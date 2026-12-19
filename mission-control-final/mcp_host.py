"""The host side of MCP: start each server, list its tools, route each call.

One client per server. The agent loop never sees MCP: it gets ordinary tool
definitions and one call_tool function, exactly like Week 1.
"""
import json
import sys
from contextlib import ExitStack

from anyio.from_thread import start_blocking_portal
from mcp import Client, StdioServerParameters


def to_openai_tool(tool):
    """Translate an MCP tool listing into the function definition the model reads."""
    parameters = dict(tool.input_schema)
    parameters["additionalProperties"] = False
    return {"type": "function", "name": tool.name, "description": tool.description,
            "parameters": parameters, "strict": True}


class MCPHost:
    def __init__(self, servers):
        self.servers = servers  # {"server name": "server_script.py"}
        self.tools = []         # the menu the model will see
        self.route = {}         # tool name -> (server name, client)

    def __enter__(self):
        self._stack = ExitStack()
        # MCP clients are async; the portal lets our ordinary loop call them.
        self.portal = self._stack.enter_context(start_blocking_portal())
        for name, script in self.servers.items():
            params = StdioServerParameters(command=sys.executable, args=[script])
            client = self._stack.enter_context(self.portal.wrap_async_context_manager(Client(params)))
            for tool in self.portal.call(client.list_tools).tools:
                self.tools.append(to_openai_tool(tool))
                self.route[tool.name] = (name, client)
        return self

    def __exit__(self, *exc):
        return self._stack.__exit__(*exc)

    def server_for(self, tool_name):
        return self.route[tool_name][0] if tool_name in self.route else None

    def call_tool(self, name, arguments):
        """Run one tool call over MCP. Any failure comes back as a result, never a crash."""
        if name not in self.route:
            return {"error": f"No tool named '{name}'."}
        _server, client = self.route[name]
        result = self.portal.call(client.call_tool, name, json.loads(arguments))
        text = "".join(part.text for part in result.content if part.type == "text")
        if result.is_error:
            return {"error": text}
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"result": text}
