import asyncio, time, secrets
from peradox.services.proxy_check import parse_proxy
from playwright.async_api import async_playwright

async def probe(pw, raw, wait, label):
    browser = await pw.chromium.launch(headless=True, args=["--no-sandbox"])
    try:
        ctx = await browser.new_context(proxy=parse_proxy(raw))
        page = await ctx.new_page()
        t0 = time.time()
        try:
            resp = await page.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=fr_ML",
                                   wait_until=wait, timeout=60000)
            print(f"{label} wait={wait}: status={resp.status} ({time.time()-t0:.1f}s) inputs={await page.locator('input').count()}")
        except Exception as e:
            print(f"{label} wait={wait}: FAIL ({time.time()-t0:.1f}s) {type(e).__name__} inputs={await page.locator('input').count()}")
    finally:
        await browser.close()

async def main():
    async with async_playwright() as pw:
        sid = secrets.token_hex(4)
        await probe(pw, f"gw.tprx.io:8080:k654hlg7hlfc-country-ml-session-{sid}:hy9Gw6lFE6EWDt5gCKxD", "domcontentloaded", f"sticky-{sid}")
        sid = secrets.token_hex(4)
        await probe(pw, f"gw.tprx.io:8080:k654hlg7hlfc-country-ml-session-{sid}:hy9Gw6lFE6EWDt5gCKxD", "commit", f"sticky-{sid}")

asyncio.run(main())