import type { Metadata } from "next";
import Dashboard from "@/components/Dashboard";

export const metadata: Metadata = { title: "Dashboard — LeadPilot for RootCare" };

export default function DashboardPage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-10">
      <h1 className="text-2xl font-bold text-brand-900 md:text-3xl">Demo dashboard</h1>
      <p className="mt-2 max-w-3xl text-slate-700">
        Read-only view of the chats from this website (demo data only — never real customers).
      </p>
      <div className="mt-6">
        <Dashboard />
      </div>
    </div>
  );
}
