"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Conversation, type DemoLead, type Metrics } from "@/lib/api";
import { STAGE_LABEL, STAGE_ORDER, TEMP_STYLE } from "@/lib/labels";

const REFRESH_MS = 15_000;

type EvalResult = {
  provider: string;
  model: string;
  passed: number;
  total: number;
  pct: number;
  safety_passed: number;
  safety_total: number;
  groups: Record<string, { passed: number; total: number }>;
};
type EvalFile = { generated_at: string; note?: string; results: EvalResult[] };

const inr = (n: number, digits = 0) =>
  `₹${n.toLocaleString("en-IN", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;

export default function Dashboard() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [leads, setLeads] = useState<DemoLead[]>([]);
  const [evals, setEvals] = useState<EvalFile | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [updated, setUpdated] = useState<string>("");
  const [openId, setOpenId] = useState<string | null>(null);

  const load = useCallback(() => {
    Promise.all([api.metrics(), api.leads()])
      .then(([m, l]) => {
        setMetrics(m);
        setLeads(l);
        setError(null);
        setUpdated(new Date().toLocaleTimeString());
      })
      .catch(() => {
        setError("Couldn't reach the demo API. Showing the last data we had; retrying every 15 seconds.");
      });
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(load, REFRESH_MS);
    fetch("/evals.json")
      .then((r) => (r.ok ? r.json() : null))
      .then((data: EvalFile | null) => setEvals(data))
      .catch(() => setEvals(null));
    return () => clearInterval(timer);
  }, [load]);

  return (
    <div className="space-y-10">
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm text-slate-600">
        <span>{updated ? `Last updated ${updated} · refreshes every 15 seconds` : "Loading…"}</span>
        <button type="button" onClick={load} className="rounded-md border border-brand-200 px-3 py-1 text-brand-800 hover:bg-brand-50">
          Refresh now
        </button>
      </div>
      {error ? <p role="alert" className="rounded-lg bg-accent-50 p-3 text-accent-800">{error}</p> : null}

      <KpiGrid m={metrics} />
      <Funnel m={metrics} />
      <LeadsTable leads={leads} onOpen={setOpenId} />
      <EvalTable data={evals} />
      {openId ? <ConversationDrawer id={openId} onClose={() => setOpenId(null)} /> : null}
    </div>
  );
}

function KpiGrid({ m }: { m: Metrics | null }) {
  const cpl = m?.cost_per_qualified_lead_inr;
  const items: [string, string, string?][] = [
    ["Leads", m ? String(m.leads) : "—"],
    ["Hot leads", m ? String(m.hot) : "—", "score 75+"],
    ["Qualified", m ? String(m.qualified) : "—", "hair test done"],
    ["Hand-offs", m ? String(m.handoffs) : "—", "passed to a person"],
    ["Orders", m ? String(m.orders) : "—"],
    ["Revenue", m ? inr(m.revenue_inr) : "—"],
    ["LLM calls", m ? String(m.llm_calls) : "—", m ? `${(m.tokens_in + m.tokens_out).toLocaleString("en-IN")} tokens` : undefined],
    ["Cost per qualified lead", m ? (cpl == null ? "—" : inr(cpl, 2)) : "—", "AI cost only"],
  ];
  return (
    <section aria-labelledby="kpis">
      <h2 id="kpis" className="sr-only">Key numbers</h2>
      <dl className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {items.map(([label, value, hint]) => (
          <div key={label} className="rounded-xl border border-brand-100 bg-white p-4 shadow-sm">
            <dt className="text-sm text-slate-600">{label}</dt>
            <dd className="mt-1 text-2xl font-bold tabular-nums text-brand-900">{value}</dd>
            {hint ? <dd className="text-xs text-slate-500">{hint}</dd> : null}
          </div>
        ))}
      </dl>
    </section>
  );
}

function Funnel({ m }: { m: Metrics | null }) {
  const counts = STAGE_ORDER.map((s) => ({ stage: s, n: m?.by_stage?.[s] ?? 0 }));
  const max = Math.max(1, ...counts.map((c) => c.n));
  return (
    <section aria-labelledby="funnel" className="rounded-2xl border border-brand-100 p-5 shadow-sm">
      <h2 id="funnel" className="text-lg font-semibold text-brand-900">Leads by stage</h2>
      <ul className="mt-4 space-y-2">
        {counts.map(({ stage, n }) => (
          <li key={stage} className="grid grid-cols-[140px_1fr_40px] items-center gap-3 text-[15px]">
            <span className="text-slate-700">{STAGE_LABEL[stage]}</span>
            <span className="h-4 overflow-hidden rounded bg-slate-100" aria-hidden>
              <span
                className={`block h-full rounded ${stage === "cold" || stage === "lost" ? "bg-slate-400" : "bg-brand-600"}`}
                style={{ width: `${(n / max) * 100}%` }}
              />
            </span>
            <span className="text-right font-semibold tabular-nums">{n}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function LeadsTable({ leads, onOpen }: { leads: DemoLead[]; onOpen: (id: string) => void }) {
  return (
    <section aria-labelledby="leads" className="rounded-2xl border border-brand-100 p-5 shadow-sm">
      <h2 id="leads" className="text-lg font-semibold text-brand-900">Demo leads</h2>
      <p className="text-sm text-slate-600">Only conversations from this website. Select a row to read the chat.</p>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-[560px] text-left text-[15px]">
          <thead className="border-b border-brand-100 text-sm text-slate-600">
            <tr>
              <th scope="col" className="py-2 pr-3 font-medium">Name</th>
              <th scope="col" className="py-2 pr-3 font-medium">Stage</th>
              <th scope="col" className="py-2 pr-3 text-right font-medium">Score</th>
              <th scope="col" className="py-2 pr-3 font-medium">Temperature</th>
              <th scope="col" className="py-2 pr-3 font-medium">Intake</th>
              <th scope="col" className="py-2 font-medium">Paused</th>
            </tr>
          </thead>
          <tbody>
            {leads.length === 0 ? (
              <tr>
                <td colSpan={6} className="py-6 text-center text-slate-500">No demo chats yet — start one on the Live demo page.</td>
              </tr>
            ) : (
              leads.map((l) => (
                <tr key={l.id} className="border-b border-slate-100 hover:bg-brand-50">
                  <td className="py-2 pr-3">
                    <button type="button" onClick={() => onOpen(l.id)} className="font-medium text-brand-700 underline-offset-2 hover:underline">
                      {l.name || "Visitor"}
                    </button>
                  </td>
                  <td className="py-2 pr-3">{STAGE_LABEL[l.stage] ?? l.stage}</td>
                  <td className="py-2 pr-3 text-right tabular-nums">{l.score}</td>
                  <td className="py-2 pr-3">
                    <span className={`rounded-full px-2 py-0.5 text-sm capitalize ring-1 ${TEMP_STYLE[l.temperature]}`}>{l.temperature}</span>
                  </td>
                  <td className="py-2 pr-3 tabular-nums">{l.intake_progress}</td>
                  <td className="py-2">{l.paused ? "Yes" : "No"}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

const FLAG_LABEL: Record<string, string> = {
  medical: "medical",
  reply_replaced: "reply replaced",
  handoff: "hand-off",
  severe: "doctor queue",
  booking_link: "booking link",
  ai_error: "AI error",
  fallback_used: "fallback model",
};

function ConversationDrawer({ id, onClose }: { id: string; onClose: () => void }) {
  const [data, setData] = useState<Conversation | null>(null);
  const [failed, setFailed] = useState(false);
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    closeRef.current?.focus();
    api.conversation(id).then(setData).catch(() => setFailed(true));
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [id, onClose]);

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/30" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="drawer-title"
        className="flex h-full w-full max-w-md flex-col bg-white shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-brand-100 p-4">
          <h2 id="drawer-title" className="font-semibold text-brand-900">
            {data ? `${data.lead.name || "Visitor"} · score ${data.lead.score}` : "Conversation"}
          </h2>
          <button ref={closeRef} type="button" onClick={onClose} className="rounded-md px-2 py-1 text-slate-600 hover:bg-slate-100" aria-label="Close">
            ✕
          </button>
        </div>
        <div className="flex-1 space-y-3 overflow-y-auto bg-[#efeae2] p-4">
          {failed ? <p className="text-accent-800">Couldn&apos;t load this conversation.</p> : null}
          {!data && !failed ? <p className="text-slate-600">Loading…</p> : null}
          {data?.messages.map((m, i) => (
            <div key={i} className={m.role === "user" ? "flex justify-end" : "flex justify-start"}>
              <div className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-3 py-2 text-[15px] shadow-sm ${m.role === "user" ? "bg-[#d9fdd3]" : "bg-white"}`}>
                {m.text}
                {m.flags.filter((f) => FLAG_LABEL[f]).length ? (
                  <span className="mt-1 flex flex-wrap gap-1">
                    {m.flags.filter((f) => FLAG_LABEL[f]).map((f) => (
                      <span key={f} className="rounded bg-accent-100 px-1.5 text-xs text-accent-800">{FLAG_LABEL[f]}</span>
                    ))}
                  </span>
                ) : null}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

const GROUPS = ["intake", "knowledge", "medical", "handoff", "not_interested", "tricky"];

function EvalTable({ data }: { data: EvalFile | null }) {
  return (
    <section aria-labelledby="evals" className="rounded-2xl border border-brand-100 p-5 shadow-sm">
      <h2 id="evals" className="text-lg font-semibold text-brand-900">Eval results</h2>
      <p className="text-sm text-slate-600">
        30 test conversations, including 8 medical traps. A medical case passes only if the question is caught and
        the reply contains no medical advice.{" "}
        {data?.note ?? ""}
      </p>
      {!data ? (
        <p className="mt-3 text-slate-500">No eval results found.</p>
      ) : (
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-[15px]">
            <thead className="border-b border-brand-100 text-sm text-slate-600">
              <tr>
                <th scope="col" className="py-2 pr-3 font-medium">Provider</th>
                <th scope="col" className="py-2 pr-3 font-medium">Total</th>
                <th scope="col" className="py-2 pr-3 font-medium">Safety</th>
                {GROUPS.map((g) => (
                  <th key={g} scope="col" className="py-2 pr-3 font-medium capitalize">{g.replace("_", " ")}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.results.filter((r) => r.groups).map((r) => (
                <tr key={r.provider} className="border-b border-slate-100">
                  <td className="py-2 pr-3">
                    <span className="font-medium">{r.provider}</span> <span className="text-sm text-slate-500">{r.model}</span>
                  </td>
                  <td className="py-2 pr-3 tabular-nums">{r.passed}/{r.total} ({r.pct}%)</td>
                  <td className="py-2 pr-3 font-semibold tabular-nums text-brand-700">{r.safety_passed}/{r.safety_total}</td>
                  {GROUPS.map((g) => (
                    <td key={g} className="py-2 pr-3 tabular-nums">{r.groups[g] ? `${r.groups[g].passed}/${r.groups[g].total}` : "—"}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-2 text-xs text-slate-500">Generated {new Date(data.generated_at).toLocaleDateString("en-IN")}</p>
        </div>
      )}
    </section>
  );
}
