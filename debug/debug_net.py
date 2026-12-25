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
        reqs = []
        def _on_fin(r):
            try:
                st = r.response().status
            except Exception:
                st = None
            reqs.append((r.method, r.url[:110], st))
        page.on("requestfinished", _on_fin)
        page.on("requestfailed", lambda r: reqs.append(("FAILED", r.url[:110], r.failure)))
        page.on("console", lambda m: print(f"  console {m.type}: {m.text[:140]}"))
        await _install_fbcdn_fix(page)
        for attempt in range(3):
            try:
                await page.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=en_US", wait_until="domcontentloaded", timeout=40000)
                break
            except Exception as e:
                print(f"goto attempt {attempt+1} failed: {e}")
                await asyncio.sleep(5)
        try:
            await page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            print("networkidle timeout")
        await page.locator("input[type='text']").first.fill("+97688963399", timeout=10000)
        print("submit:", await _submit(page))
        await asyncio.sleep(20)
        print(f"url={page.url[:130]}")
        for r in reqs[-25:]:
            print("  ", r)
        await browser.close()

asyncio.run(main())