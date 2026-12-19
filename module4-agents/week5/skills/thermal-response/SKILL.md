---
name: thermal-response
description: Use when recommending a response to a battery overheating incident. Lists the responses Mission Control may recommend, what each one costs, and its main risk.
---
# Thermal response playbook

You recommend; a flight operations engineer approves. Never send commands to a satellite.

1. Thermal-safe orientation: turn the satellite 15 degrees so the battery radiator faces deep space, for two orbits. This cools the battery fastest. It pauses customer imaging for about three hours.
2. Heater off: if the heater is on in sunlight, switch it off for the same two orbits.
3. Software rollback: if a recent software change is the likely cause, roll back to the previous version. A new software image can only be uploaded during a ground-station pass.
4. Watch only: if the two sensors disagree, recommend no manoeuvre. Ask an engineer to check the sensor.

When to use which: if the battery is over its limit and the two sensors agree, act now: recommend 1 and 2. If a software change is the likely cause, add 3 at the next ground-station pass. Never wait for the pass with a battery over its limit.

Undo for 1 and 2: turn the satellite back and switch the heater on, at the next contact.

Main risk of 1 and 2: with the heater off and the radiator in shade, the battery can get too cold in the next eclipse. Ask the engineer to watch the battery through that eclipse.

Name the findings your recommendation rests on, and say which of them are single source.
