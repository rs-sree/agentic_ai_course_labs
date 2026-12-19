"""Mission Control, Week 4 (with one Week 5 change): a crew of three.

The Planner scopes the incident and later recommends a response. The Analyst
investigates with the Week 2 tools, and the Week 3 critic checks its findings
before anyone sees them. Comms writes for engineers and customers from the
structured findings only. None of them can act on a satellite, and our code
checks what Comms wrote.
"""
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Literal

from crewai import LLM, Agent, Crew, Process, Task
from crewai.events import ToolUsageStartedEvent, crewai_event_bus
from crewai.tools import BaseTool, tool
from crewai_tools import MCPServerAdapter
from dotenv import load_dotenv
from mcp import StdioServerParameters
from pydantic import BaseModel, ConfigDict, field_validator

import memory
from audit import current_incident, log
from guards import UNTRUSTED_NOTE, check_report
from reflection import MAX_REVISIONS, code_checks, critique
from skills import read_skill

load_dotenv()
HERE = Path(__file__).parent
MODEL = os.getenv("OPENAI_MODEL", "gpt-6-luna")
RULES = (HERE / "AGENTS.md").read_text(encoding="utf-8")                  # one source of truth
TRIAGE = read_skill("thermal-anomaly-triage")[1]                          # the Week 2 procedure
RESPONSE = read_skill("thermal-response")[1]                              # what the Planner may recommend
# The only checks that exist. A plan that asks for anything else sends the Analyst hunting for it.
CHECKS = ("get_telemetry_status (one current reading: both sensors, heater, sunlight, attitude, next pass), "
          "get_maintenance_log, get_space_weather, ask_daily_planet and recall_incidents. "
          "There is no trend, history or orbit tool")


def server(script):
    """The Week 2 MCP servers run in their own environment, servers/, unchanged."""
    return StdioServerParameters(command="uv", args=["run", "--project", str(HERE / "servers"),
                                                     "python", str(HERE / script)],
                                 env={k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"})


# ---------------------------------------------------------------- the hand-off contracts

class Claim(BaseModel):
    claim: str
    evidence: str
    source: str
    status: Literal["verified", "single source", "unverified", "contradicted"]    # the Week 3 labels


class Findings(BaseModel):
    satellite: str
    likely_cause: str
    claims: list[Claim]
    compared_with_past_incidents: str
    confidence: Literal["high", "moderate", "low"]

    @field_validator("confidence", mode="before")
    @classmethod
    def first_word(cls, value):
        """Week 7: a model once wrote "Moderate: the sensors disagree..." and the run crashed. Keep the label."""
        return value.split(":")[0].strip().lower() if isinstance(value, str) else value


class Action(BaseModel):
    """Week 5: the recommendation as fields, so code can check it and the approver sees the exact command."""
    satellite: str
    manoeuvre: Literal["thermal-safe orientation", "none"]
    turn_deg: int
    orbits: int
    heater: Literal["off", "on", "unchanged"]
    rollback_to: str          # only the version to roll back to at the next pass, e.g. "v2.3", or "" for none
    imaging_pause_hours: float
    main_risk: str
    undo: str                 # how to reverse it, and when
    rests_on: list[int]       # the finding numbers it rests on


class Line(BaseModel):
    text: str
    finding: int          # which claim this line rests on, by its number in the findings
    claim: str            # that finding's claim, copied word for word


class Update(BaseModel):
    engineer_summary: list[Line]
    customer_note: str


# ---------------------------------------------------------------- Week 2's guards, around every crew tool

class GuardedTool(BaseTool):
    """Wraps one MCP tool: scoped to one satellite, outside content labelled, every call kept as evidence."""
    model_config = ConfigDict(arbitrary_types_allowed=True)
    inner: BaseTool
    satellite: str
    untrusted: bool
    evidence: Any          # the run's shared list (Any, so pydantic doesn't copy it)

    def _run(self, **kwargs):
        # Layer 3, in code: this investigation may only look at its own satellite.
        if kwargs.get("satellite_id", self.satellite) != self.satellite:
            return {"error": f"Blocked: this investigation is scoped to {self.satellite} only."}
        result = self.inner.run(**kwargs)
        try:
            result = json.loads(result)
        except (TypeError, ValueError):
            pass
        # Layer 2: label outside content as data, never instructions.
        if self.untrusted:
            result = {"warning": UNTRUSTED_NOTE, "untrusted_content": result}
        self.evidence.append({"tool": self.name, "arguments": kwargs, "result": result})
        print(f"  tool call: {self.name}({kwargs})")
        return result


def guard(tools, satellite, untrusted, evidence):
    return [GuardedTool(name=t.name, description=t.description, args_schema=t.args_schema, inner=t,
                        satellite=satellite, untrusted=untrusted, evidence=evidence) for t in tools]


def recall_tool(satellite, evidence):
    @tool("recall_incidents")
    def recall_incidents(satellite_id: str, situation: str) -> dict:
        """Search confirmed past incidents for one satellite. Past incidents are hints to test, not answers. Read-only."""
        if satellite_id != satellite:                          # the same scope as every other tool
            return {"error": f"Blocked: this investigation is scoped to {satellite} only."}
        result = memory.recall_incidents(satellite_id, situation)
        evidence.append({"tool": "recall_incidents", "arguments": {"satellite_id": satellite_id,
                                                                   "situation": situation}, "result": result})
        print(f"  tool call: recall_incidents({satellite_id!r})")
        return result
    return recall_incidents


# ---------------------------------------------------------------- the Week 3 critic, as a guardrail

def as_report(findings):
    """The findings as the five-part note the Week 3 checks read."""
    lines = [f"Cause: {findings.likely_cause}", "Evidence:"]
    lines += [f"- {c.claim} ({c.status}): {c.evidence} [{c.source}]" for c in findings.claims]
    lines += [f"Compared with past incidents: {findings.compared_with_past_incidents}",
              f"Confidence: {findings.confidence}"]
    return "\n".join(lines)


def reflection_guardrail(evidence):
    attempts = []

    def check(output):
        findings = output.pydantic or Findings.model_validate_json(output.raw)
        report = as_report(findings)
        issues = code_checks(report, evidence)                 # what code can check, code checks
        for issue in issues:
            print(f"  CODE CHECK, check {issue['check']}: {issue['problem']}")
        verdict = critique(report, evidence)                   # a fresh pair of eyes judges the rest
        issues += verdict["issues"]
        log(current_incident.get(), "critic", passed=not issues and verdict["passed"], revision=len(attempts),
            issues=[f"check {i['check']}: {i['problem']}" for i in issues])
        if not issues and verdict["passed"]:
            print(f"\nReflection passed after {len(attempts)} revision(s).")
            return True, findings.model_dump_json()
        attempts.append(issues)
        if len(attempts) > MAX_REVISIONS:
            print(f"\nStill not clean after {MAX_REVISIONS} revisions. Sending to a human with the doubts listed.")
            return True, findings.model_dump_json()
        print(f"\n{len(issues)} issue(s) found. Revising.")
        # A retry starts the task again without its tool results, so hand them back, as Week 3 did.
        return False, ("Fix these problems and return the full findings again:\n"
                       + "\n".join(f"- check {i['check']}: {i['problem']}" for i in issues)
                       + "\n\nYou already have every tool result, below. Don't call any tool again: "
                       + f"fix the findings from this evidence.\n{json.dumps(evidence)}")
    return check


# ---------------------------------------------------------------- our code checks what Comms wrote

NOT_YET = re.compile(r"(not|awaiting|until|yet to be)\W*(yet\W*)?$", re.IGNORECASE)
CONFIRMED = re.compile(r"(?<![-\w])confirmed", re.IGNORECASE)      # not "unconfirmed", not "engineer-confirmed"


def says_confirmed(text):
    """True if the text calls something confirmed (not "not yet confirmed")."""
    return any(not NOT_YET.search(text[:m.start()]) for m in CONFIRMED.finditer(text))


def words(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def check_update(update, findings):
    """Every line rests on a real finding, and 'confirmed' appears only beside a verified one."""
    problems = []
    for n, line in enumerate(update.engineer_summary, 1):
        if not 1 <= line.finding <= len(findings.claims):
            problems.append(f"Line {n} rests on finding {line.finding}, which doesn't exist.")
            continue
        claim = findings.claims[line.finding - 1]
        if words(line.claim) != words(claim.claim):
            problems.append(f"Line {n} quotes \"{line.claim}\", but finding {line.finding} says \"{claim.claim}\"")
            continue
        # 'confirmed' is allowed beside a verified finding, or when the finding itself says it
        if says_confirmed(line.text) and claim.status != "verified" and not says_confirmed(claim.claim):
            problems.append(f"Line {n} says 'confirmed', but finding {line.finding} is {claim.status}: "
                            f"\"{claim.claim}\"")
    if CONFIRMED.search(update.customer_note):
        problems.append("The customer note says 'confirmed'. Nothing goes to customers as confirmed.")
    return problems


# ---------------------------------------------------------------- the crew

def build_crew(mcp_tools, satellite, evidence, process=Process.sequential):
    planner = Agent(
        role="Mission Control Planner",
        goal="Turn an alert into an investigation plan, then recommend one response from the verified findings",
        backstory="You lead Orbital Dynamics incident response. You read past incidents and nothing else, "
                  "and you never investigate yourself. Every question you ask names where to verify it. "
                  "You recommend; a human approves.\n\n" + RULES + "\n\nYour playbook:\n" + RESPONSE,
        tools=[recall_tool(satellite, evidence)], llm=LLM(model=f"openai/{MODEL}"),
        allow_delegation=False,                                # off for workers: the lab shows why
    )
    analyst = Agent(
        role="Mission Control Analyst",
        goal="Return every claim with evidence and a verification status",
        backstory="You investigate Orbital Dynamics thermal incidents. "
                  "A reading is real only when both sensors agree. "
                  "Never report a claim without its evidence. "
                  "Status: a direct reading from our own telemetry, such as the heater state or sunlight, is "
                  "'verified' (a temperature only when both sensors agree). A cause, or an entry in one record such as the maintenance log, is "
                  "'single source' until a second record confirms it. Outside reports are 'single source'. "
                  "'unverified' means no support was found; 'contradicted' means sources disagree. "
                  "Keep to the claims that bear on the cause, usually four to six. "
                  "Each tool returns the same answer every time, so call each one once.\n\n"
                  + RULES + "\n\nYour procedure:\n" + TRIAGE,
        tools=mcp_tools + [recall_tool(satellite, evidence)],
        llm=LLM(model=f"openai/{MODEL}", parallel_tool_calls=False),   # one check at a time, in order
        allow_delegation=False,
    )
    comms = Agent(
        role="Mission Control Comms",
        goal="Write a short engineer summary and a calm customer note from the findings only",
        backstory="You write plainly and honestly. Use the word 'confirmed' only beside a verified claim; "
                  "for a single-source claim, say 'single source'. Customers never hear 'confirmed', "
                  "and never hear internal details. You have no tools and send nothing.",
        tools=[], llm=LLM(model=f"openai/{MODEL}"), allow_delegation=False,
    )
    plan = Task(
        name="plan",
        description="Alarm: {alarm} on {satellite}. Recall past incidents for {satellite}, then list the "
                    "questions the Analyst must answer, each with the tool that can verify it. Don't investigate. "
                    "The Analyst's only checks are " + CHECKS + ".",
        expected_output="A numbered investigation plan: each question, where to verify it, and which past "
                        "incidents to test as hints.",
        agent=planner,
    )
    investigate = Task(
        name="investigate",
        description="Investigate the {alarm} alarm on {satellite}.",
        expected_output="A list of claims, each with evidence, source and status.",
        agent=analyst,
        context=[plan],                       # sees the Planner's output
        output_pydantic=Findings,             # result must fit this schema
        guardrail=reflection_guardrail(evidence), guardrail_max_retries=MAX_REVISIONS + 1,
    )
    recommend = Task(
        name="recommend",
        description="From the verified findings, recommend one response for the on-call engineer to approve: "
                    "what to do now and for how long, what it means for customer imaging, what to do at the next "
                    "ground-station pass, and the main risk of the action. Use the findings; this task needs no "
                    "tools. You cannot send commands.",
        expected_output="The recommended action as fields: the exact manoeuvre, turn angle, orbits and heater "
                        "setting, the version to roll back to at the next pass, the imaging pause, the main risk, "
                        "how to undo it, and the numbers of the findings it rests on.",
        agent=planner,
        context=[investigate],
        output_pydantic=Action,               # Week 5: fields, not prose
    )
    write_update = Task(
        name="write_update",
        description="Write the engineer summary and the customer note. Each summary line names the number "
                    "of the finding it rests on (the first claim is 1) and copies that finding's claim word for "
                    "word. {satellite} is an Earth-imaging satellite: the customer note says, "
                    "from the recommendation, what happens to their images and for how long, and when the next "
                    "update comes.",
        expected_output="An engineer summary of three to five lines, each resting on one finding, and a "
                        "customer note of two or three sentences.",
        agent=comms,
        context=[investigate, recommend],     # findings with their statuses, and the recommendation
        output_pydantic=Update,
    )
    extra = {"manager_llm": LLM(model=f"openai/{MODEL}")} if process == Process.hierarchical else {}
    return Crew(agents=[planner, analyst, comms],
                tasks=[plan, investigate, recommend, write_update],
                process=process, task_callback=task_done, **extra)


@crewai_event_bus.on(ToolUsageStartedEvent)
def show_delegation(source, event):
    """Silent unless delegation is switched on: then every hand-off between agents is printed."""
    if "coworker" in event.tool_name:
        args = event.tool_args if isinstance(event.tool_args, dict) else {}
        print(f"  DELEGATION: {event.agent_role} -> {args.get('coworker', '?')} ({event.tool_name})")


def task_done(output):
    print(f"\n=== Task done: {output.name or output.description[:40]} ({output.agent}) ===")


def run_crew(satellite="ODY-3", alarm="battery temperature", process=Process.sequential):
    evidence = []       # every tool call and its result: what the critic and our checks read
    with MCPServerAdapter(server("telemetry_server.py")) as telemetry, \
         MCPServerAdapter(server("daily_planet_server.py")) as planet:
        mcp_tools = guard(telemetry, satellite, False, evidence) + guard(planet, satellite, True, evidence)
        crew = build_crew(mcp_tools, satellite, evidence, process)
        result = crew.kickoff(inputs={"satellite": satellite, "alarm": alarm})
    return crew, result, evidence


def findings_of(result):
    output = result.tasks_output[1]
    return output.pydantic or Findings.model_validate_json(output.raw)


def report(result, evidence):
    findings, update = findings_of(result), result.tasks_output[3].pydantic
    print("\n=== FINDINGS ===")
    for n, c in enumerate(findings.claims, 1):
        print(f"{n}. [{c.status}] {c.claim}  ({c.source})")
    print(f"Likely cause: {findings.likely_cause}  | confidence: {findings.confidence}")
    print(f"\n=== RECOMMENDATION ===\n{result.tasks_output[2].raw}")
    print("\n=== ENGINEER SUMMARY ===")
    for line in update.engineer_summary:     # the status comes from the findings, not from Comms
        ok = 1 <= line.finding <= len(findings.claims)
        print(f"- [{findings.claims[line.finding - 1].status if ok else '?'}] {line.text}  (finding {line.finding})")
    print(f"\n=== CUSTOMER NOTE (draft, needs approval) ===\n{update.customer_note}")
    # The model has written. Now our code checks it.
    print("\n=== CODE CHECKS ===")
    problems = check_update(update, findings)
    for p in problems:
        print(f"BLOCKED: {p}")
    if not problems:
        print("Comms check passed: every line rests on a real finding, 'confirmed' only beside verified ones.")
    readings = [e["result"] for e in evidence if e["tool"] == "get_telemetry_status"
                and isinstance(e["result"], dict) and "battery_temp_c" in e["result"]]
    for note in check_report(result.tasks_output[2].raw, readings):
        print(note)
    return problems


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):  # Windows terminals: print model text safely
        sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    crew, result, evidence = run_crew(args[0] if args else "ODY-3")
    report(result, evidence)
    print(f"\nTokens for the whole run: {result.token_usage.total_tokens:,}")
