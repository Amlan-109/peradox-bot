import asyncio, sys, time
sys.path.insert(0, ".")
from peradox.config import Settings
from peradox.services.messaging import PlaywrightMessagingProvider

async def main():
    s = Settings.from_env()
    print(f"proxy_set={bool(s.playwright_proxy)} locale={s.default_locale} transport={s.default_transport}")
    prov = PlaywrightMessagingProvider(s.playwright_proxy)
    try:
        for n in ("+22370123456", "+22372123456"):
            t0 = time.time()
            r = await prov.send(n, "", locale=s.default_locale, transport=s.default_transport, fallback=True)
            print(f"{n} -> success={r.success} transport={r.transport} locale={r.locale} error={r.error!r} ({time.time()-t0:.1f}s)", flush=True)
    finally:
        await prov.shutdown()

asyncio.run(main())