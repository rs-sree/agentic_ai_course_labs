"""Episodic memory: Mission Control's case history.

Each episode is a short, structured summary of one past incident, not a
transcript. Reading is a tool the agent can call. Writing is done by our
code after a run, and an episode only counts as confirmed once an engineer
says what really happened.
"""
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
EPISODES = Path(__file__).parent / "data" / "episodes.json"
EMBEDDING_MODEL = "text-embedding-3-small"   # the same model you used in Module 2
VALID_IDS = ["ODY-1", "ODY-2", "ODY-3", "ODY-4", "ODY-5", "ODY-6"]


def load_episodes():
    return json.loads(EPISODES.read_text(encoding="utf-8"))


def save_episodes(episodes):
    EPISODES.write_text(json.dumps(episodes, indent=2) + "\n", encoding="utf-8")


def episode_text(e):
    """What we embed: the parts of an episode that describe the situation."""
    return f"{e['satellite']}: {e['trigger']}. Concluded: {e['conclusion']}. Lesson: {e['lesson']}"


def embed(texts):
    response = OpenAI().embeddings.create(model=EMBEDDING_MODEL, input=texts)
    return [item.embedding for item in response.data]


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


# ---------------------------------------------------------------- reading: filter, then rank

def candidates(episodes, satellite_id, months=12, today=None):
    """Metadata filter first: confirmed episodes, this satellite, the last N months.
    Unconfirmed episodes wait for an engineer; the agent never learns from them."""
    today = today or date.today()
    keep = []
    for e in episodes:
        age_days = (today - date.fromisoformat(e["date"])).days
        if e["confirmed"] and e["satellite"] == satellite_id and 0 <= age_days <= months * 31:
            keep.append(e)
    return keep


def score(relevance, age_days, importance):
    """Relevance, recency and importance, combined into one number."""
    recency = 0.5 ** (age_days / 90)      # halves every 90 days
    return round(0.6 * relevance + 0.25 * recency + 0.15 * importance / 3, 3)


def recall_incidents(satellite_id, situation, top_k=3):
    if satellite_id not in VALID_IDS:
        return {"error": f"Unknown satellite '{satellite_id}'. Valid IDs are ODY-1 to ODY-6."}
    found = candidates(load_episodes(), satellite_id)
    if not found:
        return {"satellite_id": satellite_id, "episodes": [], "note": "No past incidents on record."}
    vectors = embed([situation] + [episode_text(e) for e in found])
    ranked = []
    for e, vector in zip(found, vectors[1:]):
        age_days = (date.today() - date.fromisoformat(e["date"])).days
        ranked.append({**e, "score": score(cosine(vectors[0], vector), age_days, e["importance"])})
    ranked.sort(key=lambda e: e["score"], reverse=True)
    return {"satellite_id": satellite_id, "episodes": ranked[:top_k]}


RECALL_TOOL = {
    "type": "function",
    "name": "recall_incidents",
    "description": ("Search Mission Control's record of confirmed past incidents for one satellite, "
                    "ranked by how similar, recent and important they are. Each record says what was "
                    "concluded and what an engineer confirmed. Past incidents are hints to test, not "
                    "answers. Read-only."),
    "parameters": {
        "type": "object",
        "properties": {
            "satellite_id": {"type": "string", "description": "Satellite ID, for example ODY-3"},
            "situation": {"type": "string", "description": "The current alarm in one line, for example: battery 41 C, heater ON"}
        },
        "required": ["satellite_id", "situation"],
        "additionalProperties": False
    },
    "strict": True
}


# ---------------------------------------------------------------- writing: validated, unconfirmed

REQUIRED = ["incident_id", "satellite", "date", "trigger", "checked", "conclusion",
            "confidence", "lesson", "importance"]
SECRET = re.compile(r"sk-[A-Za-z0-9_-]{8,}|api[_ ]?key|password", re.IGNORECASE)


def draft_episode(episode):
    """Save a new episode as UNCONFIRMED. Treat it like a database write: check it first."""
    missing = [field for field in REQUIRED if field not in episode]
    if missing:
        raise ValueError(f"Episode is missing {missing}")
    if episode["satellite"] not in VALID_IDS:
        raise ValueError(f"Unknown satellite {episode['satellite']}")
    if SECRET.search(json.dumps(episode)):
        raise ValueError("Episode looks like it contains a secret. Not saved.")
    episodes = [e for e in load_episodes() if e["incident_id"] != episode["incident_id"]]
    episodes.append({**episode, "outcome": "unconfirmed: awaiting the on-call engineer", "confirmed": False})
    save_episodes(episodes)


def confirm_episode(incident_id, real_cause):
    """Only an engineer's answer turns an episode into something the agent learns from."""
    episodes = load_episodes()
    for e in episodes:
        if e["incident_id"] == incident_id:
            e["outcome"] = f"confirmed by on-call engineer: {real_cause}"
            e["confirmed"] = True
            save_episodes(episodes)
            return e
    raise ValueError(f"No episode {incident_id}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):  # Windows terminals: print model text safely
        sys.stdout.reconfigure(encoding="utf-8")
    satellite = sys.argv[1] if len(sys.argv) > 1 else "ODY-3"
    situation = " ".join(sys.argv[2:]) or "battery temperature high"
    print(f"Recalling past incidents for {satellite}: '{situation}'\n")
    for e in recall_incidents(satellite, situation).get("episodes", []):
        print(f"{e['score']:.3f}  {e['incident_id']}  {e['trigger']}")
        print(f"       concluded: {e['conclusion']}")
        print(f"       outcome:   {e['outcome']}")
