import asyncio, time
from peradox.config import Settings
from peradox.engine.playwright_worker import PlaywrightWorker

async def main():
    s = Settings.from_env()
    print(f"engine={s.bulk_engine} proxy={s.playwright_proxy} goto={s.playwright_goto_timeout}s", flush=True)
    numbers = ["+855319157278", "+85560314516", "+85567698679"]
    async with PlaywrightWorker(
        s.playwright_proxy, locale="en_US", concurrency=3,
        geo_region="KH", goto_timeout_ms=int(s.playwright_goto_timeout * 1000),
    ) as w:
        t0 = time.time()
        results = await asyncio.gather(*(w.send(n) for n in numbers))
        for n, state in zip(numbers, results):
            print(f"{n} -> {state}", flush=True)
        print(f"total {time.time()-t0:.1f}s", flush=True)

asyncio.run(main())