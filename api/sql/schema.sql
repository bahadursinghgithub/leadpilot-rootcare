-- LeadPilot schema for Supabase Postgres. Run once in the Supabase SQL editor.
-- Health facts live ONLY here (leads.facts). Never copy them to HubSpot, Slack, Sheets or Notion.

create extension if not exists vector;

create table if not exists leads (
  id uuid primary key,
  channel text not null default 'whatsapp',
  phone text unique,
  email text,
  name text,
  session_id text unique,
  source text not null default 'unknown',
  is_demo boolean not null default false,
  consent text not null default 'pending',
  opted_out boolean not null default false,
  paused boolean not null default false,
  stage text not null default 'new',
  score int not null default 0,
  temperature text not null default 'cold',
  wants_consult boolean not null default false,
  facts jsonb not null default '{}'::jsonb,
  booking_link_sent boolean not null default false,
  hot_alert_sent boolean not null default false,
  followups_sent jsonb not null default '[]'::jsonb,
  checkins_sent jsonb not null default '[]'::jsonb,
  consult_at timestamptz,
  consult_status text,
  payment_link_sent_at timestamptz,
  paid_at timestamptz,
  kit text,
  amount_inr int,
  last_inbound_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists leads_email_idx on leads (email);
create index if not exists leads_demo_idx on leads (is_demo, updated_at desc);

create table if not exists messages (
  id uuid primary key,
  lead_id uuid not null references leads(id) on delete cascade,
  role text not null,
  text text not null,
  flags jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now()
);
create index if not exists messages_lead_idx on messages (lead_id, created_at);

create table if not exists llm_calls (
  id uuid primary key,
  lead_id uuid references leads(id) on delete set null,
  provider text not null,
  model text not null,
  tokens_in int not null default 0,
  tokens_out int not null default 0,
  cost_usd numeric(12, 8) not null default 0,
  ok boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists orders (
  id uuid primary key,
  lead_id uuid references leads(id) on delete set null,
  kit text not null,
  amount_inr int not null,
  payment_id text unique,
  paid_at timestamptz not null default now()
);

create table if not exists kb_chunks (
  id uuid primary key,
  source text not null,
  text text not null,
  embedding vector(384) not null
);

-- Lock the tables down: only the API (service connection string) should touch them.
alter table leads enable row level security;
alter table messages enable row level security;
alter table llm_calls enable row level security;
alter table orders enable row level security;
alter table kb_chunks enable row level security;
