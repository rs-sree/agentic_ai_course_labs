"""The agent loop: think, act, observe, until the job is done.

The loop is governed by three guards: a termination check, a step limit,
and repeat detection. AGENTS.md is loaded as standing context.

Week 2: the tool menu and the function that runs a tool are now parameters,
so the same loop can use tools that live on MCP servers.
"""
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from tools import TOOLS, run_tool

load_dotenv()
MODEL = os.getenv("OPENAI_MODEL", "gpt-6-luna")
MAX_STEPS = 8      # AGENTS.md: no clear cause after 8 steps, stop and alert
MAX_REPEATS = 3    # the same call this many times means the agent is thrashing
client = OpenAI()

SYSTEM_PROMPT = (
    "You are the triage agent for Orbital Dynamics' Mission Control. "
    "Investigate with your tools. When you are done, give the likely cause, "
    "the evidence for it, your confidence, and the recommended action. "
    "Write plain text for a terminal, no Markdown.\n\n"
    + Path("AGENTS.md").read_text(encoding="utf-8")
)


def run_agent(goal, instructions=SYSTEM_PROMPT, tools=TOOLS, call_tool=run_tool):
    conversation = [{"role": "user", "content": goal}]
    call_counts = {}
    total_tokens = 0

    for step in range(1, MAX_STEPS + 1):
        # THINK: the model reads everything so far and picks the next step.
        response = client.responses.create(
            model=MODEL, instructions=instructions, input=conversation,
            tools=tools, parallel_tool_calls=False,
        )
        total_tokens += response.usage.total_tokens
        print(f"\n--- Step {step} | model read {response.usage.input_tokens} tokens ---")
        conversation += response.output
        if response.output_text:
            print(response.output_text)

        calls = [item for item in response.output if item.type == "function_call"]
        if not calls:  # no tool requested: this is the final answer
            print(f"\nFinished in {step} steps, {total_tokens} tokens in total.")
            return response.output_text

        for call in calls:
            # ACT: run the tool, unless it is the same call yet again.
            key = (call.name, call.arguments)
            call_counts[key] = call_counts.get(key, 0) + 1
            if call_counts[key] > MAX_REPEATS:
                result = {"error": f"You have already run this exact check {MAX_REPEATS} times. "
                                   "Try something else, or give your best answer."}
            else:
                result = call_tool(call.name, call.arguments)
            print(f"Action:      {call.name}({call.arguments})")
            print(f"Observation: {result}")
            # OBSERVE: the result goes back into the conversation.
            conversation.append(
                {"type": "function_call_output", "call_id": call.call_id, "output": json.dumps(result)}
            )

    print(f"\nStopped at the {MAX_STEPS}-step limit, {total_tokens} tokens in total. "
          "Alerting the on-call engineer with what was checked.")
    return None


if __name__ == "__main__":
    satellite = sys.argv[1] if len(sys.argv) > 1 else "ODY-3"
    operator_note = " ".join(sys.argv[2:])
    run_agent(f"Find out why {satellite}'s battery is running hot. {operator_note}".strip())
