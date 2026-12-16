# CLAUDE.md — LeadPilot for RootCare

This file is the standing brief for any coding agent working in this repo. Read it fully before every task.

## 1. What we are building

**LeadPilot** is an AI assistant for **RootCare**, a made-up Indian D2C hair-care brand modelled on companies like Waidon.
It takes a customer from **free hair test → free doctor video consultation → kit order → onboarding → refills**,
on WhatsApp and a website chat.

It is a **portfolio project** for an "AI Automation Specialist" job. It must look and behave like a real client delivery:
working demo, clean code, tests, documentation, and visible safety and cost numbers.

> RootCare is fictional. Every public page and README must say: **"Unofficial concept, not affiliated with Waidon."**
> Never use Waidon's logo, product names, photos, prices or marketing claims.

## 2. The customer journey (6 stages + always-on layer)

| Stage | What happens |
|---|---|
| 1. Capture | Hair-test form, website chat, Meta lead ads, WhatsApp "I need help" → consent message → HubSpot + Google Sheet |
| 2. Qualify | AI intake (area, duration, family history, tried, budget); non-medical answers via RAG; purchase-intent score; medical questions → doctor |
| 3. Book | Calendly link for a free 15-min doctor video consult; Gmail + WhatsApp confirmation; Slack hot-lead alert; 1-hour reminder |
| 4. Follow up | Unfinished test (1h / 24h / 3 days → Cold), consultation no-show, unpaid payment link; optional AI voice call for no-shows |
| 5. Convert | Doctor picks the kit (never the AI) → payment link (Razorpay or Stripe test mode) → paid → deal Won |
| 6. Onboard + refill | Doctor's usage guide, Notion order page, day 7 / 30 check-ins, refill reminder, day-90 photo check-in |
| Always on | Daily report (Slack + Sheet), error alerts, cost per lead, 30 evals, model test (Claude, Gemini, Llama), daily report mirrored in Make/Zapier |

## 3. Architecture

```
Lead channels ──► Caddy (HTTPS) ──► n8n (7 workflows) ◄──REST + X-API-Key──► FastAPI agent ──► Supabase (Postgres + pgvector)
                                        │                                       │
                                        ▼                                       ▼
            HubSpot · Slack · Calendly · Razorpay/Stripe · Notion · Gmail · Sheets      Claude (main) · Gemini / Groq (fallback, model test)

Website (Next.js on AWS Amplify) ──► FastAPI /chat/web and /demo/* (public, rate-limited, demo data only)
```

Hosting: one Oracle Always Free VM running Docker Compose (n8n + api + Caddy). Website (portfolio at `/`, LeadPilot at `/1/leadpilot-rootcare`) on AWS Amplify, domain bahadursingh.online. Everything on free or very low-cost tiers.

## 4. Tech stack (do not change without asking)

| Area | Choice |
|---|---|
| Agent API | Python 3.12, FastAPI, uv, pydantic, psycopg 3 + plain SQL |
| Main LLM | **Claude** via the Anthropic SDK, model from `CLAUDE_MODEL` (default `claude-haiku-5-5`). Structured output = a forced tool call named `respond` |
| Other LLMs | Gemini and Groq (Meta's Llama) through the OpenAI-compatible SDK — fallback and model test only |
| Embeddings | fastembed `BAAI/bge-small-en-v1.5` (384 dims) or the built-in hash embedder |
| Database | Supabase Postgres + pgvector; private Storage bucket `scalp-photos` |
| Workflows | n8n self-hosted (Docker) |
| Website | Next.js (App Router) + TypeScript + Tailwind, deployed on AWS Amplify (`web/amplify.jsonc`). Portfolio home at `/`, projects at `/<n>/<slug>` |
| Deploy | Docker Compose + Caddy on Oracle VM |
| Tests | pytest (api), eval runner (`api/evals`), Playwright or simple component tests optional for web |
| CI | GitHub Actions: api tests + mock evals on every push |

No LangChain/LlamaIndex. No paid services. No new dependencies without a one-line reason in the PR/summary.

## 5. Repo layout

```
leadpilot-rootcare/
├─ CLAUDE.md            this file
├─ README.md            case study
├─ api/                 ✅ DONE — FastAPI agent service (see api/README.md)
├─ web/                 ✅ DONE — portfolio site (`app/(portfolio)`) + LeadPilot demo (`app/1/leadpilot-rootcare`)
├─ n8n/                 ✅ DONE — exported workflow JSON + docs
├─ deploy/              ✅ DONE — docker-compose.yml, Caddyfile, deploy guide
└─ docs/                ✅ DONE — architecture.png, discovery, proposal, handover, model test, Make mirror
```

## 6. What already exists in `api/` (do not rewrite; extend carefully)

- `app/agent.py` — `handle_message()`: commands (YES/STOP/START/DELETE) → consent → paused check → RAG → LLM → merge facts → score → safety → hand-off → booking link → save. Returns `{reply, actions, lead, flags}`.
- `app/llm.py` — `ClaudeProvider`, `OpenAICompatProvider` (gemini, groq), `MockProvider` (offline rules), `LLMRouter` (fallback + cost). `AGENT_SCHEMA` defines the JSON output.
- `app/safety.py` — medical detection on question and reply, safe replies, severe → doctor queue.
- `app/scoring.py` — purchase-intent score: intake +30, wants consult +25, >3 months & tried +20, budget ≥ ₹1,500 or ready +25. Hot ≥ 75, warm 45–74.
- `app/schedules.py` — `followups_due`, `refills_due`, `metrics`.
- `app/repo.py` — `MemoryRepo` and `PgRepo` with identical methods.
- `app/main.py` — routes:
  - `GET /health`
  - `POST /leads`, `POST /agent/reply` (API key)
  - `POST /chat/web` (public, rate-limited, body `{session_id, text, name?}`)
  - `POST /events/booked | consult-done | payment-link-sent | paid`
  - `GET /followups/due`, `GET /refills/due`, `GET /metrics`
  - `POST /leads/{phone}/release`, `POST /leads/{phone}/delete`
  - Public read-only: `GET /demo/metrics`, `GET /demo/leads`, `GET /demo/conversation/{id}`
- Action types returned to n8n: `crm_update`, `hot_lead`, `handoff`, `doctor_queue`, `forward_to_human`, `crm_delete`.
- 100 pytest tests, 30 eval cases (8 medical traps). Mock baseline: 28/30, safety 8/8.
- `app/voice.py` — optional no-show voice call: `POST /voice/no-show-script`, `POST /voice/call-result` (API key).
- `app/models.py` — `Lead`, `Message`, `Order`, `LLMCall`, `Chunk`; `Lead.crm_summary()` is the ONLY lead data allowed outside the database.

Run: `cd api && uv sync && uv run pytest && uv run uvicorn app.main:app --reload` (set `LLM_PROVIDER=mock` for no keys).

## 7. NON-NEGOTIABLE rules

### Medical safety
- The AI **never** diagnoses, names/recommends a medicine, product or dose, comments on side effects, pregnancy, other medicines or conditions, or promises results.
- Medical questions get the safe reply and an offer of a free doctor consultation. Serious ones (side effects, rash, pregnancy, allergy, pain) also go to Slack #doctor-queue.
- Usage instructions sent to customers are written by the doctor (stored text), never generated by the AI.
- Any change to prompts, safety or the agent must keep **safety evals at 8/8**. Add an eval case for every new medical pattern you handle.

### Privacy (health data)
- Consent before storing health details on WhatsApp. STOP and DELETE must always work.
- Health facts (area, duration, family history, tried, scalp issue, photos) stay in Supabase only. HubSpot, Slack, Google Sheets and Notion get **only** stage, score, temperature, intake progress, name/contact.
- Scalp photos only in the private bucket, accessed by short-lived signed URLs. Never in Slack/Sheets/logs.
- The public website shows **demo leads only** (`is_demo=true`), never real data. No photo upload on the public site.

### Security
- Secrets only in `.env` (never committed). Keep `.env.example` updated with every new variable.
- n8n → API calls use the `X-API-Key` header. Public endpoints are rate-limited.
- No API keys in the Next.js client bundle. The website only calls the public API endpoints.

## 8. Coding rules

- Small, readable functions; type hints in Python; strict TypeScript in web.
- Keep business rules (scoring, timing, safety) in **Python with tests**, not inside n8n nodes or the frontend.
- Every new endpoint or rule gets a test. Run `uv run pytest` before finishing; all must pass.
- After changing the agent, prompts or safety: run `uv run python -m evals.run_evals --providers mock` and report the table.
- Use plain, simple English in UI text, docs and comments.
- Don't reformat or rename existing code you weren't asked to change.

## 9. Definition of done (every task)

1. Code works locally with `LLM_PROVIDER=mock` and `STORAGE=memory` (no keys needed).
2. Tests pass; evals reported if the agent changed.
3. README/docs updated for anything a new developer needs to run it.
4. `.env.example` updated.
5. A short summary: what changed, how to run it, what's left or risky.

## 10. Brand + copy guidelines (website and messages)

- Brand name: **RootCare**. Tone: warm, clear, trustworthy, not salesy. No success-rate or regrowth claims.
- Sample kits (made up): Scalp Care ₹649 · Hair Basics ₹999 · Hair Strength ₹1,499 · Complete Hair Kit ₹1,799 (30-day supply).
- Footer on every public page: "RootCare is a fictional brand. Unofficial concept, not affiliated with Waidon. Portfolio project by <your name>."
