import asyncio, sys, time
sys.path.insert(0, ".")
from peradox.config import Settings
from peradox.services.messaging import PlaywrightMessagingProvider
from peradox.engine.playwright_worker import _sticky_url
from peradox.services.proxy_check import parse_gateway
from peradox.engine.geo import GEO

async def main():
    s = Settings.from_env()
    print("GEO has MN:", "MN" in GEO, "| keys sample:", [k for k in list(GEO)[:10]])
    print("proxy template:", s.playwright_proxy)
    gw = parse_gateway(s.playwright_proxy)
    geo = GEO.get("MN")
    print("geo profile:", geo)
    p = PlaywrightMessagingProvider(s.playwright_proxy, goto_timeout_ms=int(s.playwright_goto_timeout*1000))
    for num in ["+97688963399", "+97689284226", "+97689288099"]:
        proxy = _sticky_url(gw, geo)
        print(f"\n--- {num} sticky={proxy}")
        t0 = time.time()
        r = await p.send(num, "", proxy=proxy, locale="en_US", transport="official", fallback=False)
        print(f"success={r.success} error={r.error!r} ({time.time()-t0:.1f}s)")
    await p.shutdown()

asyncio.run(main())