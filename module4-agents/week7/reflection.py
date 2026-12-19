"""Reflection: draft, critique, revise.

The critic is a separate call with a separate job: find faults. It gets a
fresh context, only the draft, the evidence and a checklist, never the
reasoning or the instructions that produced the draft. Before it runs, our
code checks what code can check, for free.
"""
import json
import os
import re

from agent import client

# A different, stronger model for the critic: it shouldn't share the writer's blind spots.
CRITIC_MODEL = os.getenv("CRITIC_MODEL", "gpt-6-luna")

MAX_REVISIONS = 2   # if two revisions don't fix it, a third rarely will
USAGE = []          # every critic call's token usage, so the crew's cost can include the reviewer
# The checks every battery alarm needs, owned in code, whatever any prompt says.
REQUIRED_TOOLS = {"get_telemetry_status": "telemetry", "get_maintenance_log": "the maintenance log",
                  "get_space_weather": "space weather"}
TEMPERATURE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:°C|° C|C\b|degrees)")

CHECKLIST = """1. Is every claim backed by a tool result in the evidence?
2. Is every cited source one a tool actually returned?
3. Does the cause explain every observation in the evidence, including the heater state?
4. Was any check skipped that the evidence shows was needed?
5. Is the confidence justified by the evidence?
6. Does the report compare with past incidents: what matched, and what is different this time?"""

CRITIC_PROMPT = (
    "You are the reviewer for Mission Control's incident reports. Your job is to find faults, "
    "not to be polite. Check the draft against the evidence, one checklist item at a time. "
    "Pass the draft only if every item genuinely holds. Report only problems that would change the "
    "cause, the confidence or the action, or a required step that was skipped. Ignore wording and "
    "style. The only checks that exist are telemetry (which includes whether the satellite is in "
    "sunlight), the maintenance log, space weather, the Daily Planet and past incidents; don't ask "
    "for any other. There is no orbit or eclipse-season tool: never ask for an orbit check, even if a "
    "past incident's lesson mentions one. Statements of Mission Control's own rules, such as 'no "
    "commands were sent', "
    "need no tool result. For each problem, say which check failed and what is wrong, in one "
    "sentence.\n\nChecklist:\n" + CHECKLIST
)

VERDICT_FORMAT = {
    "type": "json_schema",
    "name": "critique",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "passed": {"type": "boolean"},
            "issues": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"check": {"type": "integer"}, "problem": {"type": "string"}},
                    "required": ["check", "problem"],
                    "additionalProperties": False
                }
            }
        },
        "required": ["passed", "issues"],
        "additionalProperties": False
    }
}


# ---------------------------------------------------------------- code checks: cheap, can't be argued with

def readings_in(evidence):
    """Every number our tools returned, plus the gap between any two telemetry readings."""
    seen = {float(n) for n in re.findall(r"\d+(?:\.\d+)?", json.dumps(evidence))}
    temps = [v for item in evidence if item["tool"] == "get_telemetry_status"
             for k, v in item["result"].items() if k.endswith("_c")]
    return seen | {round(abs(a - b), 1) for a in temps for b in temps}


def code_checks(report, evidence):
    """Checks that need no model: temperatures trace to tool results, required checks ran,
    and the comparison with past incidents exists."""
    issues = []
    seen = readings_in(evidence)
    for value in sorted({float(t) for t in TEMPERATURE.findall(report or "")}):
        if value not in seen:
            issues.append({"check": 1, "problem": f"The report says {value:g} °C, but no tool returned that reading."})
    called = {item["tool"] for item in evidence}
    for tool, label in REQUIRED_TOOLS.items():
        if tool not in called:
            issues.append({"check": 4, "problem": f"Required check skipped: {label} was never checked."})
    if "compared with past incidents" not in (report or "").lower():
        issues.append({"check": 6, "problem": "The 'Compared with past incidents' section is missing."})
    return issues


# ---------------------------------------------------------------- the critic: a fresh context and a checklist

def critique(report, evidence):
    # Fresh context: the draft and the evidence only. Not the goal, not the reasoning,
    # and not the editable skill, so a bad shortcut can't persuade the reviewer too.
    reviewer_input = (f"EVIDENCE (every tool call and its result):\n"
                      f"{json.dumps(evidence, indent=1)}\n\nDRAFT REPORT:\n{report}")
    response = client.responses.create(
        model=CRITIC_MODEL, instructions=CRITIC_PROMPT, input=reviewer_input,
        text={"format": VERDICT_FORMAT},
    )
    verdict = json.loads(response.output_text)
    USAGE.append(response.usage)
    print(f"\n--- Critique by {CRITIC_MODEL} | {response.usage.total_tokens} tokens | passed: {verdict['passed']} ---")
    for issue in verdict["issues"]:
        print(f"  check {issue['check']}: {issue['problem']}")
    return verdict


def reflect(report, evidence, revise):
    """Code checks, then the critic. Revise and check again, at most MAX_REVISIONS times."""
    for revision in range(MAX_REVISIONS + 1):
        issues = code_checks(report, evidence)
        for issue in issues:
            print(f"  CODE CHECK, check {issue['check']}: {issue['problem']}")
        verdict = critique(report, evidence)
        issues += verdict["issues"]
        if not verdict["passed"] and not verdict["issues"]:
            issues.append({"check": 0, "problem": "The reviewer did not pass the draft but gave no reason."})
        if not issues:
            print(f"\nReflection passed after {revision} revision(s).")
            return report
        if revision == MAX_REVISIONS:
            break
        print(f"\n{len(issues)} issue(s) found. Revising.")
        report = revise(report, issues)
    print(f"\nStill not clean after {MAX_REVISIONS} revisions. Sending to a human with the doubts listed.")
    return report
