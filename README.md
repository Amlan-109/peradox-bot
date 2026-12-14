# Peradox Telegram Bot

**Peradox** is an authorized, consent-first Telegram messaging, 2FA/OTP verification, and subscription management bot built with `python-telegram-bot` and async SQLite (`aiosqlite`).

## Features
- **Bilingual UI (`English / বাংলা`)** with persistent Reply Keyboard and Inline navigation menus.
- **Channel Membership Gate** (`REQUIRED_CHANNEL_ID`) using Telegram `getChatMember`.
- **Subscription & API-Key Engine**:
  - Free trial quota + bonus credits + rate limiting (`RATE_LIMIT_PER_MINUTE`).
  - Redeemable `PRX-XXXX-XXXX-XXXX` API keys with duration & quota tracking.
  - Payment request & admin verification flow (`/payments`, `/approve`, `/reject`).
- **Authorized Messaging & Consent Guard**:
  - E.164 phone validation (`+countrycode...`).
  - Opt-in consent ledger and strict `STOP` opt-out blocking (`/contacts`).
  - Pluggable providers: `sandbox` (default safe test mode), `twilio` (official Twilio SMS/WhatsApp REST API), and `webhook` (custom authorized HTTP gateway).
  - 2FA/OTP issuance and hashed challenge verification (`/otp`).
- **Admin Panel (`@amlan110` / `ADMIN_IDS`)**:
  - `/admin`, `/genkey`, `/revokekey`, `/payments`, `/approve`, `/reject`, `/grant`, `/ban`, `/unban`, `/user`, `/stats`, `/exportusers`.
- **CSV Reporting (`/files`)**:
  - Export delivered logs, failed/blocked logs, and opt-in contact lists.

## Setup (Windows PowerShell)

```powershell
Copy-Item .env.example .env
# Edit .env with your BOT_TOKEN from @BotFather
.\.venv\Scripts\python.exe main.py
```

## Running Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
