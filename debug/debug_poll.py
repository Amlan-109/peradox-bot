import asyncio, time
from peradox.services.messaging import _read_state, _submit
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
        await page.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=en_US",
                        wait_until="commit", timeout=40000)
        try:
            await page.wait_for_load_state("networkidle", timeout=15000)
            print("networkidle ok")
        except Exception:
            print("networkidle timeout")
        await page.locator("input[type='text']").first.fill("+97688963399", timeout=10000)
        print("submit:", await _submit(page))
        for i in range(8):
            await asyncio.sleep(4)
            st = (await _read_state(page))[:160].encode("ascii", "replace").decode()
            radios = await page.locator("input[value^='send_sms']").count()
            print(f"  +{(i+1)*4}s radios={radios} url={page.url[:90]}")
            print(f"     state={st!r}")
        await browser.close()

asyncio.run(main())