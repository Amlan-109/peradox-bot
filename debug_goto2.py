import asyncio, time
from peradox.services.proxy_check import parse_proxy
from playwright.async_api import async_playwright

async def try_goto(pw, raw, wait, label):
    browser = await pw.chromium.launch(headless=True, args=["--no-sandbox"])
    try:
        ctx = await browser.new_context(proxy=parse_proxy(raw))
        page = await ctx.new_page()
        t0 = time.time()
        try:
            resp = await page.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=en_US",
                                   wait_until=wait, timeout=30000)
            print(f"{label} wait={wait}: OK status={resp.status} ({time.time()-t0:.1f}s)")
        except Exception as e:
            print(f"{label} wait={wait}: FAIL ({time.time()-t0:.1f}s) {type(e).__name__}: {str(e)[:100]}")
    finally:
        await browser.close()

async def main():
    async with async_playwright() as pw:
        await try_goto(pw, "gw.tprx.io:8080:k654hlg7hlfc-country-mn-session-18fff28f:hy9Gw6lFE6EWDt5gCKxD", "commit", "sticky-mn")
        await try_goto(pw, "gw.tprx.io:8080:k654hlg7hlfc-country-mn-rotate:hy9Gw6lFE6EWDt5gCKxD", "domcontentloaded", "rotate-mn")
        await try_goto(pw, "gw.tprx.io:8080:k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD", "domcontentloaded", "rotate-ml")

asyncio.run(main())