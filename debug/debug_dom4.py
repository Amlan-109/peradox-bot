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
        await page.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=en_US",
                        wait_until="commit", timeout=60000)
        print(f"commit ({time.time()-t0:.1f}s)")
        for i in range(15):
            await asyncio.sleep(5)
            info = await page.evaluate("""() => ({
              title: document.title,
              body_len: document.body ? document.body.innerHTML.length : 0,
              inputs: document.querySelectorAll('input').length,
              readyState: document.readyState,
              text: (document.body ? document.body.innerText : '').slice(0, 120).replace(/\\n/g, ' | ')
            })""")
            print(f"  +{(i+1)*5}s {info}")
            if info["inputs"] > 0:
                break
        await browser.close()

asyncio.run(main())