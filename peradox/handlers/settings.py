"""Proxy, recovery-language, and transport-mode settings."""

from __future__ import annotations

from html import escape

import httpx
from telegram import Update
from telegram.ext import ContextTypes

from peradox.handlers.context import ensure_user, get_services, reply_target
from peradox.keyboards import (
    build_language_keyboard,
    build_main_reply_keyboard,
    build_proxy_keyboard,
)
from peradox.services.messaging import parse_proxy_url


async def proxy_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show proxy settings with the saved route."""
    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    s = await svc.repo.get_settings(user["user_id"])
    saved = s.get("proxy_url")
    body = (
        "🌐 <b>Proxy</b>\n"
        "Use Test Connection for backend evidence. Number results show the actual route used."
    )
    if saved:
        body += f"\n\nSaved custom proxy\n<code>{escape(saved)}</code>"
    await reply_target(
        update, body, reply_markup=build_proxy_keyboard(s.get("proxy_mode", "direct"), saved)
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

    if action == "noop":
        return

    if action == "set":
        context.user_data["awaiting"] = "set_proxy"
        await reply_target(
            update,
            "Send the proxy as <code>host:port:user:pass</code> or <code>host:port</code>.",
        )
        return

    if action in {"direct", "server"}:
        stored = "server_default" if action == "server" else "direct"
        await svc.repo.set_setting(user["user_id"], "proxy_mode", stored)
        label = "Direct" if action == "direct" else "Server Default"
        await reply_target(
            update,
            f"✅ Proxy mode: <b>{label}</b>",
            reply_markup=build_proxy_keyboard(stored, s.get("proxy_url")),
        )
        return

    if action == "test":
        candidate = await svc.repo.resolve_proxy(user["user_id"], svc.settings.playwright_proxy)
        if s.get("proxy_mode") == "custom" and not candidate:
            await reply_target(update, "❌ No proxy saved. Use Set / Change Proxy first.")
            return
        cfg = parse_proxy_url(candidate) if candidate else None
        if candidate and cfg is None:
            await reply_target(update, "❌ Saved proxy is malformed.")
            return
        url = None
        if cfg:
            cred = f"{cfg['username']}:{cfg['password']}@" if cfg.get("username") else ""
            url = cfg["server"].replace("http://", f"http://{cred}")
        try:
            async with httpx.AsyncClient(proxy=url, timeout=10.0) as client:
                resp = await client.get("https://api.ipify.org")
            ok, detail = resp.status_code == 200, resp.text.strip()[:45]
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, str(exc)[:60]
        await reply_target(
            update,
            (f"✅ Route OK\nEgress IP: <code>{escape(detail)}</code>" if ok
             else f"❌ Route failed: {escape(detail)}"),
            reply_markup=build_proxy_keyboard(s.get("proxy_mode", "direct"), s.get("proxy_url")),
        )


async def language_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show recovery-language settings."""
    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    s = await svc.repo.get_settings(user["user_id"])
    mode = s.get("recovery_mode", "normal")
    label = {
        "normal": "Normal • English",
        "random": "Random • Auto (76 langs)",
        "custom": f"Custom • {s.get('recovery_locale') or 'none'}",
    }.get(mode, mode)
    await reply_target(
        update,
        f"🗣 <b>Recovery Language</b>\nRecovery Mode: Active: <b>{escape(label)}</b>\n\n"
        "Normal — English only.\nRandom — auto-picks a language for every number.\n"
        "Custom — fixed language for all numbers.",
        reply_markup=build_language_keyboard(mode, s.get("recovery_locale")),
    )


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
    action = query.data.split(":", 1)[1]

    if action == "custom":
        context.user_data["awaiting"] = "set_locale"
        await reply_target(
            update, "Send a locale code, e.g. <code>en_US</code>, <code>es_ES</code>, <code>ar_AR</code>."
        )
        return

    await svc.repo.set_setting(user["user_id"], "recovery_mode", action)
    s = await svc.repo.get_settings(user["user_id"])
    await reply_target(
        update,
        f"✅ Recovery mode: <b>{action}</b>",
        reply_markup=build_language_keyboard(action, s.get("recovery_locale")),
    )


async def switch_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Flip between transport modes."""
    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    s = await svc.repo.get_settings(user["user_id"])
    nxt = "fb_basic" if s.get("active_mode") == "fb_official" else "fb_official"
    await svc.repo.set_setting(user["user_id"], "active_mode", nxt)
    label = "FB Official" if nxt == "fb_official" else "FB Basic"
    await reply_target(
        update, f"🔀 Active Mode: <b>{label}</b>", reply_markup=build_main_reply_keyboard()
    )