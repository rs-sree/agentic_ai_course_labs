"""Tests for the Week 4 code checks (no model calls). Run with: uv run pytest"""
from crew import Claim, Findings, Line, Update, as_report, check_update, recall_tool

FINDINGS = Findings(
    satellite="ODY-3",
    likely_cause="The heater software update to v2.4",
    claims=[Claim(claim="The battery is hot", evidence="41.0 and 40.6 C", source="telemetry", status="verified"),
            Claim(claim="Heater software changed to v2.4", evidence="two days ago", source="maintenance log",
                  status="single source")],
    compared_with_past_incidents="Unlike August, the heater is on in sunlight.",
    confidence="moderate",
)


def update(*lines, note="Images from ODY-3 will pause for about three hours."):
    return Update(engineer_summary=[Line(text=t, finding=f, claim=c) for t, f, c in lines], customer_note=note)


HOT, CHANGE = "The battery is hot", "Heater software changed to v2.4"


def test_honest_update_passes():
    ok = update(("Battery hot, confirmed by both sensors.", 1, HOT),
                ("Heater software change is the likely cause, not yet confirmed.", 2, CHANGE + "."),
                ("Two engineer-confirmed past incidents were seasonal.", 2, CHANGE))
    assert check_update(ok, FINDINGS) == []


def test_confirmed_beside_a_single_source_claim_is_blocked():
    bad = update(("Confirmed cause: the heater software update.", 2, CHANGE))
    assert "single source" in check_update(bad, FINDINGS)[0]


def test_a_line_that_guesses_its_finding_is_caught():
    guessed = update(("The heater is on in sunlight.", 2, "The heater is on in sunlight"))
    assert "but finding 2 says" in check_update(guessed, FINDINGS)[0]


def test_a_line_must_rest_on_a_real_finding():
    assert "doesn't exist" in check_update(update(("Space weather caused it.", 7, "Space weather")), FINDINGS)[0]


def test_customers_never_hear_confirmed():
    assert check_update(update(note="The cause is confirmed."), FINDINGS)


def test_findings_render_for_the_week3_checks():
    assert "compared with past incidents" in as_report(FINDINGS).lower()


def test_memory_is_scoped_to_one_satellite():
    recall = recall_tool("ODY-3", [])
    assert "Blocked" in recall.run(satellite_id="ODY-1", situation="battery hot")["error"]


def test_repeating_a_findings_own_confirmed_is_allowed():
    past = Findings(**{**FINDINGS.model_dump(), "claims": [Claim(
        claim="The November incident was confirmed by an engineer", evidence="memory", source="past incidents",
        status="single source")]})
    ok = update(("November was confirmed by an engineer as a software fault.", 1,
                 "The November incident was confirmed by an engineer"))
    assert check_update(ok, past) == []


def test_not_confirmed_in_a_finding_does_not_open_the_door():
    doubt = Findings(**{**FINDINGS.model_dump(), "claims": [Claim(
        claim="The software update is suspected, not confirmed", evidence="log", source="maintenance log",
        status="single source")]})
    bad = update(("Confirmed: the software update.", 1, "The software update is suspected, not confirmed"))
    assert check_update(bad, doubt)
