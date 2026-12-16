import type { Metadata } from "next";
import ChatDemo from "@/components/ChatDemo";

export const metadata: Metadata = { title: "Live demo — LeadPilot for RootCare" };

export default function TryPage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-10">
      <h1 className="text-2xl font-bold text-brand-900 md:text-3xl">Chat with the RootCare assistant</h1>
      <p className="mt-2 max-w-3xl text-slate-700">
        Try the hair-test questions, ask about delivery or price, or try to get medical advice. The panel shows
        what the assistant understood and what it would tell the team.
      </p>
      <div className="mt-6">
        <ChatDemo />
      </div>
    </div>
  );
}
