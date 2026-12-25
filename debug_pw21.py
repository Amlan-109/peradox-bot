import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(proxy={"server": "http://gw.tprx.io:8080", "username": "k654hlg7hlfc-country-ml-session-abc123", "password": "hy9Gw6lFE6EWDt5gCKxD"}, headless=True, args=["--no-sandbox"])
        ctx = await b.new_context(locale="fr_ML")
        pg = await ctx.new_page()
        async def handler(route):
            h = {k: v for k, v in route.request.headers.items() if k.lower() != "accept-encoding"}
            try:
                r = await route.fetch(headers=h); await route.fulfill(response=r)
            except Exception:
                await route.continue_()
        for pat in ("**static.xx.fbcdn.net/**", "**z-m-static.xx.fbcdn.net/**", "***.fbcdn.net/**"):
            await pg.route(pat, handler)
        await pg.goto("https://www.facebook.com/login/identify/?ctx=recover", timeout=30000, wait_until="domcontentloaded")
        f = pg.locator("input[type='text']").first
        await f.wait_for(state="visible", timeout=30000)
        await f.fill("+22370123456")
        print("filled, pressing Enter")
        await f.press("Enter")
        await asyncio.sleep(10)
        print("url:", pg.url)
        print("--- BODY ---")
        print((await pg.inner_text("body"))[:2000])
        await b.close()

asyncio.run(main())