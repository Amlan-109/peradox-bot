"""Bulk recovery run: normalise, persist, hand off to the engine."""

from __future__ import annotations

import asyncio

from telegram import Message, Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from peradox.engine import batch as engine_batch
from peradox.engine.geo import (
    dial_code,
    flag,
    modal_region,
    region_from_settings,
    resolve_geo,
)
from peradox.engine.normalize import prepare, split_rows
from peradox.handlers.context import (
    check_and_prompt_quota,
    clear_pending_state,
    ensure_user,
    get_services,
    reply_target,
)
from peradox.i18n import t

_BUFFER_KEY = "bulk_buffer"
_BUFFER_GEN = "bulk_buffer_gen"
_DEBOUNCE_S = 2.5


async def _send(update: Update, text: str, **kwargs) -> Message:
    kwargs.setdefault("parse_mode", ParseMode.HTML)
    message = update.effective_message
    if message is not None:
        return await message.reply_text(text, **kwargs)
    return await update.effective_chat.send_message(text, **kwargs)


async def start_bulk(
    update: Update, context: ContextTypes.DEFAULT_TYPE, force: bool = False
) -> None:
    """Prompt for the number list, or offer Resume vs. fresh."""
    user = await ensure_user(update, context)
    if user is None:
        return
    if await check_and_prompt_quota(update, context, user) is None:
        return
    svc = get_services(context)

    active = await svc.repo.count_active_batches(user["user_id"])
    if active >= max(svc.settings.max_active_per_user, 1):
        running = await svc.repo.fetch_running_batch(user["user_id"])
        where = (
            f"<code>{running['id']}</code> — {running['processed']}/{running['total']} done"
            if running
            else "a batch"
        )
        await reply_target(
            update,
            f"⏳ {where} is still running. Wait for it, or stop it first.",
            reply_markup=engine_batch.running_keyboard(),
        )
        return

    paused = await svc.repo.paused_batches(user["user_id"])
    if paused and not force:
        batch = paused[0]
        left = await svc.repo.pending_count(batch["id"])
        await reply_target(
            update,
            f"⏸ <b>{batch['id']}</b> is paused with {left} number(s) left.\n\n"
            "Resume it, or start a fresh batch and drop the old one.",
            reply_markup=engine_batch.paused_keyboard(batch["id"]),
        )
        return

    if paused and force:
        for batch in paused:
            await svc.repo.abandon_batch(batch["id"])

    stored = await svc.repo.get_settings(user["user_id"])
    region = region_from_settings(stored, svc.settings.bulk_geo)
    country_line = (
        f"\n🌍 Local numbers use {flag(region)} <b>{region}</b> ({dial_code(region)}) — "
        "no country code needed."
        if region
        else "\n🌍 No country set — include the country code (+880…), or set a proxy."
    )

    clear_pending_state(context)
    context.user_data.pop(_BUFFER_KEY, None)
    context.user_data.pop(_BUFFER_GEN, None)
    context.user_data["awaiting"] = "bulk_recipients"
    await reply_target(
        update,
        "📋 <b>Bulk Recovery</b>\n\n"
        "Paste phone numbers (one per line) or upload a <code>.txt</code> / <code>.csv</code>.\n"
        "The batch is saved before the first request, so a restart resumes it."
        + country_line,
    )


async def queue_bulk_text(
    update: Update, context: ContextTypes.DEFAULT_TYPE, user: dict, text: str
) -> None:
    """Merge Telegram's message chunks into one batch, then run it."""
    context.user_data.setdefault(_BUFFER_KEY, []).append(text)
    generation = context.user_data.get(_BUFFER_GEN, 0) + 1
    context.user_data[_BUFFER_GEN] = generation

    await asyncio.sleep(_DEBOUNCE_S)
    if context.user_data.get(_BUFFER_GEN) != generation:
        return

    chunks = context.user_data.pop(_BUFFER_KEY, [])
    context.user_data.pop(_BUFFER_GEN, None)
    await run_bulk(update, context, user, "\n".join(chunks))


async def run_bulk(
    update: Update, context: ContextTypes.DEFAULT_TYPE, user: dict, raw: str
) -> None:
    """Validate, persist, and start a batch."""
    svc = get_services(context)
    settings = svc.settings
    tokens = [token.strip() for token in raw.replace(",", "\n").splitlines() if token.strip()]

    stored = await svc.repo.get_settings(user["user_id"])
    default_region = region_from_settings(stored, settings.bulk_geo)

    numbers, regions, dropped = prepare(
        split_rows("\n".join(tokens)) if tokens else [],
        default_region,
        settings.bulk_max_rows,
    )
    if not numbers:
        if default_region:
            await reply_target(
                update,
                f"❌ No valid numbers found for {flag(default_region)} {default_region}. "
                "Check the country on the proxy screen, or add the country code.",
            )
        else:
            await reply_target(
                update,
                "❌ No valid numbers found. Include the country code (+880…), "
                "or set a proxy so the country is known.",
            )
        return
    if len(numbers) > settings.bulk_max_rows:
        await reply_target(
            update,
            f"❌ {len(numbers)} numbers — max {settings.bulk_max_rows} per batch.",
        )
        return

    geo = resolve_geo(
        modal_region(regions),
        settings.bulk_geo or None,
        stored.get("recovery_locale") if stored.get("recovery_mode") == "custom" else None,
    )

    decision = await svc.subscriptions.check_quota(user, skip_rate=True)
    if not decision.allowed:
        await reply_target(update, t(user["language"], "quota_preflight_blocked"))
        return
    if decision.remaining is not None and len(numbers) > decision.remaining:
        await reply_target(
            update,
            t(user["language"], "quota_preflight", have=decision.remaining, want=len(numbers)),
        )

    batch_id = engine_batch.new_batch_id()
    chat_id = update.effective_chat.id
    await svc.repo.create_batch(
        batch_id=batch_id,
        user_id=user["user_id"],
        geo=geo.region,
        engine=settings.bulk_engine,
        locale=geo.locale,
        total=len(numbers),
        chat_id=chat_id,
        numbers=numbers,
    )

    proxy = await svc.repo.resolve_proxy(user["user_id"], settings.playwright_proxy)
    route = "proxy" if proxy else "direct"
    dropped_note = f"\n⚠️ Dropped {dropped} invalid." if dropped else ""
    region_note = (
        f"\n🌍 Local numbers completed with {flag(default_region)} {dial_code(default_region)}"
        if default_region
        else ""
    )
    ack = await _send(
        update,
        f"<b>BULK RECOVERY · {geo.region}</b>\n"
        f"{len(numbers)} numbers queued · {geo.locale} · {route}\n"
        f"Batch <code>{batch_id}</code>{dropped_note}{region_note}",
        reply_markup=engine_batch.running_keyboard(),
    )
    await svc.repo.set_batch_message(batch_id, ack.message_id)
    await engine_batch.start(svc, batch_id, context.bot)
    clear_pending_state(context)


async def reset_batches_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Drop every paused batch for this user so new runs are unblocked."""
    user = await ensure_user(update, context)
    if user is None:
        return
    svc = get_services(context)
    paused = await svc.repo.paused_batches(user["user_id"])
    for batch in paused:
        await svc.repo.abandon_batch(batch["id"])
    await reply_target(update, f"🧹 Dropped {len(paused)} paused batch(es).")


async def bulk_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle `bulk:cancel`, `bulk:resume[:id]` and `bulk:new`."""
    query = update.callback_query
    if query is None or not query.data:
        return
    await query.answer()
    parts = query.data.split(":", 2)
    action = parts[1]
    arg = parts[2] if len(parts) > 2 else None
    svc = get_services(context)
    user = await ensure_user(update, context)
    if user is None:
        return

    if action == "cancel":
        running = await svc.repo.fetch_running_batch(user["user_id"])
        if running is None:
            await reply_target(update, "Nothing is running right now.")
            return
        await engine_batch.cancel(running["id"])
        await reply_target(
            update,
            "🛑 Stopping after the numbers already in flight. The rest stay queued.",
            reply_markup=engine_batch.paused_keyboard(running["id"]),
        )
    elif action == "resume":
        target = arg
        if not target:
            paused = await svc.repo.paused_batches(user["user_id"])
            target = paused[0]["id"] if paused else None
        if not target or not await engine_batch.resume(svc, target, context.bot):
            await reply_target(update, "❌ Nothing to resume.")
            return
        await reply_target(update, f"▶️ Resuming <code>{target}</code>.")
    elif action == "new":
        await start_bulk(update, context, force=True)