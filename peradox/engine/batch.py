"""Batch lifecycle: persistence first, network second. Resumable by design."""

from __future__ import annotations

import asyncio
import io
import csv
import logging
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from peradox.config import Settings
from peradox.db.repository import PeradoxRepository
from peradox.engine.geo import GeoProfile, geo_for_region
from peradox.engine.pool import ProxyPool
from peradox.engine.playwright_worker import PlaywrightWorker
from peradox.engine.trigger import RETRYABLE, TERMINAL, Outcome, Trigger
from peradox.services.proxy_check import parse_gateway

logger = logging.getLogger("peradox.engine.batch")

RUNNING: dict[str, asyncio.Task] = {}
CANCELLED: set[str] = set()
STOP_REASON: dict[str, str] = {}

STATE_KEYS = {
    "OK_SMS": "ok",
    "NO_ACCOUNT": "no_account",
    "CHECKPOINT": "checkpoint",
    "2FA": "twofa",
    "RATE_LIMITED": "throttled",
    "PROXY_FAIL": "proxy_fail",
    "UNKNOWN": "unknown",
}


def new_batch_id() -> str:
    return f"BATCH-{secrets.token_hex(4).upper()}"


def _bar(done: int, total: int, width: int = 10) -> str:
    filled = int(width * done / total) if total else 0
    return "▓" * filled + "░" * (width - filled)


def running_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("🛑 Cancel", callback_data="bulk:cancel")]]
    )


def paused_keyboard(batch_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("▶️ Resume", callback_data=f"bulk:resume:{batch_id}")],
            [InlineKeyboardButton("🆕 Start fresh", callback_data="bulk:new")],
        ]
    )


async def start(
    services,
    batch_id: str,
    bot,
) -> None:
    """Schedule a batch, replacing any stale task for the same id."""
    previous = RUNNING.pop(batch_id, None)
    if previous is not None and not previous.done():
        previous.cancel()
    CANCELLED.discard(batch_id)
    STOP_REASON.pop(batch_id, None)
    RUNNING[batch_id] = asyncio.create_task(_run(services, batch_id, bot))


async def cancel(batch_id: str) -> None:
    CANCELLED.add(batch_id)


async def resume(services, batch_id: str, bot) -> bool:
    """Re-arm a paused batch. Returns False if there is nothing to run."""
    batch = await services.repo.get_batch(batch_id)
    if batch is None or batch["status"] == "done":
        return False
    await start(services, batch_id, bot)
    return True


async def resume_all(services, bot) -> int:
    """Re-arm everything a restart interrupted."""
    settings: Settings = services.settings
    repo: PeradoxRepository = services.repo
    cutoff = (datetime.now(timezone.utc) - timedelta(seconds=settings.inflight_ttl)).isoformat()
    resumed = 0
    for batch in await repo.resumable_batches():
        await repo.release_stale_inflight(batch["id"], cutoff)
        logger.info("resuming batch %s (%s)", batch["id"], batch["status"])
        await start(services, batch["id"], bot)
        resumed += 1
    return resumed


async def _run(services, batch_id: str, bot) -> None:
    settings: Settings = services.settings
    repo: PeradoxRepository = services.repo

    batch = await repo.get_batch(batch_id)
    if batch is None or batch["status"] in {"done", "failed", "abandoned"}:
        RUNNING.pop(batch_id, None)
        return

    # Anything a crash or cancel left mid-flight goes back in the queue first.
    await repo.release_all_inflight(batch_id)
    await repo.set_batch_status(batch_id, "running")
    pending = await repo.pending_targets(batch_id)
    if not pending:
        await _finish(services, batch_id, bot)
        return

    if settings.bulk_engine == "playwright":
        await _run_playwright(services, batch_id, bot, batch)
        return

    geo = geo_for_region(batch["geo"])
    if batch["locale"]:
        geo = GeoProfile(geo.region, geo.proxy_cc, geo.accept_lang, batch["locale"])

    try:
        gateway = parse_gateway(await repo.resolve_proxy(batch["user_id"], settings.playwright_proxy))
    except Exception as exc:  # noqa: BLE001
        logger.warning("proxy unusable for %s: %r", batch_id, exc)
        gateway = None

    pool = ProxyPool(
        gateway,
        geo,
        settings.pool_size,
        settings.rate_per_slot,
        settings.direct_concurrency,
        settings.http_timeout,
    )
    trigger = Trigger(settings.http_timeout)

    queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    for row in pending:
        queue.put_nowait(row)

    stats = {value: 0 for value in STATE_KEYS.values()}
    done = 0
    stopped = False
    lock = asyncio.Lock()
    fatal: list[str] = []

    progress = asyncio.create_task(
        _progress(repo, bot, batch, pool, lambda: done, stats, lock)
    )

    async def worker() -> None:
        nonlocal done, stopped
        while True:
            async with lock:
                if stopped:
                    return
                if batch_id in CANCELLED:
                    stopped = True
                    STOP_REASON.setdefault(batch_id, "cancelled")
                    return
                try:
                    target = queue.get_nowait()
                except asyncio.QueueEmpty:
                    return

            await repo.claim_target(target["id"])
            index, session = await pool.acquire()
            try:
                outcome = await trigger.run(session, target["number"], geo)
            except asyncio.CancelledError:
                pool.release(index)
                raise
            except Exception as exc:  # noqa: BLE001
                logger.exception("target %s raised", target["number"])
                fatal.append(f"{type(exc).__name__}: {str(exc)[:140]}")
                outcome = Outcome("UNKNOWN")
            finally:
                pool.release(index)

            if outcome.state in RETRYABLE and target["attempts"] < settings.retry_max:
                try:
                    await session.rotate()
                except Exception as exc:  # noqa: BLE001
                    logger.warning("rotate failed: %r", exc)
                await asyncio.sleep(1.5 * (target["attempts"] + 1))
                await repo.requeue_target(target["id"])
                queue.put_nowait(target)
                continue

            if outcome.state not in TERMINAL:
                outcome = Outcome("UNKNOWN")

            key = STATE_KEYS.get(outcome.state, "unknown")
            await repo.settle_target(target["id"], outcome.state, outcome.masked)
            await repo.bump_batch_progress(batch_id, 1 if outcome.state == "OK_SMS" else 0, 1)

            async with lock:
                stats[key] += 1
                done += 1

            if outcome.state == "OK_SMS" and _decision is not None:
                try:
                    await services.subscriptions.consume(batch["user_id"], _decision)
                except Exception:  # noqa: BLE001
                    pass

            async with lock:
                if done >= 20 and stats["ok"] == 0 and not stopped:
                    stopped = True
                    STOP_REASON.setdefault(
                        batch_id,
                        "no SMS in the first 20 — routing, proxy or checkpoint problem",
                    )

    _decision = None
    try:
        decision = await services.subscriptions.check_quota(
            await repo.get_user(batch["user_id"]), skip_rate=True
        )
        if decision.allowed:
            _decision = decision
    except Exception:  # noqa: BLE001
        pass

    try:
        await pool.open()
        workers = [asyncio.create_task(worker()) for _ in range(pool.concurrency)]
        results = await asyncio.gather(*workers, return_exceptions=True)
        for result in results:
            if isinstance(result, BaseException) and not isinstance(
                result, asyncio.CancelledError
            ):
                logger.error("worker crashed: %r", result)
                fatal.append(f"{type(result).__name__}: {str(result)[:140]}")
        if done == 0 and fatal:
            STOP_REASON.setdefault(batch_id, fatal[0])
    finally:
        await pool.close()
        progress.cancel()
        current = asyncio.current_task()
        if RUNNING.get(batch_id) is current:
            RUNNING.pop(batch_id, None)
        await _finish(services, batch_id, bot)


async def _run_playwright(services, batch_id: str, bot, batch) -> None:
    """Bulk via real Chromium: official transport, no fallback, one sticky
    proxy session per number."""
    settings: Settings = services.settings
    repo: PeradoxRepository = services.repo
    try:
        proxy = await repo.resolve_proxy(batch["user_id"], settings.playwright_proxy)
    except Exception:  # noqa: BLE001
        proxy = settings.playwright_proxy

    async with PlaywrightWorker(
        proxy, batch["locale"] or settings.default_locale,
        settings.bulk_concurrency, batch["geo"],
    ) as worker:
        pending = await repo.pending_targets(batch_id)
        if not pending:
            await _finish(services, batch_id, bot)
            return

        stats = {value: 0 for value in STATE_KEYS.values()}
        done = 0
        stopped = False
        lock = asyncio.Lock()
        fatal: list[str] = []

        class _ConcurrencyShim:
            concurrency = settings.bulk_concurrency

        progress = asyncio.create_task(
            _progress(repo, bot, batch, _ConcurrencyShim(), lambda: done, stats, lock)
        )

        async def one(target) -> None:
            nonlocal done, stopped
            async with lock:
                if stopped or batch_id in CANCELLED:
                    stopped = True
                    STOP_REASON.setdefault(batch_id, "cancelled")
                    return
            await repo.claim_target(target["id"])
            try:
                state = await worker.send(target["number"])
            except Exception as exc:  # noqa: BLE001
                logger.exception("playwright target %s raised", target["number"])
                fatal.append(f"{type(exc).__name__}: {str(exc)[:140]}")
                state = "UNKNOWN"
            if state in RETRYABLE and target["attempts"] < settings.retry_max:
                await asyncio.sleep(1.5 * (target["attempts"] + 1))
                await repo.requeue_target(target["id"])
                await one(target)
                return
            if state not in TERMINAL:
                state = "UNKNOWN"
            key = STATE_KEYS.get(state, "unknown")
            await repo.settle_target(target["id"], state, None)
            await repo.bump_batch_progress(batch_id, 1 if state == "OK_SMS" else 0, 1)
            async with lock:
                stats[key] += 1
                done += 1
                if done >= 20 and stats["ok"] == 0 and not stopped:
                    stopped = True
                    STOP_REASON.setdefault(
                        batch_id,
                        "no SMS in the first 20 \u2014 routing, proxy or checkpoint problem",
                    )

        try:
            await asyncio.gather(
                *(one(target) for target in pending), return_exceptions=True
            )
            if done == 0 and fatal:
                STOP_REASON.setdefault(batch_id, fatal[0])
        finally:
            progress.cancel()
            current = asyncio.current_task()
            if RUNNING.get(batch_id) is current:
                RUNNING.pop(batch_id, None)
            await _finish(services, batch_id, bot)


async def _progress(repo, bot, batch, pool, done_fn, stats, lock) -> None:
    settings_interval = 2.5
    started = time.monotonic()
    while True:
        await asyncio.sleep(settings_interval)
        total = batch["total"]
        async with lock:
            current = done_fn()
            snapshot = dict(stats)
        elapsed = max(time.monotonic() - started, 0.01)
        rate = current / elapsed
        text = (
            f"<b>BULK RECOVERY · {batch['geo']}</b>\n"
            f"{_bar(current, total)} {current}/{total} · {rate:.1f}/s\n"
            f"Triggered {snapshot['ok']} · No account {snapshot['no_account']}\n"
            f"Throttled {snapshot['throttled']} · Checkpoint {snapshot['checkpoint']}\n"
            f"Pool {pool.concurrency} sessions"
        )
        if not batch["msg_id"]:
            continue
        try:
            await bot.edit_message_text(
                chat_id=batch["chat_id"],
                message_id=batch["msg_id"],
                text=text,
                reply_markup=running_keyboard(),
            )
        except Exception:  # noqa: BLE001
            pass


async def _finish(services, batch_id: str, bot) -> None:
    repo: PeradoxRepository = services.repo
    owner = RUNNING.get(batch_id)
    if owner is not None and not owner.done():
        # A newer task already owns this batch; it will report the outcome.
        return

    batch = await repo.get_batch(batch_id)
    if batch is None:
        return

    await repo.release_all_inflight(batch_id)
    counts = await repo.batch_counts(batch_id)
    rows = await repo.batch_targets(batch_id)
    pending = counts.pop("PENDING", 0)
    counts.pop("inflight", 0)
    ok = counts.get("OK_SMS", 0)
    status = "done" if pending == 0 else "paused"
    await repo.set_batch_status(batch_id, status)
    reason = STOP_REASON.pop(batch_id, None)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["number", "state", "masked"])
    for row in rows:
        writer.writerow([row["number"], row["state"] or "pending", row["masked"] or ""])

    summary = (
        f"<b>BULK RECOVERY · {batch['geo']} · "
        f"{'COMPLETE' if status == 'done' else 'PAUSED'}</b>\n"
        f"Triggered {ok} · No account {counts.get('NO_ACCOUNT', 0)} · "
        f"Checkpoint {counts.get('CHECKPOINT', 0)}\n"
        f"Throttled {counts.get('RATE_LIMITED', 0)} · "
        f"Proxy fails {counts.get('PROXY_FAIL', 0)} · Unknown {counts.get('UNKNOWN', 0)}"
    )
    if reason:
        summary += f"\n⚠️ Stopped: {reason}."
    if pending:
        summary += f"\n{pending} still queued — tap Resume, or start fresh."

    markup = (
        InlineKeyboardMarkup([[InlineKeyboardButton("🚀 New Bulk", callback_data="bulk:new")]])
        if status == "done"
        else paused_keyboard(batch_id)
    )
    try:
        await bot.edit_message_text(
            chat_id=batch["chat_id"],
            message_id=batch["msg_id"],
            text=summary,
            reply_markup=markup,
        )
    except Exception:  # noqa: BLE001
        pass

    try:
        await bot.send_document(
            chat_id=batch["chat_id"],
            document=io.BytesIO(buffer.getvalue().encode()),
            filename=f"{batch_id}.csv",
            caption=f"{ok}/{batch['total']} triggered",
        )
    except Exception:  # noqa: BLE001
        pass