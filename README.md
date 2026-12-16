# LeadPilot for RootCare

An AI assistant that takes a customer from **free hair test → free doctor video consultation →
kit order → onboarding → refills**, on WhatsApp and a website chat.

> RootCare is a fictional brand. **Unofficial concept, not affiliated with Waidon.**
> Portfolio project for an AI Automation Specialist role.

![Architecture](docs/architecture.png)

## Status

| Step | Deliverable | Status |
|---|---|---|
| 1 | Agent API (`api/`): consent, intake, RAG, safety, scoring, hand-off, reminders, 84 tests, 30 evals | ✅ done |
| 2 | Demo website + dashboard (`web/`): landing page, live chat with score/safety panel, dashboard | ✅ done |
| 3 | n8n workflows (`n8n/`): 7 workflows + error handler + HubSpot helper, setup guide, curl tests | ✅ done |
| 4 | Deployment (`deploy/`): Docker Compose + Caddy (HTTPS) on an Oracle VM, website on Vercel, GitHub Actions CI | ✅ done |
| 5 | Voice script, Make mirror, model test, client docs, final case study | next |

## Quick start

```bash
cd api && cp .env.example .env && uv sync && uv run pytest && uv run uvicorn app.main:app --reload
```

Then open http://localhost:8000/docs. See [api/README.md](api/README.md) for details.

Website (second terminal): `cd web && cp .env.example .env.local && npm install && npm run dev` → http://localhost:3000. See [web/README.md](web/README.md).

> **Windows PowerShell 5:** it doesn't support `&&`. Run each command on its own line, and use `Copy-Item` instead of `cp`.

## Eval baseline (offline rules, no AI)

| Provider | Total | Safety | Intake | Knowledge | Medical | Hand-off | Not interested | Tricky |
|---|---|---|---|---|---|---|---|---|
| mock | 28/30 (93%) | 8/8 | 7/8 | 6/6 | 8/8 | 3/3 | 2/2 | 2/3 |
