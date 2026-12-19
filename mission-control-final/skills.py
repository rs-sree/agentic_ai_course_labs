"""Agent Skills with progressive disclosure.

At startup, only each skill's name and description go into the prompt.
The full SKILL.md loads through a tool, only when a task needs it.
"""
from pathlib import Path

SKILLS_DIR = Path(__file__).parent / "skills"


def read_skill(name):
    """Split a SKILL.md into its header fields and its instructions."""
    text = (SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")
    _, header, body = text.split("---", 2)
    fields = dict(line.split(":", 1) for line in header.strip().splitlines())
    return {key.strip(): value.strip() for key, value in fields.items()}, body.strip()


def skill_catalog():
    """Stage one, discovery: one line per skill, added to the system prompt."""
    lines = ["Available skills. When a task matches a description, call load_skill first:"]
    for folder in sorted(SKILLS_DIR.iterdir()):
        header, _ = read_skill(folder.name)
        lines.append(f"- {header['name']}: {header['description']}")
    return "\n".join(lines)


def load_skill(name):
    """Stage two, activation: the full instructions, only for a skill that exists."""
    if not (SKILLS_DIR / name / "SKILL.md").is_file():
        return {"error": f"No skill named '{name}'."}
    _, body = read_skill(name)
    return {"skill": name, "instructions": body}


LOAD_SKILL_TOOL = {
    "type": "function",
    "name": "load_skill",
    "description": "Load the full step-by-step instructions of one skill from the skills list. Read-only.",
    "parameters": {
        "type": "object",
        "properties": {"name": {"type": "string", "description": "Skill name, for example thermal-anomaly-triage"}},
        "required": ["name"],
        "additionalProperties": False
    },
    "strict": True
}
