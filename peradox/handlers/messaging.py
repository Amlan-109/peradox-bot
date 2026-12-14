"""Authorized Single SMS, Bulk CSV SMS, 2FA OTP verification, and Opt-In Contact handlers."""

from __future__ import annotations

import secrets
from html import escape
from telegram import Update
from telegram.ext import ContextTypes

from peradox.handlers.account import handle_payment_tx_input, process_key_redemption
from peradox.handlers.context import (
    check_and_prompt_quota,
    check_channel_gate,
    clear_pending_state,
    ensure_user,
    get_services,
    reply_target,
    send_main_hub,
)
from peradox.keyboards import (
    build_contacts_keyboard,
    build_main_reply_keyboard,
    build_otp_keyboard,
)
from peradox.services.messaging import normalize_e164, parse_proxy_url


# ------------------------------------------------------------------
# Opt-in Contacts (/contacts)
# ------------------------------------------------------------------
async def contacts_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Manage opt-in consent list and STOP opt-outs."""
    user = await ensure_user(update, context)
    if user is None:
        return
    if not await check_channel_gate(update, context, user):
        return
    clear_pending_state(context)
    await reply_target(
        update,
        (
            "👥 <b>Opt-In Consent Manager</b>\n"
            "Only opted-in phone numbers can receive messages or 2FA OTPs.\n\n"
            "• Use <b>Add Opt-In</b> to record a consenting recipient.\n"
            "• Use <b>Opt-Out (STOP)</b> to immediately block a number."
        ),
        reply_markup=build_contacts_keyboard(),
    )


async def contacts_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle `contacts:*` inline actions."""
    query = update.callback_query
    if query is None or not query.data:
        return
    await query.answer()
    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    action = query.data.split(":", 1)[1]

    if action == "add":
        context.user_data["awaiting"] = "contact_add"
        await reply_target(
            update,
            "➕ Send the consenting recipient in E.164 format (optionally followed by a label):\n"
            "<code>+8801712345678 John Doe</code>",
        )
    elif action == "stop":
        context.user_data["awaiting"] = "contact_stop"
        await reply_target(
            update,
            "🚫 Send the phone number to mark as <b>Opted Out (STOP)</b>:\n"
            "<code>+8801712345678</code>",
        )
    elif action == "list":
        rows = await svc.repo.list_contacts(user["user_id"], limit=30)
        if not rows:
            await reply_target(update, "📋 Your opt-in list is empty.", reply_markup=build_contacts_keyboard())
            return
        lines = ["📋 <b>Contacts (Recent 30)</b>\n"]
        for r in rows:
            icon = "✅" if r["consent_status"] == "opted_in" else "🚫"
            label = f" ({escape(r['label'])})" if r.get("label") else ""
            lines.append(f"{icon} <code>{escape(r['phone_e164'])}</code>{label} — {r['consent_status']}")
        await reply_target(update, "\n".join(lines), reply_markup=build_contacts_keyboard())


# ------------------------------------------------------------------
# Single SMS (/send), Bulk SMS (/bulksend) & Proxy (/proxy)
# ------------------------------------------------------------------
async def single_sms_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Start /send flow."""
    user = await ensure_user(update, context)
    if user is None:
        return
    if not await check_channel_gate(update, context, user):
        return
    if await check_and_prompt_quota(update, context, user) is None:
        return

    clear_pending_state(context)
    context.user_data["awaiting"] = "single_recipient"
    await reply_target(
        update,
        "🚀 <b>Single SMS</b>\n"
        "Enter the recipient phone number in E.164 format (e.g. <code>+8801712345678</code>),\n"
        "or tap /cancel to abort.",
    )


async def bulk_sms_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Start /bulksend flow."""
    user = await ensure_user(update, context)
    if user is None:
        return
    if not await check_channel_gate(update, context, user):
        return
    if await check_and_prompt_quota(update, context, user) is None:
        return

    svc = get_services(context)
    clear_pending_state(context)

    if svc.settings.sms_provider == "playwright":
        context.user_data["draft_message"] = "OTP_RECOVERY"
        context.user_data["awaiting"] = "bulk_recipients"
        await reply_target(
            update,
            "📋 <b>Bulk SMS Send</b>\n\n"
            "Paste phone numbers (one per line) or upload a <code>.txt</code> file directly:\n"
            "<code>+8801700000000\n+8801700000001</code>",
        )
        return

    context.user_data["awaiting"] = "bulk_message"
    await reply_target(
        update,
        "⚡ <b>Bulk Authorized Broadcast</b>\n"
        "Step 1/2: Send the message text to broadcast to your opted-in recipients\n"
        "(reply <code>STOP</code> instructions are recommended), or tap /cancel.",
    )


async def proxy_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Set or view custom proxy for Playwright requests."""
    user = await ensure_user(update, context)
    if user is None:
        return
    current = context.user_data.get("custom_proxy") or "Direct (Local IP)"
    context.user_data["awaiting"] = "set_proxy"
    await reply_target(
        update,
        f"🌐 <b>Proxy Settings</b>\n"
        f"Current: <code>{escape(current)}</code>\n\n"
        f"Send a new proxy as <code>host:port:user:pass</code> or <code>host:port</code>,\n"
        f"or send <code>direct</code> to clear.",
    )


# ------------------------------------------------------------------
# 2FA / OTP Verification (/otp)
# ------------------------------------------------------------------
async def otp_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show 2FA OTP menu."""
    user = await ensure_user(update, context)
    if user is None:
        return
    if not await check_channel_gate(update, context, user):
        return
    clear_pending_state(context)
    await reply_target(
        update,
        (
            "🔐 <b>Authorized 2FA / OTP Service</b>\n"
            "Issue and verify 6-digit verification codes for your opted-in users."
        ),
        reply_markup=build_otp_keyboard(),
    )


async def otp_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle `otp:send` and `otp:verify` inline callbacks."""
    query = update.callback_query
    if query is None or not query.data:
        return
    await query.answer()
    user = await ensure_user(update, context)
    if user is None:
        return
    action = query.data.split(":", 1)[1]

    if action == "send":
        if await check_and_prompt_quota(update, context, user) is None:
            return
        context.user_data["awaiting"] = "otp_send_phone"
        await reply_target(
            update,
            "📤 Enter the opted-in phone number to send a 6-digit OTP (e.g. <code>+8801712345678</code>):",
        )
    elif action == "verify":
        context.user_data["awaiting"] = "otp_verify_input"
        await reply_target(
            update,
            "✅ Enter the phone number and 6-digit code separated by space:\n"
            "<code>+8801712345678 123456</code>",
        )


# ------------------------------------------------------------------
# Navigation Inline Callbacks
# ------------------------------------------------------------------
async def nav_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Route `nav:*` inline buttons."""
    from peradox.handlers.account import account_cmd, files_cmd, history_cmd

    query = update.callback_query
    if query is None or not query.data:
        return
    await query.answer()
    target = query.data.split(":", 1)[1]

    if target in {"home", "back"}:
        clear_pending_state(context)
        user = await ensure_user(update, context)
        if user:
            await send_main_hub(update, context, user)
    elif target == "single_sms":
        await single_sms_cmd(update, context)
    elif target == "bulk_sms":
        await bulk_sms_cmd(update, context)
    elif target == "otp_menu":
        await otp_cmd(update, context)
    elif target == "contacts":
        await contacts_cmd(update, context)
    elif target in {"account", "stats"}:
        await account_cmd(update, context)
    elif target == "history":
        await history_cmd(update, context)
    elif target == "files":
        await files_cmd(update, context)


# ------------------------------------------------------------------
# Stateful Text & Document Processors
# ------------------------------------------------------------------
async def handle_bulk_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Process uploaded .txt or .csv recipient file during `bulk_recipients` step."""
    if context.user_data.get("awaiting") != "bulk_recipients":
        return
    user = await ensure_user(update, context)
    if user is None or not update.message or not update.message.document:
        return
    doc = update.message.document
    if doc.file_size and doc.file_size > 1_000_000:
        await reply_target(update, "❌ File too large (max 1 MB).")
        return

    tg_file = await context.bot.get_file(doc.file_id)
    raw_bytes = await tg_file.download_as_bytearray()
    text_data = raw_bytes.decode("utf-8", errors="ignore")
    await _execute_bulk_send(update, context, user, text_data)


async def _execute_bulk_send(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    user: dict,
    raw_recipients: str,
) -> None:
    svc = get_services(context)
    body = context.user_data.get("draft_message", "")
    if not body:
        clear_pending_state(context)
        await reply_target(update, "❌ Missing draft message. Start again with /bulksend.")
        return

    tokens = [tok.strip() for tok in raw_recipients.replace(",", "\n").splitlines() if tok.strip()]
    unique_numbers: list[str] = list(dict.fromkeys(tokens))
    if not unique_numbers:
        await reply_target(update, "❌ No phone numbers found. Send numbers or /cancel.")
        return

    batch_id = f"BATCH-{secrets.token_hex(4).upper()}"
    sent_count = 0
    blocked_count = 0
    failed_count = 0
    stopped_quota = False

    for raw_num in unique_numbers[:500]:
        fresh_user = await svc.repo.get_user(user["user_id"])
        assert fresh_user is not None
        decision = await svc.subscriptions.check_quota(fresh_user)
        if not decision.allowed:
            stopped_quota = True
            break

        res = await svc.messaging.send_authorized_message(
            user_id=user["user_id"],
            raw_recipient=raw_num,
            body=body,
            channel=fresh_user["preferred_channel"],
            mode="bulk",
            batch_id=batch_id,
            proxy=context.user_data.get("custom_proxy"),
        )
        if res.success:
            await svc.subscriptions.consume(user["user_id"], decision)
            sent_count += 1
        elif res.error and "opted" in res.error.lower():
            blocked_count += 1
        else:
            failed_count += 1

    clear_pending_state(context)
    summary = (
        f"⚡ <b>Bulk Broadcast Complete</b> (<code>{batch_id}</code>)\n"
        f"• Sent: <b>{sent_count}</b>\n"
        f"• Blocked (Consent/Opt-Out): <b>{blocked_count}</b>\n"
        f"• Failed (Invalid/Gateway): <b>{failed_count}</b>\n"
        f"Use /files to export detailed CSV logs."
    )
    if stopped_quota:
        summary += "\n⚠️ Stopped early because quota/rate limit was reached."
    await reply_target(update, summary, reply_markup=build_main_reply_keyboard())


async def route_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Route reply-keyboard button presses and stateful text inputs."""
    from peradox.handlers.account import account_cmd, files_cmd, history_cmd
    from peradox.handlers.common import (
        back_or_cancel_cmd,
        help_cmd,
        provider_channel_menu,
        start_cmd,
        timezone_menu,
        toggle_language,
    )
    from peradox.keyboards import (
        BTN_ACCOUNT,
        BTN_BACK,
        BTN_BULK_SMS,
        BTN_CONTACTS,
        BTN_FILES,
        BTN_HELP,
        BTN_HISTORY,
        BTN_LANGUAGE,
        BTN_MAIN_MENU,
        BTN_OTP,
        BTN_PROVIDER,
        BTN_SINGLE_SMS,
        BTN_STATS,
        BTN_TIMEZONE,
    )

    if not update.message or not update.message.text:
        return
    text = update.message.text.strip()

    button_routes = {
        BTN_SINGLE_SMS: single_sms_cmd,
        BTN_BULK_SMS: bulk_sms_cmd,
        BTN_OTP: otp_cmd,
        BTN_CONTACTS: contacts_cmd,
        BTN_ACCOUNT: account_cmd,
        BTN_STATS: account_cmd,
        BTN_HISTORY: history_cmd,
        BTN_FILES: files_cmd,
        BTN_PROVIDER: provider_channel_menu,
        BTN_TIMEZONE: timezone_menu,
        BTN_LANGUAGE: toggle_language,
        BTN_HELP: help_cmd,
        BTN_BACK: back_or_cancel_cmd,
        BTN_MAIN_MENU: start_cmd,
    }
    if text in button_routes:
        clear_pending_state(context)
        await button_routes[text](update, context)
        return

    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    state = context.user_data.get("awaiting")

    if state == "setkey":
        await process_key_redemption(update, context, user, text)
        return

    if state == "payment_tx":
        await handle_payment_tx_input(update, context, user, text)
        return

    if state == "set_proxy":
        cleaned = text.strip()
        if cleaned.lower() in {"direct", "none", "clear", "-"}:
            clear_pending_state(context)
            context.user_data.pop("custom_proxy", None)
            await reply_target(
                update,
                "🌐 Proxy cleared. Using the direct connection.",
                reply_markup=build_main_reply_keyboard(),
            )
            return
        if parse_proxy_url(cleaned) is None:
            await reply_target(
                update,
                "❌ Invalid format. Use <code>host:port</code> or "
                "<code>host:port:user:pass</code>, or <code>direct</code> to clear.",
            )
            return
        clear_pending_state(context)
        context.user_data["custom_proxy"] = cleaned
        await reply_target(
            update,
            f"✅ Proxy saved: <code>{escape(cleaned)}</code>",
            reply_markup=build_main_reply_keyboard(),
        )
        return

    if state == "contact_add":
        parts = text.split(maxsplit=1)
        phone = normalize_e164(parts[0])
        if phone is None:
            await reply_target(update, "❌ Invalid E.164 phone number. Try e.g. <code>+8801712345678 Alice</code>")
            return
        label = parts[1].strip() if len(parts) > 1 else None
        await svc.repo.upsert_contact(user["user_id"], phone, label=label)
        clear_pending_state(context)
        await reply_target(
            update,
            f"✅ Recorded opt-in consent for <code>{escape(phone)}</code>.",
            reply_markup=build_contacts_keyboard(),
        )
        return

    if state == "contact_stop":
        phone = normalize_e164(text)
        if phone is None:
            await reply_target(update, "❌ Invalid E.164 phone number.")
            return
        await svc.repo.upsert_contact(user["user_id"], phone)
        await svc.repo.opt_out_contact(user["user_id"], phone)
        clear_pending_state(context)
        await reply_target(
            update,
            f"🚫 Marked <code>{escape(phone)}</code> as <b>opted_out (STOP)</b>.",
            reply_markup=build_contacts_keyboard(),
        )
        return

    if state == "single_recipient":
        phone = normalize_e164(text)
        if phone is None:
            await reply_target(update, "❌ Invalid E.164 phone number (example: <code>+8801712345678</code>).")
            return
        context.user_data["draft_recipient"] = phone
        context.user_data["awaiting"] = "single_body"
        await reply_target(
            update,
            f"✍️ Recipient: <code>{escape(phone)}</code>\nNow send the message text (max 480 chars):",
        )
        return

    if state == "single_body":
        recipient = context.user_data.get("draft_recipient", "")
        decision = await check_and_prompt_quota(update, context, user)
        if decision is None:
            clear_pending_state(context)
            return
        res = await svc.messaging.send_authorized_message(
            user_id=user["user_id"],
            raw_recipient=recipient,
            body=text[:480],
            channel=user["preferred_channel"],
            mode="single",
            proxy=context.user_data.get("custom_proxy"),
        )
        clear_pending_state(context)
        if res.success:
            await svc.subscriptions.consume(user["user_id"], decision)
            await reply_target(
                update,
                (
                    f"✅ <b>Message Dispatched</b>\n"
                    f"• To: <code>{escape(res.recipient)}</code>\n"
                    f"• Provider: <code>{escape(res.provider)}</code>\n"
                    f"• Message ID: <code>{escape(res.message_id or 'N/A')}</code>"
                ),
                reply_markup=build_main_reply_keyboard(),
            )
        else:
            await reply_target(
                update,
                f"❌ <b>Delivery Blocked/Failed</b>\n• Reason: {escape(res.error or 'Unknown error')}",
                reply_markup=build_main_reply_keyboard(),
            )
        return

    if state == "bulk_message":
        context.user_data["draft_message"] = text[:480]
        context.user_data["awaiting"] = "bulk_recipients"
        await reply_target(
            update,
            "📄 Step 2/2: Paste E.164 phone numbers (one per line or comma-separated), "
            "or upload a <code>.txt</code> / <code>.csv</code> file:",
        )
        return

    if state == "bulk_recipients":
        await _execute_bulk_send(update, context, user, text)
        return

    if state == "otp_send_phone":
        decision = await check_and_prompt_quota(update, context, user)
        if decision is None:
            clear_pending_state(context)
            return
        res, demo_code = await svc.otp.issue_otp(
            user_id=user["user_id"],
            raw_recipient=text,
            channel=user["preferred_channel"],
            proxy=context.user_data.get("custom_proxy"),
        )
        clear_pending_state(context)
        if res.success:
            await svc.subscriptions.consume(user["user_id"], decision)
            extra = f"\n• Sandbox OTP Code: <code>{demo_code}</code>" if demo_code else ""
            await reply_target(
                update,
                (
                    f"📤 <b>OTP Sent</b>\n"
                    f"• To: <code>{escape(res.recipient)}</code>\n"
                    f"• Provider: <code>{escape(res.provider)}</code>{extra}"
                ),
                reply_markup=build_otp_keyboard(),
            )
        else:
            await reply_target(
                update,
                f"❌ <b>OTP Failed</b>\n• Reason: {escape(res.error or 'Unknown error')}",
                reply_markup=build_otp_keyboard(),
            )
        return

    if state == "otp_verify_input":
        parts = text.split()
        if len(parts) != 2:
            await reply_target(update, "❌ Send phone and 6-digit code like: <code>+8801712345678 123456</code>")
            return
        ok, status = await svc.otp.verify_otp(user["user_id"], parts[0], parts[1])
        clear_pending_state(context)
        msg_map = {
            "verified": "✅ <b>OTP Verified Successfully!</b>",
            "mismatch": "❌ Incorrect OTP code.",
            "expired": "⌛ OTP code expired. Request a new code.",
            "locked": "🔒 Too many failed attempts. Request a new code.",
            "no_pending_otp": "⚠️ No active pending OTP found for that number.",
            "invalid_phone": "❌ Invalid E.164 phone number.",
        }
        await reply_target(update, msg_map.get(status, "❌ Verification failed."), reply_markup=build_otp_keyboard())
        return

    await reply_target(
        update,
        "ℹ️ Choose an option from the menu below or send /menu.",
        reply_markup=build_main_reply_keyboard(),
    )