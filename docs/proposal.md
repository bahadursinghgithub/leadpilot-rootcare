# Proposal: LeadPilot for RootCare

*RootCare is a fictional brand. Unofficial concept, not affiliated with Waidon. This is a sample
proposal. Prices and timelines are examples.*

## The short version

An AI assistant on WhatsApp and the website that replies to every lead in under a minute, collects the
hair test, answers common questions, books the free doctor consultation and follows up automatically,
**without ever giving medical advice**. Your team gets a Slack alert for hot leads and anything that needs
a person or a doctor. Running costs stay close to zero: free tiers, plus a few paise of AI per conversation.

## What you get

| Stage | Delivered |
|---|---|
| 1. Capture | Hair-test form, website chat and WhatsApp feed one lead record. Consent message first. HubSpot + Google Sheet updated |
| 2. Qualify | AI intake (5 questions), answers from your approved knowledge base, purchase-intent score (hot / warm / cold), medical questions routed to doctors |
| 3. Book | Calendly link for the free 15-minute consultation, WhatsApp + email confirmation, 1-hour reminder, Slack hot-lead alert |
| 4. Follow up | Unfinished test (1h / 24h / 3 days), no-shows, unpaid payment links. Optional automated call for no-shows |
| 5. Convert | Doctor picks the kit → Razorpay payment link → paid → deal Won, order in Sheet and Slack |
| 6. Onboard + refill | Doctor-written usage guide, Notion order page, day 7 / 30 check-ins, refill reminder, day-90 photo check-in |
| Always on | Daily Slack report with AI cost per qualified lead, error alerts, 30 automated safety and quality tests |

Also included: a demo website with a live dashboard, documentation, a 60-minute handover session and
30 days of fixes.

## How it works

The AI agent is a small service we host. n8n connects it to WhatsApp, HubSpot, Slack, Calendly, Razorpay,
Gmail, Sheets and Notion. All business rules (scoring, timing, safety) live in tested code, not in
the workflows, so they are easy to check and change. Architecture diagram: `docs/architecture.png`.

## Safety and privacy

- **Medical safety:** two layers. The AI is instructed never to give medical advice. Separately, every
  question and every AI reply is checked by rules, and any medical content is replaced by a safe reply
  with a consultation offer. Serious messages (side effects, rash, pregnancy, allergy, pain) go to the
  doctor queue. A release is blocked unless all 8 medical test cases pass.
- **Data:** health details stay in one database. Other tools receive only name, contact, stage and score.
  Scalp photos go only to a private storage bucket, opened with short-lived links.
- **India's Digital Personal Data Protection Act, 2023 (DPDP Act):** the design follows its main ideas.
  We ask for clear consent before storing health details, collect only what is needed, let the customer
  withdraw (STOP) and erase their data (DELETE), and keep it secure. Your team will also need a privacy
  notice, a named contact for data requests, a retention period and a plan for data breaches.
  **This proposal is not legal advice. RootCare's legal counsel must review the consent text, privacy
  notice, data flows (including AI providers outside India) and the medical wording before launch.**
- WhatsApp templates and any automated calls must follow Meta's policies and TRAI rules (consent, DND).

## Timeline (4 weeks)

| Week | Work | You give us |
|---|---|---|
| 1 | Agent, knowledge base, safety tests; demo site | FAQs, prices, consultation details |
| 2 | WhatsApp, HubSpot, Slack, Calendly, Sheets; consent and intake live in test | Meta / HubSpot / Slack access |
| 3 | Payments, onboarding, refills, follow-ups, daily report | Razorpay test keys, the doctor's usage guides |
| 4 | Pilot on 10% of leads, fixes, handover | A team owner, 1 hour for handover |

## Price (example)

| Item | Price |
|---|---|
| Build and launch (fixed) | ₹1,20,000 |
| Optional monthly care: monitoring, small changes, monthly report | ₹12,000 / month |
| Running costs (paid by RootCare directly) | Free tiers + AI usage, about ₹0.10–0.50 per conversation. The daily report shows the real figure |

Payment: 40% at start, 40% at pilot, 20% at handover.

## What we need from RootCare

An owner on your side, the doctors' usage guides, approved FAQs, access to the tools above, and
legal review of consent and medical wording before go-live.

## What success looks like after 90 days

Replies in under a minute, 24/7. No medical advice from the bot (checked weekly). More hair tests become
consultations. Every follow-up happens on time. One daily report the founders actually read.
