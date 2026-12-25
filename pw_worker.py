import asyncio, sys, time
sys.path.insert(0, ".")
from peradox.config import Settings
from peradox.engine.playwright_worker import PlaywrightWorker

async def main():
    s = Settings.from_env()
    print(f"engine={s.bulk_engine} concurrency={s.bulk_concurrency} locale={s.default_locale} geo={s.bulk_geo}")
    async with PlaywrightWorker(s.playwright_proxy, s.default_locale, s.bulk_concurrency, s.bulk_geo) as w:
        t0 = time.time()
        results = await w.run_all(["+22370123456", "+22372123456"])
        print(f"results: {results} ({time.time()-t0:.1f}s)")

asyncio.run(main())