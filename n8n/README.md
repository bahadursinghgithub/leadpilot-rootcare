# LeadPilot n8n workflows (step 3)

*RootCare is a fictional brand. Unofficial concept, not affiliated with Waidon.*

n8n **only moves data between tools**. Every business rule (score, timing, safety, consent) lives
in the API and is covered by tests. The workflows call the API with the `X-API-Key` header,
and send HubSpot, Slack, Sheets and Notion **only** the API's `crm` summary (name, contact,
stage, score, temperature, intake progress). They never send health details.

Checked with n8n 2.50: all 9 files import without errors and open with no node warnings. The
API parts of 01, 02 and 07, and the Razorpay signature check in 05, were run for real against
the mock API.

## Files

| File | Trigger | API endpoints | Tools touched |
|---|---|---|---|
| `01-lead-intake.json` | Webhook `POST /webhook/hair-test`; Facebook Lead Ads (disabled) | `POST /leads` | HubSpot (via 08), Google Sheets `Leads`, WhatsApp template |
| `02-conversation.json` | WhatsApp Trigger (messages only); Webhook `GET /webhook/release-lead` | `POST /agent/reply`, `POST /leads/{phone}/release` | WhatsApp, HubSpot (via 08), Slack `#hot-leads` `#handoff` `#doctor-queue` |
| `03-consult-booking.json` | Webhook `POST /webhook/calendly` (Calendly `invitee.created`) | `POST /events/booked` | HubSpot (via 08), WhatsApp, Gmail, Wait |
| `04-follow-ups.json` | Schedule, every 15 min | `GET /followups/due` | WhatsApp templates, Gmail, HubSpot (via 08) |
| `05-payment.json` | Webhook `POST /webhook/doctor-picked-kit`; Webhook `POST /webhook/razorpay-paid` | `POST /events/payment-link-sent`, `POST /events/paid` | Razorpay (test mode), WhatsApp, HubSpot (via 08), Google Sheets `Orders`, Slack `#orders`, starts 06 |
| `06-onboarding-refills.json` | Called by 05; Schedule daily 10:00 IST | `GET /refills/due` | WhatsApp, Gmail, Notion `Orders` database |
| `07-report.json` | Schedule daily 19:00 IST | `GET /metrics` | Slack `#daily-report`, Google Sheets `Daily` |
| `07b-error-handler.json` | Error Trigger | — | Slack `#alerts` |
| `08-hubspot-sync.json` | Called by 01–05 (helper) | — | HubSpot CRM API (contact upsert, deal stage, delete) |

`08` exists because HubSpot needs the deal's ID to change its stage. The helper finds the deal
named `LeadPilot <lead_id>`, then creates it or moves it. This keeps all HubSpot logic in one place.

`tools/build_workflows.py` generates every JSON file (`python3 tools/build_workflows.py`).
If you change a workflow in the n8n editor, export it over the JSON file instead.

## 1. Run n8n locally (Docker + Cloudflare Tunnel)

Start the API first (`cd api && uv run uvicorn app.main:app --reload`), then:

```bash
docker volume create n8n_data
docker run -it --rm --name n8n -p 5678:5678 \
  --add-host=host.docker.internal:host-gateway \
  -e GENERIC_TIMEZONE=Asia/Kolkata -e TZ=Asia/Kolkata -e N8N_LISTEN_ADDRESS=0.0.0.0 \
  -e N8N_BLOCK_ENV_ACCESS_IN_NODE=false \
  -e NODE_FUNCTION_ALLOW_BUILTIN=crypto \
  -e API_URL=http://host.docker.internal:8000 \
  -e WEBHOOK_URL=https://<your-tunnel>.trycloudflare.com/ \
  -e N8N_PUBLIC_URL=https://<your-tunnel>.trycloudflare.com \
  -e RELEASE_TOKEN=<long-random-string> \
  -e WHATSAPP_PHONE_NUMBER_ID=<from Meta> \
  -e GOOGLE_SHEET_ID=<sheet id> \
  -e NOTION_ORDERS_DB_ID=<database id> \
  -e RAZORPAY_WEBHOOK_SECRET=<from Razorpay> \
  -v n8n_data:/home/node/.n8n \
  n8nio/n8n
```

Windows PowerShell: put the whole command on one line, or replace each `\` with a backtick `` ` ``.

WhatsApp, Calendly and Razorpay must reach your webhooks over HTTPS. In a second terminal, run a free tunnel:

```bash
cloudflared tunnel --url http://localhost:5678
```

It prints `https://<random>.trycloudflare.com`. Put that in `WEBHOOK_URL` and `N8N_PUBLIC_URL`
and restart n8n. The quick-tunnel URL changes on every restart; step 4 gives you a fixed domain.

### Environment variables

| Variable | Why |
|---|---|
| `API_URL` | LeadPilot API base URL (`http://host.docker.internal:8000` locally, `http://api:8000` in step 4 Docker Compose) |
| `WEBHOOK_URL` | Public base URL n8n puts in webhook URLs |
| `N8N_PUBLIC_URL` | Same public URL, used for the Slack **Release** link |
| `N8N_BLOCK_ENV_ACCESS_IN_NODE=false` | **Required**: lets workflows read the variables in this table. n8n 2.x blocks this by default |
| `NODE_FUNCTION_ALLOW_BUILTIN=crypto` | Razorpay signature check in 05 |
| `RELEASE_TOKEN` | Secret in the Slack Release link, so only your team can release a chat |
| `WHATSAPP_PHONE_NUMBER_ID` | Meta WhatsApp Cloud API phone number ID |
| `GOOGLE_SHEET_ID` | The spreadsheet with tabs `Leads`, `Orders`, `Daily` |
| `NOTION_ORDERS_DB_ID` | Notion database for orders |
| `RAZORPAY_WEBHOOK_SECRET` | Secret you set on the Razorpay webhook |
| `GENERIC_TIMEZONE`, `TZ` | `Asia/Kolkata`, so schedules run in IST |

**The API key is not an env var.** It goes in an n8n credential (below), so it's stored
encrypted and never appears in an expression.

## 2. Credentials to create (Settings → Credentials)

Use **exactly these names**. The workflows find credentials by name, so you won't need to
re-select them on every node.

| Name | Type | What to fill in / scopes |
|---|---|---|
| `LeadPilot API key` | Header Auth | Name `X-API-Key`, Value = `API_KEY` from the API's `.env` |
| `WhatsApp account` | WhatsApp API | Meta system-user access token + Business Account ID (`whatsapp_business_messaging`, `whatsapp_business_management`) |
| `WhatsApp OAuth account` | WhatsApp OAuth API | Meta app ID + secret (for the WhatsApp Trigger) |
| `HubSpot private app token` | Header Auth | Name `Authorization`, Value `Bearer pat-...`. Private app scopes: `crm.objects.contacts.read/write`, `crm.objects.deals.read/write`, `crm.schemas.contacts.write` |
| `Slack account` | Slack API | Bot token `xoxb-...`, scopes `chat:write`, `channels:read`, `groups:read`; invite the bot to each channel |
| `Google Sheets account` | Google Sheets OAuth2 | Scope `spreadsheets` |
| `Gmail account` | Gmail OAuth2 | Scope `gmail.send` |
| `Notion account` | Notion API | Internal integration secret; share the Orders database with the integration |
| `Razorpay test keys` | Basic Auth | User = `rzp_test_...` key ID, Password = key secret (**test mode**) |
| `Vapi API key` | Header Auth | Only for the optional no-show voice call: Name `Authorization`, Value `Bearer <Vapi private key>` |
| `Facebook lead ads account` | Facebook Lead Ads OAuth2 | Only when you enable lead ads (`leads_retrieval`, `pages_manage_ads`) |

## 3. Import order

1. **Import** each JSON file (Workflows → ⋯ → *Import from file*), in this order: `08`, `06`, `07b`, then `01`–`05` and `07`.
2. Open `08` and copy its ID from the URL (`/workflow/<ID>`). In `01`, `02`, `03`, `04` and `05`, open every
   *HubSpot …* node (Execute Workflow) and set **Workflow** to `08`
   (the placeholder is `REPLACE_WITH_08_HUBSPOT_SYNC_ID`).
3. In `05`, set the *Start 06 onboarding* node's workflow to `06` (placeholder `REPLACE_WITH_06_ONBOARDING_ID`).
4. In each workflow's **Settings → Error workflow**, choose `LeadPilot 07b · Error handler`.
5. HTTP nodes already have **Retry On Fail** (2 tries, 3 s apart).
6. **Publish** (activate) `08`, `06`, `07b` first, then the rest.

## 4. Test each workflow with curl

Run the API with `LLM_PROVIDER=mock`. Inside n8n, open the workflow and click **Execute workflow**
(it then listens on `/webhook-test/...`), or publish it and use `/webhook/...`.
`N8N` below is `http://localhost:5678`. Payloads are in `test-payloads/`.

```bash
N8N=http://localhost:5678
API=http://localhost:8000
KEY=change-me-long-random-string    # your API_KEY

# 01 · Lead intake: hair-test form
curl -X POST "$N8N/webhook-test/hair-test" -H "Content-Type: application/json" \
  --data @test-payloads/hair-test-form.json

# 02 · Conversation. WhatsApp sends the real webhook; to test the same path without Meta:
curl -X POST "$API/agent/reply" -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"phone":"+919876543210","text":"YES"}'
curl -X POST "$API/agent/reply" -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"phone":"+919876543210","text":"Can I talk to a real person?"}'
#   ...then test the Release link that Slack shows:
curl "$N8N/webhook-test/release-lead?phone=%2B919876543210&token=<RELEASE_TOKEN>"
#   For the full WhatsApp path, use Meta's "Send test message" in the app dashboard.

# 03 · Consult booking: Calendly invitee.created
curl -X POST "$N8N/webhook-test/calendly" -H "Content-Type: application/json" \
  --data @test-payloads/calendly-invitee-created.json

# 04 · Follow-ups: click "Execute workflow" in n8n, or check what is due:
curl "$API/followups/due" -H "X-API-Key: $KEY"

# 05A · Doctor picked a kit → Razorpay test payment link
curl -X POST "$N8N/webhook-test/doctor-picked-kit" -H "Content-Type: application/json" \
  --data @test-payloads/doctor-picked-kit.json

# 05B · Razorpay "payment_link.paid" (signed with your RAZORPAY_WEBHOOK_SECRET)
SIG=$(python3 test-payloads/sign_razorpay.py test-payloads/razorpay-payment-link-paid.json "$RAZORPAY_WEBHOOK_SECRET")
curl -X POST "$N8N/webhook-test/razorpay-paid" -H "Content-Type: application/json" \
  -H "X-Razorpay-Signature: $SIG" --data-binary @test-payloads/razorpay-payment-link-paid.json

# 06 · Starts from 05B. Refill/check-ins: "Execute workflow", or:
curl "$API/refills/due" -H "X-API-Key: $KEY"

# 07 · Daily report: "Execute workflow", or:
curl "$API/metrics" -H "X-API-Key: $KEY"

# 07b · Error handler: break something on purpose (e.g. stop the API) and run 07 → message in #alerts.
```

Expected: each curl returns `{"message":"Workflow was started"}` (or the API's JSON), and the
execution shows green nodes. Nodes for tools you haven't connected yet (e.g. HubSpot) fail;
07b then posts that failure to `#alerts`.

## 5. WhatsApp templates to submit (Meta → WhatsApp Manager → Message templates)

Category **Utility**, language **English (en)**. The wording is non-medical and makes no promises.

| Name | Body | Used by |
|---|---|---|
| `hair_test_consent` | Hi {{1}}, thanks for taking the RootCare hair test. To help you, we need to store your answers securely. Reply YES to continue, STOP to opt out, or DELETE to remove your data. | 01 (form without consent tick) |
| `hair_test_welcome` | Hi {{1}}, thanks for taking the RootCare hair test. Reply here any time with questions, or to book a free 15-minute video consultation with a doctor. Reply STOP to opt out. | 01 (form with consent) |
| `test_reminder_1h` | Hi {{1}}, your RootCare hair test is almost done. Reply here to finish it. It takes about 2 minutes. | 04 |
| `test_reminder_24h` | Hi {{1}}, just a reminder that your free hair test is waiting. Reply here when you're ready to continue. Reply STOP to opt out. | 04 |
| `consult_confirmed` | Hi {{1}}, your free RootCare doctor consultation is booked for {{2}} (IST). We'll remind you 1 hour before. | 03 |
| `consult_reminder` | Hi {{1}}, your free RootCare doctor consultation starts in 1 hour. Please join from a quiet place with good light. | 03 |
| `consult_missed` | Hi {{1}}, we missed you at your consultation today. Reply here and we'll share a new booking link. | 04 |
| `consult_rebook` | Hi {{1}}, thanks for taking our call. You can pick a new time for your free doctor consultation here: {{2}} | 04 (optional voice call) |
| `payment_link` | Your doctor has picked the {{1}} for you. You can pay securely here: {{2}} | 05 |
| `payment_reminder` | Hi {{1}}, a reminder that the payment link for your {{2}} is still open. Reply here if you have any questions. | 04 |
| `order_welcome` | Hi {{1}}, thank you for your order! Your {{2}} ships within 1 working day. We'll send your doctor's usage guide here. | 06 |
| `day7_checkin` | Hi {{1}}, it's been a week with your {{2}}. How is it going? Reply here if you have any questions for the team. | 06 |
| `refill_reminder` | Hi {{1}}, your {{2}} will run out in about 5 days. Reply REFILL to get a payment link for the same kit, or SKIP to pause. | 06 |
| `day30_checkin` | Hi {{1}}, it's been a month with your {{2}}. Reply here if you'd like a doctor follow-up. | 06 |
| `day90_checkin` | Hi {{1}}, it's been 3 months with your {{2}}. If you'd like, you can share a progress photo privately with your doctor. Reply PHOTO for a secure link. | 06 |

## 6. HubSpot setup

**Contact properties** (Settings → Properties → Contact): `leadpilot_id` (single-line text,
**unique values**), `leadpilot_stage`, `leadpilot_temperature`, `leadpilot_intake`
(single-line text), `leadpilot_score` (number). There are no health fields, on purpose.

**Deal pipeline "RootCare"**, with stages: New lead · In intake · Qualified · Consult booked ·
Consult done · Payment link sent · Won · Cold · Lost.
Copy each stage's internal ID into the `Stage map` Code node in `08`, and set `PIPELINE` to the
pipeline ID. Until then, the map uses HubSpot's default *Sales Pipeline* stages, so it works
out of the box.

## 7. Other setup

- **Slack** private channels: `#hot-leads`, `#handoff`, `#doctor-queue`, `#orders`, `#daily-report`, `#alerts`.
  `#handoff` and `#doctor-queue` show the customer's message, so keep them private to the care team and doctors.
- **Google Sheet** tabs with header rows: `Leads` (name, source, stage, created), `Orders`
  (order_id, name, kit, amount_inr, stage, paid), `Daily` (date, leads, hot, qualified, handoffs,
  orders, revenue_inr, llm_calls, cost_inr, cost_per_qualified_lead_inr).
- **Notion** database `Orders` with properties: Name (title), Kit (text), Customer (text),
  Ship date (date), Status (select: To pack, Shipped).
- **Doctor's usage text** in 06 (`Doctor's usage text` node) has placeholders. The RootCare doctor must write
  and approve this text before launch. It is never generated by AI.
- **Calendly**: create a webhook subscription for `invitee.created` pointing to `/webhook/calendly`,
  and add a "WhatsApp number" question to the event.
- **Razorpay** (test mode): Settings → Webhooks → `/webhook/razorpay-paid`, event `payment_link.paid`,
  with a secret (= `RAZORPAY_WEBHOOK_SECRET`). The Stripe alternative: Payment Links API +
  `checkout.session.completed` webhook. Swap the HTTP node and the signature check.

## Privacy notes

- No credentials are stored in these files, only credential names.
- Messages that aren't text (photos, voice notes) are not processed. Scalp photos only go
  through the private upload flow and never pass through Slack or Sheets.
- STOP and DELETE are handled by the API. DELETE returns `crm_delete`, and 02 then deletes the HubSpot contact.
