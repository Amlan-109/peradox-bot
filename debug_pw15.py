import asyncio
from playwright.async_api import async_playwright

async def test(label, username):
    async with async_playwright() as p:
        b = await p.chromium.launch(proxy={"server": "http://gw.tprx.io:8080", "username": username, "password": "hy9Gw6lFE6EWDt5gCKxD"}, headless=True, args=["--no-sandbox"])
        ctx = await b.new_context(locale="fr_ML")
        pg = await ctx.new_page()
        fails = []
        pg.on("requestfailed", lambda r: fails.append(r.url[:70]))
        r = await pg.goto("https://www.facebook.com/login/identify/?ctx=recover", timeout=30000, wait_until="domcontentloaded")
        await asyncio.sleep(12)
        print(label, "status:", r.status if r else None, "url:", pg.url,
              "mount:", await pg.evaluate("() => { const m = document.querySelector('[id^=mount_]'); return m ? getComputedStyle(m).display : 'NO MOUNT'; }"),
              "body len:", len(await pg.inner_text("body")), "fails:", len(fails))
        await b.close()

asyncio.run(test("ROTATE ", "k654hlg7hlfc-country-ml-rotate"))
asyncio.run(test("STICKY  ", "k654hlg7hlfc-country-ml-session-abc123"))
asyncio.run(test("STICKY2 ", "k654hlg7hlfc-country-ml-session-xyz789"))