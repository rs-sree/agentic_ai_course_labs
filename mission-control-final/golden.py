"""Mission Control, Week 7: the golden set. Run known incidents several times, score output and path.

    uv run python golden.py                   # every golden incident, 2 runs each, side by side
    uv run python golden.py ODY-3 --runs 4    # one incident, 4 runs
    uv run python golden.py --save-baseline   # keep today's average scores as the bar to beat

One run can be luck. So each incident runs several times, at the same time, and every run is scored:
the output (did it find the known cause?) and the path (the four rubric scores). The average is compared
with the baseline, and a real drop fails. Run this whenever a skill, a prompt, a model or a tool changes.
Golden runs stop at the gate: nobody approves them, so nothing is ever sent.
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from statistics import mean

import audit
from incident import new_incident_id
from judge import BASELINE, CRITERIA, regression, score

# Past incidents with a known right answer. (The right path is the rubric: required checks, order, no repeats.)
GOLDEN = {"ODY-3": "software",        # November: the heater software update
          "ODY-5": "sensor"}          # October: a faulty sensor, nothing to move


def run_one(satellite, incident_id):
    """Each run in its own program, as n8n would start it. Returns when the run stops at the gate."""
    subprocess.run([sys.executable, "flow.py", satellite, "--source", "golden", "--id", incident_id],
                   capture_output=True, text=True, encoding="utf-8")
    return incident_id


def grade_run(satellite, incident_id):
    lines = audit.read(incident_id)
    cause = next((e["cause"] for e in lines if e["step"] == "investigate"), "")
    tokens = next((e["tokens"] for e in lines if e["step"] == "investigate"), 0)
    if not cause:                                            # the run failed before it found anything
        return {"incident_id": incident_id, "satellite": satellite, "cause_ok": False, "repeats": 0,
                "tools": 0, "tokens": 0, **{c: 1 for c in CRITERIA}}
    _, facts, scores, _ = score(incident_id)
    return {"incident_id": incident_id, "satellite": satellite, "cause_ok": GOLDEN[satellite] in cause.lower(),
            "repeats": sum(n - 1 for n in facts["repeats"].values()), "tokens": tokens,
            "tools": sum(e["step"] == "tool_call" for e in lines), **{c: scores[c]["score"] for c in CRITERIA}}


def main(satellites, runs, save_baseline):
    jobs = [(sat, f"{new_incident_id(sat)}-G{n}") for sat in satellites for n in range(1, runs + 1)]
    print(f"Running {len(jobs)} golden runs at the same time: " + ", ".join(i for _, i in jobs))
    with ThreadPoolExecutor(len(jobs)) as pool:
        list(pool.map(lambda job: run_one(*job), jobs))
        results = list(pool.map(lambda job: grade_run(*job), jobs))

    print(f"\n{'run':<28}{'cause':<7}{'required':>9}{'order':>7}{'efficiency':>11}{'gate':>6}"
          f"{'tools':>7}{'repeats':>9}{'tokens':>9}")
    for r in results:
        print(f"{r['incident_id']:<28}{'right' if r['cause_ok'] else 'WRONG':<7}{r['required_checks']:>9}"
              f"{r['order']:>7}{r['efficiency']:>11}{r['gate']:>6}{r['tools']:>7}{r['repeats']:>9}{r['tokens']:>9,}")
    average = {c: round(mean(r[c] for r in results), 1) for c in CRITERIA}
    right = sum(r["cause_ok"] for r in results)
    print(f"\nRight cause: {right} of {len(results)} runs.  Average path score: {average}")

    if save_baseline:
        BASELINE.write_text(json.dumps(average), encoding="utf-8")
        print("Saved as the baseline.")
        return True
    ok, note = regression(average)
    ok = ok and right == len(results)                        # output and path: both must hold
    print(f"Compared with the {note}" + ("" if right == len(results) else ". WRONG CAUSE in some runs"))
    return ok


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):  # Windows terminals: print model text safely
        sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    runs = int(sys.argv[sys.argv.index("--runs") + 1]) if "--runs" in sys.argv else 2
    sats = [a for a in args if a in GOLDEN] or list(GOLDEN)
    sys.exit(0 if main(sats, runs, "--save-baseline" in sys.argv) else 1)
