import io

p = "peradox/engine/batch.py"
t = io.open(p, encoding="utf-8").read().replace("\r\n", "\n")

# 1. Import the worker.
old = "from peradox.engine.trigger import RETRYABLE, TERMINAL, Outcome, Trigger"
new = "from peradox.engine.playwright_worker import PlaywrightWorker\nfrom peradox.engine.trigger import RETRYABLE, TERMINAL, Outcome, Trigger"
assert old in t
t = t.replace(old, new)

# 2. Dispatch on the engine in _run.
old = """    geo = geo_for_region(batch["geo"])
    if batch["locale"]:
        geo = GeoProfile(geo.region, geo.proxy_cc, geo.accept_lang, batch["locale"])
"""
new = """    if settings.bulk_engine == "playwright":
        await _run_playwright(services, batch_id, bot, batch)
        return

    geo = geo_for_region(batch["geo"])
    if batch["locale"]:
        geo = GeoProfile(geo.region, geo.proxy_cc, geo.accept_lang, batch["locale"])
"""
assert old in t
t = t.replace(old, new)

# 3. Add the Playwright runner right before _progress.
old = "async def _progress(repo, bot, batch, pool, done_fn, stats, lock) -> None:"
new = '''async def _run_playwright(services, batch_id: str, bot, batch) -> None:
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
                        "no SMS in the first 20 \\u2014 routing, proxy or checkpoint problem",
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


async def _progress(repo, bot, batch, pool, done_fn, stats, lock) -> None:'''
assert old in t
t = t.replace(old, new, 1)

io.open(p, "w", encoding="utf-8", newline="\n").write(t)
print("patched")