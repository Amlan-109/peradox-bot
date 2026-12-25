import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(proxy={"server": "http://gw.tprx.io:8080", "username": "k654hlg7hlfc-country-ml-session-abc123", "password": "hy9Gw6lFE6EWDt5gCKxD"}, headless=True, args=["--no-sandbox"])
        ctx = await b.new_context(locale="fr_ML")
        pg = await ctx.new_page()
        pg.on("console", lambda m: print("CONSOLE", m.type, m.text[:180]))
        pg.on("pageerror", lambda e: print("PAGEERROR", str(e)[:200]))
        pg.on("response", lambda r: print("OK ", r.status, r.request.resource_type, r.url[:85]))
        pg.on("requestfailed", lambda r: print("FAIL", r.resource_type, r.failure, r.url[:85]))
        r = await pg.goto("https://www.facebook.com/login/identify/?ctx=recover", timeout=30000, wait_until="domcontentloaded")
        await asyncio.sleep(12)
        print("final:", r.status if r else None, pg.url)
        print("mount:", await pg.evaluate("() => { const m = document.querySelector('[id^=mount_]'); return m ? getComputedStyle(m).display : 'NO MOUNT'; }"))
        print("body len:", len(await pg.inner_text("body")))
        await b.close()

asyncio.run(main())