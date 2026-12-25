import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(proxy={"server": "http://gw.tprx.io:8080", "username": "k654hlg7hlfc-country-ml-session-abc123", "password": "hy9Gw6lFE6EWDt5gCKxD"}, headless=True, args=["--no-sandbox"])
        ctx = await b.new_context(locale="fr_ML")
        pg = await ctx.new_page()
        n = [0]
        pg.on("response", lambda r: print("OK ", r.status, r.url[:85]) or n.__setitem__(0, n[0]+1))
        pg.on("requestfailed", lambda r: print("FAIL", r.failure, r.url[:85]))
        r = await pg.goto("https://www.facebook.com/login/identify/?ctx=recover", timeout=30000, wait_until="domcontentloaded")
        await asyncio.sleep(10)
        print("final:", r.status if r else None, pg.url, "responses:", n[0])
        await b.close()

asyncio.run(main())