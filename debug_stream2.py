import asyncio, time
from peradox.services.proxy_check import parse_proxy
from peradox.engine.playwright_worker import _sticky_url
from peradox.services.proxy_check import parse_gateway
from peradox.engine.geo import GEO
from playwright.async_api import async_playwright

async def main():
    raw = "gw.tprx.io:8080:k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD"
    proxy = _sticky_url(parse_gateway(raw), GEO["MN"])
    print("sticky:", proxy)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await browser.new_context(proxy=parse_proxy(proxy))
        page = await ctx.new_page()
        t0 = time.time()
        try:
            resp = await page.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=en_US",
                                   wait_until="domcontentloaded", timeout=120000)
            print(f"domcontentloaded status={resp.status} ({time.time()-t0:.1f}s) inputs={await page.locator('input').count()}")
        except Exception as e:
            print(f"domcontentloaded FAIL ({time.time()-t0:.1f}s) {type(e).__name__}: {str(e)[:100]}")
            print(f"after fail: inputs={await page.locator('input').count()} body_len={len(await page.content())}")
        await browser.close()

asyncio.run(main())