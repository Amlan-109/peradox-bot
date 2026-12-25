import asyncio
from peradox.services.proxy_check import parse_proxy
from peradox.engine.playwright_worker import _sticky_url
from peradox.services.proxy_check import parse_gateway
from peradox.engine.geo import GEO
from playwright.async_api import async_playwright

async def main():
    raw = "gw.tprx.io:8080:k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD"
    proxy = _sticky_url(parse_gateway(raw), GEO["ML"])
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await browser.new_context(proxy=parse_proxy(proxy))
        page = await ctx.new_page()
        for attempt in range(4):
            try:
                await page.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=fr_ML",
                                wait_until="domcontentloaded", timeout=60000)
                break
            except Exception as e:
                print(f"attempt {attempt+1} failed: {type(e).__name__}")
                await asyncio.sleep(3)
        else:
            print("all attempts failed"); return
        print("all inputs:", await page.locator("input").count())
        print("type=text:", await page.locator("input[type='text']").count())
        print("type=text:visible:", await page.locator("input[type='text']:visible").count())
        print("not hidden:", await page.locator("input:not([type='hidden'])").count())
        print("compound:", await page.locator("input[type='text']:visible, input:not([type='hidden']):visible").count())
        print("first visible?", await page.locator("input[type='text']").first.is_visible())
        await browser.close()

asyncio.run(main())