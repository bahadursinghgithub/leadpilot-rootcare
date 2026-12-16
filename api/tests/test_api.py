from app.models import Lead


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["provider"] == "mock" and body["kb_chunks"] > 20
    assert "not affiliated with Waidon" in body["disclaimer"]


def test_private_routes_need_api_key(client):
    assert client.get("/metrics").status_code == 401
    assert client.get("/metrics", headers={"X-API-Key": "wrong"}).status_code == 401


def test_create_lead_dedupes_by_phone(client, auth):
    body = {"phone": "98765 00001", "name": "Ravi", "email": "Ravi@Example.com"}
    first = client.post("/leads", json=body, headers=auth).json()
    second = client.post("/leads", json=body, headers=auth).json()
    assert first["is_new"] and not second["is_new"] and first["template"] == "hair_test_consent"
    assert first["crm"]["phone"] == "+919876500001" and first["crm"]["email"] == "ravi@example.com"


def test_create_lead_with_form_consent_stores_answers(client, auth, deps):
    body = {"phone": "9876500002", "consent": True, "answers": {"area": "crown", "since": "2 years"}}
    res = client.post("/leads", json=body, headers=auth).json()
    lead = deps.repo.find_lead(phone="+919876500002")
    assert res["template"] == "hair_test_welcome" and lead.facts["area"] == "crown"
    assert "facts" not in res["crm"]


def test_invalid_phone_rejected(client, auth):
    assert client.post("/leads", json={"phone": "123"}, headers=auth).status_code == 422


def test_agent_reply_asks_consent_for_unknown_number(client, auth):
    res = client.post("/agent/reply", json={"phone": "9876500003", "text": "hi"}, headers=auth).json()
    assert "consent_needed" in res["flags"]


def test_web_chat_flow_and_demo_dashboard(client):
    res = client.post("/chat/web", json={"session_id": "abc12345", "text": "crown since 2 years"}).json()
    assert res["lead"]["facts"]["area"] == "crown" and res["lead"]["is_demo"]
    leads = client.get("/demo/leads").json()
    assert leads[0]["id"] == res["lead_id"] and leads[0]["name"] == "Visitor"
    convo = client.get(f"/demo/conversation/{res['lead_id']}").json()
    assert [m["role"] for m in convo["messages"]] == ["user", "assistant"]
    assert client.get("/demo/metrics").json()["leads"] == 1


def test_web_chat_rate_limit(client):
    for _ in range(5):
        assert client.post("/chat/web", json={"session_id": "limit-001", "text": "hi"}).status_code == 200
    assert client.post("/chat/web", json={"session_id": "limit-001", "text": "hi"}).status_code == 429


def test_web_chat_validates_input(client):
    assert client.post("/chat/web", json={"session_id": "short", "text": "hi"}).status_code == 422
    assert client.post("/chat/web", json={"session_id": "abcdefgh", "text": "x" * 501}).status_code == 422


def test_demo_endpoints_hide_real_leads(client, deps, wa_lead):
    assert client.get("/demo/leads").json() == []
    assert client.get(f"/demo/conversation/{wa_lead.id}").status_code == 404


def test_booking_to_payment_flow(client, auth, deps, wa_lead):
    phone = wa_lead.phone
    assert client.post("/events/booked", json={"phone": phone, "start_time": "2026-12-20T10:00:00+05:30"},
                       headers=auth).json()["crm"]["stage"] == "consult_booked"
    client.post("/events/consult-done", json={"phone": phone}, headers=auth)
    r = client.post("/events/payment-link-sent", json={"phone": phone, "kit": "Hair Basics", "amount_inr": 999},
                    headers=auth)
    assert r.json()["crm"]["stage"] == "payment_pending"
    paid = {"phone": phone, "kit": "Hair Basics", "amount_inr": 999, "payment_id": "pay_1"}
    assert client.post("/events/paid", json=paid, headers=auth).json()["duplicate"] is False
    assert client.post("/events/paid", json=paid, headers=auth).json()["duplicate"] is True
    m = client.get("/metrics", headers=auth).json()
    assert m["orders"] == 1 and m["revenue_inr"] == 999 and m["by_stage"]["won"] == 1


def test_booked_by_email(client, auth, deps):
    deps.repo.create_lead(Lead(phone="+919000000001", email="a@b.co"))
    r = client.post("/events/booked", json={"email": "A@B.co", "start_time": "2026-12-20T10:00:00Z"}, headers=auth)
    assert r.status_code == 200


def test_release_and_delete(client, auth, deps, wa_lead):
    wa_lead.paused = True
    deps.repo.update_lead(wa_lead)
    assert client.post(f"/leads/{wa_lead.phone}/release", headers=auth).json()["released"]
    assert deps.repo.get_lead(wa_lead.id).paused is False
    res = client.post(f"/leads/{wa_lead.phone}/delete", headers=auth).json()
    assert res["actions"][0]["type"] == "crm_delete" and deps.repo.get_lead(wa_lead.id) is None


def test_due_endpoints(client, auth):
    assert client.get("/followups/due", headers=auth).json() == {"count": 0, "items": []}
    assert client.get("/refills/due", headers=auth).json() == {"count": 0, "items": []}


def test_cors_allows_localhost_3000(client):
    r = client.options("/chat/web", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:3000"
