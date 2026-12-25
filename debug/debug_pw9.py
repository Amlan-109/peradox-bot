import asyncio, sys
sys.path.insert(0, ".")
from peradox.config import Settings

async def main():
    s = Settings.from_env()
    from playwright.async_api import async_playwright
    parts = s.playwright_proxy.split(":")
    pw_proxy = {"server": f"http://{parts[0]}:{parts[1]}", "username": parts[2], "password": parts[3]}
    async with async_playwright() as p:
        b = await p.chromium.launch(proxy=pw_proxy, headless=True, args=["--no-sandbox"])
        ctx = await b.new_context(locale="fr_ML", viewport={"width": 412, "height": 915},
                                  user_agent="Mozilla/5.0 (Linux; Android 14; SM-A536B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36")
        pg = await ctx.new_page()
        pg.on("console", lambda m: print("CONSOLE", m.type, m.text[:160]))
        pg.on("pageerror", lambda e: print("PAGEERROR", str(e)[:200]))
        pg.on("requestfailed", lambda r: print("REQFAIL", r.url[:90], r.failure))
        r = await pg.goto("https://www.facebook.com/login/identify/?ctx=recover", timeout=30000, wait_until="domcontentloaded")
        print("status:", r.status if r else None, "url:", pg.url)
        await asyncio.sleep(15)
        print("inputs:", await pg.locator("input").count())
        print("visible:", await pg.locator("input[type='text']").first.is_visible() if await pg.locator("input").count() else False)
        print("body[:600]:", (await pg.inner_text("body"))[:600].replace("\n", " | "))
        await b.close()

asyncio.run(main())