import asyncio, time
from peradox.config import Settings
from peradox.engine.playwright_worker import PlaywrightWorker

async def main():
    s = Settings.from_env()
    print(f"engine={s.bulk_engine} geo={s.bulk_geo} proxy={s.playwright_proxy[:45]}... goto_timeout={s.playwright_goto_timeout}")
    numbers = ["+97688963399", "+97689284226", "+97689288099"]
    async with PlaywrightWorker(
        s.playwright_proxy, locale="en_US", concurrency=2,
        geo_region="MN", goto_timeout_ms=int(s.playwright_goto_timeout * 1000),
    ) as w:
        t0 = time.time()
        for n in numbers:
            t1 = time.time()
            state = await w.send(n)
            print(f"{n} -> {state} ({time.time()-t1:.1f}s)")
        print(f"total {time.time()-t0:.1f}s")

asyncio.run(main())