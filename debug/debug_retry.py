import asyncio, time
from peradox.services.messaging import PlaywrightMessagingProvider
from peradox.services.proxy_check import parse_gateway
from peradox.engine.playwright_worker import _sticky_url
from peradox.engine.geo import GEO

async def main():
    raw = "gw.tprx.io:8080:k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD"
    gw = parse_gateway(raw)
    p = PlaywrightMessagingProvider(raw, goto_timeout_ms=60000)
    for i in range(5):
        proxy = _sticky_url(gw, GEO["ML"])
        t0 = time.time()
        r = await p.send("+22370123456", "", proxy=proxy, locale="fr_ML", transport="official", fallback=False)
        print(f"attempt {i+1} sticky={proxy.split(':')[2][:40]} success={r.success} error={r.error!r} ({time.time()-t0:.1f}s)")
    await p.shutdown()

asyncio.run(main())