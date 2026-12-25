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
        f = pg.locator("input[type='text']").first
        try:
            await f.wait_for(state="visible", timeout=60000)
            print("INPUT BECAME VISIBLE")
        except Exception as e:
            print("never visible:", type(e).__name__)
        print("url:", pg.url)
        print("splash present:", await pg.locator("#splash-screen").count())
        print("body text[:1000]:")
        print((await pg.inner_text("body"))[:1000])
        await b.close()

asyncio.run(main())