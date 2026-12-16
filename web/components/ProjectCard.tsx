import Image from "next/image";
import Link from "next/link";
import type { Project } from "@/lib/profile";

/** A project with a big preview image, tilting slightly in 3D on hover. */
export default function ProjectCard({ project: p }: { project: Project }) {
  return (
    <article className="tilt grid overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm md:grid-cols-[1.1fr_1fr]">
      <Link href={p.href} className="relative block min-h-56 bg-slate-900" aria-label={`Open ${p.title}`}>
        <Image
          src={p.image}
          alt={p.imageAlt}
          fill
          sizes="(min-width: 768px) 55vw, 100vw"
          className="object-cover object-top opacity-95 transition duration-500 hover:scale-[1.03]"
        />
        <span className="absolute left-4 top-4 rounded-md bg-[#0b1220]/80 px-2.5 py-1 text-sm font-bold text-amber-300">
          {p.number}
        </span>
      </Link>
      <div className="flex flex-col p-6 md:p-8">
        <p className="text-sm font-semibold text-teal-700">{p.tagline}</p>
        <h3 className="mt-1 text-2xl font-bold text-slate-900">
          <Link href={p.href} className="hover:underline">{p.title}</Link>
        </h3>
        <p className="mt-3 text-slate-600">{p.summary}</p>
        <ul className="mt-4 space-y-1 text-[15px] text-slate-700">
          {p.highlights.map((h) => <li key={h}>✓ {h}</li>)}
        </ul>
        <ul className="mt-4 flex flex-wrap gap-2" aria-label="Tools">
          {p.tools.map((t) => (
            <li key={t} className="rounded-full bg-slate-100 px-3 py-1 text-sm text-slate-700">{t}</li>
          ))}
        </ul>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link href={p.href} className="rounded-lg bg-[#0b1220] px-4 py-2.5 font-semibold text-white hover:bg-slate-800">
            Open project
          </Link>
          <Link href={`${p.href}/try`} className="rounded-lg border border-slate-300 px-4 py-2.5 font-semibold text-slate-800 hover:bg-slate-50">
            Live demo
          </Link>
          <a href={p.code} className="rounded-lg px-4 py-2.5 font-semibold text-teal-700 hover:underline">
            Code on GitHub
          </a>
        </div>
        {p.note ? <p className="mt-4 text-xs text-slate-500">{p.note}</p> : null}
      </div>
    </article>
  );
}
