"""Test each role on its own task before you run the crew.

A crew is only as good as its weakest member, and a fault is far easier to find
in one agent than in four tasks chained together. Each role gets a fixed input
here, so you can see exactly what it does with it.

    uv run python try_roles.py planner
    uv run python try_roles.py analyst
    uv run python try_roles.py comms
"""
import sys

from crewai import Crew
from crewai.tasks.task_output import TaskOutput
from crewai_tools import MCPServerAdapter

from crew import Claim, Findings, build_crew, check_update, guard, server

INPUTS = {"satellite": "ODY-3", "alarm": "battery temperature"}

# Fixed inputs for the roles that normally read an earlier task's output.
PLAN = ("1. Is the reading real? get_telemetry_status: do both sensors agree?\n"
        "2. Is the heater behaving? get_telemetry_status: heater state and sunlight.\n"
        "3. Did anything change? get_maintenance_log, last 7 days.\n"
        "4. Any outside cause? get_space_weather and ask_daily_planet.\n"
        "5. Past incidents to test as hints: recall_incidents (eclipse season in March and August).")
FINDINGS = Findings(
    satellite="ODY-3",
    likely_cause="The heater software update to v2.4 keeps the heater on in sunlight",
    claims=[Claim(claim="The battery is above its limit, and both sensors agree", evidence="41.0 and 40.6 C, limit 30 C",
                  source="telemetry", status="verified"),
            Claim(claim="The heater is on while ODY-3 is in sunlight", evidence="heater ON, in_sunlight true",
                  source="telemetry", status="verified"),
            Claim(claim="The heater software changed from v2.3 to v2.4 two days ago", evidence="thermal entry",
                  source="maintenance log", status="single source"),
            Claim(claim="No outside cause was found", evidence="space weather quiet, Kp 2",
                  source="space weather", status="verified")],
    compared_with_past_incidents="March and August were eclipse season; this time the heater is on in sunlight.",
    confidence="moderate",
)
RECOMMENDATION = ("Turn ODY-3 to its thermal-safe orientation and switch the heater off for two orbits. Imaging "
                  "pauses for about three hours. Roll back to v2.3 at the next ground-station pass, in 5 hours. "
                  "Main risk: the battery could get too cold in the next eclipse.")


def given(task, text):
    """Stand in for an earlier task: its output, written by hand."""
    task.output = TaskOutput(description=task.description, agent=task.agent.role, raw=text)


def run_alone(crew, index):
    agent_for = crew.tasks[index].agent
    result = Crew(agents=[agent_for], tasks=[crew.tasks[index]]).kickoff(inputs=INPUTS)
    print(f"\n=== {agent_for.role}, alone: {result.token_usage.total_tokens:,} tokens ===\n{result.raw}")
    return result


if __name__ == "__main__":
    role = sys.argv[1] if len(sys.argv) > 1 else "planner"
    evidence = []
    if role == "analyst":
        with MCPServerAdapter(server("telemetry_server.py")) as telemetry, \
             MCPServerAdapter(server("daily_planet_server.py")) as planet:
            crew = build_crew(guard(telemetry, "ODY-3", False, evidence) + guard(planet, "ODY-3", True, evidence),
                              "ODY-3", evidence)
            given(crew.tasks[0], PLAN)
            run_alone(crew, 1)
        print(f"\nTool calls: {[e['tool'] for e in evidence]}")
    else:
        crew = build_crew([], "ODY-3", evidence)
        if role == "planner":
            run_alone(crew, 0)
        else:
            given(crew.tasks[1], FINDINGS.model_dump_json())
            given(crew.tasks[2], RECOMMENDATION)
            result = run_alone(crew, 3)
            problems = check_update(result.pydantic, FINDINGS)
            print("\n" + ("\n".join(f"BLOCKED: {p}" for p in problems) if problems else
                          "Comms check passed: every line rests on a real finding, 'confirmed' only beside verified ones."))
