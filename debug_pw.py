import asyncio, time
from peradox.services.proxy_check import parse_proxy, parse_gateway
from peradox.engine.playwright_worker import _sticky_url
from peradox.engine.geo import GEO, NEUTRAL
from playwright.async_api import async_playwright

async def main():
    raw = "gw.tprx.io:8080:k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD"
    print("parse_proxy:", parse_proxy(raw))
    gw = parse_gateway(raw)
    print("sticky:", _sticky_url(gw, NEUTRAL))
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await browser.new_context(proxy=parse_proxy(raw))
        page = await ctx.new_page()
        t0 = time.time()
        try:
            resp = await page.goto("https://api.ipify.org", wait_until="domcontentloaded", timeout=20000)
            print(f"ipify via proxy: status={resp.status} body={await page.inner_text('body')} ({time.time()-t0:.1f}s)")
        except Exception as e:
            print(f"ipify FAILED: {e} ({time.time()-t0:.1f}s)")
        t0 = time.time()
        try:
            resp = await page.goto("https://www.facebook.com/login/identify/?ctx=recover", wait_until="domcontentloaded", timeout=40000)
            print(f"facebook: status={resp.status} url={page.url} ({time.time()-t0:.1f}s)")
        except Exception as e:
            print(f"facebook FAILED: {e} ({time.time()-t0:.1f}s)")
        await browser.close()

asyncio.run(main())