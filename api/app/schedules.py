"""Time-based jobs that n8n polls: follow-ups, refills, metrics.

The due-lists mark items as sent when they are returned, so n8n can poll every 15 minutes
without sending duplicates. Demo leads, opted-out leads and paused leads never get reminders.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from .models import QUALIFIED_STAGES, STAGES, Lead, utcnow
from .repo import Repo

# Unfinished hair test: (step name, wait after last message, item type, template, also email)
TEST_STEPS = [
    ("test_1h", timedelta(hours=1), "followup", "test_reminder_1h", False),
    ("test_24h", timedelta(hours=24), "followup", "test_reminder_24h", True),
    ("test_3d", timedelta(days=3), "mark_cold", None, False),
]
NO_SHOW_GRACE = timedelta(minutes=30)
PAYMENT_STEPS = [("pay_24h", timedelta(hours=24)), ("pay_72h", timedelta(hours=72))]
# Days after payment. Kits are a 30-day supply, so the refill reminder goes 5 days early.
CHECKINS = [("day7_checkin", 7), ("refill_reminder", 25), ("day30_checkin", 30), ("day90_checkin", 90)]


def _reachable(lead: Lead) -> bool:
    return bool(lead.phone) and not lead.is_demo and not lead.opted_out and not lead.paused


def _item(lead: Lead, kind: str, template: str | None, **extra: Any) -> dict[str, Any]:
    return {"type": kind, "template": template, **lead.crm_summary(), **extra}


def followups_due(repo: Repo, now: datetime | None = None) -> list[dict[str, Any]]:
    now = now or utcnow()
    due: list[dict[str, Any]] = []
    for lead in repo.list_leads(demo=False):
        if not _reachable(lead):
            continue
        items = _test_reminders(lead, now) + _no_show(lead, now) + _payment_reminders(lead, now)
        if items:
            due.extend(items)
            lead.updated_at = now
            repo.update_lead(lead)
    return due


def _test_reminders(lead: Lead, now: datetime) -> list[dict[str, Any]]:
    if lead.stage not in ("new", "engaged"):
        return []
    since = lead.last_inbound_at or lead.created_at
    for step, wait, kind, template, email in TEST_STEPS:
        if step in lead.followups_sent:
            continue
        if now - since < wait:
            return []
        lead.followups_sent.append(step)
        if kind == "mark_cold":
            lead.stage = "cold"
            return [_item(lead, "mark_cold", None)]
        return [_item(lead, kind, template, send_email=email and bool(lead.email))]
    return []


def _no_show(lead: Lead, now: datetime) -> list[dict[str, Any]]:
    if lead.consult_status == "booked" and lead.consult_at and now - lead.consult_at > NO_SHOW_GRACE:
        lead.consult_status = "no_show"
        return [_item(lead, "no_show", "consult_missed")]
    return []


def _payment_reminders(lead: Lead, now: datetime) -> list[dict[str, Any]]:
    if lead.stage != "payment_pending" or not lead.payment_link_sent_at:
        return []
    for step, wait in PAYMENT_STEPS:
        if step not in lead.followups_sent and now - lead.payment_link_sent_at >= wait:
            lead.followups_sent.append(step)
            return [_item(lead, "payment_reminder", "payment_reminder", kit=lead.kit, amount_inr=lead.amount_inr)]
    return []


def refills_due(repo: Repo, now: datetime | None = None) -> list[dict[str, Any]]:
    now = now or utcnow()
    due: list[dict[str, Any]] = []
    for lead in repo.list_leads(demo=False):
        if not _reachable(lead) or not lead.paid_at:
            continue
        days = (now - lead.paid_at).days
        new = [(name, d) for name, d in CHECKINS if days >= d and name not in lead.checkins_sent]
        if not new:
            continue
        name, _ = new[-1]  # send only the latest one if several are overdue
        lead.checkins_sent.extend(n for n, _ in new)
        due.append(_item(lead, name, name, kit=lead.kit, days_since_order=days))
        repo.update_lead(lead)
    return due


def metrics(repo: Repo, demo_only: bool = False, usd_inr: float = 85.0) -> dict[str, Any]:
    leads = repo.list_leads(demo=True if demo_only else None)
    ids = {l.id for l in leads}
    calls = [c for c in repo.list_llm_calls() if not demo_only or c.lead_id in ids]
    orders = [o for o in repo.list_orders() if not demo_only or o.lead_id in ids]
    by_stage = {s: 0 for s in STAGES}
    for lead in leads:
        by_stage[lead.stage] = by_stage.get(lead.stage, 0) + 1
    qualified = sum(1 for l in leads if l.stage in QUALIFIED_STAGES)
    cost_usd = sum(c.cost_usd for c in calls)
    cost_inr = cost_usd * usd_inr
    handoffs = _handoff_count(repo, leads)
    return {
        "leads": len(leads),
        "by_stage": by_stage,
        "hot": sum(1 for l in leads if l.temperature == "hot"),
        "warm": sum(1 for l in leads if l.temperature == "warm"),
        "cold": sum(1 for l in leads if l.temperature == "cold"),
        "qualified": qualified,
        "handoffs": handoffs,
        "orders": len(orders),
        "revenue_inr": sum(o.amount_inr for o in orders),
        "llm_calls": len(calls),
        "llm_errors": sum(1 for c in calls if not c.ok),
        "tokens_in": sum(c.tokens_in for c in calls),
        "tokens_out": sum(c.tokens_out for c in calls),
        "cost_usd": round(cost_usd, 6),
        "cost_inr": round(cost_inr, 4),
        "cost_per_qualified_lead_inr": round(cost_inr / qualified, 4) if qualified else None,
    }


def _handoff_count(repo: Repo, leads: list[Lead]) -> int:
    """Leads whose conversation had a hand-off (demo leads are never paused, so we count flags)."""
    return sum(1 for l in leads if any("handoff" in m.flags for m in repo.get_messages(l.id)))
