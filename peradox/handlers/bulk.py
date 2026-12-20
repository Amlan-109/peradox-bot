"""Bulk recovery run: normalise, persist, hand off to the engine."""

from __future__ import annotations

import asyncio

from telegram import Message, Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from peradox.engine import batch as engine_batch
from peradox.engine.geo import modal_region, resolve_geo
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


async def start_bulk(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Prompt for the number list."""
    user = await ensure_user(update, context)
    if user is None:
        return
    if await check_and_prompt_quota(update, context, user) is None:
        return
    svc = get_services(context)
    active = await svc.repo.count_active_batches(user["user_id"])
    if active >= svc.settings.max_active_per_user:
        await reply_target(
            update,
            f"⏳ You already have {active} batch in flight. Wait for it, or resume it with /bulksend.",
        )
        return
    clear_pending_state(context)
    context.user_data.pop(_BUFFER_KEY, None)
    context.user_data.pop(_BUFFER_GEN, None)
    context.user_data["awaiting"] = "bulk_recipients"
    await reply_target(
        update,
        "📋 <b>Bulk Recovery</b>\n\n"
        "Paste phone numbers (one per line) or upload a <code>.txt</code> / <code>.csv</code>.\n"
        "Include the country code. The batch is saved before the first request, so a restart resumes it.",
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

    numbers, regions, dropped = prepare(
        split_rows("\n".join(tokens)) if tokens else [],
        settings.bulk_geo or None,
        settings.bulk_max_rows,
    )
    if not numbers:
        await reply_target(update, "❌ No valid numbers found. Include the country code (+880…).")
        return
    if len(numbers) > settings.bulk_max_rows:
        await reply_target(
            update,
            f"❌ {len(numbers)} numbers — max {settings.bulk_max_rows} per batch.",
        )
        return

    stored = await svc.repo.get_settings(user["user_id"])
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
    ack = await _send(
        update,
        f"<b>BULK RECOVERY · {geo.region}</b>\n"
        f"{len(numbers)} numbers queued · {geo.locale} · {route}\n"
        f"Batch <code>{batch_id}</code>{dropped_note}",
        reply_markup=engine_batch.running_keyboard(),
    )
    await svc.repo.set_batch_message(batch_id, ack.message_id)
    await engine_batch.start(svc, batch_id, context.bot)
    clear_pending_state(context)


async def bulk_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle `bulk:cancel` and `bulk:new`."""
    query = update.callback_query
    if query is None or not query.data:
        return
    await query.answer()
    action = query.data.split(":", 1)[1]
    svc = get_services(context)

    if action == "cancel":
        user = await ensure_user(update, context)
        if user is None:
            return
        running = await svc.repo.fetch_running_batch(user["user_id"])
        if running is not None:
            await engine_batch.cancel(running["id"])
        await reply_target(update, "🛑 Cancelling after the numbers in flight.")
    elif action == "new":
        await start_bulk(update, context)