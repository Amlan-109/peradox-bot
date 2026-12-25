import asyncio, time
from peradox.services.messaging import _trigger_facebook_sms_otp
from peradox.services.proxy_check import parse_proxy
from peradox.engine.playwright_worker import _sticky_url
from peradox.services.proxy_check import parse_gateway
from peradox.engine.geo import GEO
from playwright.async_api import async_playwright

async def main():
    raw = "gw.tprx.io:8080:k654hlg7hlfc-country-kh-rotate:hy9Gw6lFE6EWDt5gCKxD"
    proxy = _sticky_url(parse_gateway(raw), GEO["KH"])
    print("sticky:", proxy, flush=True)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await browser.new_context(proxy=parse_proxy(proxy))
        page = await ctx.new_page()
        t0 = time.time()
        ok, reason = await _trigger_facebook_sms_otp(page, "+855319157278", "en_US", "official", goto_timeout_ms=30000)
        print(f"ok={ok} reason={reason!r} ({time.time()-t0:.1f}s) final_url={page.url[:140]}", flush=True)
        await browser.close()

asyncio.run(main())