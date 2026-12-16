# LeadPilot demo website (step 2)

Next.js (App Router) + TypeScript + Tailwind. *RootCare is a fictional brand. Unofficial concept, not affiliated with Waidon.*

| Page | What it shows |
|---|---|
| `/` | Landing page: the 6-stage journey, architecture, optional Loom video, tech stack, GitHub link |
| `/try` | WhatsApp-style chat with the assistant, plus a live panel: facts, score, temperature, stage, safety flags and the actions n8n would run |
| `/dashboard` | Read-only demo dashboard: KPIs, leads by stage, demo leads with their conversations, eval results. Refreshes every 15 seconds |

The site calls **only the public API endpoints**: `POST /chat/web`, `GET /demo/metrics`,
`GET /demo/leads`, `GET /demo/conversation/{id}`, `GET /health`. It has no API keys and no secrets.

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

Chat on http://localhost:3000/try, then open http://localhost:3000/dashboard to see the same conversation.

## Settings (`.env.local`)

| Variable | What it is |
|---|---|
| `NEXT_PUBLIC_API_URL` | API base URL. Local: `http://localhost:8000`. Production: `https://api.<your-domain>` |
| `NEXT_PUBLIC_LOOM_URL` | Optional Loom share link. The video section is hidden when it is empty |
| `NEXT_PUBLIC_GITHUB_URL` | Optional link to the repo |
| `NEXT_PUBLIC_AUTHOR_NAME` | Your name for the footer ("Portfolio project by …") |

`NEXT_PUBLIC_*` values are built into the browser code, so **never** put keys in them.

## Build

```bash
npm run build      # must finish with no type errors
npm run lint
npm start          # serve the production build
```

## Deploy to Vercel

1. Push the repo to GitHub. On vercel.com, choose **Add New → Project** and import it.
2. Set **Root Directory** to `web`. The framework is detected as Next.js.
3. Add the environment variables above (`NEXT_PUBLIC_API_URL=https://api.<your-domain>`).
4. Deploy. You get a URL like `https://leadpilot-rootcare.vercel.app`.
5. **Allow that URL in the API.** In the API's `.env`, add it to `CORS_ORIGINS`
   (comma-separated, e.g. `CORS_ORIGINS=http://localhost:3000,https://leadpilot-rootcare.vercel.app`),
   then restart or redeploy the API. Without this, the browser blocks the calls.

## Eval results

`public/evals.json` holds the eval table shown on the dashboard. It currently contains the
offline mock results. Step 5 replaces it with the real model test (same shape as
`api/evals/results.json`).

## Files

| Path | Purpose |
|---|---|
| `lib/api.ts` | Typed client for the public endpoints (`NEXT_PUBLIC_API_URL`) |
| `lib/labels.ts` | Stage names, journey text, action explanations |
| `components/ChatDemo.tsx` | Chat + live panel (session id per tab in `sessionStorage`) |
| `components/Dashboard.tsx` | KPIs, funnel, leads table, conversation drawer, eval table |
| `app/layout.tsx` | Header and footer (fictional-brand notice on every page) |
