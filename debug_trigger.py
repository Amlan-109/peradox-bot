import asyncio, time
from peradox.services.messaging import _trigger_facebook_sms_otp, _install_fbcdn_fix, PlaywrightMessagingProvider
from peradox.services.proxy_check import parse_proxy
from playwright.async_api import async_playwright

async def main():
    raw = "gw.tprx.io:8080:k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD"
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await browser.new_context(proxy=parse_proxy(raw))
        page = await ctx.new_page()
        t0 = time.time()
        await _install_fbcdn_fix(page)
        print(f"fbcdn fix installed ({time.time()-t0:.1f}s)")
        t0 = time.time()
        ok, reason = await _trigger_facebook_sms_otp(page, "+97688963399", "en_US", "official", goto_timeout_ms=40000)
        print(f"trigger: ok={ok} reason={reason!r} ({time.time()-t0:.1f}s) url={page.url}")
        await browser.close()

asyncio.run(main())