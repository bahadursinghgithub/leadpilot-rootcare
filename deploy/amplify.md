# Put the website on AWS Amplify (bahadursingh.online)

The website in `web/` is one Next.js app with two parts:

| Address | What |
|---|---|
| `https://bahadursingh.online/` | Portfolio home page (3D hero, client work, experience, skills) |
| `https://bahadursingh.online/projects` | List of projects |
| `https://bahadursingh.online/1/leadpilot-rootcare` | Project 01: LeadPilot (overview, `/try` live demo, `/dashboard`) |

Amplify hosts only this website. The LeadPilot **API** and n8n run on the Oracle VM
([README.md](README.md)) at `api.bahadursingh.online` and `n8n.bahadursingh.online`. The portfolio pages work
without the API; only the LeadPilot live demo and dashboard need it.

Already done in the repo:
- `web/amplify.jsonc` holds the app settings (name `bahadursingh-online`, build with the Next.js adapter).
- The adapter `@aws-amplifygen3/adapter-nextjs` is in `web/package.json`.
- The Amplify build was tested: all six pages and the old `/try` and `/dashboard` redirects are in the bundle.

## Cost (keep it cheap)

- All pages are pre-built static pages, so Amplify mostly serves files from its CDN. That's the cheapest
  kind of hosting. You pay for build minutes, storage and data served.
- New AWS accounts get free-tier benefits. After that, a personal site with modest traffic usually costs
  very little. Check the current prices on the AWS Amplify pricing page.
- **Do step 2** (a budget alert), so you get an email before anything costs more than you expect.
- Keep the domain's DNS at your registrar (free). Use Route 53 (about $0.50 a month) only if your registrar
  can't point the root domain at Amplify (step 9).

---

## Step 1 — Install the tools (Windows, one time)

1. **Node.js 24 LTS** from https://nodejs.org. It replaces your Node 20. Open a new PowerShell and check:
   ```
   node --version
   ```
   ✅ `v24...` or newer
2. **AWS CLI v2:**
   ```
   msiexec.exe /i https://awscli.amazonaws.com/AWSCLIV2.msi
   ```
   Open a new PowerShell and check:
   ```
   aws amplifygen3 help
   ```
   ✅ The list includes `create`, `deploy`, `domain`, `var`. If `amplifygen3` is unknown, run the installer
   again to get the latest version.

## Step 2 — AWS account and a budget alert

1. Sign in at https://console.aws.amazon.com (or create an account).
2. Search **Budgets** → **Create budget** → **Use a template** → **Monthly cost budget**. Set the amount to
   `5` (USD) and add your email. ✅ You get an email if spending heads past $5.

## Step 3 — Sign in from PowerShell

```
aws login
```
Your browser opens. Sign in. If you use IAM Identity Center, run `aws sso login` instead. Then check:
```
aws sts get-caller-identity
```
✅ It shows your account ID and ARN.

## Step 4 — Get the latest code and test the build

```
cd D:\Python\Project\LeadPilot\leadpilot-rootcare
git pull
cd web
npm install
npm run build
```
✅ The build lists `/`, `/projects` and the three `/1/leadpilot-rootcare` pages.

## Step 5 — Create the Amplify app

Still in the `web` folder:
```
aws amplifygen3 create
```
It reads the name `bahadursingh-online` from `amplify.jsonc` and creates the app and its IAM roles in your
account. If it asks to install the Next.js adapter, say **yes**. It is already in `package.json`, so it may not ask.

## Step 6 — Website settings (environment variables)

Make a settings file **in the `web` folder**:
```
notepad .env.amplify
```
Paste this, change the values, and save. Delete any line you don't need: empty values are not allowed.
```
NEXT_PUBLIC_SITE_URL=https://bahadursingh.online
NEXT_PUBLIC_API_URL=https://api.bahadursingh.online
NEXT_PUBLIC_CONTACT_EMAIL=you@example.com
NEXT_PUBLIC_LINKEDIN_URL=https://www.linkedin.com/in/your-profile
NEXT_PUBLIC_GITHUB_URL=https://github.com/bahadursinghgithub/leadpilot-rootcare
```
Upload it to both environments:
```
aws amplifygen3 var upload .env.amplify -e preview -e production --secrets ""
```

- `--secrets ""` means none of these are secrets. They are shown in the browser anyway, so **never** put an
  API key here.
- `.env.amplify` is git-ignored (`.env*`), so it won't be uploaded to GitHub.
- The email you put here is shown on your public site, so use one you're happy to share.

## Step 7 — Deploy a preview

```
aws amplifygen3 deploy
```
✅ Copy the URL from the `Visit:` line, e.g. `https://preview-ab12--bahadursingh-online.amplify.app/`.
Open it and check:
- the home page with the moving 3D bars
- **Projects** → **LeadPilot for RootCare**
- **Live demo** (this works only once the API is online at `api.bahadursingh.online`)

## Step 8 — Deploy to production

```
aws amplifygen3 deploy --env production
```
This is the live site. It prints its own `Visit:` URL.

## Step 9 — Connect bahadursingh.online

```
aws amplifygen3 domain add bahadursingh.online --env production
```
1. The command prints **DNS records**. Add them where you bought the domain (DNS / Manage DNS). One record
   proves you own the domain (for the free HTTPS certificate). The others point the domain at Amplify.
2. Check until it's ready (it can take from a few minutes to a few hours):
   ```
   aws amplifygen3 domain verify bahadursingh.online --watch
   ```
   ✅ The status becomes `active`. Then open https://bahadursingh.online.
3. Make `www` redirect to the main address:
   ```
   aws amplifygen3 domain add www.bahadursingh.online --redirect-to bahadursingh.online
   ```
   Add the records it prints, then run `aws amplifygen3 domain verify www.bahadursingh.online --watch`.

**If your registrar can't add the record at the root (`@`):** some registrars allow only A records there.
Then create a Route 53 hosted zone for `bahadursingh.online` in the AWS console, change the domain's
nameservers at your registrar to the four Route 53 ones, and run the `domain add` again. Amplify then adds the
records itself. Also add these two **A records** in Route 53 for the Oracle VM: `api` and `n8n` → the VM's
public IP.

**For the Oracle VM** (any DNS provider): add A records `api` → VM IP and `n8n` → VM IP, and set
`DOMAIN=bahadursingh.online` in `deploy/.env` ([README.md](README.md), steps 4–5).

## Step 10 — Let the website call the API

On the Oracle VM, in `deploy/.env`:
```
CORS_ORIGINS=https://bahadursingh.online,https://www.bahadursingh.online
```
Then:
```
docker compose up -d api
```
✅ On https://bahadursingh.online/1/leadpilot-rootcare/try, the chips get replies. If not, press F12 →
Console. A "CORS" error means the address in `CORS_ORIGINS` doesn't match exactly (https, no trailing slash).

## Updating the site later

```
cd D:\Python\Project\LeadPilot\leadpilot-rootcare
git pull
cd web
aws amplifygen3 deploy --env production
```
Each deploy builds in Amplify (a few build minutes). To check what went wrong in a failed build:
```
aws amplifygen3 logs get
```

## Turn it off

This deletes the app and all its environments, and **can't be undone**:
```
aws amplifygen3 app delete --app bahadursingh-online --yes
```

## Not done here

- The website was **built** with the real Amplify adapter, but not **deployed**: that needs your AWS sign-in.
- The DNS records depend on your domain registrar, so you'll see them only after `domain add`.
