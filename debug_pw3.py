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
        ctx = await b.new_context(locale="fr_ML",
                                  user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
        pg = await ctx.new_page()
        await pg.goto("https://www.facebook.com/login/identify/?ctx=recover&from_login_screen=0", timeout=30000)
        await pg.wait_for_load_state("networkidle", timeout=10000)
        print("url:", pg.url, "title:", await pg.title())
        for i in await pg.locator("input").all():
            print("INPUT:", await i.evaluate("e => e.outerHTML"))
        for i in (await pg.locator("button, input[type='submit']").all())[:5]:
            print("BTN:", await i.evaluate("e => e.outerHTML")[:200])
        await b.close()

asyncio.run(main())