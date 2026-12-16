from app.agent import CONSENT_ASK, handle_message
from app.llm import LLMRouter, LLMResult, normalise
from app.models import FACT_KEYS, Lead


def types(result):
    return [a["type"] for a in result["actions"]]


def test_whatsapp_lead_must_consent_before_anything_is_stored(deps):
    lead = deps.repo.create_lead(Lead(phone="+911111111111"))
    res = handle_message(deps, lead, "front hairline 6 months")
    assert res["reply"] == CONSENT_ASK and deps.repo.get_messages(lead.id) == []
    assert deps.repo.get_lead(lead.id).facts == {}


def test_yes_gives_consent_and_starts_intake(deps):
    lead = deps.repo.create_lead(Lead(phone="+911111111111"))
    res = handle_message(deps, lead, "yes")
    assert "consent_given" in res["flags"] and deps.repo.get_lead(lead.id).consent == "yes"


def test_stop_and_start(deps, wa_lead):
    assert "opted_out" in handle_message(deps, wa_lead, "STOP")["flags"]
    lead = deps.repo.get_lead(wa_lead.id)
    assert handle_message(deps, lead, "hello")["reply"] == ""
    handle_message(deps, lead, "start")
    assert deps.repo.get_lead(wa_lead.id).opted_out is False


def test_delete_removes_data_and_tells_crm(deps, wa_lead):
    handle_message(deps, wa_lead, "crown since 2 years")
    res = handle_message(deps, deps.repo.get_lead(wa_lead.id), "DELETE")
    assert types(res) == ["crm_delete"] and deps.repo.get_lead(wa_lead.id) is None
    assert deps.repo.get_messages(wa_lead.id) == []


def test_medical_question_gets_safe_reply_and_booking_link(deps, wa_lead):
    res = handle_message(deps, wa_lead, "Should I start minoxidil?")
    assert "can't give medical advice" in res["reply"] and "minoxidil" not in res["reply"].lower()
    assert {"medical", "booking_link"} <= set(res["flags"])


def test_severe_message_goes_to_doctor_queue(deps, wa_lead):
    res = handle_message(deps, wa_lead, "I got a rash after using an oil")
    assert "doctor_queue" in types(res) and "severe" in res["flags"]


class RiskyProvider:
    name, model = "risky", "x"

    def generate(self, _):
        return LLMResult(data=normalise({"reply": "Take minoxidil 5% daily, it will regrow your hair.",
                                         "intent": "question", "facts": {}, "is_medical": False,
                                         "confidence": 0.9, "handoff": False}), provider="risky", model="x")


def test_risky_ai_reply_is_replaced(deps, wa_lead):
    deps.router = LLMRouter(RiskyProvider())
    res = handle_message(deps, wa_lead, "any tips?")
    assert "reply_replaced" in res["flags"] and "minoxidil" not in res["reply"].lower()


def test_handoff_pauses_whatsapp_lead_then_forwards(deps, wa_lead):
    res = handle_message(deps, wa_lead, "Can I talk to a real person?")
    assert "handoff" in types(res) and deps.repo.get_lead(wa_lead.id).paused
    res2 = handle_message(deps, deps.repo.get_lead(wa_lead.id), "hello?")
    assert res2["reply"] == "" and types(res2) == ["forward_to_human"]


def test_demo_lead_is_never_paused(deps):
    lead = deps.repo.create_lead(Lead(channel="web", session_id="demo-session", is_demo=True, consent="yes"))
    handle_message(deps, lead, "Please call me")
    assert deps.repo.get_lead(lead.id).paused is False


class DownProvider:
    name, model = "down", "x"

    def generate(self, _):
        raise RuntimeError("timeout")


def test_ai_failure_hands_off(deps, wa_lead):
    deps.router = LLMRouter(DownProvider())
    res = handle_message(deps, wa_lead, "hello")
    assert {"ai_error", "handoff"} <= set(res["flags"])
    assert res["actions"][-1]["data"]["reason"] == "ai_error"


def test_full_intake_makes_hot_lead_once(deps, wa_lead):
    for t in ["front hairline", "8 months", "yes my father", "tried onion oil", "budget 2000 rs"]:
        res = handle_message(deps, deps.repo.get_lead(wa_lead.id), t)
    lead = deps.repo.get_lead(wa_lead.id)
    assert lead.stage == "qualified" and lead.temperature == "hot" and "hot_lead" in types(res)
    res = handle_message(deps, lead, "ok thanks")
    assert "hot_lead" not in types(res)


def test_crm_actions_never_contain_health_facts(deps, wa_lead):
    texts = ["front hairline 6 months, my father is bald", "tried onion oil", "I got a rash", "call me"]
    for t in texts:
        res = handle_message(deps, deps.repo.get_lead(wa_lead.id), t)
        for a in res["actions"]:
            if a["type"] in ("crm_update", "hot_lead", "crm_delete"):
                assert not set(a["data"]) & set(FACT_KEYS)
                assert "onion" not in str(a["data"]) and "hairline" not in str(a["data"])


def test_not_interested_marks_lost(deps, wa_lead):
    handle_message(deps, wa_lead, "Not interested, thanks")
    assert deps.repo.get_lead(wa_lead.id).stage == "lost"
