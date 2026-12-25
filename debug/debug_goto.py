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
        ctx = await browser.new_context(
            proxy=parse_proxy(proxy),
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 800},
            locale="en_US",
        )
        page = await ctx.new_page()
        for i in range(3):
            t0 = time.time()
            try:
                resp = await page.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=en_US",
                                       wait_until="domcontentloaded", timeout=40000)
                print(f"attempt {i+1}: OK status={resp.status} ({time.time()-t0:.1f}s)")
                break
            except Exception as e:
                print(f"attempt {i+1}: FAIL ({time.time()-t0:.1f}s) {type(e).__name__}: {str(e)[:120]}")
        await browser.close()

asyncio.run(main())