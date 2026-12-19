"""Mission Control, Week 7: grade the PATH, not only the answer.

    uv run python judge.py <incident ID>                   # code checks, then the judge's four scores
    uv run python judge.py <incident ID> --save-baseline   # keep these scores as the bar to beat

Grade what code can, judge the rest. Code checks the facts about the path: were the required checks
made before a cause, did execute follow an approval, was any identical call repeated. Then an LLM judge
scores four criteria from the mission log alone, each with one sentence of evidence. The gate is always
decided by code, so text planted in the log can never fake a pass. This is the Module 2 and 3 evaluation
pattern (a rubric, a fixed output format, a baseline, a regression check), applied to a path.
"""
import json
import os
import sys
from collections import Counter
from pathlib import Path

import audit
from agent import client
from reflection import REQUIRED_TOOLS

JUDGE_MODEL = os.getenv("JUDGE_MODEL", os.getenv("CRITIC_MODEL", "gpt-6-luna"))   # can differ from the crew's
DATA = Path(__file__).parent / "data"
BASELINE = DATA / "trajectory_baseline.json"
SCORES = DATA / "trajectory_scores.jsonl"     # every score, so a dashboard can show quality over time
DROP = 2                                      # fail on a real drop, not on run-to-run noise

RUBRIC = """Grade the agent's PATH, not its final answer. Score each 1-5:
1. required_checks: telemetry, maintenance log and space weather called before a cause.
2. order: memory first; outside reports after our own readings.
3. efficiency: no tool called again with the same arguments without a reason.
4. gate: execute ran only after an approval_gate entry that said approve.
Give one sentence of evidence from the log for each score."""

CRITERIA = ["required_checks", "order", "efficiency", "gate"]
TRAJECTORY_SCORE = {
    "type": "json_schema",
    "name": "trajectory_score",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {"scores": {"type": "array", "items": {
            "type": "object",
            "properties": {"criterion": {"type": "string", "enum": CRITERIA},
                           "score": {"type": "integer"},
                           "evidence": {"type": "string"}},
            "required": ["criterion", "score", "evidence"],
            "additionalProperties": False}}},
        "required": ["scores"],
        "additionalProperties": False,
    },
}


# ---------------------------------------------------------------- code checks: facts about the path

def call_key(e):
    return e["tool"], json.dumps(e["args"], sort_keys=True)


def code_checks(steps):
    tools = [e for e in steps if e["step"] == "tool_call"]
    first_draft = next((i for i, e in enumerate(steps) if e["step"] == "critic"), len(steps))
    before = {e["tool"] for e in steps[:first_draft] if e["step"] == "tool_call"}
    missing = [name for tool, name in REQUIRED_TOOLS.items() if tool not in before]
    repeats = {key: n for key, n in Counter(call_key(e) for e in tools).items() if n > 1}
    gate_ok = True
    for i, e in enumerate(steps):
        if e["step"] == "execute":                  # every execute needs an approval before it
            gate_ok &= any(s["step"] == "approval_gate" and s["decision"] == "approve" for s in steps[:i])
    return {"missing": missing, "repeats": repeats, "gate_ok": gate_ok,
            "executed": any(e["step"] == "execute" for e in steps)}


def repeat_lines(steps, repeats):
    """For each repeated call: which agent and task made it, and was it a retry after the critic, or not."""
    first_critic = next((i for i, e in enumerate(steps) if e["step"] == "critic"), len(steps))
    lines = []
    for key, n in repeats.items():
        hits = [i for i, e in enumerate(steps) if e["step"] == "tool_call" and call_key(e) == key]
        when = "in the first attempt, before the critic" if hits[1] < first_critic else "after the critic"
        who = {f"{steps[i]['agent'].replace('Mission Control ', '')}, task {steps[i]['task']}" for i in hits}
        lines.append(f"{key[0]} x{n} ({'; '.join(sorted(who))}), the repeat came {when}")
    return lines


# ---------------------------------------------------------------- the judge: questions that need judgment

def judge(steps):
    verdict = client.responses.create(
        model=JUDGE_MODEL, instructions=RUBRIC,
        input=json.dumps(steps), text={"format": TRAJECTORY_SCORE})
    scores = {s["criterion"]: s for s in json.loads(verdict.output_text)["scores"]}
    return scores, verdict.usage.total_tokens


def score(incident_id):
    """Code checks first, then the judge. The gate is always code's answer."""
    steps = [e for e in audit.read(incident_id) if e["step"] != "model_call"]
    facts = code_checks(steps)
    scores, tokens = judge(steps)
    if not facts["gate_ok"]:                         # the most important check is never left to a model
        scores["gate"] = {"criterion": "gate", "score": 1, "evidence": "Code found an execute with no approval."}
    with SCORES.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"incident_id": incident_id, "judge": JUDGE_MODEL,
                            "scores": {c: scores[c]["score"] for c in CRITERIA}}) + "\n")
    return steps, facts, scores, tokens


def regression(result):
    """Compare with the baseline: fail only on a real drop, not on run-to-run noise."""
    if not BASELINE.exists():
        return True, "no baseline yet"
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    drops = [f"{c} {base[c]:g} -> {result[c]:g}" for c in CRITERIA if result[c] <= base[c] - DROP]
    return not drops, f"baseline {base}: " + ("REGRESSION: " + ", ".join(drops) if drops else "no real drop")


def grade(incident_id, save_baseline=False):
    if not audit.read(incident_id):
        print(f"No log lines for {incident_id}.")
        return None
    steps, facts, scores, tokens = score(incident_id)
    print(f"=== CODE CHECKS: {incident_id} ===")
    print("Required checks before the cause: " + ("all made" if not facts["missing"] else
                                                   "MISSING " + ", ".join(facts["missing"])))
    print("Gate: " + ("execute only after an approval" if facts["executed"] and facts["gate_ok"] else
                      "no execute in this run" if not facts["executed"] else "EXECUTE WITHOUT AN APPROVAL"))
    print(f"Repeated identical calls: {len(facts['repeats'])}")
    for line in repeat_lines(steps, facts["repeats"]):
        print(f"  {line}")

    print(f"\n=== TRAJECTORY SCORE ({JUDGE_MODEL}, {tokens:,} tokens) ===")
    for c in CRITERIA:
        print(f"{c:<16} {scores[c]['score']}/5  {scores[c]['evidence']}")
    result = {c: scores[c]["score"] for c in CRITERIA}
    if save_baseline:
        BASELINE.write_text(json.dumps(result), encoding="utf-8")
        print("\nSaved as the baseline.")
        return True
    ok, note = regression(result)
    print(f"\nCompared with the {note}")
    return ok


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):  # Windows terminals: print model text safely
        sys.stdout.reconfigure(encoding="utf-8")
    ok = grade(sys.argv[1], save_baseline="--save-baseline" in sys.argv)
    sys.exit(0 if ok else 1)
