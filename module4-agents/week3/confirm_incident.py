"""The on-call engineer closes an incident.

The agent drafted the episode. Only this step, a person picking the real
cause from a short list, makes it something future runs learn from.
"""
import sys

from memory import confirm_episode, load_episodes

if hasattr(sys.stdout, "reconfigure"):  # Windows terminals: print model text safely
    sys.stdout.reconfigure(encoding="utf-8")

CAUSES = ["heater control software fault", "eclipse-season heating",
          "faulty temperature sensor", "other"]

waiting = [e for e in load_episodes() if not e["confirmed"]]
if not waiting:
    print("No unconfirmed incidents.")
    raise SystemExit

for e in waiting:
    print(f"\n{e['incident_id']}  {e['trigger']}")
    print(f"The agent concluded: {e['conclusion']} (confidence: {e['confidence']})")
    for number, cause in enumerate(CAUSES, start=1):
        print(f"  {number}. {cause}")
    choice = input("What was the real cause? Enter a number: ").strip()
    if choice not in {str(n) for n in range(1, len(CAUSES) + 1)}:
        print("Not a valid choice. Left unconfirmed.")
        continue
    cause = CAUSES[int(choice) - 1]
    if cause == "other":
        cause = input("Describe the real cause in a few words: ").strip() or "other"
    confirm_episode(e["incident_id"], cause)
    print(f"Confirmed: {cause}. Future investigations will learn from this.")
