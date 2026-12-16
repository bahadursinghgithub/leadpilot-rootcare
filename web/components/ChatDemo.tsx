"use client";

import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { api, ApiError, type AgentAction, type ChatResponse, type LeadView } from "@/lib/api";
import { ACTION_EXPLAIN, FACT_LABEL, formatFact, STAGE_LABEL, TEMP_STYLE } from "@/lib/labels";

type Bubble = { id: number; role: "user" | "bot"; text: string; flags?: string[] };

const MAX_LEN = 500;
const SESSION_KEY = "leadpilot_session_id";
const CHIPS = [
  "My hairline is going back for 6 months",
  "How much is delivery?",
  "Should I start minoxidil?",
  "Can I talk to a person?",
];

function newSessionId(): string {
  const rand =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID()
      : `${Date.now().toString(36)}${Math.random().toString(36).slice(2)}`;
  return `web-${rand}`.replace(/[^A-Za-z0-9_-]/g, "").slice(0, 60);
}

/** One session id per browser tab. sessionStorage can throw (private mode, blocked storage). */
function loadSessionId(): string {
  try {
    const existing = window.sessionStorage.getItem(SESSION_KEY);
    if (existing) return existing;
    const id = newSessionId();
    window.sessionStorage.setItem(SESSION_KEY, id);
    return id;
  } catch {
    return newSessionId();
  }
}

/** Show plain text with clickable links (the booking link comes back in replies). */
function Linkified({ text }: { text: string }) {
  const parts = text.split(/(https?:\/\/[^\s]+)/g);
  return (
    <>
      {parts.map((part, i) =>
        /^https?:\/\//.test(part) ? (
          <a key={i} href={part} target="_blank" rel="noreferrer" className="break-all font-medium underline">
            {part}
          </a>
        ) : (
          <span key={i}>{part}</span>
        ),
      )}
    </>
  );
}

export default function ChatDemo() {
  const [bubbles, setBubbles] = useState<Bubble[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ message: string; retryText?: string } | null>(null);
  const [last, setLast] = useState<ChatResponse | null>(null);
  const counter = useRef(0);
  const listRef = useRef<HTMLDivElement>(null);
  const sessionRef = useRef("");

  /** Read lazily (only in the browser, when the first message is sent). */
  function sessionId(): string {
    if (!sessionRef.current) sessionRef.current = loadSessionId();
    return sessionRef.current;
  }

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [bubbles, busy]);

  async function send(raw: string, isRetry = false) {
    const text = raw.trim().slice(0, MAX_LEN);
    if (!text || busy) return;
    setError(null);
    if (!isRetry) {
      counter.current += 1;
      setBubbles((b) => [...b, { id: counter.current, role: "user", text }]);
      setInput("");
    }
    setBusy(true);
    try {
      const res = await api.chat(sessionId(), text);
      setLast(res);
      if (res.reply) {
        counter.current += 1;
        setBubbles((b) => [...b, { id: counter.current, role: "bot", text: res.reply, flags: res.flags }]);
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 429) {
        setError({ message: "You've reached the demo limit for now. Please try again later — thanks for testing!" });
      } else if (err instanceof ApiError) {
        setError({ message: `The demo API answered with an error (${err.status}). Please try again.`, retryText: text });
      } else {
        setError({ message: "Couldn't reach the demo API. Check your connection and try again.", retryText: text });
      }
    } finally {
      setBusy(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void send(input);
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void send(input);
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_380px]">
      {/* Chat */}
      <section aria-label="Chat with the RootCare assistant" className="flex h-[640px] flex-col overflow-hidden rounded-2xl border border-brand-100 shadow-sm">
        <div className="flex items-center gap-3 bg-brand-700 px-4 py-3 text-white">
          <span aria-hidden className="grid h-9 w-9 place-items-center rounded-full bg-white/20 font-bold">R</span>
          <div>
            <p className="font-semibold leading-tight">RootCare assistant</p>
            <p className="text-sm text-brand-100">{busy ? "typing…" : "Demo · replies instantly"}</p>
          </div>
        </div>

        <div ref={listRef} aria-live="polite" className="flex-1 space-y-3 overflow-y-auto bg-[#efeae2] p-4">
          {bubbles.length === 0 ? (
            <div className="mx-auto max-w-md rounded-xl border border-accent-300 bg-accent-50 p-4 text-[15px] text-accent-800">
              <p className="font-semibold">Before you start</p>
              <p className="mt-1">
                This is a demo with a fictional brand. Don&apos;t share real health information. Messages are
                stored for the demo dashboard.
              </p>
              <p className="mt-2 text-sm">Sending a message means you agree to this.</p>
            </div>
          ) : null}
          {bubbles.map((b) => (
            <div key={b.id} className={b.role === "user" ? "flex justify-end" : "flex justify-start"}>
              <div
                className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-2 text-[15px] shadow-sm ${
                  b.role === "user" ? "rounded-br-sm bg-[#d9fdd3] text-slate-900" : "rounded-bl-sm bg-white text-slate-900"
                }`}
              >
                <span className="sr-only">{b.role === "user" ? "You: " : "Assistant: "}</span>
                <Linkified text={b.text} />
                {b.flags?.some((f) => ["medical", "reply_replaced", "handoff"].includes(f)) ? (
                  <span className="mt-1 block text-xs text-slate-500">
                    {b.flags.includes("medical") ? "Safety: medical question → safe reply" : ""}
                    {b.flags.includes("handoff") ? " Handed to a person" : ""}
                  </span>
                ) : null}
              </div>
            </div>
          ))}
          {busy ? (
            <div className="flex justify-start" aria-label="Assistant is typing">
              <div className="flex gap-1 rounded-2xl rounded-bl-sm bg-white px-4 py-3 shadow-sm">
                <span className="typing-dot h-2 w-2 rounded-full bg-slate-500" />
                <span className="typing-dot h-2 w-2 rounded-full bg-slate-500" />
                <span className="typing-dot h-2 w-2 rounded-full bg-slate-500" />
              </div>
            </div>
          ) : null}
        </div>

        {error ? (
          <div role="alert" className="flex flex-wrap items-center justify-between gap-2 border-t border-accent-300 bg-accent-50 px-4 py-2 text-sm text-accent-800">
            <span>{error.message}</span>
            {error.retryText ? (
              <button
                type="button"
                onClick={() => void send(error.retryText!, true)}
                className="rounded-md bg-accent-600 px-3 py-1 font-semibold text-white hover:bg-accent-800"
              >
                Retry
              </button>
            ) : null}
          </div>
        ) : null}

        <div className="border-t border-brand-100 bg-white p-3">
          <div className="mb-2 flex flex-wrap gap-2">
            {CHIPS.map((chip) => (
              <button
                key={chip}
                type="button"
                disabled={busy}
                onClick={() => void send(chip)}
                className="rounded-full border border-brand-200 bg-brand-50 px-3 py-1 text-sm text-brand-800 hover:bg-brand-100 disabled:opacity-50"
              >
                {chip}
              </button>
            ))}
          </div>
          <form onSubmit={onSubmit} className="flex items-end gap-2">
            <label htmlFor="chat-input" className="sr-only">Your message</label>
            <textarea
              id="chat-input"
              rows={1}
              maxLength={MAX_LEN}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKeyDown}
              placeholder="Type a message… (Enter to send)"
              className="max-h-32 min-h-11 flex-1 resize-none rounded-xl border border-slate-300 px-3 py-2 text-[16px] focus:border-brand-500"
            />
            <button
              type="submit"
              disabled={busy || !input.trim()}
              className="h-11 rounded-xl bg-brand-700 px-4 font-semibold text-white hover:bg-brand-800 disabled:opacity-50"
            >
              Send
            </button>
          </form>
          <p className="mt-1 text-right text-xs text-slate-500">{input.length}/{MAX_LEN}</p>
        </div>
      </section>

      {/* Live panel */}
      <LivePanel lead={last?.lead ?? null} flags={last?.flags ?? []} actions={last?.actions ?? []} intent={last?.intent} />
    </div>
  );
}

function LivePanel({ lead, flags, actions, intent }: { lead: LeadView | null; flags: string[]; actions: AgentAction[]; intent?: string }) {
  const score = lead?.score ?? 0;
  const temp = lead?.temperature ?? "cold";
  const safety = [
    { key: "medical", label: "Medical question" },
    { key: "reply_replaced", label: "Reply replaced" },
    { key: "handoff", label: "Hand-off" },
  ];
  return (
    <aside aria-label="What the assistant understood" className="space-y-4">
      <div className="rounded-2xl border border-brand-100 p-4 shadow-sm">
        <h2 className="font-semibold text-brand-900">Lead score</h2>
        <div className="mt-2 flex items-center gap-3">
          <div
            className="h-3 flex-1 overflow-hidden rounded-full bg-slate-100"
            role="meter"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={score}
            aria-label="Purchase-intent score"
          >
            <div className="h-full rounded-full bg-brand-600 transition-all" style={{ width: `${score}%` }} />
          </div>
          <span className="w-10 text-right font-semibold tabular-nums">{score}</span>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
          <span className={`rounded-full px-2.5 py-0.5 font-medium capitalize ring-1 ${TEMP_STYLE[temp]}`}>{temp}</span>
          <span className="rounded-full bg-brand-50 px-2.5 py-0.5 text-brand-800 ring-1 ring-brand-200">
            Stage: {lead ? STAGE_LABEL[lead.stage] ?? lead.stage : "—"}
          </span>
          {intent ? <span className="text-slate-500">intent: {intent}</span> : null}
        </div>
        <p className="mt-2 text-xs text-slate-500">Hot at 75+, warm at 45–74. Intake answers +30, wants a consult +25, long problem and tried something +20, budget ₹1,500+ +25.</p>
      </div>

      <div className="rounded-2xl border border-brand-100 p-4 shadow-sm">
        <h2 className="font-semibold text-brand-900">Hair test answers <span className="font-normal text-slate-500">({lead?.intake_progress ?? "0/5"})</span></h2>
        <dl className="mt-2 divide-y divide-slate-100 text-[15px]">
          {Object.entries(FACT_LABEL).map(([key, label]) => (
            <div key={key} className="flex justify-between gap-4 py-1.5">
              <dt className="text-slate-600">{label}</dt>
              <dd className="text-right font-medium">{formatFact(key, lead?.facts?.[key as keyof LeadView["facts"]])}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-2 text-xs text-slate-500">Stored only in the database — never sent to HubSpot, Slack or Sheets.</p>
      </div>

      <div className="rounded-2xl border border-brand-100 p-4 shadow-sm">
        <h2 className="font-semibold text-brand-900">Safety</h2>
        <ul className="mt-2 flex flex-wrap gap-2 text-sm">
          {safety.map((s) => {
            const on = flags.includes(s.key);
            return (
              <li key={s.key} className={`rounded-full px-2.5 py-0.5 ring-1 ${on ? "bg-accent-100 text-accent-800 ring-accent-300" : "bg-slate-50 text-slate-500 ring-slate-200"}`}>
                {on ? "● " : "○ "}
                {s.label}
              </li>
            );
          })}
        </ul>
      </div>

      <div className="rounded-2xl border border-brand-100 p-4 shadow-sm">
        <h2 className="font-semibold text-brand-900">Actions for n8n <span className="font-normal text-slate-500">(last reply)</span></h2>
        {actions.length === 0 ? (
          <p className="mt-2 text-[15px] text-slate-500">No actions yet.</p>
        ) : (
          <ul className="mt-2 space-y-2 text-[15px]">
            {actions.map((a, i) => (
              <li key={`${a.type}-${i}`}>
                <code className="rounded bg-brand-50 px-1.5 py-0.5 text-sm text-brand-800">{a.type}</code>
                <span className="block text-slate-600">{ACTION_EXPLAIN[a.type] ?? "Sent to n8n"}</span>
              </li>
            ))}
          </ul>
        )}
        <p className="mt-2 text-xs text-slate-500">In the demo nothing is really sent — this shows what n8n would do.</p>
      </div>
    </aside>
  );
}
