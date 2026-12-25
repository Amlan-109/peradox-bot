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
        print("1. identify url:", pg.url)
        f = pg.locator("input[type='text']").first
        await f.fill("+22370123456")
        print("2. filled")
        await f.press("Enter")
        try:
            await pg.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        print("3. after Enter url:", pg.url)
        txt = await pg.inner_text("body")
        print("--- BODY AFTER SUBMIT ---")
        print(txt[:1500])
        await b.close()

asyncio.run(main())