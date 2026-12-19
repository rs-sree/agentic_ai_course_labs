"""Week 2 live session: an X-ray of MCP. The real messages on the wire, with no SDK client in between.

    uv run python mcp_wire.py

Starts the ground-station server and talks to it in plain JSON-RPC, one line at a time, exactly as any
host would. What you see here is all the server ever tells the outside world.
"""
import json
import subprocess
import sys

server = subprocess.Popen([sys.executable, "ground_station_server.py"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True)


def send(message, expect_reply=True):
    print("\nHOST   ->", json.dumps(message))
    server.stdin.write(json.dumps(message) + "\n")
    server.stdin.flush()
    if expect_reply:
        reply = json.loads(server.stdout.readline())
        print("SERVER <-", json.dumps(reply, indent=2)[:1400])
        return reply


send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
      "params": {"protocolVersion": "2026-07-28", "capabilities": {},     # we ask for the newest spec
                 "clientInfo": {"name": "mcp-wire", "version": "1.0"}}})
send({"jsonrpc": "2.0", "method": "notifications/initialized"}, expect_reply=False)
send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
send({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
      "params": {"name": "get_next_pass", "arguments": {"satellite_id": "ODY-3"}}})
server.terminate()
