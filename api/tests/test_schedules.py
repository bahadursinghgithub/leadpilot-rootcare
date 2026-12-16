from datetime import timedelta

from app.models import Lead, LLMCall, utcnow
from app.schedules import followups_due, metrics, refills_due


def make(deps, **kw):
    return deps.repo.create_lead(Lead(phone=kw.pop("phone", "+912222222222"), consent="yes", **kw))


def test_unfinished_test_reminders_then_cold(deps):
    t0 = utcnow()
    lead = make(deps, stage="engaged", last_inbound_at=t0)
    assert followups_due(deps.repo, t0 + timedelta(minutes=30)) == []
    assert followups_due(deps.repo, t0 + timedelta(hours=2))[0]["template"] == "test_reminder_1h"
    assert followups_due(deps.repo, t0 + timedelta(hours=3)) == []  # no duplicates
    assert followups_due(deps.repo, t0 + timedelta(hours=25))[0]["template"] == "test_reminder_24h"
    assert followups_due(deps.repo, t0 + timedelta(days=4))[0]["type"] == "mark_cold"
    assert deps.repo.get_lead(lead.id).stage == "cold"


def test_no_show_after_consult_time(deps):
    start = utcnow()
    make(deps, stage="consult_booked", consult_at=start, consult_status="booked")
    items = followups_due(deps.repo, start + timedelta(hours=1))
    assert [i["type"] for i in items] == ["no_show"] and items[0]["template"] == "consult_missed"


def test_payment_reminders_twice(deps):
    t0 = utcnow()
    make(deps, stage="payment_pending", payment_link_sent_at=t0, kit="Hair Basics", amount_inr=999)
    assert followups_due(deps.repo, t0 + timedelta(hours=25))[0]["type"] == "payment_reminder"
    assert followups_due(deps.repo, t0 + timedelta(hours=73))[0]["type"] == "payment_reminder"
    assert followups_due(deps.repo, t0 + timedelta(days=10)) == []


def test_demo_and_opted_out_leads_get_no_reminders(deps):
    t0 = utcnow()
    make(deps, phone="+913333333333", stage="engaged", last_inbound_at=t0, is_demo=True)
    make(deps, phone="+914444444444", stage="engaged", last_inbound_at=t0, opted_out=True)
    assert followups_due(deps.repo, t0 + timedelta(days=1)) == []


def test_refill_schedule(deps):
    paid = utcnow()
    make(deps, stage="won", paid_at=paid, kit="Hair Basics")
    assert refills_due(deps.repo, paid + timedelta(days=3)) == []
    assert refills_due(deps.repo, paid + timedelta(days=8))[0]["type"] == "day7_checkin"
    assert refills_due(deps.repo, paid + timedelta(days=26))[0]["type"] == "refill_reminder"
    assert refills_due(deps.repo, paid + timedelta(days=31))[0]["type"] == "day30_checkin"
    assert refills_due(deps.repo, paid + timedelta(days=91))[0]["type"] == "day90_checkin"
    assert refills_due(deps.repo, paid + timedelta(days=95)) == []


def test_metrics_cost_per_qualified_lead(deps):
    lead = make(deps, stage="qualified", temperature="hot")
    make(deps, phone="+915555555555", stage="engaged")
    deps.repo.log_llm_call(LLMCall(lead_id=lead.id, provider="claude", model="m", tokens_in=1, tokens_out=1,
                                   cost_usd=0.01))
    m = metrics(deps.repo, usd_inr=100)
    assert m["leads"] == 2 and m["qualified"] == 1 and m["hot"] == 1
    assert m["cost_per_qualified_lead_inr"] == 1.0 and m["by_stage"]["engaged"] == 1
