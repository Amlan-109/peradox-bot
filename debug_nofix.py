import asyncio, time
from peradox.services.messaging import _submit, _read_state
from peradox.services.proxy_check import parse_proxy
from playwright.async_api import async_playwright

async def main():
    raw = "gw.tprx.io:8080:k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD"
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await browser.new_context(proxy=parse_proxy(raw))
        page = await ctx.new_page()
        posts = []
        page.on("request", lambda r: posts.append((r.method, r.url[:120])) if r.method == "POST" else None)
        for attempt in range(3):
            try:
                await page.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=en_US", wait_until="domcontentloaded", timeout=40000)
                break
            except Exception as e:
                print(f"attempt {attempt+1} failed: {e}"); await asyncio.sleep(5)
        try:
            await page.wait_for_load_state("networkidle", timeout=15000)
            print("networkidle ok")
        except Exception:
            print("networkidle timeout")
        await page.locator("input[type='text']").first.fill("+97688963399", timeout=10000)
        print("submit:", await _submit(page))
        for i in range(6):
            await asyncio.sleep(5)
            print(f"  +{(i+1)*5}s url={page.url[:110]}")
            print(f"     state={(await _read_state(page))[:160].encode('ascii','replace').decode()!r}")
            print(f"     POSTs so far: {len(posts)}")
        for p in posts[-10:]:
            print("  POST:", p)
        await browser.close()

asyncio.run(main())