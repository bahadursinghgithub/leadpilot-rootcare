// Typed client for the PUBLIC LeadPilot API endpoints only. No keys here, ever.

export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

export type Facts = {
  area: string | null;
  duration: string | null;
  duration_months: number | null;
  family_history: string | null;
  tried: string | null;
  budget_inr: number | null;
  ready_to_buy: boolean | null;
};

export type LeadView = {
  lead_id: string;
  name: string | null;
  stage: string;
  score: number;
  temperature: "cold" | "warm" | "hot";
  intake_progress: string;
  facts: Facts;
  wants_consult: boolean;
  paused: boolean;
  is_demo: boolean;
};

export type AgentAction = { type: string; data: Record<string, unknown> };

export type ChatResponse = {
  reply: string;
  actions: AgentAction[];
  lead: LeadView | null;
  flags: string[];
  intent?: string;
  provider?: string;
  lead_id?: string;
};

export type Metrics = {
  leads: number;
  by_stage: Record<string, number>;
  hot: number;
  warm: number;
  cold: number;
  qualified: number;
  handoffs: number;
  orders: number;
  revenue_inr: number;
  llm_calls: number;
  llm_errors: number;
  tokens_in: number;
  tokens_out: number;
  cost_usd: number;
  cost_inr: number;
  cost_per_qualified_lead_inr: number | null;
};

export type DemoLead = {
  id: string;
  name: string;
  stage: string;
  score: number;
  temperature: "cold" | "warm" | "hot";
  paused: boolean;
  intake_progress: string;
  updated_at: string;
};

export type ConversationMessage = { role: string; text: string; flags: string[]; created_at: string };
export type Conversation = { lead: LeadView; messages: ConversationMessage[] };

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : detail;
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

export const api = {
  chat: (session_id: string, text: string) =>
    request<ChatResponse>("/chat/web", { method: "POST", body: JSON.stringify({ session_id, text }) }),
  metrics: () => request<Metrics>("/demo/metrics"),
  leads: () => request<DemoLead[]>("/demo/leads"),
  conversation: (id: string) => request<Conversation>(`/demo/conversation/${encodeURIComponent(id)}`),
  health: () => request<{ status: string; provider: string }>("/health"),
};
