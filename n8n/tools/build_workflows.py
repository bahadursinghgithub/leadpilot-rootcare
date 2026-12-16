"""Generate the importable n8n workflow JSON files in n8n/workflows/.

    python3 n8n/tools/build_workflows.py

Rules baked in:
  * API base URL comes from the n8n env var API_URL; the API key is an n8n credential
    ("LeadPilot API key", type Header Auth, header X-API-Key). Nothing is hard-coded.
  * No credentials are stored in the files: nodes only reference credentials by name.
  * Business logic stays in the API. n8n only moves data between tools.
  * HubSpot, Slack, Sheets and Notion only get the API's `crm` summary (no health facts).
  * Every HTTP node retries once on failure.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

OUT = Path(__file__).resolve().parent.parent / "workflows"
TZ = "Asia/Kolkata"


_COUNTER = [0]


def _id() -> str:
    """Stable node ids, so re-running the builder gives the same files."""
    _COUNTER[0] += 1
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"leadpilot-node-{_COUNTER[0]}"))


class WF:
    def __init__(self, name: str, tags: list[str]):
        self.name, self.tags = name, tags
        self.nodes: list[dict[str, Any]] = []
        self.connections: dict[str, Any] = {}
        self.notes: list[dict[str, Any]] = []

    def add(self, name: str, type_: str, version: float, params: dict[str, Any], pos: tuple[int, int],
            creds: dict[str, str] | None = None, **extra: Any) -> str:
        node: dict[str, Any] = {"parameters": params, "id": _id(), "name": name, "type": type_,
                                "typeVersion": version, "position": list(pos)}
        if creds:
            node["credentials"] = {k: {"id": "", "name": v} for k, v in creds.items()}
        node.update(extra)
        self.nodes.append(node)
        return name

    def link(self, src: str, dst: str, out: int = 0) -> None:
        outs = self.connections.setdefault(src, {"main": []})["main"]
        while len(outs) <= out:
            outs.append([])
        outs[out].append({"node": dst, "type": "main", "index": 0})

    def chain(self, *names: str) -> None:
        for a, b in zip(names, names[1:]):
            self.link(a, b)

    def sticky(self, text: str, pos: tuple[int, int], width: int = 420, height: int = 220) -> None:
        self.add(f"Note {len(self.nodes)}", "n8n-nodes-base.stickyNote", 1,
                 {"content": text, "width": width, "height": height}, pos)

    def dump(self, filename: str) -> None:
        data = {
            "name": self.name,
            "nodes": self.nodes,
            "connections": self.connections,
            "active": False,
            "settings": {"executionOrder": "v1", "timezone": TZ, "saveManualExecutions": True,
                         "callerPolicy": "workflowsFromSameOwner"},
            "pinData": {},
            "tags": [],
            "meta": {"templateCredsSetupCompleted": False},
        }
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / filename).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ node helpers

API_CRED = {"httpHeaderAuth": "LeadPilot API key"}
RETRY = {"retryOnFail": True, "maxTries": 2, "waitBetweenTries": 3000}


def api(wf: WF, name: str, method: str, path: str, pos, body: str | None = None) -> str:
    """HTTP call to the LeadPilot API. `path` is an n8n expression fragment, `body` a JS object expression."""
    params: dict[str, Any] = {
        "method": method,
        "url": "={{ $env.API_URL }}" + path,
        "authentication": "genericCredentialType",
        "genericAuthType": "httpHeaderAuth",
        "options": {"timeout": 30000},
    }
    if body:
        params.update({"sendBody": True, "specifyBody": "json", "jsonBody": "={{ JSON.stringify(" + body + ") }}"})
    return wf.add(name, "n8n-nodes-base.httpRequest", 4.2, params, pos, API_CRED, **RETRY)


def code(wf: WF, name: str, js: str, pos, mode: str = "runOnceForEachItem") -> str:
    return wf.add(name, "n8n-nodes-base.code", 2, {"mode": mode, "jsCode": js.strip()}, pos)


def webhook(wf: WF, name: str, path: str, pos, method: str = "POST", respond: str = "onReceived",
            raw_body: bool = False) -> str:
    options = {"rawBody": True} if raw_body else {}
    return wf.add(name, "n8n-nodes-base.webhook", 2, {"httpMethod": method, "path": path, "responseMode": respond,
                                                      "options": options}, pos, webhookId=str(uuid.uuid5(uuid.NAMESPACE_URL, path)))


def cond(left: str, op_type: str, operation: str, right: Any = "", single: bool = False) -> dict[str, Any]:
    op: dict[str, Any] = {"type": op_type, "operation": operation}
    if single:
        op["singleValue"] = True
    return {"id": _id(), "leftValue": left, "rightValue": right, "operator": op}


def conditions(*items: dict[str, Any]) -> dict[str, Any]:
    return {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
            "conditions": list(items), "combinator": "and"}


def if_node(wf: WF, name: str, c: dict[str, Any], pos) -> str:
    return wf.add(name, "n8n-nodes-base.if", 2.2, {"conditions": conditions(c), "options": {}}, pos)


def switch(wf: WF, name: str, field: str, values: list[str], pos) -> str:
    rules = [{"conditions": conditions(cond(field, "string", "equals", v)), "renameOutput": True, "outputKey": v}
             for v in values]
    return wf.add(name, "n8n-nodes-base.switch", 3.2, {"rules": {"values": rules}, "options": {}}, pos)


def split_out(wf: WF, name: str, field: str, pos) -> str:
    return wf.add(name, "n8n-nodes-base.splitOut", 1, {"fieldToSplitOut": field, "options": {}}, pos)


def wa_text(wf: WF, name: str, to: str, text: str, pos) -> str:
    return wf.add(name, "n8n-nodes-base.whatsApp", 1, {
        "operation": "send", "phoneNumberId": "={{ $env.WHATSAPP_PHONE_NUMBER_ID }}",
        "recipientPhoneNumber": to, "textBody": text, "additionalFields": {},
    }, pos, {"whatsAppApi": "WhatsApp account"}, **RETRY)


def wa_template(wf: WF, name: str, to: str, template: str, params: list[str], pos) -> str:
    """Send an approved WhatsApp template. `template` is 'name|language' or an expression giving the name."""
    components = {"component": [{"type": "body", "bodyParameters": {"parameter": [
        {"type": "text", "text": p} for p in params]}}]} if params else {}
    return wf.add(name, "n8n-nodes-base.whatsApp", 1, {
        "operation": "sendTemplate", "phoneNumberId": "={{ $env.WHATSAPP_PHONE_NUMBER_ID }}",
        "recipientPhoneNumber": to, "template": template, "components": components,
    }, pos, {"whatsAppApi": "WhatsApp account"}, **RETRY)


def slack(wf: WF, name: str, channel: str, text: str, pos) -> str:
    return wf.add(name, "n8n-nodes-base.slack", 2.2, {
        "select": "channel", "channelId": {"__rl": True, "value": channel, "mode": "name"},
        "text": text, "otherOptions": {"includeLinkToWorkflow": False},
    }, pos, {"slackApi": "Slack account"}, **RETRY)


def sheets_append(wf: WF, name: str, sheet: str, columns: dict[str, str], pos) -> str:
    schema = [{"id": k, "displayName": k, "required": False, "defaultMatch": False, "display": True,
               "type": "string", "canBeUsedToMatch": True} for k in columns]
    return wf.add(name, "n8n-nodes-base.googleSheets", 4.5, {
        "operation": "append",
        "documentId": {"__rl": True, "value": "={{ $env.GOOGLE_SHEET_ID }}", "mode": "id"},
        "sheetName": {"__rl": True, "value": sheet, "mode": "name"},
        "columns": {"mappingMode": "defineBelow", "value": columns, "matchingColumns": [], "schema": schema},
        "options": {},
    }, pos, {"googleSheetsOAuth2Api": "Google Sheets account"}, **RETRY)


def gmail(wf: WF, name: str, to: str, subject: str, message: str, pos) -> str:
    return wf.add(name, "n8n-nodes-base.gmail", 2.1, {
        "sendTo": to, "subject": subject, "emailType": "text", "message": message,
        "options": {"appendAttribution": False},
    }, pos, {"gmailOAuth2": "Gmail account"}, **RETRY)


def hubspot(wf: WF, name: str, op: str, pos, crm: str = "={{ $json.crm }}") -> str:
    """Call the 08 HubSpot helper workflow with {op, crm}."""
    return wf.add(name, "n8n-nodes-base.executeWorkflow", 1.2, {
        "source": "database",
        "workflowId": {"__rl": True, "value": "REPLACE_WITH_08_HUBSPOT_SYNC_ID", "mode": "id",
                       "cachedResultName": "LeadPilot 08 · HubSpot sync (helper)"},
        "workflowInputs": {"mappingMode": "defineBelow", "value": {"op": op, "crm": crm},
                           "matchingColumns": [], "schema": [
                               {"id": "op", "displayName": "op", "type": "string", "display": True, "required": False,
                                "defaultMatch": False, "canBeUsedToMatch": True},
                               {"id": "crm", "displayName": "crm", "type": "object", "display": True, "required": False,
                                "defaultMatch": False, "canBeUsedToMatch": True}]},
        "options": {"waitForSubWorkflow": False},
    }, pos)


def schedule_cron(wf: WF, name: str, cron: str, pos) -> str:
    return wf.add(name, "n8n-nodes-base.scheduleTrigger", 1.2,
                  {"rule": {"interval": [{"field": "cronExpression", "expression": cron}]}}, pos)


PHONE = "={{ $json.crm.phone }}"


# ------------------------------------------------------------------ 01 lead intake

def wf01() -> None:
    wf = WF("LeadPilot 01 · Lead intake", ["leadpilot"])
    wf.sticky("## 01 · Lead intake\nHair-test form (webhook) or Meta lead ads → clean → **POST /leads** → if new: "
              "HubSpot contact + deal, Google Sheet row (name, source, stage only), WhatsApp consent/welcome "
              "template.\n\nFacebook trigger is disabled until your Meta app is approved.", (-60, -260), 520, 200)
    webhook(wf, "Hair-test form", "hair-test", (0, 0))
    wf.add("Facebook lead ads", "n8n-nodes-base.facebookLeadAdsTrigger", 1, {
        "page": {"__rl": True, "value": "", "mode": "list"}, "form": {"__rl": True, "value": "", "mode": "list"},
        "options": {}}, (0, 200), {"facebookLeadAdsOAuth2Api": "Facebook lead ads account"}, disabled=True,
        webhookId=str(uuid.uuid5(uuid.NAMESPACE_URL, "fb-lead-ads")))
    code(wf, "Clean form data", r"""
// Accepts the hair-test webhook body or a Meta lead ads lead. Only cleans and maps fields.
const src = $json.body ?? $json;
const fb = src.field_data ? Object.fromEntries(src.field_data.map(f => [f.name, (f.values || [])[0]])) : null;
const raw = fb ?? src;
const digits = String(raw.phone ?? raw.phone_number ?? '').replace(/\D/g, '');
const email = String(raw.email ?? '').trim().toLowerCase();
return {
  json: {
    phone: digits,
    name: String(raw.name ?? raw.full_name ?? '').trim().slice(0, 80) || null,
    email: /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email) ? email : null,
    source: fb ? 'meta_lead_ads' : String(raw.source ?? 'hair_test').slice(0, 40),
    consent: raw.consent === true || raw.consent === 'true' || raw.consent === 'yes',
    answers: (raw.answers && typeof raw.answers === 'object') ? raw.answers : {},
  },
};
""", (240, 100))
    api(wf, "POST /leads", "POST", "/leads", (480, 100),
        "{ phone: $json.phone, name: $json.name, email: $json.email, source: $json.source, consent: $json.consent, answers: $json.answers }")
    if_node(wf, "Is new lead?", cond("={{ $json.is_new }}", "boolean", "true", single=True), (720, 100))
    hubspot(wf, "HubSpot: contact + deal", "upsert", (960, -40))
    sheets_append(wf, "Sheet: add lead", "Leads", {
        "name": "={{ $('POST /leads').item.json.crm.name || 'Unknown' }}",
        "source": "={{ $('POST /leads').item.json.crm.source }}",
        "stage": "={{ $('POST /leads').item.json.crm.stage }}",
        "created": "={{ $now.setZone('Asia/Kolkata').toFormat('yyyy-LL-dd HH:mm') }}",
    }, (960, 100))
    wa_template(wf, "WhatsApp: welcome", "={{ $('POST /leads').item.json.crm.phone }}",
                "={{ $('POST /leads').item.json.template }}|en",
                ["={{ $('POST /leads').item.json.crm.name || 'there' }}"], (960, 240))
    wf.link("Hair-test form", "Clean form data")
    wf.link("Facebook lead ads", "Clean form data")
    wf.chain("Clean form data", "POST /leads", "Is new lead?")
    for n in ("HubSpot: contact + deal", "Sheet: add lead", "WhatsApp: welcome"):
        wf.link("Is new lead?", n)
    wf.dump("01-lead-intake.json")


# ------------------------------------------------------------------ 02 conversation

def wf02() -> None:
    wf = WF("LeadPilot 02 · Conversation", ["leadpilot"])
    wf.sticky("## 02 · Conversation\nWhatsApp message → **POST /agent/reply** → send the reply → run each action:\n"
              "crm_update / crm_delete → HubSpot helper · hot_lead → #hot-leads · handoff & forward_to_human → "
              "#handoff (with Release link) · doctor_queue → #doctor-queue.\n\nSecond trigger: the Release link "
              "(GET /webhook/release-lead) gives the chat back to the bot.", (-60, -300), 560, 230)
    wf.add("WhatsApp trigger", "n8n-nodes-base.whatsAppTrigger", 1, {"updates": ["messages"]}, (0, 0),
           {"whatsAppTriggerApi": "WhatsApp OAuth account"},
           webhookId=str(uuid.uuid5(uuid.NAMESPACE_URL, "whatsapp-trigger")))
    code(wf, "Text messages only", r"""
// Keep incoming customer messages; ignore delivery/read status updates.
const value = $json.value ?? $json;
const out = [];
for (const m of value.messages ?? []) {
  const contact = (value.contacts ?? []).find(c => c.wa_id === m.from);
  const text = m.type === 'text' ? m.text.body
    : m.type === 'button' ? m.button.text
    : m.type === 'interactive' ? (m.interactive.button_reply?.title ?? m.interactive.list_reply?.title ?? '')
    : '';
  out.push({ json: {
    phone: m.from,
    name: contact?.profile?.name ?? null,
    // Photos, voice notes etc. are not processed (scalp photos go through the private upload flow only).
    text: text || '[non-text message]',
  }});
}
return out;
""", (220, 0), mode="runOnceForAllItems")
    api(wf, "POST /agent/reply", "POST", "/agent/reply", (440, 0),
        "{ phone: $json.phone, text: $json.text.slice(0, 2000), name: $json.name }")
    if_node(wf, "Has reply?", cond("={{ $json.reply }}", "string", "notEmpty", single=True), (660, -120))
    wa_text(wf, "WhatsApp: send reply", "={{ $('Text messages only').item.json.phone }}", "={{ $json.reply }}",
            (880, -140))
    split_out(wf, "One item per action", "actions", (660, 100))
    switch(wf, "Action type", "={{ $json.type }}",
           ["crm_update", "hot_lead", "handoff", "doctor_queue", "forward_to_human", "crm_delete"], (880, 100))
    hubspot(wf, "HubSpot: update", "upsert", (1140, -140), crm="={{ $json.data }}")
    release = ("<{{ $env.N8N_PUBLIC_URL }}/webhook/release-lead?phone={{ encodeURIComponent($json.data.phone) }}"
               "&token={{ $env.RELEASE_TOKEN }}|Release to bot>")
    slack(wf, "Slack #hot-leads", "hot-leads",
          "=:fire: Hot lead: *{{ $json.data.name || 'Unknown' }}* ({{ $json.data.phone }}) · score {{ $json.data.score }} · "
          "stage {{ $json.data.stage }} · intake {{ $json.data.intake_progress }}", (1140, 20))
    slack(wf, "Slack #handoff", "handoff",
          "=:raising_hand: Hand-off ({{ $json.data.reason }}) · *{{ $json.data.name || 'Unknown' }}* {{ $json.data.phone }}\n"
          "> {{ $json.data.message }}\nReply on WhatsApp Business, then " + release, (1140, 180))
    slack(wf, "Slack #doctor-queue", "doctor-queue",
          "=:stethoscope: Doctor review needed · *{{ $json.data.name || 'Unknown' }}* {{ $json.data.phone }}\n"
          "> {{ $json.data.message }}", (1140, 340))
    slack(wf, "Slack #handoff (forward)", "handoff",
          "=:speech_balloon: New message from paused chat *{{ $json.data.name || 'Unknown' }}* {{ $json.data.phone }}\n"
          "> {{ $json.data.message }}\n" + release, (1140, 500))
    hubspot(wf, "HubSpot: delete contact", "delete", (1140, 660), crm="={{ $json.data }}")
    wf.chain("WhatsApp trigger", "Text messages only", "POST /agent/reply")
    wf.link("POST /agent/reply", "Has reply?")
    wf.link("POST /agent/reply", "One item per action")
    wf.link("Has reply?", "WhatsApp: send reply")
    wf.link("One item per action", "Action type")
    for i, n in enumerate(["HubSpot: update", "Slack #hot-leads", "Slack #handoff", "Slack #doctor-queue",
                           "Slack #handoff (forward)", "HubSpot: delete contact"]):
        wf.link("Action type", n, i)

    # Release link (from Slack).
    webhook(wf, "Release link", "release-lead", (0, 860), method="GET", respond="responseNode")
    code(wf, "Check token", r"""
// The link is only valid with the shared RELEASE_TOKEN (set in n8n's environment).
const q = $json.query ?? {};
if (!q.token || q.token !== $env.RELEASE_TOKEN) throw new Error('Invalid release token');
return { json: { phone: String(q.phone ?? '').replace(/[^\d+]/g, '') } };
""", (220, 860))
    api(wf, "POST /leads/{phone}/release", "POST", "/leads/{{ encodeURIComponent($json.phone) }}/release", (440, 860))
    wf.add("Say released", "n8n-nodes-base.respondToWebhook", 1.1, {
        "respondWith": "text", "responseBody": "Done: the assistant is answering this customer again. You can close this tab.",
        "options": {}}, (660, 860))
    wf.chain("Release link", "Check token", "POST /leads/{phone}/release", "Say released")
    wf.dump("02-conversation.json")


# ------------------------------------------------------------------ 03 consult booking

def wf03() -> None:
    wf = WF("LeadPilot 03 · Consult booking", ["leadpilot"])
    wf.sticky("## 03 · Consult booking\nCalendly `invitee.created` → **POST /events/booked** → HubSpot stage "
              "*Consult booked* → WhatsApp + Gmail confirmation → wait until 1 hour before → WhatsApp reminder.",
              (-60, -240), 520, 170)
    webhook(wf, "Calendly invitee.created", "calendly", (0, 0))
    code(wf, "Read Calendly event", r"""
// Calendly webhook v2 payload. Only booking data is used here.
const p = ($json.body ?? $json).payload ?? {};
const qa = p.questions_and_answers ?? [];
const phoneAnswer = qa.find(q => /phone|whatsapp|mobile/i.test(q.question))?.answer;
return { json: {
  email: (p.email ?? '').toLowerCase() || null,
  phone: (p.text_reminder_number ?? phoneAnswer ?? '').replace(/[^\d+]/g, '') || null,
  name: p.name ?? null,
  start_time: p.scheduled_event?.start_time,
  join_url: p.scheduled_event?.location?.join_url ?? null,
}};
""", (220, 0))
    api(wf, "POST /events/booked", "POST", "/events/booked", (440, 0),
        "{ email: $json.email, phone: $json.phone, start_time: $json.start_time }")
    hubspot(wf, "HubSpot: Consult booked", "upsert", (680, -140))
    when = "={{ DateTime.fromISO($json.consult_at).setZone('Asia/Kolkata').toFormat('cccc d LLL, h:mm a') }}"
    wa_template(wf, "WhatsApp: confirmation", PHONE, "consult_confirmed|en",
                ["={{ $json.crm.name || 'there' }}", when], (680, 0))
    gmail(wf, "Gmail: confirmation", "={{ $('Read Calendly event').item.json.email }}",
          "Your free RootCare doctor consultation is booked",
          "=Hi {{ $json.crm.name || 'there' }},\n\nYour free 15-minute video consultation is booked for "
          "{{ DateTime.fromISO($json.consult_at).setZone('Asia/Kolkata').toFormat('cccc d LLL, h:mm a') }} (IST).\n\n"
          "What to keep ready:\n- A quiet place with good light\n- Your hair test answers\n"
          "- A list of anything you have already tried for your hair\n- Be ready to show your scalp on camera\n\n"
          "You'll get a WhatsApp reminder 1 hour before.\n\nRootCare care team\n"
          "(RootCare is a fictional brand used for a portfolio demo.)", (680, 140))
    wf.add("Wait until 1 hour before", "n8n-nodes-base.wait", 1.1, {
        "resume": "specificTime",
        "dateTime": "={{ DateTime.fromISO($('POST /events/booked').item.json.consult_at).minus({ hours: 1 }).toISO() }}",
    }, (920, 0), webhookId=str(uuid.uuid5(uuid.NAMESPACE_URL, "wait-consult")))
    wa_template(wf, "WhatsApp: 1-hour reminder", "={{ $('POST /events/booked').item.json.crm.phone }}",
                "consult_reminder|en", ["={{ $('POST /events/booked').item.json.crm.name || 'there' }}"], (1140, 0))
    wf.chain("Calendly invitee.created", "Read Calendly event", "POST /events/booked")
    for n in ("HubSpot: Consult booked", "WhatsApp: confirmation", "Gmail: confirmation"):
        wf.link("POST /events/booked", n)
    wf.chain("WhatsApp: confirmation", "Wait until 1 hour before", "WhatsApp: 1-hour reminder")
    wf.dump("03-consult-booking.json")


# ------------------------------------------------------------------ 04 follow-ups

def wf04() -> None:
    wf = WF("LeadPilot 04 · Follow-ups", ["leadpilot"])
    wf.sticky("## 04 · Follow-ups (every 15 min)\n**GET /followups/due** (the API marks items as sent, so no "
              "duplicates) → one item each → followup (WhatsApp template + optional Gmail) · no_show · "
              "payment_reminder · mark_cold (HubSpot Cold).", (-60, -240), 520, 170)
    wf.add("Every 15 minutes", "n8n-nodes-base.scheduleTrigger", 1.2,
           {"rule": {"interval": [{"field": "minutes", "minutesInterval": 15}]}}, (0, 0))
    api(wf, "GET /followups/due", "GET", "/followups/due", (220, 0))
    split_out(wf, "One item per follow-up", "items", (440, 0))
    switch(wf, "Follow-up type", "={{ $json.type }}", ["followup", "no_show", "payment_reminder", "mark_cold"], (660, 0))
    wa_template(wf, "WhatsApp: test reminder", "={{ $json.phone }}", "={{ $json.template }}|en",
                ["={{ $json.name || 'there' }}"], (900, -160))
    if_node(wf, "Also email?", cond("={{ $('One item per follow-up').item.json.send_email }}", "boolean", "true",
                                     single=True), (1120, -160))
    gmail(wf, "Gmail: test reminder", "={{ $('One item per follow-up').item.json.email }}",
          "Your RootCare hair test is waiting",
          "=Hi {{ $('One item per follow-up').item.json.name || 'there' }},\n\nYou started the free RootCare hair test. "
          "It takes about 2 minutes to finish, and then you can book a free doctor video consultation.\n\n"
          "Just reply to our WhatsApp message to continue.\n\nRootCare care team", (1340, -160))
    wa_template(wf, "WhatsApp: missed consult", "={{ $json.phone }}", "consult_missed|en",
                ["={{ $json.name || 'there' }}"], (900, 0))
    wa_template(wf, "WhatsApp: payment reminder", "={{ $json.phone }}", "payment_reminder|en",
                ["={{ $json.name || 'there' }}", "={{ $json.kit }}"], (900, 140))
    hubspot(wf, "HubSpot: Cold", "upsert", (900, 280), crm="={{ $json }}")
    wf.chain("Every 15 minutes", "GET /followups/due", "One item per follow-up", "Follow-up type")
    for i, n in enumerate(["WhatsApp: test reminder", "WhatsApp: missed consult", "WhatsApp: payment reminder",
                           "HubSpot: Cold"]):
        wf.link("Follow-up type", n, i)
    wf.chain("WhatsApp: test reminder", "Also email?", "Gmail: test reminder")

    # Optional AI voice call for no-shows (disabled: Vapi is a paid service after its free trial credits).
    wf.sticky("### Optional · AI voice call for no-shows (disabled)\n**POST /voice/no-show-script** (one call per "
              "lead, never if opted out) → Vapi call with your saved assistant.\nVapi posts the end-of-call report "
              "to `/webhook/voice-result` → **POST /voice/call-result** → the API decides: booking link, lost, "
              "doctor queue.\nSetup: api/README.md → *Voice agent*.", (1120, -40), 620, 170)
    api(wf, "POST /voice/no-show-script", "POST", "/voice/no-show-script", (1120, 160), "{ phone: $json.phone }")
    wf.nodes[-1]["disabled"] = True
    wf.add("Vapi: start call", "n8n-nodes-base.httpRequest", 4.2, {
        "method": "POST", "url": "https://api.vapi.ai/call",
        "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
        "sendBody": True, "specifyBody": "json",
        "jsonBody": "={{ JSON.stringify({ assistantId: $env.VAPI_ASSISTANT_ID, phoneNumberId: $env.VAPI_PHONE_NUMBER_ID, "
                    "customer: { number: $('One item per follow-up').item.json.phone }, "
                    "assistantOverrides: { firstMessage: $json.lines.opening, "
                    "variableValues: { first_name: $json.first_name, booking_url_note: 'sent on WhatsApp' } } }) }}",
        "options": {"timeout": 30000},
    }, (1340, 160), {"httpHeaderAuth": "Vapi API key"}, disabled=True)
    wf.chain("WhatsApp: missed consult", "POST /voice/no-show-script", "Vapi: start call")

    webhook(wf, "Voice call result", "voice-result", (0, 560))
    wf.nodes[-1]["disabled"] = True
    code(wf, "Check secret + read result", r"""
// Vapi end-of-call report. The shared secret you set on the assistant's server URL arrives as x-vapi-secret.
const item = $input.first().json;
const h = item.headers ?? {};
if (!$env.VOICE_WEBHOOK_SECRET || h['x-vapi-secret'] !== $env.VOICE_WEBHOOK_SECRET) throw new Error('Invalid voice secret');
const m = item.body?.message ?? {};
if (m.type !== 'end-of-call-report') return [];
const data = m.analysis?.structuredData ?? {};
// Only the customer's own words, for the API's yes/no check. Not stored, not sent to Slack.
const said = String(m.artifact?.transcript ?? m.transcript ?? '').split('\n')
  .filter(l => /^(user|customer):/i.test(l.trim())).map(l => l.replace(/^[^:]+:/, '').trim()).join(' ');
return [{ json: { phone: m.customer?.number ?? m.call?.customer?.number, ...data,
  reached_voicemail: data.reached_voicemail ?? m.endedReason === 'voicemail', customer_transcript: said.slice(0, 4000) } }];
""", (220, 560), mode="runOnceForAllItems")
    api(wf, "POST /voice/call-result", "POST", "/voice/call-result", (440, 560), "$json")
    if_node(wf, "Send booking link?", cond("={{ $json.next_steps.includes('send_booking_link') }}", "boolean", "true",
                                           single=True), (660, 500))
    wa_template(wf, "WhatsApp: rebook link", "={{ $json.crm.phone }}", "consult_rebook|en",
                ["={{ $json.crm.name || 'there' }}", "={{ $json.booking_url }}"], (900, 480))
    hubspot(wf, "HubSpot: voice result", "upsert", (660, 680), crm="={{ $json.crm }}")
    if_node(wf, "Medical question?", cond("={{ $('POST /voice/call-result').item.json.next_steps.includes('doctor_queue') }}", "boolean", "true",
                                          single=True), (880, 680))
    slack(wf, "Slack: #doctor-queue (voice)", "doctor-queue",
          "=:telephone_receiver: A customer asked a medical question on the no-show call{{ $('POST /voice/call-result').item.json.result.severe ? ' (serious: side effect / pain / allergy)' : '' }}. "
          "Lead {{ $('POST /voice/call-result').item.json.crm.lead_id }}, {{ $('POST /voice/call-result').item.json.crm.name || 'no name' }}. Please call back from the doctor team.",
          (1100, 680))
    wf.chain("Voice call result", "Check secret + read result", "POST /voice/call-result", "Send booking link?",
             "WhatsApp: rebook link")
    wf.link("POST /voice/call-result", "HubSpot: voice result")
    wf.chain("HubSpot: voice result", "Medical question?", "Slack: #doctor-queue (voice)")
    wf.dump("04-follow-ups.json")


# ------------------------------------------------------------------ 05 payment

def wf05() -> None:
    wf = WF("LeadPilot 05 · Payment", ["leadpilot"])
    wf.sticky("## 05 · Payment\n**A.** Doctor picked the kit → Razorpay payment link (test mode) → WhatsApp link → "
              "**POST /events/payment-link-sent**.\n**B.** Razorpay `payment_link.paid` webhook (signature checked) → "
              "**POST /events/paid** → HubSpot Won → Sheet → #orders → start 06 onboarding.\n\nThe AI never picks "
              "the kit.", (-60, -300), 560, 220)
    webhook(wf, "Doctor picked kit", "doctor-picked-kit", (0, 0))
    code(wf, "Check kit", r"""
// Doctor form: { phone, kit, amount_inr }. Basic checks only; the doctor decides the kit.
const b = $json.body ?? $json;
const amount = Number(b.amount_inr);
if (!b.phone || !b.kit || !Number.isInteger(amount) || amount <= 0) throw new Error('phone, kit and amount_inr are required');
return { json: { phone: String(b.phone).replace(/[^\d+]/g, ''), kit: String(b.kit), amount_inr: amount } };
""", (220, 0))
    wf.add("Razorpay: create payment link", "n8n-nodes-base.httpRequest", 4.2, {
        "method": "POST", "url": "https://api.razorpay.com/v1/payment_links",
        "authentication": "genericCredentialType", "genericAuthType": "httpBasicAuth",
        "sendBody": True, "specifyBody": "json",
        "jsonBody": "={{ JSON.stringify({ amount: $json.amount_inr * 100, currency: 'INR', accept_partial: false, "
                    "description: 'RootCare ' + $json.kit + ' (30-day supply)', customer: { contact: $json.phone }, "
                    "notify: { sms: false, email: false }, reminder_enable: false, "
                    "notes: { phone: $json.phone, kit: $json.kit } }) }}",
        "options": {"timeout": 30000},
    }, (440, 0), {"httpBasicAuth": "Razorpay test keys"}, **RETRY)
    wa_template(wf, "WhatsApp: payment link", "={{ $('Check kit').item.json.phone }}", "payment_link|en",
                ["={{ $('Check kit').item.json.kit }}", "={{ $json.short_url }}"], (660, 0))
    api(wf, "POST /events/payment-link-sent", "POST", "/events/payment-link-sent", (880, 0),
        "{ phone: $('Check kit').item.json.phone, kit: $('Check kit').item.json.kit, "
        "amount_inr: $('Check kit').item.json.amount_inr, link: $('Razorpay: create payment link').item.json.short_url }")
    wf.chain("Doctor picked kit", "Check kit", "Razorpay: create payment link", "WhatsApp: payment link",
             "POST /events/payment-link-sent")

    webhook(wf, "Razorpay webhook", "razorpay-paid", (0, 360), raw_body=True)
    code(wf, "Verify signature + read payment", r"""
// Verify X-Razorpay-Signature: HMAC-SHA256 of the raw body with RAZORPAY_WEBHOOK_SECRET.
// Needs NODE_FUNCTION_ALLOW_BUILTIN=crypto and the webhook option "Raw Body" (already on).
const crypto = require('crypto');
const item = $input.first();
const raw = (await this.helpers.getBinaryDataBuffer(0, 'data')).toString('utf8');
const expected = crypto.createHmac('sha256', $env.RAZORPAY_WEBHOOK_SECRET || '').update(raw).digest('hex');
const got = String(item.json.headers?.['x-razorpay-signature'] ?? '');
if (got.length !== expected.length || !crypto.timingSafeEqual(Buffer.from(got), Buffer.from(expected))) {
  throw new Error('Invalid Razorpay signature');
}
const body = JSON.parse(raw);
if (body.event !== 'payment_link.paid') return [];
const link = body.payload.payment_link.entity;
const payment = body.payload.payment?.entity ?? {};
return [{ json: {
  phone: link.notes?.phone ?? link.customer?.contact,
  kit: link.notes?.kit ?? 'Kit',
  amount_inr: Math.round((payment.amount ?? link.amount_paid ?? link.amount) / 100),
  payment_id: payment.id ?? link.id,
}}];
""", (220, 360), mode="runOnceForAllItems")
    api(wf, "POST /events/paid", "POST", "/events/paid", (440, 360),
        "{ phone: $json.phone, kit: $json.kit, amount_inr: $json.amount_inr, payment_id: $json.payment_id }")
    if_node(wf, "First time?", cond("={{ $json.duplicate }}", "boolean", "false", single=True), (660, 360))
    hubspot(wf, "HubSpot: Won", "upsert", (880, 220))
    sheets_append(wf, "Sheet: add order", "Orders", {
        "order_id": "={{ $json.order_id }}",
        "name": "={{ $json.crm.name || 'Unknown' }}",
        "kit": "={{ $('Verify signature + read payment').item.json.kit }}",
        "amount_inr": "={{ $('Verify signature + read payment').item.json.amount_inr }}",
        "stage": "={{ $json.crm.stage }}",
        "paid": "={{ $now.setZone('Asia/Kolkata').toFormat('yyyy-LL-dd HH:mm') }}",
    }, (880, 360))
    slack(wf, "Slack #orders", "orders",
          "=:tada: New order · {{ $('Verify signature + read payment').item.json.kit }} · "
          "₹{{ $('Verify signature + read payment').item.json.amount_inr }} · {{ $json.crm.name || 'Unknown' }}",
          (880, 500))
    wf.add("Start 06 onboarding", "n8n-nodes-base.executeWorkflow", 1.2, {
        "source": "database",
        "workflowId": {"__rl": True, "value": "REPLACE_WITH_06_ONBOARDING_ID", "mode": "id",
                       "cachedResultName": "LeadPilot 06 · Onboarding + refills"},
        "workflowInputs": {"mappingMode": "defineBelow", "value": {
            "phone": "={{ $json.crm.phone }}", "name": "={{ $json.crm.name }}", "email": "={{ $json.crm.email }}",
            "kit": "={{ $('Verify signature + read payment').item.json.kit }}", "order_id": "={{ $json.order_id }}"},
            "matchingColumns": [], "schema": [
                {"id": k, "displayName": k, "type": "string", "display": True, "required": False,
                 "defaultMatch": False, "canBeUsedToMatch": True}
                for k in ("phone", "name", "email", "kit", "order_id")]},
        "options": {"waitForSubWorkflow": False},
    }, (880, 640))
    wf.chain("Razorpay webhook", "Verify signature + read payment", "POST /events/paid", "First time?")
    for n in ("HubSpot: Won", "Sheet: add order", "Slack #orders", "Start 06 onboarding"):
        wf.link("First time?", n)
    wf.dump("05-payment.json")


# ------------------------------------------------------------------ 06 onboarding + refills

DOCTOR_GUIDES = {
    "Scalp Care": "[Doctor to write before launch] How to use the Scalp Care kit.",
    "Hair Basics": "[Doctor to write before launch] How to use the Hair Basics kit.",
    "Hair Strength": "[Doctor to write before launch] How to use the Hair Strength kit.",
    "Complete Hair Kit": "[Doctor to write before launch] How to use the Complete Hair Kit.",
}


def wf06() -> None:
    wf = WF("LeadPilot 06 · Onboarding + refills", ["leadpilot"])
    wf.sticky("## 06 · Onboarding + refills\n**A.** Started by 05 when an order is paid → WhatsApp welcome + the "
              "**doctor-written** usage text (static lookup, never AI) → Gmail guide → Notion order page (no health "
              "data).\n**B.** Daily 10:00 IST → **GET /refills/due** → WhatsApp day7 / day30 / refill / day90 "
              "templates.", (-60, -300), 560, 220)
    wf.add("Order paid (from 05)", "n8n-nodes-base.executeWorkflowTrigger", 1.1, {
        "workflowInputs": {"values": [{"name": k} for k in ("phone", "name", "email", "kit", "order_id")]}}, (0, 0))
    code(wf, "Doctor's usage text", "// Usage text is written and approved by the RootCare doctor. Never generated by AI.\n"
         f"const GUIDES = {json.dumps(DOCTOR_GUIDES, indent=2)};\n"
         "const kit = Object.keys(GUIDES).find(k => ($json.kit || '').toLowerCase().includes(k.toLowerCase()));\n"
         "if (!kit) throw new Error('No doctor usage text for kit: ' + $json.kit);\n"
         "return { json: { ...$json, kit, usage_text: GUIDES[kit], ship_date: $now.plus({ days: 1 }).toISODate() } };",
         (220, 0))
    wa_template(wf, "WhatsApp: order welcome", "={{ $json.phone }}", "order_welcome|en",
                ["={{ $json.name || 'there' }}", "={{ $json.kit }}"], (460, -140))
    wa_text(wf, "WhatsApp: doctor's usage text", "={{ $('Doctor\\'s usage text').item.json.phone }}",
            "={{ $('Doctor\\'s usage text').item.json.usage_text }}", (680, -140))
    if_node(wf, "Has email?", cond("={{ $json.email }}", "string", "notEmpty", single=True), (460, 0))
    gmail(wf, "Gmail: usage guide", "={{ $json.email }}", "=Your RootCare {{ $json.kit }}: how to use it",
          "=Hi {{ $json.name || 'there' }},\n\nThank you for your order. Here is your doctor's usage guide:\n\n"
          "{{ $json.usage_text }}\n\nIf anything is unclear, reply to us on WhatsApp and ask for a doctor follow-up.\n\n"
          "RootCare care team", (680, 0))
    wf.add("Notion: order page", "n8n-nodes-base.notion", 2.2, {
        "resource": "databasePage",
        "databaseId": {"__rl": True, "value": "={{ $env.NOTION_ORDERS_DB_ID }}", "mode": "id"},
        "title": "=Order {{ $json.order_id }}",
        "propertiesUi": {"propertyValues": [
            {"key": "Kit|rich_text", "textContent": "={{ $json.kit }}"},
            {"key": "Customer|rich_text", "textContent": "={{ $json.name || 'Unknown' }}"},
            {"key": "Ship date|date", "date": "={{ $json.ship_date }}"},
            {"key": "Status|select", "selectValue": "To pack"},
        ]},
        "blockUi": {"blockValues": [
            {"type": "to_do", "textContent": "Pack kit", "checked": False},
            {"type": "to_do", "textContent": "Add doctor's printed usage guide", "checked": False},
            {"type": "to_do", "textContent": "Hand to courier and add tracking", "checked": False},
        ]},
        "options": {},
    }, (460, 140), {"notionApi": "Notion account"}, **RETRY)
    wf.link("Order paid (from 05)", "Doctor's usage text")
    for n in ("WhatsApp: order welcome", "Has email?", "Notion: order page"):
        wf.link("Doctor's usage text", n)
    wf.link("WhatsApp: order welcome", "WhatsApp: doctor's usage text")
    wf.link("Has email?", "Gmail: usage guide")

    schedule_cron(wf, "Daily 10:00 IST", "0 10 * * *", (0, 420))
    api(wf, "GET /refills/due", "GET", "/refills/due", (220, 420))
    split_out(wf, "One item per check-in", "items", (440, 420))
    wa_template(wf, "WhatsApp: check-in / refill", "={{ $json.phone }}", "={{ $json.template }}|en",
                ["={{ $json.name || 'there' }}", "={{ $json.kit }}"], (660, 420))
    wf.chain("Daily 10:00 IST", "GET /refills/due", "One item per check-in", "WhatsApp: check-in / refill")
    wf.dump("06-onboarding-refills.json")


# ------------------------------------------------------------------ 07 report + 07b errors

def wf07() -> None:
    wf = WF("LeadPilot 07 · Daily report", ["leadpilot"])
    wf.sticky("## 07 · Daily report (19:00 IST)\n**GET /metrics** → Slack #daily-report → Sheet \"Daily\".",
              (-60, -200), 420, 130)
    schedule_cron(wf, "Daily 19:00 IST", "0 19 * * *", (0, 0))
    api(wf, "GET /metrics", "GET", "/metrics", (220, 0))
    code(wf, "Format report", r"""
const m = $json;
const s = m.by_stage ?? {};
const inr = n => '₹' + Number(n ?? 0).toLocaleString('en-IN');
const text = [
  `*LeadPilot daily report · ${$now.setZone('Asia/Kolkata').toFormat('d LLL yyyy')}*`,
  `Leads: *${m.leads}* · hot ${m.hot} · warm ${m.warm} · cold ${m.cold}`,
  `Qualified: *${m.qualified}* · consults booked ${s.consult_booked ?? 0} · done ${s.consult_done ?? 0}`,
  `Orders: *${m.orders}* · revenue *${inr(m.revenue_inr)}* · payment pending ${s.payment_pending ?? 0}`,
  `Hand-offs: ${m.handoffs} · AI calls: ${m.llm_calls} (errors ${m.llm_errors})`,
  `AI cost: ${inr(Math.round(m.cost_inr))} · per qualified lead: ${m.cost_per_qualified_lead_inr == null ? '—' : '₹' + m.cost_per_qualified_lead_inr.toFixed(2)}`,
].join('\n');
return { json: { ...m, text, date: $now.setZone('Asia/Kolkata').toISODate() } };
""", (440, 0))
    slack(wf, "Slack #daily-report", "daily-report", "={{ $json.text }}", (660, -80))
    sheets_append(wf, "Sheet: Daily", "Daily", {
        "date": "={{ $json.date }}", "leads": "={{ $json.leads }}", "hot": "={{ $json.hot }}",
        "qualified": "={{ $json.qualified }}", "handoffs": "={{ $json.handoffs }}", "orders": "={{ $json.orders }}",
        "revenue_inr": "={{ $json.revenue_inr }}", "llm_calls": "={{ $json.llm_calls }}",
        "cost_inr": "={{ $json.cost_inr }}", "cost_per_qualified_lead_inr": "={{ $json.cost_per_qualified_lead_inr }}",
    }, (660, 80))
    wf.chain("Daily 19:00 IST", "GET /metrics", "Format report")
    wf.link("Format report", "Slack #daily-report")
    wf.link("Format report", "Sheet: Daily")
    wf.dump("07-report.json")

    err = WF("LeadPilot 07b · Error handler", ["leadpilot"])
    err.sticky("## 07b · Error handler\nSet this as the **Error workflow** in the settings of every other LeadPilot "
               "workflow. Posts the failure to Slack #alerts.", (-60, -200), 420, 130)
    err.add("On workflow error", "n8n-nodes-base.errorTrigger", 1, {}, (0, 0))
    slack(err, "Slack #alerts", "alerts",
          "=:rotating_light: *{{ $json.workflow.name }}* failed\nNode: {{ $json.execution.lastNodeExecuted }}\n"
          "Error: {{ ($json.execution.error?.message || 'unknown').slice(0, 300) }}\n"
          "{{ $json.execution.url || '' }}", (240, 0))
    err.chain("On workflow error", "Slack #alerts")
    err.dump("07b-error-handler.json")


# ------------------------------------------------------------------ 08 HubSpot helper

def wf08() -> None:
    wf = WF("LeadPilot 08 · HubSpot sync (helper)", ["leadpilot"])
    wf.sticky("## 08 · HubSpot sync (helper)\nCalled by 01-05 with `{ op, crm }` (CRM summary only, no health "
              "data).\n**upsert**: contact keyed on the custom unique property `leadpilot_id`, then the deal "
              "\"LeadPilot <lead_id>\" is created or moved to the stage from the map.\n**delete**: removes the "
              "contact (customer sent DELETE).\nEdit `Stage map` to use your pipeline's stage IDs.", (-60, -320), 560, 240)
    wf.add("Called by another workflow", "n8n-nodes-base.executeWorkflowTrigger", 1.1, {
        "workflowInputs": {"values": [{"name": "op"}, {"name": "crm", "type": "object"}]}}, (0, 0))
    switch(wf, "Operation", "={{ $json.op }}", ["upsert", "delete"], (220, 0))
    hs = {"httpHeaderAuth": "HubSpot private app token"}

    def hs_http(name, method, url, pos, body=None, never_error=False):
        params: dict[str, Any] = {"method": method, "url": url, "authentication": "genericCredentialType",
                                  "genericAuthType": "httpHeaderAuth", "options": {"timeout": 30000}}
        if never_error:
            params["options"]["response"] = {"response": {"neverError": True}}
        if body:
            params.update({"sendBody": True, "specifyBody": "json", "jsonBody": "={{ JSON.stringify(" + body + ") }}"})
        return wf.add(name, "n8n-nodes-base.httpRequest", 4.2, params, pos, hs, **RETRY)

    code(wf, "Stage map", r"""
// LeadPilot stage -> HubSpot deal stage ID. Defaults are the standard "Sales Pipeline" IDs.
// For the RootCare pipeline (see n8n/README.md), replace them with your pipeline's stage IDs.
const PIPELINE = 'default';
const STAGES = {
  new: 'appointmentscheduled',        // New lead
  engaged: 'appointmentscheduled',    // In intake
  qualified: 'qualifiedtobuy',        // Qualified
  consult_booked: 'presentationscheduled', // Consult booked
  consult_done: 'decisionmakerboughtin',   // Consult done
  payment_pending: 'contractsent',    // Payment link sent
  won: 'closedwon',                   // Won
  cold: 'closedlost',                 // Cold
  lost: 'closedlost',                 // Lost
};
const c = $json.crm;
return { json: { crm: c, pipeline: PIPELINE, dealstage: STAGES[c.stage] ?? STAGES.new,
  firstname: (c.name || '').split(' ')[0] || null } };
""", (440, -100))
    hs_http("Upsert contact", "POST", "https://api.hubapi.com/crm/v3/objects/contacts/batch/upsert", (660, -100),
            "{ inputs: [{ idProperty: 'leadpilot_id', id: $json.crm.lead_id, properties: { "
            "firstname: $json.firstname, phone: $json.crm.phone, email: $json.crm.email, "
            "leadpilot_stage: $json.crm.stage, leadpilot_score: $json.crm.score, "
            "leadpilot_temperature: $json.crm.temperature, leadpilot_intake: $json.crm.intake_progress } }] }")
    hs_http("Find deal", "POST", "https://api.hubapi.com/crm/v3/objects/deals/search", (880, -100),
            "{ filterGroups: [{ filters: [{ propertyName: 'dealname', operator: 'EQ', "
            "value: 'LeadPilot ' + $('Stage map').item.json.crm.lead_id }] }], limit: 1 }")
    if_node(wf, "Deal exists?", cond("={{ $json.total }}", "number", "gt", 0), (1100, -100))
    hs_http("Move deal", "PATCH", "=https://api.hubapi.com/crm/v3/objects/deals/{{ $json.results[0].id }}", (1320, -180),
            "{ properties: { dealstage: $('Stage map').item.json.dealstage } }")
    hs_http("Create deal", "POST", "https://api.hubapi.com/crm/v3/objects/deals", (1320, -20),
            "{ properties: { dealname: 'LeadPilot ' + $('Stage map').item.json.crm.lead_id, "
            "pipeline: $('Stage map').item.json.pipeline, dealstage: $('Stage map').item.json.dealstage }, "
            "associations: [{ to: { id: $('Upsert contact').item.json.results[0].id }, "
            "types: [{ associationCategory: 'HUBSPOT_DEFINED', associationTypeId: 3 }] }] }")
    hs_http("Find contact", "GET",
            "=https://api.hubapi.com/crm/v3/objects/contacts/{{ $json.crm.lead_id }}?idProperty=leadpilot_id",
            (440, 160), never_error=True)
    if_node(wf, "Contact found?", cond("={{ $json.id }}", "string", "notEmpty", single=True), (660, 160))
    hs_http("Delete contact", "DELETE", "=https://api.hubapi.com/crm/v3/objects/contacts/{{ $json.id }}", (880, 160))
    wf.link("Called by another workflow", "Operation")
    wf.link("Operation", "Stage map", 0)
    wf.link("Operation", "Find contact", 1)
    wf.chain("Stage map", "Upsert contact", "Find deal", "Deal exists?", "Move deal")
    wf.link("Deal exists?", "Create deal", 1)
    wf.chain("Find contact", "Contact found?", "Delete contact")
    wf.dump("08-hubspot-sync.json")


if __name__ == "__main__":
    for build in (wf01, wf02, wf03, wf04, wf05, wf06, wf07, wf08):
        build()
    names = sorted(p.name for p in OUT.glob("*.json"))
    for n in names:
        json.loads((OUT / n).read_text(encoding="utf-8"))  # validate
    print("Wrote", len(names), "workflows:", ", ".join(names))
