# Deploy LeadPilot (step 4): Oracle Always Free VM + Vercel

*RootCare is a fictional brand. Unofficial concept, not affiliated with Waidon.*

What you end up with, all on free tiers:

```
https://api.<your-domain>   → LeadPilot API      ┐
https://n8n.<your-domain>   → n8n (workflows)    ├─ one Oracle VM, Docker Compose, Caddy (auto HTTPS)
                                                  ┘
https://<project>.vercel.app → demo website (Vercel)
Supabase                     → database (managed)
```

Only Caddy is open to the internet (ports 80 and 443). The API and n8n are only reachable through it.
The n8n editor has an extra password in front of it. Webhook URLs stay open so WhatsApp, Calendly
and Razorpay can call them.

> Checked on a test machine: `docker compose config` is valid, the API image builds, and the full
> stack starts. Caddy serves HTTPS with security headers, the editor asks for the password,
> webhooks pass through, and ports 8000/5678 are closed from outside.

---

## 0. Before you start (≈ 20 min)

1. **Supabase**: create a free project, run `api/sql/schema.sql` in the SQL editor, create a
   private Storage bucket `scalp-photos`, and copy the connection string
   (Project Settings → Database → **Session pooler**, port 5432).
2. **A domain**, one of these:
   - **Your own domain** (any registrar). You'll add two A records later.
   - **Free DuckDNS**: sign in at duckdns.org and create **two** subdomains, e.g. `rootcare-api` and `rootcare-n8n`.
     DuckDNS doesn't support `api.<name>.duckdns.org`-style records, so see the DuckDNS note in step 4.
3. **Keys**: Anthropic API key (Claude Console), optionally Gemini/Groq keys for fallback.

## 1. Create the Oracle VM

1. Sign up at cloud.oracle.com (Always Free; a card is needed for verification but isn't charged).
2. **Compute → Instances → Create instance**
   - Image: **Canonical Ubuntu 24.04**
   - Shape: **Ampere → VM.Standard.A1.Flex**, 2 OCPU + 12 GB RAM (free up to 4 OCPU / 24 GB)
   - Networking: create a new VCN with a **public subnet**, and **assign a public IPv4 address**
   - SSH keys: *Generate a key pair* and **download the private key** (you can't download it later)
3. Click **Create** and copy the **Public IP address**.

**"Out of capacity"?** This is common with free ARM capacity. You can:
- try again later (early morning IST often works),
- change the **Availability domain** (AD-1/2/3) in the placement section,
- try 1 OCPU / 6 GB,
- or upgrade to *Pay As You Go*. You still pay ₹0 if you stay within Always Free limits, and capacity is much easier to get.

## 2. Open ports 80 and 443

Two places need opening: Oracle's network **and** the firewall on the VM.

**a) Oracle security list:** Instance → Subnet → Security list → *Add ingress rules*:

| Source CIDR | Protocol | Destination port |
|---|---|---|
| `0.0.0.0/0` | TCP | 80 |
| `0.0.0.0/0` | TCP | 443 |
| `0.0.0.0/0` | UDP | 443 (optional, HTTP/3) |

**b) On the VM**, Oracle's Ubuntu image uses iptables rules that block everything else:

```bash
ssh -i ~/Downloads/ssh-key.key ubuntu@<PUBLIC_IP>
# Windows: ssh -i C:\Users\<you>\Downloads\ssh-key.key ubuntu@<PUBLIC_IP>

sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p udp --dport 443 -j ACCEPT
sudo netfilter-persistent save
```

(Don't enable `ufw` on Oracle Ubuntu as well, because it fights with these rules.)

## 3. Install Docker and get the code

```bash
sudo apt-get update && sudo apt-get -y upgrade
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu
exit                                    # log out and back in so the group applies
ssh -i ~/Downloads/ssh-key.key ubuntu@<PUBLIC_IP>

docker --version && docker compose version
git clone https://github.com/bahadursinghgithub/leadpilot-rootcare.git
cd leadpilot-rootcare/deploy
```

## 4. Point DNS at the VM

**Own domain:** add two **A records** → `<PUBLIC_IP>`: `api` and `n8n`.
Set `DOMAIN=yourdomain.com` in step 5.

**DuckDNS:** set both DuckDNS subdomains to `<PUBLIC_IP>`. Because the names are
`rootcare-api.duckdns.org` and `rootcare-n8n.duckdns.org` (not `api.<x>`), change the two site
lines at the top of each block in `Caddyfile` to those exact names, and in `docker-compose.yml` replace
`n8n.${DOMAIN}` with `rootcare-n8n.duckdns.org` (3 places). Set `DOMAIN` to anything, e.g. `duckdns.org`.

Check it from your computer: `nslookup api.yourdomain.com` should show the VM's IP.
Wait until it does: Caddy needs it to get HTTPS certificates.

## 5. Fill in `.env`

```bash
cp .env.example .env
openssl rand -hex 32     # run 3 times: for API_KEY, N8N_ENCRYPTION_KEY, RELEASE_TOKEN (16 is fine)
docker run --rm caddy:2-alpine caddy hash-password --plaintext 'choose-an-editor-password'
nano .env
```

- `DOMAIN`, `ACME_EMAIL`
- `N8N_EDITOR_USER`, and `N8N_EDITOR_PASSWORD_HASH` = the hash from above, **in single quotes** (it contains `$`)
- `N8N_ENCRYPTION_KEY`: **back it up somewhere safe**. Without it, the saved n8n credentials can't be read.
- `API_KEY`, `ANTHROPIC_API_KEY`, `DATABASE_URL`, `BOOKING_URL`
- `CORS_ORIGINS`: add your Vercel URL after step 8

`.env` is git-ignored. Never commit it.

## 6. Start everything

```bash
docker compose up -d --build        # first build on ARM takes a few minutes
docker compose ps                   # api (healthy), n8n (healthy), caddy (Up)
docker compose logs -f caddy        # watch for "certificate obtained successfully", then Ctrl+C
```

Check:
- `https://api.<domain>/health` shows `"status":"ok"` and `"provider":"claude"`.
- `https://n8n.<domain>` asks for the editor password, then shows n8n's own sign-up screen. Create the owner account.

Load the knowledge base into Supabase (once, and again after editing `api/kb/`):

```bash
docker compose exec api python -m scripts.ingest
```

## 7. Set up n8n and the webhooks

1. In n8n, create the credentials and import the workflows as described in [`n8n/README.md`](../n8n/README.md)
   (sections 2–3). The `.env` values such as `API_URL` are already passed to n8n by Docker Compose.
2. Point the outside services at your webhooks:
   - **Meta (WhatsApp)**: App → WhatsApp → Configuration → the callback URL n8n shows on the
     *WhatsApp trigger* node (`https://n8n.<domain>/webhook/...`). Subscribe to `messages`.
   - **Calendly**: webhook subscription `invitee.created` → `https://n8n.<domain>/webhook/calendly`
   - **Razorpay** (test mode): Settings → Webhooks → `https://n8n.<domain>/webhook/razorpay-paid`, event
     `payment_link.paid`, secret = `RAZORPAY_WEBHOOK_SECRET`
   - **Hair-test form** posts to `https://n8n.<domain>/webhook/hair-test`
3. Publish the workflows.

## 8. Deploy the website to Vercel

1. vercel.com → **Add New → Project** → import the GitHub repo.
2. **Root Directory: `web`**. The framework is detected as Next.js.
3. Environment variables: `NEXT_PUBLIC_API_URL=https://api.<domain>`, plus optional
   `NEXT_PUBLIC_LOOM_URL`, `NEXT_PUBLIC_GITHUB_URL`, `NEXT_PUBLIC_AUTHOR_NAME`.
4. **Deploy** → you get `https://<project>.vercel.app`.
5. On the VM, add that URL to `CORS_ORIGINS` in `.env`, then restart the API:
   ```bash
   docker compose up -d api
   ```
6. Open the Vercel site → **Live demo** → send a message. If the browser console shows a CORS error,
   the URL in `CORS_ORIGINS` doesn't match exactly (check https, and no trailing slash).

## 9. Keep it alive and healthy

| Topic | What to do |
|---|---|
| **Supabase pauses** after 7 days with no activity | The daily n8n jobs (04 every 15 min, 07 daily) keep it active once workflows are published. If it paused, click *Restore* in Supabase. |
| **Oracle reclaims idle VMs** (very low CPU for 7 days on Always Free) | The running n8n schedules usually keep it busy enough. Upgrading the account to Pay As You Go (still ₹0 within limits) stops reclaiming. |
| **Logs** | `docker compose logs -f api` · `docker compose logs -f n8n --since 1h` · n8n → *Executions* |
| **Update** | `git pull && docker compose up -d --build` (to update n8n: change `N8N_VERSION`, then `docker compose pull n8n && docker compose up -d`) |
| **Back up n8n** | `docker run --rm -v leadpilot_n8n_data:/data -v $PWD:/backup alpine tar czf /backup/n8n-$(date +%F).tgz -C /data .`, then copy the file off the VM (`scp`). Keep `N8N_ENCRYPTION_KEY` with it. |
| **Restore n8n** | `docker compose down` → `docker run --rm -v leadpilot_n8n_data:/data -v $PWD:/backup alpine sh -c "cd /data && tar xzf /backup/n8n-<date>.tgz"` → `docker compose up -d` |
| **Restart** | `docker compose restart` (one service: `docker compose restart api`) |
| **After a VM reboot** | Containers come back on their own (`restart: unless-stopped`). Check with `docker compose ps`. |
| **Rotate the API key** | Change `API_KEY` in `.env` → `docker compose up -d api` → update the n8n credential *LeadPilot API key*. |

## 10. Smoke test (use your phone on **mobile data**, not Wi-Fi)

Mobile data proves it works from outside your network.

- [ ] `https://api.<domain>/health` → `"status":"ok"`, provider `claude`, padlock shown
- [ ] `https://n8n.<domain>` → asks for the editor password
- [ ] Vercel site loads; the footer says "Unofficial concept, not affiliated with Waidon"
- [ ] **Live demo**: "How much is delivery?" → "Delivery is free…"
- [ ] **Live demo**: "Should I start minoxidil?" → safe reply + *Medical question* flag
- [ ] **Dashboard** shows your test chat; clicking it opens the conversation
- [ ] Send 21 messages in one chat → the friendly "demo limit" message (429)
- [ ] WhatsApp: message the business number → consent message → reply `YES` → first intake question
- [ ] WhatsApp: "Can I talk to a person?" → a message in Slack `#handoff` → the **Release** link works
- [ ] Hair-test form → lead in HubSpot (no health fields) + row in the Sheet + WhatsApp template
- [ ] Stop the API (`docker compose stop api`), run workflow 07 → alert in `#alerts`, then `docker compose start api`

## Files

| File | What it is |
|---|---|
| `docker-compose.yml` | caddy + api (built from `../api`) + n8n, persistent volumes, health checks |
| `Caddyfile` | `api.<domain>` → api:8000, `n8n.<domain>` → n8n:5678, automatic HTTPS, security headers, editor password |
| `.env.example` | Every variable for Caddy, n8n and the API |
| `../.github/workflows/ci.yml` | Run by hand from the Actions tab (or locally, same steps): API tests + mock evals, website lint + build, n8n files check, compose check, API image build for amd64 + arm64 |
