"""FastAPI routes. Open http://localhost:8000/docs for the interactive API docs."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import schedules, voice
from .agent import AgentDeps, action, handle_message
from .config import Settings, get_settings
from .llm import LLMRouter, extract_facts
from .models import Lead, Order, utcnow
from .rag import load_kb_chunks, make_embedder
from .repo import make_repo
from .scoring import clean_email, clean_phone, score_lead, temperature

DISCLAIMER = "RootCare is a fictional brand. Unofficial concept, not affiliated with Waidon."


# ------------------------------------------------------------------ request bodies

class LeadIn(BaseModel):
    phone: str
    name: str | None = Field(default=None, max_length=80)
    email: str | None = None
    source: str = Field(default="hair_test", max_length=40)
    consent: bool = False  # ticked on the hair-test form
    answers: dict[str, Any] = Field(default_factory=dict)  # hair-test answers, stored only with consent


class ReplyIn(BaseModel):
    phone: str
    text: str = Field(max_length=2000)
    name: str | None = Field(default=None, max_length=80)


class WebChatIn(BaseModel):
    session_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    text: str = Field(min_length=1, max_length=500)
    name: str | None = Field(default=None, max_length=40)


class BookedIn(BaseModel):
    phone: str | None = None
    email: str | None = None
    start_time: datetime


class PhoneIn(BaseModel):
    phone: str


class PaymentLinkIn(BaseModel):
    phone: str
    kit: str
    amount_inr: int = Field(gt=0)
    link: str | None = None


class VoiceResultIn(BaseModel):
    phone: str
    wants_new_slot: str | None = None
    preferred_time: str | None = Field(default=None, max_length=200)
    asked_medical_question: bool = False
    do_not_call: bool = False
    reached_voicemail: bool = False
    customer_transcript: str | None = Field(default=None, max_length=8000)


class PaidIn(BaseModel):
    phone: str
    kit: str
    amount_inr: int = Field(gt=0)
    payment_id: str | None = None


# ------------------------------------------------------------------ helpers

class DemoLimiter:
    """Simple in-memory limits for the public chat: per session and per day."""

    def __init__(self, per_session: int, per_day: int) -> None:
        self.per_session, self.per_day = per_session, per_day
        self.sessions: dict[str, int] = defaultdict(int)
        self.day, self.today = date.today(), 0

    def allow(self, session_id: str) -> bool:
        if date.today() != self.day:
            self.day, self.today = date.today(), 0
        if self.sessions[session_id] >= self.per_session or self.today >= self.per_day:
            return False
        self.sessions[session_id] += 1
        self.today += 1
        return True


def build_deps(settings: Settings) -> AgentDeps:
    repo = make_repo(settings.storage, settings.database_url)
    embedder = make_embedder(settings.embedder)
    if settings.storage == "memory":
        repo.replace_chunks(load_kb_chunks(embedder))  # Postgres: run scripts/ingest.py instead
    return AgentDeps(repo=repo, router=LLMRouter.from_settings(settings), embedder=embedder, settings=settings)


def create_app(deps: AgentDeps | None = None) -> FastAPI:
    settings = deps.settings if deps else get_settings()
    deps = deps or build_deps(settings)
    limiter = DemoLimiter(settings.demo_max_per_session, settings.demo_max_per_day)

    app = FastAPI(title="LeadPilot API", version="1.0.0", description=DISCLAIMER)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_list, allow_methods=["GET", "POST"],
                       allow_headers=["Content-Type"])
    app.state.deps = deps

    def require_key(x_api_key: str = Header(default="")) -> None:
        if not x_api_key or x_api_key != settings.api_key:
            raise HTTPException(401, "Invalid X-API-Key")

    def lead_by_phone(raw: str) -> Lead:
        phone = clean_phone(raw)
        lead = deps.repo.find_lead(phone=phone) if phone else None
        if not lead:
            raise HTTPException(404, "Lead not found")
        return lead

    key = [Depends(require_key)]

    # ---------------- public

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "provider": deps.router.name,
                "fallback": deps.router.fallback.name if deps.router.fallback else None,
                "storage": settings.storage, "kb_chunks": deps.repo.count_chunks(), "disclaimer": DISCLAIMER}

    @app.post("/chat/web")
    def chat_web(body: WebChatIn) -> dict[str, Any]:
        if not limiter.allow(body.session_id):
            raise HTTPException(429, "Demo limit reached. Please try again later.")
        lead = deps.repo.find_lead(session_id=body.session_id)
        if not lead:
            # The website shows a consent notice before the first message.
            lead = deps.repo.create_lead(Lead(channel="web", session_id=body.session_id, name=body.name,
                                              source="web_demo", is_demo=True, consent="yes", stage="engaged"))
        elif body.name and not lead.name:
            lead.name = body.name
        return {**handle_message(deps, lead, body.text), "lead_id": lead.id}

    @app.get("/demo/metrics")
    def demo_metrics() -> dict[str, Any]:
        return schedules.metrics(deps.repo, demo_only=True, usd_inr=settings.usd_inr)

    @app.get("/demo/leads")
    def demo_leads() -> list[dict[str, Any]]:
        return [{"id": l.id, "name": l.name or "Visitor", "stage": l.stage, "score": l.score,
                 "temperature": l.temperature, "paused": l.paused, "intake_progress": f"{l.intake_progress}/5",
                 "updated_at": l.updated_at.isoformat()} for l in deps.repo.list_leads(demo=True)[:100]]

    @app.get("/demo/conversation/{lead_id}")
    def demo_conversation(lead_id: str) -> dict[str, Any]:
        lead = deps.repo.get_lead(lead_id)
        if not lead or not lead.is_demo:
            raise HTTPException(404, "Demo conversation not found")
        return {"lead": lead.public_view(),
                "messages": [{"role": m.role, "text": m.text, "flags": m.flags, "created_at": m.created_at.isoformat()}
                             for m in deps.repo.get_messages(lead.id)]}

    # ---------------- n8n (X-API-Key)

    @app.post("/leads", dependencies=key)
    def create_lead(body: LeadIn) -> dict[str, Any]:
        phone = clean_phone(body.phone)
        if not phone:
            raise HTTPException(422, "Invalid phone number")
        lead = deps.repo.find_lead(phone=phone)
        is_new = lead is None
        if lead is None:
            lead = Lead(channel="whatsapp", phone=phone, source=body.source)
        lead.name = lead.name or body.name
        lead.email = lead.email or clean_email(body.email)
        if body.consent:
            lead.consent = "yes"
            text = " ".join(f"{k}: {v}" for k, v in body.answers.items())
            lead.facts.update(extract_facts(text, None) if text else {})
            lead.score = score_lead(lead.facts, lead.wants_consult)
            lead.temperature = temperature(lead.score)
            if lead.stage == "new" and lead.facts:
                lead.stage = "engaged"
        lead.updated_at = utcnow()
        (deps.repo.create_lead if is_new else deps.repo.update_lead)(lead)
        template = "hair_test_welcome" if lead.consent == "yes" else "hair_test_consent"
        return {"is_new": is_new, "template": template if is_new else None, "crm": lead.crm_summary()}

    @app.post("/agent/reply", dependencies=key)
    def agent_reply(body: ReplyIn) -> dict[str, Any]:
        phone = clean_phone(body.phone)
        if not phone:
            raise HTTPException(422, "Invalid phone number")
        lead = deps.repo.find_lead(phone=phone)
        if not lead:
            lead = deps.repo.create_lead(Lead(channel="whatsapp", phone=phone, name=body.name, source="whatsapp"))
        return handle_message(deps, lead, body.text)

    @app.post("/events/booked", dependencies=key)
    def booked(body: BookedIn) -> dict[str, Any]:
        lead = None
        if body.phone and clean_phone(body.phone):
            lead = deps.repo.find_lead(phone=clean_phone(body.phone))
        if not lead and body.email:
            lead = deps.repo.find_lead(email=clean_email(body.email))
        if not lead:
            raise HTTPException(404, "Lead not found")
        lead.stage, lead.consult_at, lead.consult_status = "consult_booked", body.start_time, "booked"
        lead.updated_at = utcnow()
        deps.repo.update_lead(lead)
        return {"crm": lead.crm_summary(), "consult_at": body.start_time.isoformat()}

    @app.post("/events/consult-done", dependencies=key)
    def consult_done(body: PhoneIn) -> dict[str, Any]:
        lead = lead_by_phone(body.phone)
        lead.stage, lead.consult_status, lead.updated_at = "consult_done", "done", utcnow()
        deps.repo.update_lead(lead)
        return {"crm": lead.crm_summary()}

    @app.post("/events/payment-link-sent", dependencies=key)
    def payment_link_sent(body: PaymentLinkIn) -> dict[str, Any]:
        lead = lead_by_phone(body.phone)
        lead.stage, lead.kit, lead.amount_inr = "payment_pending", body.kit, body.amount_inr
        lead.payment_link_sent_at = lead.updated_at = utcnow()
        deps.repo.update_lead(lead)
        return {"crm": lead.crm_summary()}

    @app.post("/events/paid", dependencies=key)
    def paid(body: PaidIn) -> dict[str, Any]:
        lead = lead_by_phone(body.phone)
        if body.payment_id and (existing := deps.repo.find_order(body.payment_id)):
            return {"crm": lead.crm_summary(), "order_id": existing.id, "duplicate": True}
        order = deps.repo.add_order(Order(lead_id=lead.id, kit=body.kit, amount_inr=body.amount_inr,
                                          payment_id=body.payment_id))
        lead.stage, lead.kit, lead.amount_inr = "won", body.kit, body.amount_inr
        lead.paid_at = lead.updated_at = order.paid_at
        lead.checkins_sent = []
        deps.repo.update_lead(lead)
        return {"crm": lead.crm_summary(), "order_id": order.id, "duplicate": False}

    @app.post("/voice/no-show-script", dependencies=key)
    def voice_script(body: PhoneIn) -> dict[str, Any]:
        lead = lead_by_phone(body.phone)
        if lead.opted_out or "voice_do_not_call" in lead.followups_sent:
            raise HTTPException(409, "Lead does not want calls")
        if lead.consult_status != "no_show":
            raise HTTPException(409, "Only leads who missed their consultation get a voice call")
        if "voice_call" in lead.followups_sent:
            raise HTTPException(409, "Already called once")
        lead.followups_sent.append("voice_call")
        lead.updated_at = utcnow()
        deps.repo.update_lead(lead)
        return voice.no_show_script(lead, settings.booking_url)

    @app.post("/voice/call-result", dependencies=key)
    def voice_result(body: VoiceResultIn) -> dict[str, Any]:
        lead = lead_by_phone(body.phone)
        result = voice.read_result(body.model_dump(exclude={"phone"}))
        steps = voice.next_steps(result)
        if result["do_not_call"]:
            lead.followups_sent.append("voice_do_not_call")
        if "mark_lost" in steps:
            lead.stage = "lost"
        lead.updated_at = utcnow()
        deps.repo.update_lead(lead)
        actions = [action("crm_update", lead)]
        if "doctor_queue" in steps:
            actions.append(action("doctor_queue", lead, reason="voice_call", severe=result["severe"]))
        return {"result": result, "next_steps": steps, "booking_url": settings.booking_url,
                "actions": actions, "crm": lead.crm_summary()}

    @app.get("/followups/due", dependencies=key)
    def followups() -> dict[str, Any]:
        items = schedules.followups_due(deps.repo)
        return {"count": len(items), "items": items}

    @app.get("/refills/due", dependencies=key)
    def refills() -> dict[str, Any]:
        items = schedules.refills_due(deps.repo)
        return {"count": len(items), "items": items}

    @app.get("/metrics", dependencies=key)
    def all_metrics() -> dict[str, Any]:
        return schedules.metrics(deps.repo, usd_inr=settings.usd_inr)

    @app.post("/leads/{phone}/release", dependencies=key)
    def release(phone: str) -> dict[str, Any]:
        lead = lead_by_phone(phone)
        lead.paused, lead.updated_at = False, utcnow()
        deps.repo.update_lead(lead)
        return {"released": True, "crm": lead.crm_summary()}

    @app.post("/leads/{phone}/delete", dependencies=key)
    def delete(phone: str) -> dict[str, Any]:
        lead = lead_by_phone(phone)
        deps.repo.delete_lead(lead.id)
        return {"deleted": True, "actions": [action("crm_delete", lead)]}

    @app.exception_handler(ValueError)
    def value_error(_: Request, exc: ValueError):  # pragma: no cover - safety net
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail": str(exc)}, status_code=422)

    return app


app = create_app()  # uvicorn app.main:app
