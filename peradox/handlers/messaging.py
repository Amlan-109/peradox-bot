"""Authorized Single SMS, Bulk CSV SMS, 2FA OTP verification, and Opt-In Contact handlers."""

from __future__ import annotations

import asyncio
import re
from html import escape
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from peradox.engine.geo import dial_code, flag, region_from_input, region_from_settings
from peradox.engine.normalize import resolve_number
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
from peradox.i18n import t
from peradox.keyboards import (
    build_contacts_keyboard,
    build_language_keyboard,
    build_main_reply_keyboard,
    build_menu_keyboard,
    build_otp_keyboard,
    build_proxy_keyboard,
    build_recovery_keyboard,
)
from peradox.locales import LOCALE_CODES
from peradox.services.messaging import (
    DeliveryResult,
    ProxyFormatError,
    parse_proxy_url,
)
from peradox.services.proxy_check import direct_egress_ip, lookup_region, probe_egress_ip
from peradox.transports import DEFAULT_TRANSPORT

_TRANSPORT_BY_MODE = {
    "fb_lite": "lite",
    "fb_basic": "mbasic",
    "fb_official": "official",
}

_MODE_LABELS = {"fb_lite": "FB Lite", "fb_basic": "FB Basic", "fb_official": "FB Official"}


def resolve_transport(mode: str | None) -> str:
    """Map a stored active_mode value onto a transport key."""
    return _TRANSPORT_BY_MODE.get((mode or "").strip(), DEFAULT_TRANSPORT)


def mode_label(mode: str | None) -> str:
    """Human label for a stored active_mode value."""
    return _MODE_LABELS.get((mode or "").strip(), "FB Official")


_TRANSPORT_LABELS = {"lite": "FB Lite", "mbasic": "FB Basic", "official": "FB Official"}


def transport_label(transport: str | None) -> str:
    """Human label for a transport key."""
    return _TRANSPORT_LABELS.get((transport or "").strip(), "FB Official")


async def _delivery_context(svc, user_id: int) -> dict:
    """Resolve proxy, recovery locale mode, and transport for one dispatch."""
    stored = await svc.repo.get_settings(user_id)
    return {
        "proxy": await svc.repo.resolve_proxy(user_id, svc.settings.playwright_proxy),
        "locale": stored.get("recovery_locale"),
        "locale_mode": stored.get("recovery_mode", "normal"),
        "transport": resolve_transport(stored.get("active_mode")),
    }


async def _finish_single(update, context, user, recipient, body, decision, ack) -> None:
    """Complete a single send off the reply path, then rewrite the ack."""
    svc = get_services(context)
    route = await _delivery_context(svc, user["user_id"])
    try:
        res = await asyncio.wait_for(
            svc.messaging.send_authorized_message(
                user_id=user["user_id"],
                raw_recipient=recipient,
                body=body,
                channel=user["preferred_channel"],
                mode="single",
                **route,
            ),
            timeout=max(30.0, svc.settings.playwright_timeout * 2),
        )
    except asyncio.TimeoutError:
        res = DeliveryResult(False, "playwright", recipient, error="timeout")

    if res.success:
        await svc.subscriptions.consume(user["user_id"], decision)
        text = (
            f"✅ <b>Message Dispatched</b>\n"
            f"• To: <code>{escape(res.recipient)}</code>\n"
            f"• Provider: <code>{escape(res.provider)}</code>\n"
            f"• Route: <code>{escape(transport_label(res.transport or route['transport']))}</code>\n"
            f"• Message ID: <code>{escape(res.message_id or 'N/A')}</code>"
        )
    else:
        text = f"❌ <b>Delivery Blocked/Failed</b>\n• Reason: {escape(res.error or 'Unknown error')}"

    try:
        await ack.edit_text(text, parse_mode="HTML", reply_markup=build_main_reply_keyboard())
    except Exception:  # noqa: BLE001
        await reply_target(update, text, reply_markup=build_main_reply_keyboard())


async def _finish_otp(update, context, user, raw, decision, ack) -> None:
    """Complete the OTP send off the reply path, then rewrite the ack with the result."""
    svc = get_services(context)
    route = await _delivery_context(svc, user["user_id"])
    try:
        res, demo_code = await asyncio.wait_for(
            svc.otp.issue_otp(
                user_id=user["user_id"],
                raw_recipient=raw,
                channel=user["preferred_channel"],
                **route,
            ),
            timeout=max(30.0, svc.settings.playwright_timeout * 2),
        )
    except asyncio.TimeoutError:
        res, demo_code = DeliveryResult(False, "playwright", raw, error="timeout"), None

    if res.success:
        await svc.subscriptions.consume(user["user_id"], decision)
        extra = f"\n• Sandbox OTP Code: <code>{demo_code}</code>" if demo_code else ""
        text = (
            f"📤 <b>OTP Sent</b>\n"
            f"• To: <code>{escape(res.recipient)}</code>\n"
            f"• Provider: <code>{escape(res.provider)}</code>\n"
            f"• Route: <code>{escape(transport_label(res.transport or route['transport']))}</code>{extra}"
        )
    else:
        text = f"❌ <b>OTP Failed</b>\n• Reason: {escape(res.error or 'Unknown error')}"

    try:
        await ack.edit_text(text, parse_mode="HTML", reply_markup=build_otp_keyboard())
    except Exception:  # noqa: BLE001
        await reply_target(update, text, reply_markup=build_otp_keyboard())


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
# Single SMS (/send), Bulk SMS (/bulksend), Recovery & Proxy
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

    from peradox.handlers.bulk import start_bulk

    await start_bulk(update, context)


async def recovery_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Recovery hub: routing controls plus the two senders."""
    user = await ensure_user(update, context)
    if user is None:
        return
    if not await check_channel_gate(update, context, user):
        return
    clear_pending_state(context)
    svc = get_services(context)
    stored = await svc.repo.get_settings(user["user_id"])
    await reply_target(
        update,
        t(user["language"], "recovery_title"),
        reply_markup=build_recovery_keyboard(mode_label(stored.get("active_mode"))),
    )


async def menu_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Everything that is not a primary service."""
    user = await ensure_user(update, context)
    if user is None:
        return
    if not await check_channel_gate(update, context, user):
        return
    clear_pending_state(context)
    await reply_target(
        update,
        t(user["language"], "menu_title"),
        reply_markup=build_menu_keyboard(),
    )


async def autocreate_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Auto Create placeholder."""
    user = await ensure_user(update, context)
    if user is None:
        return
    await reply_target(
        update,
        "🧾 <b>Auto Create</b>\n\nNot wired yet.",
        reply_markup=build_main_reply_keyboard(),
    )


async def proxy_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Open the proxy settings screen."""
    from peradox.handlers.settings import proxy_menu

    await proxy_menu(update, context)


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
    from peradox.handlers.common import provider_channel_menu, timezone_menu, toggle_language

    query = update.callback_query
    if query is None or not query.data:
        return
    await query.answer()
    target = query.data.split(":", 1)[1]

    if target in {"home", "back", "menu"}:
        clear_pending_state(context)
        user = await ensure_user(update, context)
        if user:
            await menu_cmd(update, context)
    elif target == "recovery":
        await recovery_cmd(update, context)
    elif target == "single_sms":
        await single_sms_cmd(update, context)
    elif target == "bulk_sms":
        await bulk_sms_cmd(update, context)
    elif target == "otp_menu":
        await otp_cmd(update, context)
    elif target == "contacts":
        await contacts_cmd(update, context)
    elif target == "proxy":
        from peradox.handlers.settings import proxy_menu

        await proxy_menu(update, context)
    elif target == "lang":
        from peradox.handlers.settings import language_menu

        await language_menu(update, context)
    elif target == "lang_ui":
        await toggle_language(update, context)
    elif target == "switch":
        from peradox.handlers.settings import switch_mode

        await switch_mode(update, context)
    elif target == "provider":
        await provider_channel_menu(update, context)
    elif target == "timezone":
        await timezone_menu(update, context)
    elif target in {"account", "stats"}:
        await account_cmd(update, context)
    elif target == "history":
        await history_cmd(update, context)
    elif target == "files":
        await files_cmd(update, context)
    elif target == "help":
        from peradox.handlers.common import help_cmd

        await help_cmd(update, context)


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
    if doc.file_size and doc.file_size > 5_000_000:
        await reply_target(update, "❌ File too large (max 5 MB).")
        return

    tg_file = await context.bot.get_file(doc.file_id)
    raw_bytes = await tg_file.download_as_bytearray()
    text_data = raw_bytes.decode("utf-8", errors="ignore")
    from peradox.handlers.bulk import run_bulk

    context.user_data.pop("bulk_buffer", None)
    context.user_data.pop("bulk_buffer_gen", None)
    while context.user_data.get("bulk_running"):
        await asyncio.sleep(1.0)
    await run_bulk(update, context, user, text_data)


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
    from peradox.handlers.settings import switch_mode
    from peradox.keyboards import (
        BTN_ACCOUNT,
        BTN_AUTOCREATE,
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
        BTN_PROXY,
        BTN_RECOVERY,
        BTN_SINGLE_SMS,
        BTN_STATS,
        BTN_SWITCH_MODE,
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
        BTN_MAIN_MENU: menu_cmd,
        BTN_PROXY: proxy_cmd,
        BTN_SWITCH_MODE: switch_mode,
        BTN_RECOVERY: recovery_cmd,
        BTN_AUTOCREATE: autocreate_cmd,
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
            await svc.repo.set_user_proxy(user["user_id"], None, "direct")
            await reply_target(
                update,
                "🌐 Proxy cleared. Using the direct connection.",
                reply_markup=build_proxy_keyboard("direct", None),
            )
            return

        try:
            parse_proxy_url(cleaned)
        except ProxyFormatError as exc:
            await reply_target(update, f"❌ {exc}")
            return

        await reply_target(update, "⏳ Probing proxy…")
        egress_ip = await probe_egress_ip(cleaned)
        if egress_ip is None:
            await reply_target(
                update,
                "❌ <b>Proxy Connection Failed!</b>\n\n"
                "Please verify host, port, and credentials, then send it again.",
            )
            return

        region = await lookup_region(egress_ip)
        geo_line = (
            f"\n🌍 Country: {flag(region)} <b>{region}</b> ({dial_code(region)}) — "
            "local numbers need no country code."
            if region
            else "\n🌍 Country unknown. Tap Country and set it, or include the country code."
        )

        if "direct_ip" not in context.bot_data:
            context.bot_data["direct_ip"] = await direct_egress_ip()
        if egress_ip == context.bot_data["direct_ip"]:
            clear_pending_state(context)
            await svc.repo.set_user_proxy(user["user_id"], cleaned, "custom", region)
            await reply_target(
                update,
                f"⚠️ Proxy saved, but its egress IP <code>{escape(egress_ip)}</code> "
                f"matches your server IP — traffic may not be routed through it.{geo_line}",
                reply_markup=build_proxy_keyboard("custom", cleaned, region),
            )
            return

        clear_pending_state(context)
        await svc.repo.set_user_proxy(user["user_id"], cleaned, "custom", region)
        await reply_target(
            update,
            f"✅ <b>Proxy Connected Successfully!</b>\n\n"
            f"🌐 External IP: <code>{escape(egress_ip)}</code>{geo_line}",
            reply_markup=build_proxy_keyboard("custom", cleaned, region),
        )
        return

    if state == "set_proxy_region":
        region = region_from_input(text)
        if region is None:
            await reply_target(
                update,
                "❌ Unrecognised country. Send a 2-letter code like <code>BD</code> "
                "or a dial prefix like <code>+880</code>.",
            )
            return
        clear_pending_state(context)
        stored = await svc.repo.get_settings(user["user_id"])
        await svc.repo.set_setting(user["user_id"], "proxy_region", region)
        await reply_target(
            update,
            f"✅ Country set: {flag(region)} <b>{region}</b> ({dial_code(region)}). "
            "Local numbers will be completed with this prefix.",
            reply_markup=build_proxy_keyboard(
                stored.get("proxy_mode", "direct"), stored.get("proxy_url"), region
            ),
        )
        return

    if state == "set_locale":
        if not re.fullmatch(r"[a-z]{2}_[A-Z]{2}", text):
            await reply_target(update, "❌ Format: <code>en_US</code>")
            return
        clear_pending_state(context)
        await svc.repo.set_setting(user["user_id"], "recovery_locale", text)
        await svc.repo.set_setting(user["user_id"], "recovery_mode", "custom")
        await reply_target(
            update,
            f"✅ Locale set: <code>{text}</code>",
            reply_markup=build_language_keyboard("custom", text),
        )
        return

    if state == "contact_add":
        parts = text.split(maxsplit=1)
        stored = await svc.repo.get_settings(user["user_id"])
        region = region_from_settings(stored, svc.settings.bulk_geo)
        phone = resolve_number(parts[0], region)
        if phone is None:
            await reply_target(update, "❌ Invalid phone number. Try e.g. <code>+8801712345678 Alice</code>")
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
        stored = await svc.repo.get_settings(user["user_id"])
        region = region_from_settings(stored, svc.settings.bulk_geo)
        phone = resolve_number(text, region)
        if phone is None:
            await reply_target(update, "❌ Invalid phone number.")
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
        stored = await svc.repo.get_settings(user["user_id"])
        region = region_from_settings(stored, svc.settings.bulk_geo)
        phone = resolve_number(text, region)
        if phone is None:
            hint = f" for {region}" if region else ""
            await reply_target(
                update,
                f"❌ Invalid phone number{hint} (example: <code>+8801712345678</code>).",
            )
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
        clear_pending_state(context)
        ack = await reply_target(
            update, "⏳ <b>Sending SMS…</b>\nContacting Facebook, usually 5–15s."
        )
        context.application.create_task(
            _finish_single(update, context, user, recipient, text[:480], decision, ack)
        )
        return

    if state == "bulk_recipients":
        from peradox.handlers.bulk import queue_bulk_text

        await queue_bulk_text(update, context, user, text)
        return

    if state == "otp_send_phone":
        decision = await check_and_prompt_quota(update, context, user)
        if decision is None:
            clear_pending_state(context)
            return
        stored = await svc.repo.get_settings(user["user_id"])
        region = region_from_settings(stored, svc.settings.bulk_geo)
        phone = resolve_number(text, region)
        if phone is None:
            await reply_target(update, "❌ Invalid phone number. Try again or /cancel.")
            return
        clear_pending_state(context)
        ack = await reply_target(
            update, "⏳ <b>Sending OTP…</b>\nContacting Facebook, usually 5–15s."
        )
        context.application.create_task(
            _finish_otp(update, context, user, phone, decision, ack)
        )
        return

    if state == "otp_verify_input":
        parts = text.split()
        if len(parts) != 2:
            await reply_target(update, "❌ Send phone and 6-digit code like: <code>+8801712345678 123456</code>")
            return
        stored = await svc.repo.get_settings(user["user_id"])
        region = region_from_settings(stored, svc.settings.bulk_geo)
        phone = resolve_number(parts[0], region) or parts[0]
        ok, status = await svc.otp.verify_otp(user["user_id"], phone, parts[1])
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

    if not state:
        stored = await svc.repo.get_settings(user["user_id"])
        region = region_from_settings(stored, svc.settings.bulk_geo)
        phone = resolve_number(text, region)
        if phone:
            if not await check_channel_gate(update, context, user):
                return
            if await check_and_prompt_quota(update, context, user) is None:
                return
            context.user_data["draft_recipient"] = phone
            context.user_data["awaiting"] = "single_body"
            await reply_target(
                update,
                f"✍️ Recipient: <code>{escape(phone)}</code>\nNow send the message text:",
            )
            return
        if text.startswith("lift_"):
            await process_key_redemption(update, context, user, text)
            return

    await reply_target(
        update,
        "ℹ️ Choose an option from the menu below or send /menu.",
        reply_markup=build_main_reply_keyboard(),
    )