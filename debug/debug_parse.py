import asyncio, time
from peradox.services.proxy_check import parse_proxy
from peradox.engine.playwright_worker import _sticky_url
from peradox.services.proxy_check import parse_gateway
from peradox.engine.geo import GEO
from playwright.async_api import async_playwright

async def main():
    raw = "gw.tprx.io:8080:k654hlg7hlfc-country-kh-rotate:hy9Gw6lFE6EWDt5gCKxD"
    sticky = _sticky_url(parse_gateway(raw), GEO["KH"])
    print("sticky URL:", sticky)
    print("parse raw form:", parse_proxy(raw))
    print("parse URL form:", parse_proxy(sticky))
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await browser.new_context(proxy=parse_proxy(sticky))
        page = await ctx.new_page()
        t0 = time.time()
        try:
            resp = await page.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=en_US",
                                   wait_until="domcontentloaded", timeout=30000)
            print(f"URL-form proxy: status={resp.status} ({time.time()-t0:.1f}s) inputs={await page.locator('input').count()}")
        except Exception as e:
            print(f"URL-form proxy: FAIL ({time.time()-t0:.1f}s) {type(e).__name__}: {str(e)[:80]}")
        await browser.close()

asyncio.run(main())