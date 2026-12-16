"""Bulk recovery run: worker pool, progress, pre-flight quota, failed file."""

from __future__ import annotations

import asyncio
import io
import secrets
import time

from telegram import Message, Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from peradox.handlers.context import (
    check_and_prompt_quota,
    clear_pending_state,
    ensure_user,
    get_services,
    reply_target,
)
from peradox.i18n import t
from peradox.keyboards import (
    build_bulk_done_keyboard,
    build_bulk_running_keyboard,
)
from peradox.services.messaging import DeliveryResult, normalize_e164
from peradox.handlers.messaging import resolve_transport


def _bar(done: int, total: int, width: int = 10) -> str:
    filled = int(width * done / total) if total else 0
    return "▓" * filled + "░" * (width - filled)


async def _send(update: Update, text: str, **kwargs) -> Message:
    """Send and hand back the Message; reply_target discards it."""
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
    clear_pending_state(context)
    context.user_data["awaiting"] = "bulk_recipients"
    await reply_target(
        update,
        "📋 <b>Bulk SMS Send</b>\n\n"
        "Paste phone numbers (one per line) or upload a <code>.txt</code> file directly.",
    )


async def run_bulk(
    update: Update, context: ContextTypes.DEFAULT_TYPE, user: dict, raw: str
) -> None:
    """Execute the batch with a worker pool, a pinned transport, and throttled progress."""
    svc = get_services(context)
    tokens = [t.strip() for t in raw.replace(",", "\n").splitlines() if t.strip()]
    unique = list(dict.fromkeys(tokens))
    numbers = [n for n in unique if normalize_e164(n)]
    dropped = len(unique) - len(numbers)

    if not numbers:
        await reply_target(update, "❌ No valid E.164 numbers found.")
        return
    if len(numbers) > svc.settings.bulk_max_rows:
        await reply_target(
            update, f"❌ {len(numbers)} numbers — max {svc.settings.bulk_max_rows} per batch."
        )
        return

    settings = await svc.repo.get_settings(user["user_id"])
    proxy = await svc.repo.resolve_proxy(user["user_id"], svc.settings.playwright_proxy)
    mode = settings.get("active_mode", "fb_official")
    lang_mode = settings.get("recovery_mode", "normal")
    fixed = settings.get("recovery_locale")
    timeout = svc.settings.playwright_timeout
    workers = max(1, min(svc.settings.bulk_concurrency, len(numbers)))
    batch_id = f"BATCH-{secrets.token_hex(4).upper()}"
    mode_label = {"fb_lite": "FB Lite", "fb_basic": "FB Basic"}.get(mode, "FB Official")

    decision = await svc.subscriptions.check_quota(user, skip_rate=True)
    if not decision.allowed:
        await reply_target(update, t(user["language"], "quota_preflight_blocked"))
        return
    budget = decision.remaining

    if budget is not None and len(numbers) > budget:
        await reply_target(
            update,
            t(user["language"], "quota_preflight", have=budget, want=len(numbers)),
        )

    context.user_data["bulk_cancel"] = False
    context.user_data["bulk_failures"] = []

    warm = getattr(svc.messaging.provider, "warm", None)
    if warm is not None:
        await warm()

    progress = await _send(
        update,
        f"<b>BULK RECOVERY • {mode_label}</b>\n{_bar(0, len(numbers))} 0/{len(numbers)} (0%)",
        reply_markup=build_bulk_running_keyboard(),
    )
    chat_id, msg_id = progress.chat_id, progress.message_id
    started = time.perf_counter()
    sent = failed = blocked = processed = 0
    rows: list[str] = []
    stopped = False
    last_edit = 0.0
    pinned: list[str | None] = [None]
    lock = asyncio.Lock()
    queue: asyncio.Queue[str] = asyncio.Queue()
    for num in numbers:
        queue.put_nowait(num)

    async def worker() -> None:
        nonlocal sent, failed, blocked, processed, stopped, budget, last_edit
        while True:
            if stopped or context.user_data.get("bulk_cancel"):
                stopped = True
                return
            if budget is not None and budget <= 0:
                stopped = True
                return
            try:
                num = queue.get_nowait()
            except asyncio.QueueEmpty:
                return

            pin = pinned[0]
            t0 = time.perf_counter()
            try:
                res = await asyncio.wait_for(
                    svc.messaging.send_authorized_message(
                        user_id=user["user_id"],
                        raw_recipient=num,
                        body="RECOVERY",
                        channel=user["preferred_channel"],
                        mode="bulk",
                        batch_id=batch_id,
                        proxy=proxy,
                        locale=fixed,
                        locale_mode=lang_mode,
                        transport=pin or resolve_transport(mode),
                        fallback=pin is None,
                    ),
                    timeout=timeout,
                )
            except asyncio.TimeoutError:
                res = DeliveryResult(False, "playwright", num, error="timeout")
            elapsed = time.perf_counter() - t0

            if res.success and pinned[0] is None:
                pinned[0] = res.transport or resolve_transport(mode)

            now = time.perf_counter()
            snapshot = ""
            async with lock:
                if res.success:
                    await svc.subscriptions.consume(user["user_id"], decision)
                    sent += 1
                    if budget is not None:
                        budget -= 1
                    rows.append(f"✅ {num} · {elapsed:.1f}s")
                elif "opt" in (res.error or "").lower():
                    blocked += 1
                    rows.append(f"🚫 {num} · not opted in")
                    context.user_data["bulk_failures"].append((num, res.error or "not opted in"))
                else:
                    failed += 1
                    rows.append(f"❌ {num} · {elapsed:.1f}s · {(res.error or '')[:36]}")
                    context.user_data["bulk_failures"].append((num, res.error or "unknown"))
                processed += 1

                if now - last_edit >= 1.2:
                    last_edit = now
                    snapshot = (
                        f"<b>BULK RECOVERY • {mode_label}</b>\n"
                        f"{_bar(processed, len(numbers))} {processed}/{len(numbers)} "
                        f"({int(100 * processed / len(numbers))}%) "
                        f"· {now - started:.0f}s · {processed / max(now - started, 0.01):.1f}/s\n"
                        f"OTP Sent: {sent} · Failed: {failed} · Blocked: {blocked}\n"
                        + "\n".join(rows[-8:])
                    )

            if snapshot:
                try:
                    await context.bot.edit_message_text(
                        chat_id=chat_id,
                        message_id=msg_id,
                        text=snapshot,
                        reply_markup=build_bulk_running_keyboard(),
                    )
                except Exception:  # noqa: BLE001
                    pass

    await asyncio.gather(*(worker() for _ in range(workers)))

    failures = context.user_data.get("bulk_failures") or []
    if failures:
        buf = "\n".join(f"{n}\t{why}" for n, why in failures)
        await update.effective_chat.send_document(
            document=io.BytesIO(buf.encode()),
            filename=f"failed_{batch_id}.txt",
            caption=f"Failed ({len(failures)}) · {batch_id}",
        )

    tail = f"\n⚠️ Dropped {dropped} invalid." if dropped else ""
    if stopped:
        tail += "\n🛑 Stopped early (cancel or quota)."
    await context.bot.edit_message_text(
        chat_id=chat_id,
        message_id=msg_id,
        text=(
            f"<b>BULK RECOVERY • {mode_label} • COMPLETE</b>\n"
            f"{_bar(processed, len(numbers))} {processed}/{len(numbers)} "
            f"· {time.perf_counter() - started:.0f}s\n"
            f"OTP Sent: {sent} · Failed: {failed} · Blocked: {blocked}{tail}\n\n"
            + "\n".join(rows[-10:]) + "\n\nDone • files delivered below"
        ),
        reply_markup=build_bulk_done_keyboard(bool(failures)),
    )
    clear_pending_state(context)


async def bulk_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle `bulk:cancel`, `bulk:new`, `bulk:failed`."""
    query = update.callback_query
    if query is None or not query.data:
        return
    await query.answer()
    action = query.data.split(":", 1)[1]

    if action == "cancel":
        context.user_data["bulk_cancel"] = True
        await reply_target(update, "🛑 Cancelling after the current number…")
    elif action == "new":
        await start_bulk(update, context)
    elif action == "failed":
        failures = context.user_data.get("bulk_failures") or []
        if not failures:
            await reply_target(update, "No failures in the last batch.")
            return
        buf = "\n".join(f"{n}\t{why}" for n, why in failures)
        await update.effective_chat.send_document(
            document=io.BytesIO(buf.encode()),
            filename="failed_retry.txt",
            caption=f"Failed ({len(failures)})",
        )