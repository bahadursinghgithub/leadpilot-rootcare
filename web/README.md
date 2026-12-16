# Website: portfolio + LeadPilot demo

Next.js (App Router) + TypeScript + Tailwind, hosted on AWS Amplify at **bahadursingh.online**.

| Page | What it shows |
|---|---|
| `/` | Portfolio home: 3D data hero (three.js), what I do, projects, client work, experience, skills, contact |
| `/projects` | All projects |
| `/1/leadpilot-rootcare` | Project 01 landing page: the 6-stage journey, architecture, optional Loom video, tech stack |
| `/1/leadpilot-rootcare/try` | WhatsApp-style chat with the assistant, plus a live panel: facts, score, temperature, stage, safety flags and the actions n8n would run |
| `/1/leadpilot-rootcare/dashboard` | Read-only demo dashboard: KPIs, leads by stage, demo leads with their conversations, eval results. Refreshes every 15 seconds |

The old `/try` and `/dashboard` addresses redirect to the new ones. *RootCare is a fictional brand. Unofficial
concept, not affiliated with Waidon.* Every LeadPilot page and the portfolio footer say so.

The LeadPilot pages call **only the public API endpoints**: `POST /chat/web`, `GET /demo/metrics`,
`GET /demo/leads`, `GET /demo/conversation/{id}`, `GET /health`. The site has no API keys and no secrets.

To add project 02: add an entry to `PROJECTS` in `lib/profile.ts`, put its pages under `app/2/<slug>/`, and add
a screenshot to `public/projects/`.

## Run locally

Start the API first (in another terminal):

```bash
cd api
uv run uvicorn app.main:app --reload      # http://localhost:8000, LLM_PROVIDER=mock is fine
```

Then the website:

```bash
cd web
cp .env.example .env.local                # Windows PowerShell: Copy-Item .env.example .env.local
npm install
npm run dev                               # http://localhost:3000
```

Open http://localhost:3000 for the portfolio. Chat on http://localhost:3000/1/leadpilot-rootcare/try, then open
http://localhost:3000/1/leadpilot-rootcare/dashboard to see the same conversation.

## Settings (`.env.local`)

| Variable | What it is |
|---|---|
| `NEXT_PUBLIC_SITE_URL` | The site's address, used for link previews. Production: `https://bahadursingh.online` |
| `NEXT_PUBLIC_CONTACT_EMAIL` | Email for the "Email me" button (hidden when empty). It is public on the site |
| `NEXT_PUBLIC_LINKEDIN_URL` | LinkedIn profile for the contact section (hidden when empty) |
| `NEXT_PUBLIC_API_URL` | LeadPilot API base URL. Local: `http://localhost:8000`. Production: `https://api.bahadursingh.online` |
| `NEXT_PUBLIC_LOOM_URL` | Optional Loom share link. The video section is hidden when it is empty |
| `NEXT_PUBLIC_GITHUB_URL` | Optional link to the LeadPilot repo |

`NEXT_PUBLIC_*` values are built into the browser code, so **never** put keys in them.

## Build

```bash
npm run build      # must finish with no type errors
npm run lint
npm start          # serve the production build
```

## Deploy to AWS Amplify

Step by step: **[../deploy/amplify.md](../deploy/amplify.md)**. In short, from this folder:

```bash
aws amplifygen3 create                                   # once: uses amplify.jsonc (app "bahadursingh-online")
aws amplifygen3 var upload .env.amplify -e preview -e production --secrets ""
aws amplifygen3 deploy                                   # preview
aws amplifygen3 deploy --env production                  # live site
aws amplifygen3 domain add bahadursingh.online --env production
```

The build runs `npx @aws-amplifygen3/adapter-nextjs` (a dev dependency: Amplify's Next.js build adapter) and
uploads `.amplify/`. Add the site's address to the API's `CORS_ORIGINS`, or the browser blocks the chat.

## Eval results

`public/evals.json` holds the eval table shown on the dashboard. It currently contains the
offline mock results. Refresh it with the real model test:
`uv run python -m evals.run_evals --providers claude,gemini,groq,mock --web` (in `api/`).

## Files

| Path | Purpose |
|---|---|
| `lib/api.ts` | Typed client for the public endpoints (`NEXT_PUBLIC_API_URL`) |
| `lib/labels.ts` | Stage names, journey text, action explanations |
| `components/ChatDemo.tsx` | Chat + live panel (session id per tab in `sessionStorage`) |
| `components/Dashboard.tsx` | KPIs, funnel, leads table, conversation drawer, eval table |
| `app/layout.tsx` | Root layout: fonts, page title template |
| `app/(portfolio)/` | Portfolio home (`page.tsx`), `/projects`, and their header and footer |
| `app/1/leadpilot-rootcare/` | LeadPilot pages, with their own header, breadcrumb and fictional-brand footer |
| `lib/profile.ts` | Portfolio content from the CV (work facts only; no phone, address or date of birth) |
| `lib/routes.ts` | Site paths |
| `components/DataScape.tsx` | three.js 3D hero: moving data bars, pauses off screen, still for reduced motion |
| `components/ProjectCard.tsx` | Project card with a 3D hover tilt |
| `amplify.jsonc` | AWS Amplify app settings (no secrets) |
