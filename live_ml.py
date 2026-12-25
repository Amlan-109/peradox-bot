import asyncio, time
from peradox.config import Settings
from peradox.engine.playwright_worker import PlaywrightWorker

async def main():
    s = Settings.from_env()
    async with PlaywrightWorker(
        s.playwright_proxy, locale="fr_ML", concurrency=1,
        geo_region="ML", goto_timeout_ms=int(s.playwright_goto_timeout * 1000),
    ) as w:
        t0 = time.time()
        print("+22370123456 ->", await w.send("+22370123456"), f"({time.time()-t0:.1f}s)")

asyncio.run(main())