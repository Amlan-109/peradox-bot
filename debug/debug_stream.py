import asyncio, time
from peradox.services.proxy_check import parse_proxy
from playwright.async_api import async_playwright

async def probe(pw, raw, label):
    browser = await pw.chromium.launch(headless=True, args=["--no-sandbox"])
    try:
        ctx = await browser.new_context(proxy=parse_proxy(raw))
        page = await ctx.new_page()
        t0 = time.time()
        try:
            resp = await page.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=en_US",
                                   wait_until="domcontentloaded", timeout=60000)
            print(f"{label}: domcontentloaded status={resp.status} ({time.time()-t0:.1f}s)")
        except Exception as e:
            print(f"{label}: domcontentloaded FAIL ({time.time()-t0:.1f}s) {type(e).__name__}")
        t0 = time.time()
        try:
            html = await page.content()
            print(f"{label}: page.content() len={len(html)} ({time.time()-t0:.1f}s)")
        except Exception as e:
            print(f"{label}: page.content() FAIL {e}")
    finally:
        await browser.close()

async def main():
    async with async_playwright() as pw:
        await probe(pw, "gw.tprx.io:8080:k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD", "ML-rotate")
        await probe(pw, "gw.tprx.io:8080:k654hlg7hlfc-country-mn-session-18fff28f:hy9Gw6lFE6EWDt5gCKxD", "MN-sticky")

asyncio.run(main())