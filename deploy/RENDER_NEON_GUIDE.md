# Hosting Peradox Free on Render + Neon Postgres (No Card Required)

This setup runs Peradox on **Render (Free Web Service)** with **Telegram Webhooks** and stores all users, API keys, opt-in contacts, payments, and logs in a free **Neon PostgreSQL** database (so nothing resets when Render sleeps).

---

## Step 1: Create a Free Postgres Database (Neon)
1. Go to **https://neon.tech** and sign up free with GitHub or Google (no credit card required).
2. Click **Create Project** → name it `peradox` → click **Create**.
3. On the dashboard, click **Connect** and copy the **Connection string** (it looks like:
   `postgresql://neondb_owner:...@ep-....aws.neon.tech/neondb?sslmode=require`).
4. Save this URL — you will paste it into Render as `DATABASE_URL`.

*(Alternative: **Supabase** free Postgres works the same way — copy its Session Pooler / Direct Postgres connection URI as `DATABASE_URL`.)*

---

## Step 2: Push `d:\Peradox` to a Private GitHub Repository
1. Create a new **Private** repository on **https://github.com/new** named `peradox-bot`.
2. In Windows PowerShell inside `d:\Peradox`, run:
   ```powershell
   git init
   git add .
   git commit -m "Initial Peradox bot"
   git branch -M main
   git remote add origin https://github.com/YOUR_GITHUB_USERNAME/peradox-bot.git
   git push -u origin main
   ```
   *(Your `.env` and `.venv` are automatically excluded by `.gitignore`, so your bot token is not pushed to GitHub.)*

---

## Step 3: Deploy on Render (Free Tier)
1. Go to **https://render.com** and sign in with GitHub (no card required for Free Web Services).
2. Click **New +** → **Blueprint** (or **Web Service**):
   - **If using Blueprint:** Select your `peradox-bot` repo — Render automatically reads `render.yaml` and prompts you only for `BOT_TOKEN` and `DATABASE_URL`.
   - **If using Web Service manually:**
     - Runtime: `Python 3`
     - Build Command: `pip install -r requirements.txt`
     - Start Command: `python main.py`
     - Instance Type: **Free**
     - Add Environment Variables:
       - `BOT_TOKEN` = your BotFather token
       - `DATABASE_URL` = your Neon `postgresql://...` connection string
       - `ADMIN_CONTACT` = `@amlan110`
       - `ADMIN_USERNAMES` = `amlan110`
       - `ADMIN_IDS` = `6312227787`
       - `SMS_PROVIDER` = `sandbox` (or `twilio` with Twilio env vars)
3. Click **Deploy**. Render automatically sets `PORT` and `RENDER_EXTERNAL_URL`, and Peradox registers the Telegram Webhook at `https://<your-app>.onrender.com/telegram`.

---

## Important Note About Render Free Tier Sleep
- After ~15 minutes with no requests, Render puts the free Web Service to sleep.
- Because Peradox uses **Telegram Webhooks**, when someone sends `/start` to `@PeradoX_bot`, Telegram automatically wakes the Render service up (~20–40 seconds on the first cold wake-up, then instant while active), and all data remains safely stored in Neon Postgres.
- **Stop local `main.py` on your PC** once Render is live so your PC doesn't delete the Telegram webhook!
