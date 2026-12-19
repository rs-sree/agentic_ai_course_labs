"""Stand in for the telemetry system: send one alarm to n8n's webhook.

The same event shape the real system would send, with the shared secret in a header.

    uv run python send_alarm.py ODY-3 --source drill      # a drill: the whole path, nothing sent to the satellite
    uv run python send_alarm.py ODY-1 --test              # n8n's test URL, while you build the workflow
"""
import argparse
import os

import httpx
from dotenv import load_dotenv

load_dotenv()
N8N_URL = os.getenv("N8N_URL", "http://localhost:5678")

p = argparse.ArgumentParser()
p.add_argument("satellite", nargs="?", default="ODY-3")
p.add_argument("--alarm", default="battery temperature")
p.add_argument("--source", default="telemetry")
p.add_argument("--test", action="store_true", help="use the test URL (the workflow is open in the editor)")
p.add_argument("--no-key", action="store_true", help="send without the secret, to check the door is locked")
a = p.parse_args()

url = f"{N8N_URL}/{'webhook-test' if a.test else 'webhook'}/telemetry-alarm"
headers = {} if a.no_key else {"X-Alarm-Key": os.environ["ALARM_KEY"]}   # read from .env, never printed
reply = httpx.post(url, json={"satellite": a.satellite, "alarm": a.alarm, "source": a.source},
                   headers=headers, timeout=30)
print(f"{reply.status_code} {reply.text}")
