import asyncio, sys, time
sys.path.insert(0, ".")
from peradox.config import Settings
from peradox.services.messaging import PlaywrightMessagingProvider, _trigger_facebook_sms_otp
from peradox.services.messaging import parse_proxy_url
from playwright.async_api import async_playwright

async def main():
    s = Settings.from_env()
    print("proxy_cfg:", parse_proxy_url(s.playwright_proxy))
    # Direct official trigger with fresh sticky session
    async with async_playwright() as p:
        b = await p.chromium.launch(proxy=parse_proxy_url(s.playwright_proxy), headless=True, args=["--no-sandbox"])
        ctx = await b.new_context(locale="fr_ML")
        pg = await ctx.new_page()
        from peradox.services.messaging import _install_fbcdn_fix
        await _install_fbcdn_fix(pg)
        t0 = time.time()
        ok, reason = await _trigger_facebook_sms_otp(pg, "+22370123456", "fr_ML", "official")
        print(f"direct official -> ok={ok} reason={reason!r} ({time.time()-t0:.1f}s) url={pg.url[:120]}")
        await b.close()

asyncio.run(main())