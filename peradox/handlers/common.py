"""Common navigation, localization, channel gate, and preference handlers."""

from __future__ import annotations

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from peradox.handlers.context import (
    check_channel_gate,
    clear_pending_state,
    ensure_user,
    get_services,
    reply_target,
    send_main_hub,
)
from peradox.i18n import t
from peradox.keyboards import (
    build_admins_keyboard,
    build_help_keyboard,
    build_main_reply_keyboard,
    build_provider_channel_keyboard,
    build_timezone_keyboard,
)
from peradox.services.channel_gate import is_channel_member


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/start and /menu handler."""
    clear_pending_state(context)
    user = await ensure_user(update, context)
    if user is None:
        return
    await send_main_hub(update, context, user)


async def back_or_cancel_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/back and /cancel handler."""
    clear_pending_state(context)
    user = await ensure_user(update, context)
    if user is None:
        return
    await reply_target(
        update,
        t(user["language"], "cancelled"),
        reply_markup=build_main_reply_keyboard(),
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/help and Guide & Help button handler."""
    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    await reply_target(
        update,
        t(user["language"], "help_text", bot_name=svc.settings.bot_name),
        reply_markup=build_help_keyboard(),
    )


async def help_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Render the admin roster in place."""
    query = update.callback_query
    if query is None or not query.data:
        return
    await query.answer()
    user = await ensure_user(update, context)
    if user is None:
        return
    text = t(user["language"], "help_admins")
    markup = build_admins_keyboard()
    if query.message is not None:
        try:
            await query.message.edit_text(text, parse_mode=ParseMode.HTML, reply_markup=markup)
            return
        except Exception:  # noqa: BLE001
            pass
    await reply_target(update, text, reply_markup=markup)


async def toggle_language(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Toggle UI language between English and বাংলা."""
    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    new_lang = "bn" if user["language"] == "en" else "en"
    await svc.repo.set_user_language(user["user_id"], new_lang)
    await reply_target(
        update,
        t(new_lang, "lang_switched"),
        reply_markup=build_main_reply_keyboard(),
    )


async def provider_channel_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show authorized delivery channel preference (SMS / WhatsApp)."""
    user = await ensure_user(update, context)
    if user is None:
        return
    if not await check_channel_gate(update, context, user):
        return
    svc = get_services(context)
    await reply_target(
        update,
        (
            f"📡 <b>Channel &amp; Provider Settings</b>\n"
            f"• Active Gateway: <code>{svc.settings.sms_provider}</code>\n"
            f"• Preferred Channel: <code>{user['preferred_channel']}</code>\n\n"
            f"Select your default outbound channel:"
        ),
        reply_markup=build_provider_channel_keyboard(user["preferred_channel"]),
    )


async def timezone_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show timezone selector."""
    user = await ensure_user(update, context)
    if user is None:
        return
    await reply_target(
        update,
        f"🕒 <b>Timezone Settings</b>\nCurrent: <code>{user['timezone']}</code>\nSelect a timezone:",
        reply_markup=build_timezone_keyboard(user["timezone"]),
    )


async def gate_verify_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle '✅ I Have Joined' inline callback."""
    query = update.callback_query
    if query is None:
        return
    await query.answer()
    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    if await is_channel_member(context.bot, user["user_id"], svc.settings, user.get("username")):
        await query.edit_message_text(
            t(user["language"], "channel_verified", bot_name=svc.settings.bot_name),
            parse_mode=ParseMode.HTML,
        )
        await send_main_hub(update, context, user)
    else:
        await reply_target(
            update,
            t(user["language"], "channel_still_missing"),
        )


async def pref_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle `pref:channel:...` and `pref:tz:...` inline callbacks."""
    query = update.callback_query
    if query is None or not query.data:
        return
    await query.answer()
    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    parts = query.data.split(":", 2)
    if len(parts) != 3:
        return
    _, kind, value = parts
    if kind == "channel" and value in {"sms", "whatsapp"}:
        await svc.repo.set_user_channel(user["user_id"], value)
        await query.edit_message_text(
            f"✅ Preferred delivery channel updated to <code>{value}</code>.",
            parse_mode=ParseMode.HTML,
            reply_markup=build_provider_channel_keyboard(value),
        )
    elif kind == "tz":
        await svc.repo.set_user_timezone(user["user_id"], value)
        await query.edit_message_text(
            f"✅ Timezone updated to <code>{value}</code>.",
            parse_mode=ParseMode.HTML,
            reply_markup=build_timezone_keyboard(value),
        )