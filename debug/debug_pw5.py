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
        await pg.goto("https://www.facebook.com/login/identify/?ctx=recover", timeout=30000)
        await pg.wait_for_load_state("networkidle", timeout=15000)
        print("url:", pg.url)
        print("inputs:", await pg.locator("input").count())
        for i in (await pg.locator("input").all())[:6]:
            print("INPUT visible=", await i.is_visible(), "type=", await i.get_attribute("type"),
                  "id=", await i.get_attribute("id"),
                  "box=", await i.bounding_box())
        print("--- BODY TEXT ---")
        print((await pg.inner_text("body"))[:1200])
        await b.close()

asyncio.run(main())