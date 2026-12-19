"""Measure the crew: tokens, calls, seconds and dollars, per agent and per run.

The crew reports one total. You can't fix a total, so each agent has its own
model object, and each one counts its own calls. The Week 3 critic calls
OpenAI directly, so its usage is counted separately.

    uv run python measure.py               # sequential
    uv run python measure.py hierarchical  # a manager plans and delegates
"""
import sys
import time

from crewai import Process

import reflection
from crew import MODEL, findings_of, run_crew

# US dollars per million tokens, gpt-6-luna, standard tier (OpenAI pricing page, checked 2026-11-19).
# Prices change: check yours before you trust any total.
PRICE = {"input": 0.10, "cached": 0.01, "output": 0.50}
RUNS_PER_MONTH = 300            # an assumption: about ten alarms a day across the fleet


def dollars(input_tokens, cached, output_tokens):
    return ((input_tokens - cached) * PRICE["input"] + cached * PRICE["cached"]
            + output_tokens * PRICE["output"]) / 1_000_000


def row(name, calls, input_tokens, cached, output_tokens):
    cost = dollars(input_tokens, cached, output_tokens)
    print(f"{name:<10}{calls:>6}{input_tokens:>10,}{cached:>9,}{output_tokens:>9,}   ${cost:.4f}")
    return cost


if __name__ == "__main__":
    process = Process.hierarchical if "hierarchical" in sys.argv else Process.sequential
    reflection.USAGE.clear()
    start = time.time()
    crew, result, evidence = run_crew(process=process)
    seconds = time.time() - start

    print(f"\n=== COST: {process.value} process, {MODEL}, {seconds:.0f} seconds ===")
    print(f"{'agent':<10}{'calls':>6}{'input':>10}{'cached':>9}{'output':>9}   cost")
    total = 0.0
    models = [(a.role.replace("Mission Control ", ""), a.llm) for a in crew.agents]
    if crew.manager_agent:                                   # hierarchical only
        models.append(("Manager", crew.manager_agent.llm))
    for name, llm in models:
        u = llm.get_token_usage_summary()
        total += row(name, u.successful_requests, u.prompt_tokens, u.cached_prompt_tokens, u.completion_tokens)
    critic = reflection.USAGE
    total += row("Critic", len(critic), sum(u.input_tokens for u in critic),
                 sum(u.input_tokens_details.cached_tokens for u in critic), sum(u.output_tokens for u in critic))
    print(f"{'Total':<10}{'':>34}   ${total:.4f} per run")
    print(f"At {RUNS_PER_MONTH} runs a month: ${total * RUNS_PER_MONTH:.2f}")
    print(f"Crew's own total: {result.token_usage.total_tokens:,} tokens (the critic is outside the crew)")
    print(f"Tool calls: {len(evidence)}  | likely cause: {findings_of(result).likely_cause[:90]}")
