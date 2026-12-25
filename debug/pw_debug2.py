import asyncio, sys, time
sys.path.insert(0, ".")
from peradox.config import Settings
from peradox.engine.playwright_worker import _sticky_url
from peradox.services.proxy_check import parse_gateway
from peradox.engine.geo import GEO
from peradox.services.messaging import PlaywrightMessagingProvider

async def main():
    s = Settings.from_env()
    gw = parse_gateway(s.playwright_proxy)
    geo = GEO.get("ML")
    for n in ["+22370123456", "+22372123456"]:
        url = _sticky_url(gw, geo)
        print(f"\n=== {n} proxy={url} ===", flush=True)
        p = PlaywrightMessagingProvider(s.playwright_proxy)
        t0 = time.time()
        r = await p.send(n, "", proxy=url, locale=s.default_locale, transport="official", fallback=False)
        print(f"-> success={r.success} error={r.error!r} ({time.time()-t0:.1f}s)", flush=True)
        await p.shutdown()

asyncio.run(main())