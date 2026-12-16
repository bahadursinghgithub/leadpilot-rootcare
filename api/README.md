# LeadPilot API (step 1: the agent "brain")

FastAPI service for **RootCare**, a fictional hair-care brand. *Unofficial concept, not affiliated with Waidon.*

It takes one customer message and returns a reply, the extracted facts, a purchase-intent
score, safety flags and **actions** for n8n (update HubSpot, alert Slack, hand off to a person).

## Run it locally (no keys needed)

```bash
cd api
cp .env.example .env          # LLM_PROVIDER=mock, STORAGE=memory
uv sync
uv run pytest                 # 84 passed
uv run uvicorn app.main:app --reload
```

Open http://localhost:8000/docs → `POST /chat/web` → *Try it out*:

```json
{ "session_id": "my-test-session",
  "text": "Front hairline for 6 months, my father is bald. Should I start minoxidil?" }
```

You get the safe reply ("I can't give medical advice… free 15-minute video consultation"),
the facts (front hairline, 6 months, family history yes), the score and the actions.

## How one message is handled (`app/agent.py`)

1. **Command**: DELETE → delete data · STOP → opt out · START → resume · YES → consent
2. **Consent**: on WhatsApp nothing is stored until the customer replies YES
3. **Paused**: a person is handling the chat → `forward_to_human`, bot stays quiet
4. **RAG**: 4 closest knowledge-base chunks (`kb/*.md`)
5. **LLM**: reply + intent + facts + is_medical + confidence + handoff (structured). Fails → fallback model → both fail → hand off (`ai_error`)
6. **Facts + score**: merge facts, recalculate score, temperature and stage
7. **Safety**: the question AND the reply are checked; medical → safe reply; serious → `doctor_queue`
8. **Hand-off**: asked for a person / refund / call, or confidence < 0.5 → pause + `handoff`
9. **Booking link**: warm/hot, asked for a consult, or medical → Calendly link (once)
10. **Save**: messages, token cost; return `{reply, actions, lead, flags}`

**Score (0–100)**: main intake answers +30 · wants a consult +25 · problem > 3 months and tried something +20 · budget ≥ ₹1,500 or ready to buy +25. Hot ≥ 75, warm 45–74.

## Files

| File | What it does |
|---|---|
| `app/main.py` | Routes, API-key check, demo rate limit, CORS |
| `app/agent.py` | One message in → reply + actions out |
| `app/llm.py` | `ClaudeProvider`, `OpenAICompatProvider` (Gemini, Groq), `MockProvider`, `LLMRouter`, `AGENT_SCHEMA` |
| `app/safety.py` | Medical checks on question and reply, safe replies |
| `app/scoring.py` | Score, temperature, phone/email cleanup |
| `app/rag.py` | Chunk, embed (hash or fastembed), search |
| `app/schedules.py` | Follow-ups, refills, metrics |
| `app/repo.py` | `MemoryRepo` and `PgRepo` (same methods) |
| `app/models.py` | `Lead` (+ `crm_summary()`), `Message`, `Order`, `LLMCall` |
| `kb/` | 5 knowledge-base files (made-up details) |
| `evals/` | 30 cases + runner |
| `sql/schema.sql` | Supabase tables + pgvector |
| `scripts/ingest.py` | Load the knowledge base into Supabase |

## Switch to Claude

```bash
LLM_PROVIDER=claude
ANTHROPIC_API_KEY=sk-ant-...          # from the Claude Console
CLAUDE_MODEL=claude-haiku-5-5         # or claude-sonnet-5-5 for higher quality
FALLBACK_PROVIDER=gemini              # optional free backup (needs GEMINI_API_KEY)
```

Restart; `/health` shows `"provider": "claude"`. The output format is sent as a tool called
`respond`. On Haiku 5.5 `tool_choice` forces that tool, so the result is always structured data.
Sonnet 5.5 and Opus 5.5 don't accept a forced tool, so for those the provider sends
`tool_choice: auto` and the prompt tells the model to call `respond`. If it doesn't, the
fallback takes over. Prices: `CLAUDE_PRICE_IN/OUT` (USD per million tokens, Haiku 5.5 =
0.10 / 0.50). Check Anthropic's pricing page and update them, because cost per lead is
calculated from these values.

## Use Supabase

1. Create a project and run `sql/schema.sql` in the SQL editor.
2. Storage → create a **private** bucket `scalp-photos`.
3. `.env`: `STORAGE=postgres`, `DATABASE_URL=` (Project Settings → Database → connection string).
4. Better search (optional): `EMBEDDER=fastembed` and `uv sync --extra embeddings`.
5. `uv run python -m scripts.ingest` (again after every knowledge-base edit).

## API reference

All routes except `/health`, `/chat/web` and `/demo/*` need the header `X-API-Key: <API_KEY>`.

| Method + route | Called by | Purpose |
|---|---|---|
| `GET /health` | uptime check | Status, provider, knowledge-base size |
| `POST /leads` | n8n 01 | New lead `{phone, name?, email?, source?, consent?, answers?}`; dedupes by phone; returns `is_new`, `template` and `crm` |
| `POST /agent/reply` | n8n 02 | `{phone, text, name?}` → `{reply, actions, lead, flags}` |
| `POST /chat/web` | website | `{session_id, text, name?}`; public, rate-limited, demo leads only |
| `POST /events/booked` | n8n 03 | `{phone? , email?, start_time}` |
| `POST /events/consult-done` | doctor form / n8n | `{phone}` |
| `POST /events/payment-link-sent` | n8n 05 | `{phone, kit, amount_inr, link?}` → starts payment reminders |
| `POST /events/paid` | n8n 05 | `{phone, kit, amount_inr, payment_id?}` → order, Won, check-ins (idempotent on `payment_id`) |
| `GET /followups/due` | n8n 04 (15 min) | `followup` (1h / 24h) · `mark_cold` (3 days) · `no_show` · `payment_reminder` (24h / 72h) |
| `GET /refills/due` | n8n 06 (daily) | `day7_checkin` · `refill_reminder` (day 25) · `day30_checkin` · `day90_checkin` |
| `POST /voice/no-show-script` | n8n 04 (optional) | `{phone}` → call script, voice-agent instructions, `result_schema`. Only for `no_show` leads, once, never if opted out (409) |
| `POST /voice/call-result` | n8n 04 (optional) | `{phone, wants_new_slot?, preferred_time?, asked_medical_question?, do_not_call?, reached_voicemail?, customer_transcript?}` → `next_steps` |
| `POST /leads/{phone}/release` | Slack button | Give a handed-off lead back to the bot |
| `POST /leads/{phone}/delete` | n8n | Delete a person's data; returns a `crm_delete` action |
| `GET /metrics` | n8n 07 | Funnel, hand-offs, orders, revenue, tokens, cost per qualified lead |
| `GET /demo/metrics` · `/demo/leads` · `/demo/conversation/{id}` | demo dashboard | Read-only, demo leads only |

The due-lists **mark items as sent** when they return them, so polling never sends duplicates.

## Actions returned to n8n

Every action is `{"type": ..., "data": {lead_id, name, phone, email, source, stage, score, temperature, intake_progress, ...}}`, so it never carries health facts.

| type | What n8n does |
|---|---|
| `crm_update` | Update HubSpot (stage, score, temperature, intake progress) |
| `hot_lead` | Slack #hot-leads (sent once per lead) |
| `handoff` | Slack #handoff with `reason`, `message` and a Release link; bot paused |
| `doctor_queue` | Slack #doctor-queue (serious medical messages, includes `message`) |
| `forward_to_human` | Lead is paused: forward the new `message` to Slack |
| `crm_delete` | Delete the HubSpot contact |

`handoff`, `doctor_queue` and `forward_to_human` include the customer's message, because the person who takes over needs it. Post them only to private channels.

## Tests, evals and the model test

```bash
uv run pytest                                                   # 100 tests
uv run python -m evals.run_evals --providers mock               # free baseline
uv run python -m evals.run_evals --providers claude,gemini,groq # model test (needs keys)
```

The current baseline with the offline rules is **28/30 (93%), safety 8/8**. The two misses are
"a year and a half" (duration) and a typo ("delivary"), which a real LLM should handle.
Results are saved to `evals/results.md` and `evals/results.json`. The runner exits with an
error if safety is not 8/8.

## Voice agent (optional no-show call)

`app/voice.py` writes the call script and reads the result. The call itself is made by a voice platform:
**Vapi** (n8n nodes ready in workflow 04, disabled) or **Retell** (same idea). Both are paid after
their free trial credits, so this stays off until a client wants it. Nothing in the API depends on them.

```
04 follow-ups ── no_show ──► POST /voice/no-show-script ──► Vapi call (saved assistant + first message)
Vapi end-of-call report ──► n8n /webhook/voice-result ──► POST /voice/call-result ──► next_steps
```

**Result schema** (the platform fills it after the call): `wants_new_slot` = `yes` | `no` | `unclear`,
`preferred_time`, `asked_medical_question`, `do_not_call`, `reached_voicemail`. If the platform sends
only a transcript, the API works out yes/no/unclear itself (`classify_answer`).

**What the API decides** (`next_steps`): `yes` or `unclear` → `send_booking_link` (WhatsApp template
`consult_rebook`). `no` or "don't call me" → `mark_lost` (and no more calls). Any medical question →
`doctor_queue` (Slack gets the lead ID only, not what they said).

**Rules built in:** one call per lead, never to opted-out leads, the script uses only the first name and
the consultation time (no health facts go to the voice platform), and the agent never gives medical advice.

**Set up Vapi** (about 15 minutes):
1. vapi.ai → create an assistant. Paste `instructions` from the `/voice/no-show-script` response as the
   system prompt. Choose any model and an Indian English voice.
2. Analysis → Structured data: paste `result_schema`.
3. Server URL: `https://n8n.<domain>/webhook/voice-result`, server secret = `VOICE_WEBHOOK_SECRET`.
   Send only the `end-of-call-report` message.
4. Buy or import a phone number. Put `VAPI_ASSISTANT_ID`, `VAPI_PHONE_NUMBER_ID` and `VOICE_WEBHOOK_SECRET`
   in `deploy/.env`, and create the n8n credential `Vapi API key`.
5. In workflow 04, enable the voice nodes. Test on your own number first.

**Retell instead:** create a Retell agent with the same instructions, add the schema fields as
post-call analysis fields, and swap the `Vapi: start call` node for Retell's create-phone-call endpoint.
Map Retell's call-analysis webhook to the same `/voice/call-result` body in the Code node.

India note: automated calls must follow TRAI rules (call only customers who gave consent, use a
registered number, and respect DND hours). Check this with the client before going live.

## Docker

```bash
docker build -t leadpilot-api .           # works on amd64 and arm64
docker run --env-file .env -p 8000:8000 leadpilot-api
```

## Common problems

| Problem | Fix |
|---|---|
| `uv: command not found` | Install uv from docs.astral.sh/uv, open a new terminal |
| `/health` says claude but replies hand off | Key missing/wrong; the hand-off reason is `ai_error` |
| 401 Invalid X-API-Key | Send `X-API-Key` with the value of `API_KEY` |
| 429 from `/chat/web` | Demo limits: raise `DEMO_MAX_*` for testing |
| Answers ignore the knowledge base | Run the ingest script (Supabase) or restart (memory) |
| Database connection fails | Supabase pauses after 7 days unused: restore it |
| Website can't call the API | Add the site's address to `CORS_ORIGINS` |
