import Image from "next/image";
import Link from "next/link";
import { JOURNEY } from "@/lib/labels";
import { LEADPILOT_DASHBOARD, LEADPILOT_TRY } from "@/lib/routes";

const LOOM_URL = process.env.NEXT_PUBLIC_LOOM_URL || "";
const GITHUB_URL = process.env.NEXT_PUBLIC_GITHUB_URL || "";

const STACK = [
  ["Agent API", "Python 3.12 · FastAPI · pydantic · uv"],
  ["Main AI", "Claude Haiku 5.5 with a forced structured-output tool call"],
  ["Fallback + model test", "Gemini · Groq (Meta Llama) via the OpenAI-compatible SDK"],
  ["Knowledge base", "RAG with local embeddings (no paid vector service)"],
  ["Database", "Supabase Postgres + pgvector"],
  ["Workflows", "n8n (self-hosted): WhatsApp, HubSpot, Slack, Calendly, Razorpay, Notion, Gmail, Sheets"],
  ["Website", "Next.js · TypeScript · Tailwind on AWS Amplify"],
  ["Hosting", "Oracle Always Free VM · Docker Compose · Caddy (HTTPS)"],
  ["Quality", "100 automated tests · 30 eval conversations incl. 8 medical traps"],
];

function loomEmbed(url: string): string {
  return url.replace("loom.com/share/", "loom.com/embed/");
}

export default function LeadPilotHome() {
  return (
    <>
      <section className="bg-gradient-to-b from-brand-50 to-white">
        <div className="mx-auto max-w-6xl px-4 py-16 md:py-24">
          <p className="mb-3 inline-block rounded-full bg-accent-100 px-3 py-1 text-sm font-medium text-accent-800">
            Portfolio demo · fictional brand
          </p>
          <h1 className="max-w-3xl text-3xl font-bold leading-tight text-brand-900 md:text-5xl">
            LeadPilot — an AI assistant that turns hair-test sign-ups into consultations, orders and refills.
          </h1>
          <p className="mt-5 max-w-2xl text-lg text-slate-700">
            Built for RootCare, a made-up Indian hair-care brand. It chats on WhatsApp and the website,
            asks the hair-test questions, answers common questions, books a free doctor consultation and
            never gives medical advice.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              href={LEADPILOT_TRY}
              className="rounded-lg bg-brand-700 px-5 py-3 font-semibold text-white shadow-sm hover:bg-brand-800"
            >
              Try the live demo
            </Link>
            <Link
              href={LEADPILOT_DASHBOARD}
              className="rounded-lg border border-brand-300 bg-white px-5 py-3 font-semibold text-brand-800 hover:bg-brand-50"
            >
              See the dashboard
            </Link>
          </div>
        </div>
      </section>

      <section aria-labelledby="journey" className="mx-auto max-w-6xl px-4 py-14">
        <h2 id="journey" className="text-2xl font-bold text-brand-900">The customer journey, in 6 stages</h2>
        <ol className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
          {JOURNEY.map((step, i) => (
            <li key={step.key} className="relative rounded-xl border border-brand-100 bg-white p-4 shadow-sm">
              <span className="grid h-8 w-8 place-items-center rounded-full bg-brand-700 text-sm font-bold text-white">
                {i + 1}
              </span>
              <h3 className="mt-3 font-semibold text-brand-800">{step.title}</h3>
              <p className="mt-1 text-[15px] text-slate-600">{step.text}</p>
            </li>
          ))}
        </ol>
        <p className="mt-4 text-[15px] text-slate-600">
          Always on: daily report, error alerts, cost per lead, safety checks on every reply.
        </p>
      </section>

      <section aria-labelledby="architecture" className="bg-brand-50/60">
        <div className="mx-auto max-w-6xl px-4 py-14">
          <h2 id="architecture" className="text-2xl font-bold text-brand-900">How it fits together</h2>
          <p className="mt-2 max-w-3xl text-slate-700">
            n8n moves data between tools. All business rules — scoring, timing and medical safety — live in a
            tested Python API. Health details stay in the database; HubSpot, Slack and Sheets only see stage,
            score and contact.
          </p>
          <Image
            src="/architecture.png"
            alt="Architecture: lead channels go through Caddy to n8n, which calls the FastAPI agent. The agent uses Supabase and Claude, with Gemini and Groq as fallback. n8n updates HubSpot, Slack, Calendly, payments, Notion, Gmail and Sheets. The demo website calls the agent's public endpoints."
            width={2800}
            height={1560}
            className="mt-6 h-auto w-full rounded-xl border border-brand-100 bg-white"
            priority={false}
          />
        </div>
      </section>

      {LOOM_URL ? (
        <section aria-labelledby="video" className="mx-auto max-w-6xl px-4 py-14">
          <h2 id="video" className="text-2xl font-bold text-brand-900">5-minute walkthrough</h2>
          <div className="mt-6 aspect-video overflow-hidden rounded-xl border border-brand-100">
            <iframe
              src={loomEmbed(LOOM_URL)}
              title="LeadPilot walkthrough video"
              allowFullScreen
              className="h-full w-full"
            />
          </div>
        </section>
      ) : null}

      <section aria-labelledby="stack" className="mx-auto max-w-6xl px-4 py-14">
        <h2 id="stack" className="text-2xl font-bold text-brand-900">Tech stack</h2>
        <dl className="mt-6 grid gap-x-8 gap-y-3 md:grid-cols-2">
          {STACK.map(([k, v]) => (
            <div key={k} className="border-b border-brand-100 pb-3">
              <dt className="font-semibold text-brand-800">{k}</dt>
              <dd className="text-slate-700">{v}</dd>
            </div>
          ))}
        </dl>
        {GITHUB_URL ? (
          <a
            href={GITHUB_URL}
            className="mt-8 inline-block rounded-lg border border-brand-300 px-5 py-3 font-semibold text-brand-800 hover:bg-brand-50"
          >
            View the code on GitHub
          </a>
        ) : null}
      </section>
    </>
  );
}
