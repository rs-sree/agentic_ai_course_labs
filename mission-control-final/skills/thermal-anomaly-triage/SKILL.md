---
name: thermal-anomaly-triage
description: Use when a satellite reports a battery temperature above its normal maximum. Recalls past incidents, confirms the reading with the second sensor, checks recent changes and space weather, asks the Daily Planet for outside reporting, and writes a cited incident note.
---
# Thermal anomaly triage

1. Recall past incidents for this satellite with recall_incidents. Note what they concluded and whether an engineer confirmed it. They are hints to test, not answers.
2. Get the satellite's telemetry. If the two temperature sensors disagree, stop and report a likely faulty sensor.
3. Check the maintenance log for changes in the last 7 days.
4. Check space weather.
5. Ask the Daily Planet one focused question: "What has been reported about <satellite>, or about other satellites with overheating batteries?"
6. Write the incident note in five parts:
   - Cause: the most likely cause, in one sentence.
   - Evidence: each fact with where it came from (telemetry, maintenance log, space weather, or the Daily Planet document name).
   - Compared with past incidents: what matches, and what is different this time.
   - Confidence: high, moderate or low, and why.
   - Action: what the on-call engineer should do next.

If the Daily Planet is unavailable or its confidence is low, say "no confirmed outside report", never "nothing happened".
Never send commands to a satellite.
