"""Bulk OTP trigger over the two-request HTTP chain."""

from __future__ import annotations

import asyncio
import io
import secrets
import time

from html import escape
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
from peradox.handlers.messaging import mode_label, resolve_transport
from peradox.keyboards import build_bulk_done_keyboard, build_bulk_running_keyboard
from peradox.services import fb_engine
from peradox.services.messaging import normalize_e164
from peradox.services.proxy_check import ProxyFormatError

_PROGRESS_EVERY = 2.5


def _bar(done: int, total: int, width: int = 10) -> str:
    filled = int(width * done / total) if total else 0
    return "▓" * filled + "░" * (width - filled)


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
    clear_pending_state(context)
    context.user_data["awaiting"] = "bulk_recipients"
    await reply_target(
        update,
        "📋 <b>Bulk OTP Trigger</b>\n\n"
        "Paste numbers or upload a <code>.txt</code> / <code>.csv</code> file.\n"
        "Use E.164 with country code: <code>+8801712345678</code>.",
    )


async def run_bulk(
    update: Update, context: ContextTypes.DEFAULT_TYPE, user: dict, raw: str
) -> None:
    """Pre-flight the proxy, then run the batch across sticky workers."""
    svc = get_services(context)
    cfg = svc.settings

    tokens = [t.strip() for t in raw.replace(",", "\n").replace(";", "\n").splitlines() if t.strip()]
    unique = list(dict.fromkeys(tokens))
    numbers = [n for n in unique if normalize_e164(n)]
    dropped = len(unique) - len(numbers)

    if not numbers:
        await reply_target(update, "❌ No valid E.164 numbers found.")
        return
    if len(numbers) > cfg.bulk_max_rows:
        await reply_target(update, f"❌ {len(numbers)} numbers — max {cfg.bulk_max_rows} per batch.")
        return

    stored = await svc.repo.get_settings(user["user_id"])
    raw_proxy = await svc.repo.resolve_proxy(user["user_id"], cfg.playwright_proxy)
    if not raw_proxy:
        await reply_target(
            update,
            "❌ No proxy set. Bulk needs a sticky residential proxy — open 🌐 Proxy first.",
        )
        return
    try:
        template = fb_engine.StickyProxy.parse(raw_proxy)
    except (ProxyFormatError, ValueError) as exc:
        await reply_target(update, f"❌ Saved proxy unusable: {escape(str(exc))}")
        return
    if not template.user:
        await reply_target(
            update,
            "❌ Proxy has no credentials. Sticky sessions need "
            "<code>host:port:user:pass</code> so <code>-sessid-</code> can be appended.",
        )
        return

    locale = stored.get("recovery_locale") or cfg.default_locale
    if stored.get("recovery_mode") == "random":
        from peradox.locales import RECOVERY_LOCALES

        locale = secrets.choice(RECOVERY_LOCALES)[0]
    template = template.with_country(locale.split("_")[1].lower())
    transport = resolve_transport(stored.get("active_mode"))

    probe_msg = await _send(update, "🔎 Probing proxy…")
    distinct, rtt = await fb_engine.probe_proxy(template, cfg.bulk_probe_count, cfg.bulk_rpm_per_ip)
    try:
        await probe_msg.delete()
    except Exception:  # noqa: BLE001
        pass

    if distinct == 0:
        await reply_target(update, "❌ Proxy unreachable. Check credentials, then retry.")
        return
    if distinct < cfg.bulk_min_distinct_ips:
        await reply_target(
            update,
            f"❌ Only <b>{distinct}</b> distinct IP from {cfg.bulk_probe_count} probes — "
            "this looks like a rotating gateway. Use a sticky session proxy.",
        )
        return

    fresh = await svc.repo.get_user(user["user_id"])
    decision = await svc.subscriptions.check_quota(fresh) if fresh else None
    if decision is None or not decision.allowed:
        await reply_target(update, "❌ Quota or rate limit reached.")
        return
    remaining = decision.remaining

    count = fb_engine.plan_workers(len(numbers), cfg.bulk_rpm_per_ip, cfg.bulk_concurrency)
    eta = len(numbers) / max(1.0, count * cfg.bulk_rpm_per_ip / 60.0)
    batch_id = f"BATCH-{secrets.token_hex(4).upper()}"
    label = mode_label(stored.get("active_mode"))

    context.user_data["bulk_cancel"] = False
    context.user_data["bulk_failures"] = []

    progress = await _send(
        update,
        f"<b>BULK OTP • {label}</b>\n"
        f"{_bar(0, len(numbers))} 0/{len(numbers)}\n"
        f"{count} workers · {distinct} IPs · {rtt:.1f}s RTT · ETA ~{eta / 60:.0f}m",
        reply_markup=build_bulk_running_keyboard(),
    )
    chat_id, msg_id = progress.chat_id, progress.message_id
    started = time.monotonic()

    counters = {s: 0 for s in fb_engine.STATE_LABELS}
    processed = 0
    rows: list[tuple[str, str, str]] = []
    stop = asyncio.Event()
    queue: asyncio.Queue[str] = asyncio.Queue()
    for n in numbers:
        queue.put_nowait(n)

    workers = [
        fb_engine.Worker(template, fb_engine.TRANSPORTS.get(transport, fb_engine.TRANSPORTS["m"]),
                         locale, cfg.bulk_rpm_per_ip)
        for _ in range(count)
    ]
    await asyncio.gather(*(w.start() for w in workers))

    lock = asyncio.Lock()
    quota_left = [remaining]

    def _can_spend() -> bool:
        return quota_left[0] is None or quota_left[0] > 0

    async def consume_one(number: str, worker: fb_engine.Worker) -> None:
        nonlocal processed
        state, detail = await worker.send(number, transport)

        if state in fb_engine.RETRY_STATES:
            retry = fb_engine.Worker(worker.proxy, worker.host, worker.locale, cfg.bulk_rpm_per_ip)
            try:
                await retry.start()
                state, detail = await retry.send(number, transport)
            finally:
                await retry.close()

        async with lock:
            counters[state] = counters.get(state, 0) + 1
            rows.append((number, state, detail))
            processed += 1
            if state in fb_engine.OK_STATES:
                if quota_left[0] is not None:
                    quota_left[0] -= 1
                await svc.repo.log_message(
                    user_id=user["user_id"], recipient=number, channel="sms",
                    provider="http", mode="bulk", body_preview="OTP",
                    status="sent", batch_id=batch_id,
                    locale=locale, transport=transport,
                )
                await svc.repo.increment_user_delivery(user["user_id"], success=True)
                await svc.subscriptions.consume(user["user_id"], decision)
            else:
                await svc.repo.log_message(
                    user_id=user["user_id"], recipient=number, channel="sms",
                    provider="http", mode="bulk", body_preview="OTP",
                    status="failed", error_message=f"{state}: {detail}",
                    batch_id=batch_id, locale=locale, transport=transport,
                )
                await svc.repo.increment_user_delivery(user["user_id"], success=False)
                context.user_data["bulk_failures"].append((number, state, detail))

    async def consumer(worker: fb_engine.Worker) -> None:
        while not stop.is_set():
            try:
                number = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            if not _can_spend():
                stop.set()
                return
            await consume_one(number, worker)

    async def reporter() -> None:
        while not stop.is_set():
            await asyncio.sleep(_PROGRESS_EVERY)
            pct = int(100 * processed / len(numbers)) if numbers else 0
            rate = processed / max(time.monotonic() - started, 0.01) * 60
            try:
                await context.bot.edit_message_text(
                    chat_id=chat_id,
                    message_id=msg_id,
                    text=(
                        f"<b>BULK OTP • {label}</b>\n"
                        f"{_bar(processed, len(numbers))} {processed}/{len(numbers)} ({pct}%)\n"
                        f"✅ {sum(counters[s] for s in fb_engine.OK_STATES)} · "
                        f"❌ {counters[fb_engine.NO_ACCOUNT]} no-acct · "
                        f"⏳ {counters[fb_engine.RATE_LIMITED]} throttled · "
                        f"🛡 {counters[fb_engine.CHECKPOINT]} checkpt\n"
                        f"{rate:.0f}/min · {time.monotonic() - started:.0f}s"
                    ),
                    reply_markup=build_bulk_running_keyboard(),
                )
            except Exception:  # noqa: BLE001
                pass
            if context.user_data.get("bulk_cancel"):
                stop.set()

    reporter_task = asyncio.create_task(reporter())
    try:
        await asyncio.gather(*(consumer(w) for w in workers))
    finally:
        stop.set()
        await asyncio.gather(*(w.close() for w in workers), return_exceptions=True)
        await asyncio.gather(reporter_task, return_exceptions=True)

    failures = context.user_data.get("bulk_failures") or []
    if failures:
        buf = "number,state,detail\n" + "\n".join(f"{n},{s},{d}" for n, s, d in failures)
        await update.effective_chat.send_document(
            document=io.BytesIO(buf.encode()),
            filename=f"failed_{batch_id}.csv",
            caption=f"Failed {len(failures)} · {batch_id}",
        )

    tail = f"\n⚠️ Dropped {dropped} invalid." if dropped else ""
    if stop.is_set() and processed < len(numbers):
        tail += f"\n🛑 Stopped at {processed}/{len(numbers)}."
    ok_total = sum(counters[s] for s in fb_engine.OK_STATES)
    await context.bot.edit_message_text(
        chat_id=chat_id,
        message_id=msg_id,
        text=(
            f"<b>BULK OTP • {label} • DONE</b>\n"
            f"{_bar(processed, len(numbers))} {processed}/{len(numbers)} "
            f"· {time.monotonic() - started:.0f}s\n"
            f"✅ Triggered {ok_total} · ❌ No account {counters[fb_engine.NO_ACCOUNT]} · "
            f"⏳ Throttled {counters[fb_engine.RATE_LIMITED]} · "
            f"🛡 Checkpoint {counters[fb_engine.CHECKPOINT]} · "
            f"🔌 Proxy {counters[fb_engine.PROXY_FAIL]}{tail}"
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
        await reply_target(update, "🛑 Cancelling…")
    elif action == "new":
        await start_bulk(update, context)
    elif action == "failed":
        failures = context.user_data.get("bulk_failures") or []
        if not failures:
            await reply_target(update, "No failures in the last batch.")
            return
        buf = "number,state,detail\n" + "\n".join(f"{n},{s},{d}" for n, s, d in failures)
        await update.effective_chat.send_document(
            document=io.BytesIO(buf.encode()),
            filename="failed_retry.csv",
            caption=f"Failed {len(failures)}",
        )