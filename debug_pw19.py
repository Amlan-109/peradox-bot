import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        print("chromium exe:", p.chromium.executable_path)
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await b.new_context(locale="fr_ML")
        pg = await ctx.new_page()
        pg.on("console", lambda m: print("CONSOLE", m.type, m.text[:150]) if "CORS" in m.text or "ERR" in m.text else None)
        r = await pg.goto("https://www.facebook.com/login/identify/?ctx=recover", timeout=30000, wait_until="domcontentloaded")
        await asyncio.sleep(15)
        print("DIRECT status:", r.status if r else None, "url:", pg.url)
        print("mount:", await pg.evaluate("() => { const m = document.querySelector('[id^=mount_]'); return m ? getComputedStyle(m).display : 'NO MOUNT'; }"))
        print("inputs:", await pg.locator("input").count(), "visible:", await pg.locator("input[type='text']").first.is_visible() if await pg.locator("input").count() else False)
        print("body len:", len(await pg.inner_text("body")))
        await b.close()

asyncio.run(main())