"""Proxy, recovery-language, and transport-mode settings."""

from __future__ import annotations

from html import escape

import httpx
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from peradox.engine.geo import dial_code, flag, region_from_input
from peradox.handlers.context import ensure_user, get_services, reply_target
from peradox.keyboards import (
    build_language_keyboard,
    build_main_reply_keyboard,
    build_proxy_keyboard,
)
from peradox.locales import LOCALE_CODES
from peradox.services.proxy_check import ProxyFormatError, parse_proxy, proxy_url


async def proxy_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show proxy settings with the saved route and number country."""
    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    s = await svc.repo.get_settings(user["user_id"])
    saved = s.get("proxy_url")
    region = s.get("proxy_region")
    body = (
        "🌐 <b>Proxy</b>\n"
        "Use Test Connection for backend evidence. Number results show the actual route used."
    )
    if saved:
        body += f"\n\nSaved custom proxy\n<code>{escape(saved)}</code>"
    if region:
        body += (
            f"\n\n🌍 Local numbers default to {flag(region)} <b>{escape(region)}</b> "
            f"({dial_code(region)}) — no country code needed."
        )
    else:
        body += "\n\n🌍 No country set. Local numbers need a country code, or set the Country here."
    await reply_target(
        update,
        body,
        reply_markup=build_proxy_keyboard(s.get("proxy_mode", "direct"), saved, region),
    )


async def proxy_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle `proxy:*` callbacks."""
    query = update.callback_query
    if query is None or not query.data:
        return
    await query.answer()
    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    action = query.data.split(":", 1)[1]
    s = await svc.repo.get_settings(user["user_id"])
    region = s.get("proxy_region")

    if action == "noop":
        return

    if action == "set":
        context.user_data["awaiting"] = "set_proxy"
        await reply_target(
            update,
            "Send the proxy as <code>host:port:user:pass</code> or <code>host:port</code>.",
        )
        return

    if action == "country":
        context.user_data["awaiting"] = "set_proxy_region"
        await reply_target(
            update,
            "Send the country for local numbers: a 2-letter code (<code>BD</code>) "
            "or a dial prefix (<code>+880</code>).\n\n"
            "This is applied automatically when you save a proxy, so only use this to correct it.",
        )
        return

    if action in {"direct", "server"}:
        stored = "server_default" if action == "server" else "direct"
        await svc.repo.set_setting(user["user_id"], "proxy_mode", stored)
        label = "Direct" if action == "direct" else "Server Default"
        await reply_target(
            update,
            f"✅ Proxy mode: <b>{label}</b>",
            reply_markup=build_proxy_keyboard(stored, s.get("proxy_url"), region),
        )
        return

    if action == "test":
        candidate = await svc.repo.resolve_proxy(user["user_id"], svc.settings.playwright_proxy)
        if s.get("proxy_mode") == "custom" and not candidate:
            await reply_target(update, "❌ No proxy saved. Use Set / Change Proxy first.")
            return
        try:
            cfg = parse_proxy(candidate) if candidate else None
        except ProxyFormatError as exc:
            await reply_target(update, f"❌ Saved proxy is malformed: {escape(str(exc))}")
            return
        if candidate and cfg is None:
            await reply_target(update, "❌ Saved proxy is malformed.")
            return
        url = proxy_url(cfg)
        try:
            async with httpx.AsyncClient(proxy=url, timeout=20.0) as client:
                resp = await client.get("https://api.ipify.org")
            ok, detail = resp.status_code == 200, resp.text.strip()[:45]
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, str(exc)[:60]
        await reply_target(
            update,
            (f"✅ Route OK\nEgress IP: <code>{escape(detail)}</code>" if ok
             else f"❌ Route failed: {escape(detail)}"),
            reply_markup=build_proxy_keyboard(s.get("proxy_mode", "direct"), s.get("proxy_url"), region),
        )


async def _render_language(update: Update, context: ContextTypes.DEFAULT_TYPE, s: dict, page: int = 0) -> None:
    """Render the recovery-language screen, editing in place when possible."""
    mode = s.get("recovery_mode", "normal")
    locale = s.get("recovery_locale")
    label = {
        "normal": "Normal • English",
        "random": "Random • Auto (76 langs)",
        "custom": f"Custom • {locale or 'none'}",
    }.get(mode, mode)
    text = (
        f"🗣 <b>Recovery Language</b>\nRecovery Mode: Active: <b>{escape(label)}</b>\n\n"
        "Normal — English only.\nRandom — auto-picks a language for every number.\n"
        "Custom — fixed language for all numbers."
    )
    markup = build_language_keyboard(mode, locale, page)
    query = update.callback_query
    if query is not None and query.message is not None:
        try:
            await query.message.edit_text(text, parse_mode=ParseMode.HTML, reply_markup=markup)
            return
        except Exception:  # noqa: BLE001
            pass
    await reply_target(update, text, reply_markup=markup)


async def language_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show recovery-language settings."""
    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    s = await svc.repo.get_settings(user["user_id"])
    await _render_language(update, context, s, 0)


async def language_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle `lang:*` callbacks."""
    query = update.callback_query
    if query is None or not query.data:
        return
    await query.answer()
    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    parts = query.data.split(":")
    action = parts[1] if len(parts) > 1 else ""
    arg = parts[2] if len(parts) > 2 else None
    s = await svc.repo.get_settings(user["user_id"])

    if action == "noop":
        return

    if action == "page":
        try:
            page = int(arg or "0")
        except ValueError:
            page = 0
        await _render_language(update, context, s, page)
        return

    if action == "set":
        if arg not in LOCALE_CODES:
            await reply_target(update, f"❌ Unknown locale: <code>{escape(arg or '')}</code>")
            return
        await svc.repo.set_setting(user["user_id"], "recovery_locale", arg)
        await svc.repo.set_setting(user["user_id"], "recovery_mode", "custom")
        await _render_language(
            update, context, {"recovery_mode": "custom", "recovery_locale": arg}
        )
        return

    if action == "custom":
        context.user_data["awaiting"] = "set_locale"
        await reply_target(
            update, "Send a locale code, e.g. <code>en_US</code>, <code>es_ES</code>, <code>ar_AR</code>."
        )
        return

    if action in {"normal", "random"}:
        await svc.repo.set_setting(user["user_id"], "recovery_mode", action)
        await _render_language(
            update,
            context,
            {"recovery_mode": action, "recovery_locale": s.get("recovery_locale")},
        )


async def switch_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Cycle Lite → Basic → Official."""
    from peradox.handlers.messaging import mode_label

    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    s = await svc.repo.get_settings(user["user_id"])
    order = ["fb_lite", "fb_basic", "fb_official"]
    current = s.get("active_mode") or "fb_official"
    nxt = order[(order.index(current) + 1) % len(order)] if current in order else order[0]
    await svc.repo.set_setting(user["user_id"], "active_mode", nxt)
    label = mode_label(nxt)
    await reply_target(
        update, f"🔀 Active Mode: <b>{label}</b>", reply_markup=build_main_reply_keyboard()
    )