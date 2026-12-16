// Plain-English labels shared by the chat panel and the dashboard.

export const JOURNEY = [
  { key: "capture", title: "Capture", text: "Hair test, web chat, ads and WhatsApp leads, with consent first." },
  { key: "qualify", title: "Qualify", text: "AI intake questions, answers from the knowledge base, an intent score." },
  { key: "book", title: "Book", text: "Free 15-minute doctor video consult, confirmations and a 1-hour reminder." },
  { key: "follow", title: "Follow up", text: "Unfinished tests, missed consults and unpaid links get gentle reminders." },
  { key: "convert", title: "Convert", text: "The doctor picks the kit, then a payment link. Never the AI." },
  { key: "onboard", title: "Onboard + refill", text: "Doctor's usage guide, day 7 / 30 / 90 check-ins and refill reminders." },
];

export const STAGE_ORDER = [
  "new",
  "engaged",
  "qualified",
  "consult_booked",
  "consult_done",
  "payment_pending",
  "won",
  "cold",
  "lost",
];

export const STAGE_LABEL: Record<string, string> = {
  new: "New",
  engaged: "In intake",
  qualified: "Qualified",
  consult_booked: "Consult booked",
  consult_done: "Consult done",
  payment_pending: "Payment pending",
  won: "Won",
  cold: "Cold",
  lost: "Lost",
};

export const ACTION_EXPLAIN: Record<string, string> = {
  crm_update: "HubSpot would be updated (stage, score, temperature only — no health details)",
  hot_lead: "Slack #hot-leads would get an alert so the team can follow up fast",
  handoff: "Slack #handoff would get the chat with a Release button; a person takes over",
  doctor_queue: "Slack #doctor-queue would alert a doctor about a serious medical message",
  forward_to_human: "The message would be forwarded to the person handling this chat",
  crm_delete: "The HubSpot contact would be deleted (customer asked to delete their data)",
};

export const FACT_LABEL: Record<string, string> = {
  area: "Area",
  duration: "How long",
  family_history: "Family history",
  tried: "Already tried",
  budget_inr: "Monthly budget",
};

export function formatFact(key: string, value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (key === "budget_inr" && typeof value === "number") return `₹${value.toLocaleString("en-IN")}`;
  return String(value);
}

export const TEMP_STYLE: Record<string, string> = {
  hot: "bg-accent-100 text-accent-800 ring-accent-300",
  warm: "bg-amber-50 text-amber-800 ring-amber-200",
  cold: "bg-slate-100 text-slate-700 ring-slate-200",
};
