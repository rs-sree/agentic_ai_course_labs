"""ReAct in action: plan first, then Thought, Action, Observation.

Reuses the governed loop from agent.py. Two additions: a plan made before
any tool runs, and a ReAct rule that makes the agent's reasoning visible.
"""
import sys

from agent import MODEL, SYSTEM_PROMPT, client, run_agent
from tools import TOOLS

REACT_RULE = (
    "\n\nWork in the ReAct style. On every turn, first write one short line starting "
    "with 'Thought:' that says what you want to find out and why, then call one tool. "
    "When the evidence is enough, write your final answer instead, with no tool call."
)


def make_plan(goal):
    response = client.responses.create(
        model=MODEL,
        instructions=SYSTEM_PROMPT,
        input=(f"Goal: {goal}\n\nBefore using any tools, break this goal into a short "
               "numbered list of sub-tasks. Each sub-task should need one tool call or one "
               "clear piece of reasoning. Write the plan only."),
        tools=TOOLS,          # the planner sees the real tool menu...
        tool_choice="none",   # ...but may not call anything yet
    )
    return response.output_text


if __name__ == "__main__":
    satellite = sys.argv[1] if len(sys.argv) > 1 else "ODY-3"
    goal = f"Investigate why {satellite}'s battery is running hot."

    plan = make_plan(goal)
    print(f"PLAN\n{plan}")

    run_agent(
        f"{goal}\n\nYour plan:\n{plan}\n\nFollow the plan, but change it if an observation surprises you.",
        instructions=SYSTEM_PROMPT + REACT_RULE,
    )
