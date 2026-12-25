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
                                   wait_until="domcontentloaded", timeout=30000)
            print(f"{label}: status={resp.status} ({time.time()-t0:.1f}s) inputs={await page.locator('input').count()}", flush=True)
        except Exception as e:
            print(f"{label}: FAIL ({time.time()-t0:.1f}s) {type(e).__name__}: {str(e)[:80]}", flush=True)
    finally:
        await browser.close()

async def main():
    async with async_playwright() as pw:
        await probe(pw, "gw.tprx.io:8080:k654hlg7hlfc-country-kh-rotate:hy9Gw6lFE6EWDt5gCKxD", "KH-rotate")

        await probe(pw, "gw.tprx.io:8080:k654hlg7hlfc-country-kh-session-a940f480:hy9Gw6lFE6EWDt5gCKxD", "KH-sticky-a940f480")

asyncio.run(main())