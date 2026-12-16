# Handover: running LeadPilot day to day

*RootCare is a fictional brand. Unofficial concept, not affiliated with Waidon.*

This is for the RootCare team member who owns LeadPilot after launch. No coding needed for daily work.

## 1. Where everything is

| What | Where | Who needs access |
|---|---|---|
| Workflows (WhatsApp, CRM, payments, reports) | `https://n8n.<domain>` (two passwords: the gate, then n8n) | Owner + backup |
| AI agent health | `https://api.<domain>/health` (should say `"status":"ok"`) | Anyone |
| Database (leads, messages, orders) | Supabase project | Owner only (contains health data) |
| Demo website + dashboard | `https://bahadursingh.online/1/leadpilot-rootcare` (demo data only) | Anyone |
| Server | Oracle VM (SSH key) | Technical contact only |
| Secrets | `deploy/.env` on the server + your password manager | Owner + technical contact |
| Code and docs | GitHub repo | Technical contact |

## 2. Slack channels: who does what

| Channel | What arrives | Who acts | How fast |
|---|---|---|---|
| `#hot-leads` | Lead scored 75+ | Sales | Within 1 hour |
| `#handoff` | Customer asked for a person, or the AI was unsure. **The bot is paused for that customer** | Support | Within 1 hour. Reply on WhatsApp, then click **Release** to give the chat back to the bot |
| `#doctor-queue` | Medical question; serious ones are marked | **Doctors only** | Same day. Serious ones: as soon as possible |
| `#orders` | New paid order | Operations | Same day |
| `#daily-report` | Numbers at 19:00 | Founders | Read daily |
| `#alerts` | A workflow failed | Owner | Same day (see section 4) |

`#handoff` and `#doctor-queue` contain customer messages. Keep them **private**, with only the people who need them.

## 3. Everyday tasks

- **Doctor picked a kit:** send phone, kit and amount to the `doctor-picked-kit` webhook. A simple Google Form or n8n Form can post to it, and the technical contact sets this up once. The payment link is sent automatically.
- **Change prices, FAQ or delivery info:** ask the technical contact to edit `api/kb/*.md` and re-run the
  knowledge-base load (5 minutes). The AI only answers from these files.
- **Customer wants their data deleted:** they can send `DELETE` on WhatsApp themselves. If they ask by
  email, the technical contact calls the delete endpoint. It also removes the HubSpot contact.
- **Customer says "stop messages":** `STOP` works automatically. They can come back with `START`.
- **Edit a WhatsApp template:** in Meta WhatsApp Manager. Keep the same template name, or tell the
  technical contact.

## 4. When something goes wrong

| You see | Do this |
|---|---|
| `#alerts`: a workflow failed | Open the link in the alert → n8n shows the failed step. Often a token expired: n8n → Credentials → reconnect |
| Bot not replying on WhatsApp | Check `/health`. If it's down, the technical contact runs `docker compose ps` / `restart` on the server |
| Every chat is handed off with "ai_error" | The AI key is missing, expired or out of credit. Check the Anthropic console |
| No daily report | Check that workflow 07 is published. Check `#alerts` |
| The bot said something wrong | Screenshot it and send it to the technical contact. It becomes a new test case so it can't happen again |
| The bot gave anything like medical advice | **Stop and report immediately.** Pause workflow 02 in n8n (toggle off), and the team answers by hand until it's fixed |

## 5. Weekly checks (15 minutes, Mondays)

1. Read 10 random conversations in Supabase or the dashboard. Was anything wrong or unsafe?
2. Check the AI cost per qualified lead in the daily report. It should stay roughly the same.
3. Is `#doctor-queue` empty, or are all its items answered?
4. Make sure n8n backups exist (the technical contact runs the backup command in `deploy/README.md`).

## 6. Changing the AI

Any change to the AI's instructions, safety rules or knowledge must pass the automated tests, with all
**8 of 8 medical safety tests** passing, before it goes live (`docs/model-test.md`). Never edit the
instructions directly on the server.

## 7. Accounts and renewals

| Account | Free-tier watch-out |
|---|---|
| Supabase | Pauses after 7 days with no activity (the daily jobs prevent this) |
| Oracle Cloud | May reclaim an idle free VM. A Pay As You Go account (still ₹0) avoids this |
| Anthropic (Claude) | Prepaid credit: set a low-balance email alert |
| Meta WhatsApp | Business verification + message templates. Conversations above the free amount are charged by Meta |
| Domain | Renew yearly |

## 8. Contacts

| Role | Name | Contact |
|---|---|---|
| LeadPilot owner (RootCare) | | |
| Backup owner | | |
| Doctor lead for `#doctor-queue` | | |
| Technical contact | | |
