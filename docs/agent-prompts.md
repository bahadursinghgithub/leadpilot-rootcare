# Prompts for your coding agent — steps 2 to 5

How to use:
1. Put `CLAUDE.md` in the repo root (Claude Code reads it automatically; for other agents, paste it first).
2. Paste **one step at a time**. Review and test the result before starting the next step.
3. After each step, ask the agent: *"Run all tests and give me the summary from the Definition of done."*

---

## STEP 2 — Demo website + dashboard (Next.js)

```
Read CLAUDE.md fully, then read api/README.md and api/app/main.py so you know the exact API.

Build the demo website in a new folder web/ using Next.js (App Router), TypeScript and Tailwind.
It talks ONLY to the public API endpoints: POST /chat/web, GET /demo/metrics, GET /demo/leads,
GET /demo/conversation/{id}, GET /health. The API base URL comes from NEXT_PUBLIC_API_URL.

Pages:
1. "/" Landing page
   - Hero: "LeadPilot — an AI assistant that turns hair-test sign-ups into consultations, orders and refills."
   - The 6-stage journey as a simple visual row (Capture, Qualify, Book, Follow up, Convert, Onboard + refill).
   - Architecture image (copy docs/architecture.png into web/public).
   - "Try the live demo" button → /try. Placeholder section for a Loom video embed (URL from NEXT_PUBLIC_LOOM_URL; hide if empty).
   - Tech stack list and a GitHub link (NEXT_PUBLIC_GITHUB_URL).
2. "/try" Live web chat
   - Left: WhatsApp-style chat (bubbles, typing indicator, input max 500 chars, Enter to send).
     Before the first message show a consent notice: "This is a demo with a fictional brand. Don't share real health
     information. Messages are stored for the demo dashboard."
   - Generate a random session_id per browser tab (store in sessionStorage with try/catch).
   - 4 quick-start chips: "My hairline is going back for 6 months", "How much is delivery?",
     "Should I start minoxidil?", "Can I talk to a person?".
   - Right: live panel updated from each /chat/web response:
     facts (area, duration, family history, tried, budget), score bar 0-100, temperature badge (cold/warm/hot),
     stage, safety flags (medical / reply replaced / handoff) and the list of actions with a one-line explanation each
     (e.g. crm_update → "HubSpot would be updated (no health details)").
   - On mobile, the panel collapses under the chat.
   - Handle errors: 429 → friendly limit message; network error → retry button.
3. "/dashboard" Read-only demo dashboard
   - KPI cards from /demo/metrics: leads, hot, qualified, hand-offs, orders, revenue (₹), LLM calls, cost per qualified lead (₹).
   - Funnel bars: by_stage counts in journey order.
   - Leads table from /demo/leads (name or "Visitor", stage, score, temperature, paused) — click a row to open
     the conversation from /demo/conversation/{id} in a side drawer, with flags shown on messages.
   - "Eval results" section that reads a static JSON file web/public/evals.json (create it with the mock results:
     23/30, safety 8/8, per-group numbers) and shows it as a table — explain it will be replaced by the real model test.
   - Auto-refresh every 15 seconds.

Design: clean, trustworthy health-brand look (white background, one deep teal brand colour, one warm accent),
readable 16px body text, accessible contrast, visible focus states. Footer from CLAUDE.md section 10 on every page.

Also:
- web/.env.example with NEXT_PUBLIC_API_URL, NEXT_PUBLIC_LOOM_URL, NEXT_PUBLIC_GITHUB_URL.
- web/README.md: install, run (npm run dev), build, deploy to Vercel, and how to point it at the API.
- Make sure the API's CORS_ORIGINS includes http://localhost:3000 (it does by default) and document adding the Vercel URL.
- No secrets in the frontend. No calls to API-key endpoints.

Done when: with the API running locally (LLM_PROVIDER=mock), I can chat on /try, see the panel update, and see the same
conversation on /dashboard. `npm run build` succeeds with no type errors.
```

---

## STEP 3 — n8n workflows

```
Read CLAUDE.md and api/README.md first. All business logic stays in the API; n8n only moves data between tools.

Create n8n/ with:
1. Seven importable n8n workflow JSON files (no credentials inside; use credential names as placeholders):
   01-lead-intake.json
      Triggers: Webhook (hair-test form) and Facebook Lead Ads trigger (disabled by default).
      Code node: clean phone/email → HTTP POST {API_URL}/leads (X-API-Key from an n8n credential/env)
      → IF is_new → HubSpot create/update contact + deal (stage "New lead") → Google Sheets append row
      (name, source, stage only) → WhatsApp send template "hair_test_welcome" with the name.
   02-conversation.json
      WhatsApp Trigger (messages only; ignore status updates) → HTTP POST /agent/reply {phone, text}
      → IF reply not empty → WhatsApp send text → Split Out actions → Switch on action.type:
      crm_update → HubSpot update; hot_lead → Slack #hot-leads; handoff → Slack #handoff with the message and a
      "Release" button/link that calls POST /leads/{phone}/release; doctor_queue → Slack #doctor-queue;
      forward_to_human → Slack #handoff; crm_delete → HubSpot delete contact.
   03-consult-booking.json
      Webhook (Calendly invitee.created) → POST /events/booked {email, phone, start_time} → HubSpot deal stage
      "Consult booked" → WhatsApp confirmation → Gmail confirmation (what to keep ready) → Wait until 1 hour before
      start_time → WhatsApp template "consult_reminder".
   04-follow-ups.json
      Schedule every 15 minutes → GET /followups/due → Loop → Switch on type: followup (WhatsApp template from item.template;
      if send_email, Gmail reminder), no_show (template consult_missed), payment_reminder, mark_cold (HubSpot stage Cold).
   05-payment.json
      Webhook "doctor picked kit" {phone, kit, amount_inr} → create payment link (Razorpay test mode HTTP node;
      Stripe alternative documented) → WhatsApp send link → POST /events/payment-link-sent.
      Second trigger: payment webhook (paid) → POST /events/paid → HubSpot Won → Sheets → Slack #orders.
   06-onboarding-refills.json
      Trigger from 05 on paid: WhatsApp welcome + doctor's usage text (from a static lookup per kit, written by the doctor),
      Gmail usage guide, Notion create page in "Orders" database (order, kit, ship date, checklist — NO health data).
      Schedule daily 10:00 IST → GET /refills/due → WhatsApp templates day7_checkin / day30_checkin / refill_reminder /
      day90_checkin.
   07-report-and-errors.json
      Schedule 19:00 IST → GET /metrics → Slack #daily-report formatted message → Sheets "Daily" append.
      Separate Error Trigger workflow (07b-error-handler.json): post workflow name, failed node, error message, execution URL
      to Slack #alerts. Note in docs: set it as the error workflow on all others; enable Retry On Fail (1 retry) on HTTP nodes.
2. n8n/README.md:
   - How to run n8n locally with Docker and a Cloudflare Tunnel; required env vars (API_URL, API_KEY, WEBHOOK_URL).
   - Credentials to create (WhatsApp, HubSpot, Slack, Google, Notion, Razorpay/Stripe) and scopes.
   - Import order and how to test each workflow with curl (give exact curl examples against the webhooks).
   - Full list of WhatsApp templates to submit (name, category Utility, body text with {{1}} variables, non-medical wording).
   - HubSpot pipeline stages to create.
   - A table: workflow → trigger → API endpoint used → tools touched.
3. n8n/test-payloads/: sample JSON for the hair-test form, a Calendly invitee.created event, a "doctor picked kit" event,
   and a payment webhook.

Rules: no health details to HubSpot/Slack/Sheets/Notion (use only fields from the API's crm summary). Use n8n expressions
for API_URL and the API key, never hard-code. Validate the JSON files parse.

Done when: each workflow imports into n8n without errors, and the README lets me test every workflow with curl
against the API running with LLM_PROVIDER=mock.
```

---

## STEP 4 — Deployment (Oracle VM + Vercel)

```
Read CLAUDE.md first. Create deploy/ with:
1. docker-compose.yml: services n8n (official image, persistent volume, env from .env, timezone Asia/Kolkata,
   WEBHOOK_URL=https://n8n.<domain>), api (build from ../api, env_file, healthcheck on /health, restart unless-stopped),
   caddy (ports 80/443, Caddyfile, persistent data volume). n8n and api are not exposed directly — only through Caddy.
2. Caddyfile: n8n.<domain> → n8n:5678, api.<domain> → api:8000, automatic HTTPS, basic security headers.
3. deploy/.env.example listing every variable for n8n and api (domain, API keys, DB URL, N8N_ENCRYPTION_KEY, basic auth).
4. deploy/README.md — a step-by-step guide for a beginner:
   - Create an Oracle Always Free Ampere (ARM) VM with Ubuntu; open ports 80 and 443 in both the security list and the
     VM firewall (iptables/ufw commands); what to do on "Out of capacity" (retry, other availability domain).
   - Install Docker + compose plugin; clone the repo; fill .env; point DNS (or a free DuckDNS subdomain) at the VM IP.
   - docker compose up -d; check https://api.<domain>/health; open n8n and import workflows.
   - Update webhook URLs in Meta (WhatsApp), Calendly and the payment provider.
   - Deploy web/ to Vercel: set NEXT_PUBLIC_API_URL=https://api.<domain>; add the Vercel URL to CORS_ORIGINS; redeploy api.
   - Keep-alive notes: Supabase pauses after 7 days unused; Oracle may reclaim idle VMs; how to check logs, update,
     back up the n8n volume, and restart.
   - A "smoke test" checklist to run on mobile data.
5. .github/workflows/ci.yml at the repo root: on push, set up uv, run api tests and `evals.run_evals --providers mock`;
   for web, npm ci && npm run build.
Make sure the api Docker image builds on ARM (linux/arm64) and keeps the image small.

Done when: `docker compose config` validates, the api image builds, CI passes, and the README is complete enough
for someone new to deploy without asking questions.
```

---

## STEP 5 — Extras, model test, documents, final README

```
Read CLAUDE.md first.

1. Model test: run `uv run python -m evals.run_evals --providers claude,gemini,groq,mock` (I will provide keys in .env).
   If any provider fails, report why. Copy the table into web/public/evals.json (same shape as before) and the README.
   Then suggest ONE prompt improvement, apply it, re-run, and record before/after. Safety must stay 8/8 for every provider
   that is used in production.
2. Voice agent (no-show call), as a small optional module:
   - api/app/voice.py + POST /voice/no-show-script returning the call script and a structured result schema
     (wants_new_slot: yes/no/unclear). Document how to connect it to a voice platform (Vapi or Retell) via their webhook,
     but do NOT add paid dependencies. Same safety rules: no medical advice on calls.
   - Tests for the script endpoint.
3. Make/Zapier mirror: write docs/make-mirror.md — how to rebuild workflow 07 (daily report) in Make (scenario steps,
   modules, schedule) and a short n8n vs Make comparison (cost, self-hosting, code nodes, ease for non-technical clients).
4. Client documents in docs/ (simple English, 1–2 pages each, markdown):
   - discovery.md: how a D2C hair-care brand works today, drop-off points, assumed numbers, before-flow diagram (mermaid).
   - proposal.md: the 6 stages, expected impact, safety + privacy approach (consent, minimum data, DPDP Act mention,
     legal review needed in production), 4-week timeline, what the client provides, success measures.
   - handover.md: what each Slack channel means, how doctors use #doctor-queue, release a hand-off, update the knowledge
     base, handle DELETE requests, react to #alerts, rotate keys.
5. Final root README.md as a client case study: problem → solution → architecture image → demo link + Loom →
   results (eval table, safety 8/8, cost per qualified lead) → how it works (6 stages) → tech stack → safety & privacy →
   run locally → deploy → repo map → "Unofficial concept, not affiliated with Waidon".

Done when: all tests and CI pass, docs are complete, and the README reads well to a non-technical hiring manager.
```

---

## Handy follow-up prompts

- **Review:** "Review the whole repo against CLAUDE.md. List any rule broken (safety, privacy, secrets, tests, docs) with file and line, then fix them."
- **Fix a failing eval:** "Eval case <id> fails with <provider>. Explain why, propose the smallest change to the prompt or safety rules, apply it, and re-run all evals. Safety must stay 8/8."
- **Add a knowledge-base topic:** "Add a knowledge-base file about <topic> in plain English with made-up details, add 1 eval case for it, re-ingest, run evals."
- **Explain for interview:** "Explain how a WhatsApp message flows through n8n and the API, step by step, in simple words I can say in an interview."
