import Link from "next/link";
import HeroScene from "@/components/HeroScene";
import ProjectCard from "@/components/ProjectCard";
import {
  CASE_STUDIES,
  CERTIFICATIONS,
  EDUCATION,
  EXPERIENCE,
  PROFILE,
  PROJECTS,
  SKILLS,
  STATS,
} from "@/lib/profile";

const SERVICES = [
  {
    title: "Data preparation",
    text: "Alteryx workflows and SQL Server queries that clean, blend and standardise data from many sources, every month, without manual work.",
    tools: "Alteryx · SQL Server · Oracle",
  },
  {
    title: "Dashboards",
    text: "Power BI and Tableau dashboards built around the decisions people make, from HR leaders to government teams.",
    tools: "Power BI · Tableau · Excel",
  },
  {
    title: "Analysis & AI automation",
    text: "Python and statistics to find trends and predict outcomes, and now AI assistants that act on the data.",
    tools: "Python · SAS · LLM APIs · n8n",
  },
];

function SectionTitle({ id, eyebrow, title }: { id: string; eyebrow: string; title: string }) {
  return (
    <div className="mb-8">
      <p className="text-sm font-semibold uppercase tracking-wider text-teal-700">{eyebrow}</p>
      <h2 id={id} className="mt-1 text-3xl font-bold text-slate-900">{title}</h2>
    </div>
  );
}

export default function Home() {
  return (
    <>
      {/* Hero with the 3D data landscape */}
      <section aria-labelledby="hero" className="relative isolate overflow-hidden bg-[#0b1220] text-white">
        <div className="absolute inset-0 -z-10 bg-[radial-gradient(ellipse_at_70%_40%,#13315c_0%,#0b1220_65%)]" />
        <div className="absolute inset-0 -z-10 opacity-90 md:left-[35%]">
          <HeroScene />
        </div>
        <div className="pointer-events-none absolute inset-0 -z-10 bg-gradient-to-r from-[#0b1220] via-[#0b1220]/70 to-transparent md:via-[#0b1220]/40" />
        <div className="mx-auto max-w-6xl px-4 pb-16 pt-20 md:pb-24 md:pt-28">
          <p className="inline-flex items-center gap-2 rounded-full border border-teal-400/30 bg-teal-400/10 px-3 py-1 text-sm text-teal-200">
            <span aria-hidden className="h-2 w-2 rounded-full bg-teal-400" />
            {PROFILE.title} · {PROFILE.location}
          </p>
          <h1 id="hero" className="mt-5 max-w-2xl text-4xl font-bold leading-tight md:text-6xl">
            {PROFILE.name}
          </h1>
          <p className="mt-4 max-w-xl text-xl text-slate-200 md:text-2xl">{PROFILE.headline}</p>
          <p className="mt-4 max-w-xl text-slate-300">{PROFILE.intro}</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link href="/projects" className="rounded-lg bg-teal-400 px-5 py-3 font-semibold text-[#0b1220] hover:bg-teal-300">
              View projects
            </Link>
            <Link href="/#contact" className="rounded-lg border border-white/25 px-5 py-3 font-semibold text-white hover:bg-white/10">
              Contact me
            </Link>
          </div>
          <dl className="mt-14 grid max-w-3xl grid-cols-2 gap-4 md:grid-cols-4">
            {STATS.map((s) => (
              <div key={s.label} className="flex flex-col rounded-xl border border-white/10 bg-white/5 p-4 backdrop-blur-sm">
                <dt className="text-sm text-slate-300">{s.label}</dt>
                <dd className="order-first text-3xl font-bold text-amber-300">{s.value}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      {/* What I do */}
      <section aria-labelledby="what-title" className="mx-auto max-w-6xl px-4 py-16">
        <SectionTitle id="what-title" eyebrow="What I do" title="From raw data to decisions" />
        <div className="grid gap-5 md:grid-cols-3">
          {SERVICES.map((s, i) => (
            <div key={s.title} className="tilt rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <span className="text-sm font-bold text-amber-600">0{i + 1}</span>
              <h3 className="mt-2 text-xl font-semibold text-slate-900">{s.title}</h3>
              <p className="mt-2 text-slate-600">{s.text}</p>
              <p className="mt-4 text-sm font-medium text-teal-700">{s.tools}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Projects */}
      <section aria-labelledby="projects-title" className="bg-white">
        <div className="mx-auto max-w-6xl px-4 py-16">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <SectionTitle id="projects-title" eyebrow="Projects" title="Things you can open and try" />
            <Link href="/projects" className="mb-8 font-semibold text-teal-700 hover:underline">All projects →</Link>
          </div>
          <div className="grid gap-6">
            {PROJECTS.map((p) => (
              <ProjectCard key={p.slug} project={p} />
            ))}
          </div>
        </div>
      </section>

      {/* Client work */}
      <section id="work" aria-labelledby="work-title" className="mx-auto max-w-6xl scroll-mt-16 px-4 py-16">
        <SectionTitle id="work-title" eyebrow="Client work" title="Analytics I have delivered" />
        <p className="-mt-4 mb-8 max-w-3xl text-slate-600">
          These were built for employers and their clients, so the data and dashboards stay private. Here is what each one solved.
        </p>
        <div className="grid gap-5 md:grid-cols-2">
          {CASE_STUDIES.map((c) => (
            <article key={c.title} className="tilt flex flex-col rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <h3 className="text-lg font-semibold text-slate-900">{c.title}</h3>
              <dl className="mt-3 space-y-2 text-[15px]">
                <div><dt className="inline font-semibold text-slate-800">Problem: </dt><dd className="inline text-slate-600">{c.problem}</dd></div>
                <div><dt className="inline font-semibold text-slate-800">What I built: </dt><dd className="inline text-slate-600">{c.work}</dd></div>
                <div><dt className="inline font-semibold text-slate-800">Result: </dt><dd className="inline text-slate-600">{c.result}</dd></div>
              </dl>
              <ul className="mt-auto flex flex-wrap gap-2 pt-4" aria-label="Tools">
                {c.tools.map((t) => (
                  <li key={t} className="rounded-full bg-slate-100 px-3 py-1 text-sm text-slate-700">{t}</li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      </section>

      {/* Experience + skills */}
      <section id="experience" aria-labelledby="experience-title" className="scroll-mt-16 bg-white">
        <div className="mx-auto grid max-w-6xl gap-12 px-4 py-16 lg:grid-cols-2">
          <div>
            <SectionTitle id="experience-title" eyebrow="Experience" title="Where I have worked" />
            <ol className="relative border-l-2 border-teal-200 pl-6">
              {EXPERIENCE.map((e) => (
                <li key={e.company} className="relative mb-7 last:mb-0">
                  <span aria-hidden className="absolute -left-[33px] top-1.5 h-4 w-4 rounded-full border-4 border-white bg-teal-500 shadow" />
                  <p className="text-sm text-slate-500">{e.period}</p>
                  <h3 className="font-semibold text-slate-900">{e.role}</h3>
                  <p className="text-slate-600">{e.company}</p>
                </li>
              ))}
            </ol>
            <div className="mt-10 grid gap-4 sm:grid-cols-2">
              <div className="rounded-xl border border-slate-200 p-4">
                <h3 className="font-semibold text-slate-900">Certifications</h3>
                <ul className="mt-2 space-y-1 text-[15px] text-slate-600">
                  {CERTIFICATIONS.map((c) => <li key={c}>✓ {c}</li>)}
                </ul>
              </div>
              <div className="rounded-xl border border-slate-200 p-4">
                <h3 className="font-semibold text-slate-900">Education</h3>
                <p className="mt-2 text-[15px] text-slate-600">{EDUCATION.degree}</p>
                <p className="text-sm text-slate-500">{EDUCATION.school} · {EDUCATION.period}</p>
              </div>
            </div>
          </div>
          <div>
            <SectionTitle id="skills-title" eyebrow="Skills" title="Tools I use every day" />
            <div className="grid gap-4 sm:grid-cols-2">
              {SKILLS.map((s) => (
                <div key={s.group} className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                  <h3 className="font-semibold text-slate-900">{s.group}</h3>
                  <ul className="mt-2 flex flex-wrap gap-2">
                    {s.items.map((i) => (
                      <li key={i} className="rounded-md bg-white px-2.5 py-1 text-sm text-slate-700 shadow-sm">{i}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Contact */}
      <section id="contact" aria-labelledby="contact-title" className="scroll-mt-16 bg-[#0b1220] text-white">
        <div className="mx-auto max-w-6xl px-4 py-16 text-center">
          <h2 id="contact-title" className="text-3xl font-bold">Let&apos;s work with your data</h2>
          <p className="mx-auto mt-3 max-w-xl text-slate-300">
            Open to Data Analyst, BI and analytics automation roles in Bengaluru or remote.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-3">
            {PROFILE.email ? (
              <a href={`mailto:${PROFILE.email}`} className="rounded-lg bg-teal-400 px-5 py-3 font-semibold text-[#0b1220] hover:bg-teal-300">
                Email me
              </a>
            ) : null}
            {PROFILE.linkedin ? (
              <a href={PROFILE.linkedin} className="rounded-lg border border-white/25 px-5 py-3 font-semibold hover:bg-white/10">
                LinkedIn
              </a>
            ) : null}
            <a href={PROFILE.github} className="rounded-lg border border-white/25 px-5 py-3 font-semibold hover:bg-white/10">
              GitHub
            </a>
          </div>
        </div>
      </section>
    </>
  );
}
