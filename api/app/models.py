"""Plain data objects shared by the agent, repos and routes."""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

# Journey order, used for funnels and dashboards.
STAGES = [
    "new",
    "engaged",
    "qualified",
    "consult_booked",
    "consult_done",
    "payment_pending",
    "won",
    "cold",
    "lost",
]
QUALIFIED_STAGES = {"qualified", "consult_booked", "consult_done", "payment_pending", "won"}

# Health facts. These stay in our database only.
FACT_KEYS = ["area", "duration", "duration_months", "family_history", "tried", "budget_inr", "ready_to_buy"]
INTAKE_KEYS = ["area", "duration", "family_history", "tried", "budget_inr"]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


@dataclass
class Lead:
    id: str = field(default_factory=new_id)
    channel: str = "whatsapp"  # whatsapp | web
    phone: str | None = None
    email: str | None = None
    name: str | None = None
    session_id: str | None = None
    source: str = "unknown"
    is_demo: bool = False
    consent: str = "pending"  # pending | yes | no
    opted_out: bool = False
    paused: bool = False
    stage: str = "new"
    score: int = 0
    temperature: str = "cold"
    wants_consult: bool = False
    facts: dict[str, Any] = field(default_factory=dict)
    booking_link_sent: bool = False
    hot_alert_sent: bool = False
    followups_sent: list[str] = field(default_factory=list)
    checkins_sent: list[str] = field(default_factory=list)
    consult_at: datetime | None = None
    consult_status: str | None = None  # booked | done | no_show
    payment_link_sent_at: datetime | None = None
    paid_at: datetime | None = None
    kit: str | None = None
    amount_inr: int | None = None
    last_inbound_at: datetime | None = None
    created_at: datetime = field(default_factory=utcnow)
    updated_at: datetime = field(default_factory=utcnow)

    @property
    def intake_progress(self) -> int:
        """How many of the 5 intake answers we have (0-5)."""
        return sum(1 for k in INTAKE_KEYS if self.facts.get(k) not in (None, ""))

    def crm_summary(self) -> dict[str, Any]:
        """The ONLY lead data allowed outside our database (HubSpot, Slack, Sheets, Notion)."""
        return {
            "lead_id": self.id,
            "name": self.name,
            "phone": self.phone,
            "email": self.email,
            "source": self.source,
            "stage": self.stage,
            "score": self.score,
            "temperature": self.temperature,
            "intake_progress": f"{self.intake_progress}/5",
        }

    def public_view(self) -> dict[str, Any]:
        """Lead data for the agent response and the demo website."""
        return {
            **self.crm_summary(),
            "facts": {k: self.facts.get(k) for k in FACT_KEYS},
            "wants_consult": self.wants_consult,
            "paused": self.paused,
            "consent": self.consent,
            "is_demo": self.is_demo,
            "channel": self.channel,
        }

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Message:
    lead_id: str
    role: str  # user | assistant | human
    text: str
    flags: list[str] = field(default_factory=list)
    id: str = field(default_factory=new_id)
    created_at: datetime = field(default_factory=utcnow)


@dataclass
class Order:
    lead_id: str
    kit: str
    amount_inr: int
    payment_id: str | None = None
    id: str = field(default_factory=new_id)
    paid_at: datetime = field(default_factory=utcnow)


@dataclass
class LLMCall:
    lead_id: str | None
    provider: str
    model: str
    tokens_in: int
    tokens_out: int
    cost_usd: float
    ok: bool = True
    id: str = field(default_factory=new_id)
    created_at: datetime = field(default_factory=utcnow)


@dataclass
class Chunk:
    source: str
    text: str
    embedding: list[float]
    id: str = field(default_factory=new_id)
