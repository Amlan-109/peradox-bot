"""Batch lifecycle: persistence first, network second. Resumable by design."""

from __future__ import annotations

import asyncio
import csv
import io
import logging
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from peradox.config import Settings
from peradox.db.repository import PeradoxRepository
from peradox.engine.geo import GeoProfile, geo_for_region
from peradox.engine.playwright_worker import PlaywrightWorker
from peradox.engine.pool import ProxyPool
from peradox.engine.trigger import RETRYABLE, TERMINAL, Outcome, Trigger
from peradox.services.proxy_check import parse_gateway

logger = logging.getLogger("peradox.engine.batch")

RUNNING: dict[str, asyncio.Task] = {}
CANCELLED: set[str] = set()
STOP_REASON: dict[str, str] = {}

# The breaker only fires after this many seconds AND a concurrency-scaled floor,
# so a cold pool is never declared dead while it is still warming.
STOP_MIN_SECONDS = 45.0

STATE_KEYS = {
    "OK_SMS": "ok",
    "NO_ACCOUNT": "no_account",
    "CHECKPOINT": "checkpoint",
    "2FA": "twofa",
    "CAPTCHA": "captcha",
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


async def start(services, batch_id: str, bot) -> None:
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


def _stop_rule(done: int, ok: int, width: int, elapsed: float, floor: int) -> bool:
    """Zero successes, past the grace window, past a concurrency-scaled floor."""
    if ok:
        return False
    if elapsed < STOP_MIN_SECONDS:
        return False
    return done >= max(floor, width // 4)


async def _run(services, batch_id: str, bot) -> None:
    settings: Settings = services.settings
    repo: PeradoxRepository = services.repo

    batch = await repo.get_batch(batch_id)
    if batch is None or batch["status"] in {"done", "failed", "abandoned"}:
        RUNNING.pop(batch_id, None)
        return

    await repo.release_all_inflight(batch_id)
    await repo.set_batch_status(batch_id, "running")
    pending = await repo.pending_targets(batch_id)
    if not pending:
        await _finish(services, batch_id, bot)
        return

    try:
        await _drive(services, batch_id, bot, batch, pending)
    finally:
        current = asyncio.current_task()
        if RUNNING.get(batch_id) is current:
            RUNNING.pop(batch_id, None)
        await _finish(services, batch_id, bot)


async def _drive(services, batch_id, bot, batch, pending) -> None:
    settings: Settings = services.settings
    repo: PeradoxRepository = services.repo

    stats = {value: 0 for value in STATE_KEYS.values()}
    state = {"done": 0, "stopped": False}
    lock = asyncio.Lock()
    started = time.monotonic()

    queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    for row in pending:
        queue.put_nowait(row)

    if settings.bulk_engine == "playwright":
        await _drive_playwright(
            services, batch_id, bot, batch, queue, stats, state, lock, started
        )
        return

    geo = geo_for_region(batch["geo"])
    if batch["locale"]:
        geo = GeoProfile(geo.region, geo.proxy_cc, geo.accept_lang, batch["locale"])

    try:
        gateway = parse_gateway(
            await repo.resolve_proxy(batch["user_id"], settings.playwright_proxy)
        )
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
        settings.pool_mode,
        settings.max_inflight,
        settings.warm_sessions,
    )
    trigger = Trigger(settings.http_timeout)

    progress = asyncio.create_task(
        _progress(repo, bot, batch, lambda: pool.width, state, stats, lock, settings)
    )
    try:
        await pool.open()
        workers = [
            asyncio.create_task(
                _worker(
                    repo, batch_id, queue, trigger, pool, geo, settings,
                    stats, state, lock, started,
                )
            )
            for _ in range(pool.width)
        ]
        results = await asyncio.gather(*workers, return_exceptions=True)
        for result in results:
            if isinstance(result, BaseException) and not isinstance(
                result, asyncio.CancelledError
            ):
                logger.error("worker crashed: %r", result)
                STOP_REASON.setdefault(
                    batch_id, f"{type(result).__name__}: {str(result)[:140]}"
                )
    finally:
        progress.cancel()
        await pool.close()


async def _worker(
    repo, batch_id, queue, trigger, pool, geo, settings, stats, state, lock, started
) -> None:
    while True:
        async with lock:
            if state["stopped"]:
                return
            if batch_id in CANCELLED:
                state["stopped"] = True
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
            await repo.requeue_target(target["id"])
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("target %s raised", target["number"])
            outcome = Outcome("UNKNOWN", detail=f"{type(exc).__name__}")
        finally:
            await pool.release(index)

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
            outcome = Outcome("UNKNOWN", detail=outcome.detail)

        await repo.settle_target(target["id"], outcome.state, outcome.masked)
        await repo.bump_batch_progress(batch_id, 1 if outcome.state == "OK_SMS" else 0, 1)

        async with lock:
            stats[STATE_KEYS[outcome.state]] += 1
            state["done"] += 1
            if _stop_rule(
                state["done"], stats["ok"], pool.width,
                time.monotonic() - started, settings.stop_min_done,
            ):
                state["stopped"] = True
                STOP_REASON.setdefault(
                    batch_id,
                    f"no SMS in {state['done']} numbers over "
                    f"{int(time.monotonic() - started)}s — routing, proxy or checkpoint",
                )


async def _drive_playwright(
    services, batch_id, bot, batch, queue, stats, state, lock, started
) -> None:
    settings: Settings = services.settings
    repo: PeradoxRepository = services.repo
    try:
        proxy = await repo.resolve_proxy(batch["user_id"], settings.playwright_proxy)
    except Exception:  # noqa: BLE001
        proxy = settings.playwright_proxy

    concurrency = max(1, min(settings.bulk_concurrency, settings.max_inflight))
    progress = asyncio.create_task(
        _progress(repo, bot, batch, lambda: concurrency, state, stats, lock, settings)
    )
    try:
        async with PlaywrightWorker(
            proxy, batch["locale"] or settings.default_locale, concurrency, batch["geo"]
        ) as worker:

            async def one() -> None:
                while True:
                    async with lock:
                        if state["stopped"]:
                            return
                        if batch_id in CANCELLED:
                            state["stopped"] = True
                            STOP_REASON.setdefault(batch_id, "cancelled")
                            return
                        try:
                            target = queue.get_nowait()
                        except asyncio.QueueEmpty:
                            return

                    await repo.claim_target(target["id"])
                    try:
                        outcome_state = await worker.send(target["number"])
                    except asyncio.CancelledError:
                        await repo.requeue_target(target["id"])
                        raise
                    except Exception as exc:  # noqa: BLE001
                        logger.exception("playwright target %s raised", target["number"])
                        outcome_state = "UNKNOWN"

                    if outcome_state not in TERMINAL:
                        outcome_state = "UNKNOWN"
                    await repo.settle_target(target["id"], outcome_state, None)
                    await repo.bump_batch_progress(
                        batch_id, 1 if outcome_state == "OK_SMS" else 0, 1
                    )
                    async with lock:
                        stats[STATE_KEYS[outcome_state]] += 1
                        state["done"] += 1
                        if _stop_rule(
                            state["done"], stats["ok"], concurrency,
                            time.monotonic() - started, settings.stop_min_done,
                        ):
                            state["stopped"] = True
                            STOP_REASON.setdefault(
                                batch_id,
                                f"no SMS in {state['done']} numbers over "
                                f"{int(time.monotonic() - started)}s — proxy or checkpoint",
                            )

            workers = [asyncio.create_task(one()) for _ in range(concurrency)]
            await asyncio.gather(*workers, return_exceptions=True)
    finally:
        progress.cancel()


async def _progress(repo, bot, batch, width_fn, state, stats, lock, settings) -> None:
    interval = max(1.0, settings.progress_ms / 1000)
    started = time.monotonic()
    while True:
        await asyncio.sleep(interval)
        total = batch["total"]
        async with lock:
            current = state["done"]
            snapshot = dict(stats)
            width = width_fn()
        elapsed = max(time.monotonic() - started, 0.01)
        text = (
            f"<b>BULK RECOVERY · {batch['geo']}</b>\n"
            f"{_bar(current, total)} {current}/{total} · {current / elapsed:.1f}/s\n"
            f"Triggered {snapshot['ok']} · No account {snapshot['no_account']}\n"
            f"Throttled {snapshot['throttled']} · Checkpoint {snapshot['checkpoint']}\n"
            f"Live {width} · Engine {batch['engine']}"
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