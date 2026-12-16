# Discovery: RootCare lead journey

*RootCare is a fictional brand. Unofficial concept, not affiliated with Waidon. This is a sample discovery
document, written the way I would for a real client after a 45-minute discovery call.*

## 1. The business in one paragraph

RootCare sells doctor-prescribed hair-care kits online in India (₹649 to ₹1,799 for 30 days). Customers
find RootCare through ads, take a free hair test, have a free 15-minute video consultation with a doctor,
and buy the kit the doctor picks. Most revenue comes from **refills**, so a customer who stays for 3–6
months is worth much more than the first order.

## 2. What happens today (the problems)

| # | Problem | What it costs |
|---|---|---|
| 1 | Hair-test leads wait hours for a WhatsApp reply. The team replies by hand, 10:00–19:00 only | Leads go cold. Evening and weekend leads are often lost |
| 2 | The same questions every day: price, delivery, "is the consultation really free?" | 2–3 hours of team time a day |
| 3 | Customers ask medical questions ("can I use minoxidil?") and staff sometimes answer | **Medical and legal risk** |
| 4 | Nobody chases unfinished tests, no-shows or unpaid payment links | Paid ad leads leak out of the funnel |
| 5 | Lead data is spread across WhatsApp, a sheet and the CRM. Health details are copied everywhere | Privacy risk. No single view of a lead |
| 6 | Refill reminders depend on someone remembering | Lower repeat orders |
| 7 | No daily numbers until someone builds a report by hand | Decisions are slow |

## 3. Goals (what "good" looks like in 90 days)

- Every lead gets a reply in **under 1 minute**, 24/7.
- **Zero** medical advice from anyone except doctors. Every medical question is offered a free consultation.
- More hair tests become booked consultations, with no extra team members.
- Every follow-up (unfinished test, no-show, unpaid link, refill) happens on time, automatically.
- Health data lives in **one** secure place. Other tools see only what they need.
- A daily report in Slack at 19:00, including how much the AI costs per qualified lead.

## 4. The customer journey we will automate

```mermaid
flowchart LR
    A["Lead comes in<br/>hair test · website chat · ads · WhatsApp"] --> B{"Consent?"}
    B -- "YES" --> C["AI intake<br/>area · how long · family · tried · budget"]
    B -- "no reply" --> R1["Reminders 1h / 24h<br/>then Cold after 3 days"]
    C --> D{"Question type"}
    D -- "general" --> E["Answer from approved<br/>knowledge base"]
    D -- "medical" --> F["Safe reply + free consult offer<br/>serious → #doctor-queue"]
    D -- "wants a person" --> H["Hand-off to team<br/>bot paused"]
    E --> G["Score lead<br/>hot / warm / cold"]
    F --> G
    G -- "warm or hot" --> I["Booking link<br/>free 15-min video consult"]
    I --> J["Consultation"]
    J -- "missed" --> NS["No-show follow-up<br/>(optional AI call)"]
    J -- "done" --> K["Doctor picks the kit"]
    K --> L["Payment link"]
    L -- "paid" --> M["Onboarding<br/>doctor's usage guide"]
    L -- "unpaid" --> PR["Reminders 24h / 72h"]
    M --> N["Day 7 / 30 check-ins<br/>refill day 25 · photo day 90"]
```

## 5. Rules we agreed on

1. **The AI never gives medical advice.** It doesn't diagnose, name medicines or doses, discuss side
   effects or pregnancy, or promise results. Only doctors pick the kit.
2. **Usage instructions are written by the doctor** and stored as text. The AI never writes them.
3. **Consent first.** Nothing about a customer's health is stored before they reply YES.
   STOP and DELETE always work.
4. **Health details stay in one database** (Supabase). The CRM, Slack, Sheets and Notion get only name,
   contact, stage, score and progress.
5. A person can take over any chat at any time, and give it back to the bot with one click.

## 6. Tools (already used, or free)

WhatsApp Business (Meta Cloud API), HubSpot (free CRM), Slack, Google Sheets, Gmail, Calendly, Razorpay
(test mode first), Notion. New: an AI agent service (Claude), n8n for the workflows, and Supabase for the
database. All are on free tiers except the AI, which costs a few paise per message.

## 7. Open questions for RootCare

1. Who on the doctor team owns #doctor-queue, and how fast should they reply? (Suggested: same day.)
2. Can the doctors write the usage guide for each kit before launch? (Needed for onboarding.)
3. Which Razorpay account goes live, and who approves refunds?
4. Is an automated call to no-shows acceptable to the brand? (It's optional, and calls need consent.)
5. Who will be the internal owner of the system after handover?

## 8. Out of scope (for now)

Diagnosis from photos, AI product recommendations, Instagram DMs, a native app, and multi-language
voice. Any of these can be planned as a later phase.
