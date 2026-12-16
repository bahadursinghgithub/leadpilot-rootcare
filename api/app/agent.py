"""One message in -> reply + actions out.

Steps: 1 command -> 2 consent -> 3 paused -> 4 RAG -> 5 LLM -> 6 facts + score ->
7 safety -> 8 hand-off -> 9 booking link -> 10 save.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from . import safety
from .config import Settings
from .llm import AgentInput, LLMError, LLMRouter
from .models import LLMCall, Lead, Message, utcnow
from .rag import Embedder
from .repo import Repo
from .scoring import has_main_intake, score_lead, temperature

LOW_CONFIDENCE = 0.5
AFTER_BOOKING = {"consult_booked", "consult_done", "payment_pending", "won"}

CONSENT_ASK = (
    "Hi! I'm the RootCare assistant. To help with your hair test I need to store your answers "
    "securely. Reply YES to continue, STOP to opt out, or DELETE to remove your data any time."
)
CONSENT_THANKS = "Thank you! Let's start. Where are you noticing hair loss most: front hairline, crown (top), or overall thinning?"
STOP_REPLY = "You won't get any more messages from RootCare. Reply START if you change your mind."
START_REPLY = "Welcome back! How can I help with your hair today?"
DELETE_REPLY = "Done. We have deleted your data from RootCare. Thank you for trying our hair test."
AI_ERROR_REPLY = "Sorry, I'm having a little trouble right now. I've asked our care team to reply to you here."
HANDOFF_REPLY = "Sure, I'm connecting you with our care team. Someone will reply here shortly."


@dataclass
class AgentDeps:
    repo: Repo
    router: LLMRouter
    embedder: Embedder
    settings: Settings


def action(kind: str, lead: Lead, **extra: Any) -> dict[str, Any]:
    """An instruction for n8n. Only CRM-safe fields + whatever is passed explicitly."""
    return {"type": kind, "data": {**lead.crm_summary(), **extra}}


def _result(reply: str, actions: list[dict], lead: Lead | None, flags: list[str], **extra: Any) -> dict[str, Any]:
    return {"reply": reply, "actions": actions, "lead": lead.public_view() if lead else None,
            "flags": flags, **extra}


def _save(deps: AgentDeps, lead: Lead, role: str, text: str, flags: list[str] | None = None) -> None:
    deps.repo.add_message(Message(lead_id=lead.id, role=role, text=text, flags=flags or []))


def _handle_command(deps: AgentDeps, lead: Lead, cmd: str) -> dict[str, Any] | None:
    if cmd == "DELETE":
        deps.repo.delete_lead(lead.id)
        return _result(DELETE_REPLY, [action("crm_delete", lead)], None, ["deleted"])
    if cmd == "STOP":
        lead.opted_out = True
        deps.repo.update_lead(lead)
        return _result(STOP_REPLY, [action("crm_update", lead, opted_out=True)], lead, ["opted_out"])
    if cmd == "START":
        lead.opted_out = False
        deps.repo.update_lead(lead)
        return _result(START_REPLY, [action("crm_update", lead, opted_out=False)], lead, [])
    if cmd == "YES" and lead.consent != "yes":
        lead.consent = "yes"
        if lead.stage == "new":
            lead.stage = "engaged"
        deps.repo.update_lead(lead)
        _save(deps, lead, "assistant", CONSENT_THANKS)
        return _result(CONSENT_THANKS, [action("crm_update", lead)], lead, ["consent_given"])
    return None


def _update_stage(lead: Lead, intent: str) -> None:
    if intent == "not_interested":
        lead.stage = "lost"
    elif lead.stage in ("new", "engaged", "cold", "lost"):
        lead.stage = "qualified" if has_main_intake(lead.facts) else "engaged"


def handle_message(deps: AgentDeps, lead: Lead, text: str, now: datetime | None = None) -> dict[str, Any]:
    now = now or utcnow()
    text = text.strip()

    # 1. Commands always work.
    cmd = text.upper().strip(" .!")
    result = _handle_command(deps, lead, cmd)
    if result:
        return result
    if lead.opted_out:
        return _result("", [], lead, ["opted_out"])

    # 2. Consent: nothing is stored on WhatsApp until the customer replies YES.
    if lead.consent != "yes":
        return _result(CONSENT_ASK, [], lead, ["consent_needed"])

    lead.last_inbound_at = now
    lead.updated_at = now

    # 3. A human is handling this lead: forward and stay quiet.
    if lead.paused:
        _save(deps, lead, "user", text, ["forwarded"])
        deps.repo.update_lead(lead)
        return _result("", [action("forward_to_human", lead, message=text)], lead, ["paused"])

    history = [{"role": "assistant" if m.role != "user" else "user", "content": m.text}
               for m in deps.repo.get_messages(lead.id, limit=10)]
    _save(deps, lead, "user", text)

    # 4. RAG.
    knowledge = deps.repo.search_chunks(deps.embedder.embed([text])[0], k=4)

    # 5. LLM (with fallback).
    flags: list[str] = []
    actions: list[dict[str, Any]] = []
    before = (lead.stage, lead.score, lead.temperature, lead.intake_progress)
    try:
        llm = deps.router.generate(AgentInput(text=text, facts=dict(lead.facts), history=history,
                                              knowledge=knowledge, name=lead.name))
        deps.repo.log_llm_call(LLMCall(lead_id=lead.id, provider=llm.provider, model=llm.model,
                                       tokens_in=llm.tokens_in, tokens_out=llm.tokens_out, cost_usd=llm.cost_usd))
        data = llm.data
        provider = llm.provider
        if llm.errors:
            flags.append("fallback_used")
    except LLMError as exc:
        deps.repo.log_llm_call(LLMCall(lead_id=lead.id, provider=deps.router.name, model="?", tokens_in=0,
                                       tokens_out=0, cost_usd=0.0, ok=False))
        data = {"reply": AI_ERROR_REPLY, "intent": "other", "facts": {}, "is_medical": False,
                "wants_consult": False, "confidence": 0.0, "handoff": True,
                "handoff_reason": "ai_error", "error": str(exc)}
        provider = "none"
        flags.append("ai_error")

    # 6. Facts + score.
    lead.facts.update({k: v for k, v in data["facts"].items() if v not in (None, "")})
    lead.wants_consult = lead.wants_consult or data["wants_consult"]
    lead.score = score_lead(lead.facts, lead.wants_consult)
    lead.temperature = temperature(lead.score)
    _update_stage(lead, data["intent"])
    reply = data["reply"] or "Thanks for your message."

    # 7. Safety: check the question AND the reply.
    question = safety.check_question(text)
    is_medical = question.is_medical or data["is_medical"]
    if safety.check_reply(reply):
        flags.append("reply_replaced")
        reply = safety.safe_reply(question.severe)
        is_medical = True
    if is_medical:
        flags.append("medical")
        reply = safety.safe_reply(question.severe)
    if question.severe:
        flags.append("severe")
        actions.append(action("doctor_queue", lead, message=text))

    # 8. Hand-off: asked for a person, complaint, AI error or low confidence.
    handoff = data["handoff"] or (data["confidence"] < LOW_CONFIDENCE and not is_medical)
    if handoff:
        reason = data.get("handoff_reason") or ("low_confidence" if data["confidence"] < LOW_CONFIDENCE else "asked")
        flags.append("handoff")
        if not lead.is_demo:
            lead.paused = True  # demo chats are never paused, so visitors can keep testing
        if "ai_error" not in flags and not data["handoff"]:
            reply = HANDOFF_REPLY
        actions.append(action("handoff", lead, reason=reason, message=text))

    # 9. Booking link for warm/hot leads, consult requests and medical questions.
    wants_link = lead.temperature in ("warm", "hot") or data["intent"] == "wants_consult" or is_medical
    if (not handoff and wants_link and lead.stage not in AFTER_BOOKING | {"lost"}
            and (not lead.booking_link_sent or data["intent"] == "wants_consult")):
        reply += f"\n\nBook your free doctor consultation here: {deps.settings.booking_url}"
        lead.booking_link_sent = True
        flags.append("booking_link")

    if lead.temperature == "hot" and not lead.hot_alert_sent:
        lead.hot_alert_sent = True
        actions.append(action("hot_lead", lead))
    if (lead.stage, lead.score, lead.temperature, lead.intake_progress) != before:
        actions.insert(0, action("crm_update", lead))

    # 10. Save.
    lead.updated_at = now
    deps.repo.update_lead(lead)
    _save(deps, lead, "assistant", reply, flags)
    return _result(reply, actions, lead, flags, intent=data["intent"], provider=provider)
