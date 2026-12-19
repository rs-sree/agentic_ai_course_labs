"""One tool, one round trip. Not an agent yet.

We hard-code exactly one round: ask, the model requests a tool, our code
runs it, we send the result back, the model answers.
"""
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from tools import TELEMETRY_TOOL, run_tool

load_dotenv()
MODEL = os.getenv("OPENAI_MODEL", "gpt-6-luna")
client = OpenAI()  # reads OPENAI_API_KEY from .env

instructions = Path("AGENTS.md").read_text(encoding="utf-8")
conversation = [{"role": "user", "content": "Is ODY-3's battery temperature normal right now?"}]

# 1. Send the question, plus the menu of tools.
response = client.responses.create(
    model=MODEL, instructions=instructions, input=conversation, tools=[TELEMETRY_TOOL]
)

# 2. The model does not answer in words. It asks for a tool.
call = response.output[0]
print(f"Model asked for: {call.name}({call.arguments})  call_id={call.call_id}")

# 3. Our code runs the tool.
result = run_tool(call.name, call.arguments)
print(f"Tool returned:   {result}")

# 4. Send the result back, tied to the same call_id.
conversation += response.output
conversation.append(
    {"type": "function_call_output", "call_id": call.call_id, "output": json.dumps(result)}
)

final = client.responses.create(
    model=MODEL, instructions=instructions, input=conversation, tools=[TELEMETRY_TOOL]
)
print(f"\nFinal answer:\n{final.output_text}")
