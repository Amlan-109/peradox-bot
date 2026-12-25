import asyncio, time
from peradox.services.messaging import _install_fbcdn_fix, _submit, _read_state
from peradox.services.proxy_check import parse_proxy
from playwright.async_api import async_playwright

async def main():
    raw = "gw.tprx.io:8080:k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD"
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await browser.new_context(proxy=parse_proxy(raw))
        page = await ctx.new_page()
        await _install_fbcdn_fix(page)
        t0 = time.time()
        await page.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=en_US", wait_until="domcontentloaded", timeout=40000)
        print(f"goto ({time.time()-t0:.1f}s) url={page.url}")
        try:
            await page.wait_for_load_state("networkidle", timeout=15000)
            print("networkidle ok")
        except Exception:
            print("networkidle timeout")
        field = page.locator("input[type='text']").first
        print("field visible:", await field.is_visible(), "id:", await field.get_attribute("id"))
        await field.fill("+97688963399", timeout=10000)
        print("filled, value:", await field.input_value())
        print("submit clicked:", await _submit(page))
        for i in range(8):
            await asyncio.sleep(3)
            st = await _read_state(page)
            print(f"  +{(i+1)*3}s url={page.url[:130]}")
            print(f"     state={st[:180].encode('ascii', 'replace').decode()!r}")
        await browser.close()

asyncio.run(main())