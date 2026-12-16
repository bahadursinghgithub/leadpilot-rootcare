from datetime import datetime, timezone

import pytest

from app import voice
from app.models import Lead
from app.safety import check_reply


@pytest.fixture
def no_show(deps) -> Lead:
    lead = Lead(phone="+919876511111", name="asha verma", consent="yes", stage="consult_booked",
                consult_status="no_show", consult_at=datetime(2026, 3, 7, 12, 30, tzinfo=timezone.utc),
                facts={"area": "crown", "family_history": "yes"})
    return deps.repo.create_lead(lead)


def test_script_uses_first_name_and_ist_time_only(no_show):
    script = voice.no_show_script(no_show, "https://cal.example/x")
    text = " ".join(script["lines"].values())
    assert script["first_name"] == "Asha" and "Saturday at 6:00 PM" in text
    assert "crown" not in text and "verma" not in text.lower() and "+91" not in text


def test_script_lines_pass_reply_safety_check(no_show):
    script = voice.no_show_script(no_show, "https://cal.example/x")
    for line in script["lines"].values():
        assert check_reply(line) == []
    assert "NEVER give medical advice" in script["instructions"]


def test_result_schema_has_three_answers():
    assert voice.RESULT_SCHEMA["properties"]["wants_new_slot"]["enum"] == ["yes", "no", "unclear"]


@pytest.mark.parametrize("text, expected", [
    ("Yes please send the link", "yes"),
    ("haan ji, Saturday is fine", "yes"),
    ("No, I'm not interested anymore", "no"),
    ("please don't call me again", "no"),
    ("hmm I don't know, maybe", "unclear"),
    ("", "unclear"),
])
def test_classify_answer(text, expected):
    assert voice.classify_answer(text) == expected


def test_read_result_fills_gaps_from_transcript():
    result = voice.read_result({"wants_new_slot": "maybe?", "customer_transcript": "yes, can I also use minoxidil?"})
    assert result["wants_new_slot"] == "yes" and result["asked_medical_question"] is True
    assert voice.next_steps(result) == ["send_booking_link", "doctor_queue"]


def test_severe_side_effect_on_call_goes_to_doctor():
    result = voice.read_result({"wants_new_slot": "no", "customer_transcript": "No. I got a rash after the oil"})
    assert result["severe"] and "doctor_queue" in voice.next_steps(result)


def test_script_endpoint_needs_key_and_no_show(client, auth, wa_lead, no_show):
    assert client.post("/voice/no-show-script", json={"phone": no_show.phone}).status_code == 401
    assert client.post("/voice/no-show-script", json={"phone": wa_lead.phone}, headers=auth).status_code == 409
    res = client.post("/voice/no-show-script", json={"phone": no_show.phone}, headers=auth)
    assert res.status_code == 200 and res.json()["result_schema"]["required"][0] == "wants_new_slot"
    # only one call per lead
    assert client.post("/voice/no-show-script", json={"phone": no_show.phone}, headers=auth).status_code == 409


def test_opted_out_lead_is_never_called(client, auth, deps, no_show):
    no_show.opted_out = True
    deps.repo.update_lead(no_show)
    assert client.post("/voice/no-show-script", json={"phone": no_show.phone}, headers=auth).status_code == 409


def test_call_result_yes_sends_booking_link(client, auth, no_show):
    res = client.post("/voice/call-result", headers=auth,
                      json={"phone": no_show.phone, "wants_new_slot": "yes", "preferred_time": "Saturday evening"}).json()
    assert res["next_steps"] == ["send_booking_link"] and res["booking_url"]
    assert res["result"]["preferred_time"] == "Saturday evening"
    assert all("facts" not in a["data"] and "area" not in a["data"] for a in res["actions"])


def test_call_result_do_not_call_marks_lost_and_blocks_calls(client, auth, deps, no_show):
    res = client.post("/voice/call-result", headers=auth,
                      json={"phone": no_show.phone, "customer_transcript": "Stop calling me"}).json()
    assert res["result"]["wants_new_slot"] == "no" and res["next_steps"] == ["mark_lost"]
    lead = deps.repo.get_lead(no_show.id)
    assert lead.stage == "lost" and "voice_do_not_call" in lead.followups_sent
    assert client.post("/voice/no-show-script", json={"phone": no_show.phone}, headers=auth).status_code == 409


def test_call_result_medical_question_goes_to_doctor_queue_without_transcript(client, auth, no_show):
    res = client.post("/voice/call-result", headers=auth,
                      json={"phone": no_show.phone, "wants_new_slot": "unclear", "asked_medical_question": True,
                            "customer_transcript": "is finasteride safe?"}).json()
    queue = [a for a in res["actions"] if a["type"] == "doctor_queue"]
    assert queue and "finasteride" not in str(queue)
