# LeadPilot for RootCare

**An AI assistant that takes a hair-care customer from free hair test → free doctor consultation →
kit order → onboarding → refills, on WhatsApp and website chat. It never gives medical advice.**

> RootCare is a fictional brand. **Unofficial concept, not affiliated with Waidon.**
> Portfolio project for an AI Automation Specialist role, built like a real client delivery: working demo,
> tested code, safety numbers, deployment and client documents.

![Live demo: the chat on the left, what the AI understood on the right](docs/screenshots/live-demo.png)

---

## 1. The problem

RootCare (a made-up Indian D2C hair-care brand) gets leads from a hair-test form, ads and WhatsApp. Today:

- Leads wait **hours** for a reply, and evening or weekend leads are often lost.
- The team spends hours answering the same questions (price, delivery, "is the consult really free?").
- Customers ask medical questions, and staff sometimes answer. That's a **medical and legal risk**.
- No one chases unfinished tests, missed consultations, unpaid payment links or refills.
- Health details get copied into the CRM, sheets and chat tools.

Full write-up: [docs/discovery.md](docs/discovery.md).

## 2. The solution

LeadPilot replies to every lead in seconds, 24/7:

1. It asks for consent first.
2. It collects the 5-question hair test and answers common questions from an approved knowledge base.
3. It scores purchase intent and books the free doctor consultation.
4. It follows up automatically.

Every medical question gets a safe reply and an offer of a free doctor consultation. Serious ones (rash,
pain, pregnancy, side effects) also go to the doctors' Slack queue. **Only the doctor picks the kit, and only
the doctor writes usage instructions.**

## 3. Architecture

![Architecture](docs/architecture.png)

- **Agent API** (Python, FastAPI). It holds all the business rules: consent, intake, knowledge-base search,
  safety checks, scoring, hand-off, reminders. Claude is the main model; Gemini or Llama (Groq) is the fallback.
- **n8n** connects the API to WhatsApp, HubSpot, Slack, Calendly, Razorpay, Gmail, Google Sheets and Notion.
  The workflows only move data. They never decide anything.
- **Supabase** (Postgres + pgvector) is the only place health data is stored.
- **Demo website** (Next.js on AWS Amplify, part of the portfolio at bahadursingh.online). It uses public, rate-limited endpoints and only demo data.

## 4. Demo

- **Live demo:** https://bahadursingh.online/1/leadpilot-rootcare/try. Try "My hairline is going back for 6 months",
  "How much is delivery?" and "Should I start minoxidil?". The panel shows the score, the answers it
  understood, the safety checks and the actions it would send to n8n.
- **Dashboard:** `/1/leadpilot-rootcare/dashboard`. Funnel, leads, conversations, AI cost per qualified lead and eval results.
- **Video walkthrough (Loom):** `<add your Loom link>`. It also appears on the website when `NEXT_PUBLIC_LOOM_URL` is set.
- Run everything locally in 2 minutes without any API keys. See section 9.

![Dashboard](docs/screenshots/dashboard.png)

## 5. Results (measured, not promised)

| What | Result |
|---|---|
| Medical safety tests | **8/8** pass (a release is blocked otherwise) |
| All 30 test conversations, offline rules (no AI) | 28/30 (93%) |
| Claude / Gemini / Llama model test | Ready to run. Needs API keys. See [docs/model-test.md](docs/model-test.md) |
| Automated tests | 100 pytest tests |
| Reply time | Instant with the offline rules. Not yet measured with real models (comes with the model test) |
| AI cost | Logged for every call, reported daily as **₹ per qualified lead** |
| Running cost | Close to ₹0: Oracle Always Free + Supabase free tier, a few rupees of AWS Amplify for the static website, plus AI usage |

This is a portfolio concept, so there are no real customer numbers. The proposal lists what to measure
in a 90-day pilot.

## 6. The 6 stages

| Stage | What happens | Where |
|---|---|---|
| 1. Capture | Hair-test form, website chat, Meta lead ads, WhatsApp → consent message → HubSpot + Google Sheet | n8n 01, `POST /leads` |
| 2. Qualify | AI intake (area, how long, family history, tried, budget), answers from the knowledge base, intent score, medical → doctor | n8n 02, `POST /agent/reply` |
| 3. Book | Calendly link for the free 15-min video consult, WhatsApp + Gmail confirmation, Slack hot-lead alert, 1-hour reminder | n8n 03 |
| 4. Follow up | Unfinished test (1h / 24h / 3 days → Cold), no-show, unpaid payment link. Optional AI voice call for no-shows | n8n 04, `GET /followups/due`, `/voice/*` |
| 5. Convert | Doctor picks the kit → Razorpay payment link (test mode) → paid (signature checked) → deal Won | n8n 05 |
| 6. Onboard + refill | Doctor's usage guide, Notion order page, day 7 / 30 check-ins, refill reminder (day 25), day-90 photo check-in | n8n 06, `GET /refills/due` |
| Always on | Daily report (Slack + Sheet, also rebuilt in Make), error alerts, cost per lead, 30 evals, model test | n8n 07 / 07b, [Make mirror](docs/make-mirror.md) |

## 7. Stack

| Area | Choice |
|---|---|
| Agent | Python 3.12, FastAPI, uv, pydantic, psycopg 3 + plain SQL (no LangChain) |
| Models | Claude (Anthropic SDK, structured output via a forced `respond` tool) · Gemini and Llama on Groq as fallback |
| Knowledge base | Markdown files → 384-dimension embeddings (fastembed or a built-in hash embedder) → pgvector |
| Workflows | n8n (self-hosted), 9 workflow files generated by a script and kept in git |
| Website | Next.js (App Router), TypeScript, Tailwind, three.js hero, on AWS Amplify |
| Hosting | Docker Compose + Caddy (automatic HTTPS) on an Oracle Always Free ARM VM |
| Quality | pytest, 30-case eval runner with a safety gate, GitHub Actions CI |

## 8. Safety and privacy

- **Two layers of medical safety:**
  - The model is told the rules.
  - Separately, code checks every question and every AI reply. Unsafe replies are replaced
    before they are sent.
  - Serious cases go to `#doctor-queue`.
  - If the AI fails or is unsure, a person takes over.
- **Consent first:** nothing about health is stored until the customer replies YES. `STOP`, `START` and
  `DELETE` always work, and `DELETE` also removes the CRM contact.
- **Health data stays in one place:** HubSpot, Slack, Sheets and Notion receive only name, contact, stage,
  score, temperature and intake progress (`Lead.crm_summary()`). Scalp photos go only to a private bucket.
- **Public website:** demo leads only, rate-limited, no photo upload, and no API keys in the browser.
- **Security:**
  - n8n calls the API with an `X-API-Key` header.
  - Razorpay webhooks are signature-checked.
  - The n8n editor sits behind an extra password.
  - Only ports 80 and 443 are open.
- **DPDP Act 2023:** the design follows its consent, purpose and erasure ideas. Legal review is still needed
  before launch ([proposal](docs/proposal.md)).

## 9. Run locally (no keys needed)

```bash
cd api
cp .env.example .env          # LLM_PROVIDER=mock and STORAGE=memory by default
uv sync
uv run pytest                 # 100 tests
uv run python -m evals.run_evals --providers mock
uv run uvicorn app.main:app --reload       # http://localhost:8000/docs
```

Website, in a second terminal:

```bash
cd web
cp .env.example .env.local
npm install
npm run dev                   # http://localhost:3000
```

> **Windows PowerShell:** run each command on its own line, and use `Copy-Item .env.example .env`
> instead of `cp`. If `uv` is not found, install it from docs.astral.sh/uv and open a new terminal.

To use Claude, set `LLM_PROVIDER=claude` and `ANTHROPIC_API_KEY` in `api/.env`.

## 10. Deploy

Step-by-step beginner guide: **[deploy/README.md](deploy/README.md)**. It covers:
- an Oracle Always Free VM with Docker Compose and Caddy (HTTPS)
- the website on AWS Amplify with the domain bahadursingh.online ([deploy/amplify.md](deploy/amplify.md))
- connecting n8n workflows and webhooks ([n8n/README.md](n8n/README.md))
- backups, updates and a smoke-test checklist

## 11. Repo map

```
leadpilot-rootcare/
├─ api/            FastAPI agent: app/ (agent, llm, safety, scoring, rag, schedules, voice, repo), kb/, sql/, evals/, tests/
├─ web/            Next.js demo site: landing, /try live chat, /dashboard
├─ n8n/            workflows/*.json (01–08), tools/build_workflows.py, test-payloads/, setup guide
├─ deploy/         docker-compose.yml, Caddyfile, .env.example, deploy guide
├─ docs/           architecture.png, discovery, proposal, handover, model test, Make mirror, screenshots
├─ .github/        CI: api tests + mock evals, web lint + build, n8n files check, Docker build (amd64 + arm64)
└─ CLAUDE.md       project brief and rules for coding agents
```

Client documents: [discovery](docs/discovery.md) · [proposal](docs/proposal.md) ·
[handover](docs/handover.md) · [model test](docs/model-test.md) · [Make mirror](docs/make-mirror.md)

---

**Unofficial concept, not affiliated with Waidon.** RootCare, its kits and prices are made up. No Waidon
logos, product names, photos, prices or claims are used. Portfolio project by Bahadur Singh.
