import asyncio, time
from peradox.services.messaging import _install_fbcdn_fix, _submit, _read_state
from peradox.services.proxy_check import parse_proxy
from peradox.transports import TRANSPORTS
from playwright.async_api import async_playwright

async def main():
    raw = "gw.tprx.io:8080:k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD"
    base, selectors = TRANSPORTS["official"]
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await browser.new_context(proxy=parse_proxy(raw))
        page = await ctx.new_page()
        await _install_fbcdn_fix(page)
        t0 = time.time()
        await page.goto(f"{base}?locale2=en_US", wait_until="domcontentloaded", timeout=40000)
        print(f"goto done ({time.time()-t0:.1f}s) url={page.url}")
        try:
            await page.wait_for_load_state("networkidle", timeout=15000)
            print("networkidle ok")
        except Exception as e:
            print("networkidle timeout")
        print("inputs:", await page.locator("input").count())
        for i in range(min(8, await page.locator("input").count())):
            el = page.locator("input").nth(i)
            print(f"  input[{i}] id={await el.get_attribute('id')} name={await el.get_attribute('name')} type={await el.get_attribute('type')} placeholder={await el.get_attribute('placeholder')}")
        field = page.locator(selectors).first
        print("selector match:", await field.count(), "visible:", await field.is_visible())
        await field.fill("+97688963399", timeout=10000)
        print("filled")
        ok = await _submit(page)
        print("submit clicked:", ok)
        for i in range(6):
            await asyncio.sleep(3)
            print(f"  +{(i+1)*3}s url={page.url[:120]} state={ (await _read_state(page))[:200]!r}")
        await browser.close()

asyncio.run(main())