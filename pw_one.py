import asyncio, sys, time
sys.path.insert(0, ".")
from peradox.config import Settings
from peradox.services.messaging import PlaywrightMessagingProvider

async def main():
    s = Settings.from_env()
    prov = PlaywrightMessagingProvider(s.playwright_proxy)
    try:
        t0 = time.time()
        r = await prov.send("+22370123456", "", locale=s.default_locale, transport="official", fallback=False)
        print(f"official only -> success={r.success} error={r.error!r} ({time.time()-t0:.1f}s)", flush=True)
    finally:
        await prov.shutdown()

asyncio.run(main())