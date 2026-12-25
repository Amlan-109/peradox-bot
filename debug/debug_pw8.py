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
        for url in ["https://lite.facebook.com/login/identify/?ctx=recover",
                    "https://mbasic.facebook.com/login/identify/?ctx=recover",
                    "https://www.facebook.com/login/identify/?ctx=recover&_rdc=1&_rdr"]:
            try:
                r = await pg.goto(url, timeout=30000)
                print(f"--- {url} status={r.status if r else None} final={pg.url}")
            except Exception as e:
                print(f"--- {url} GOTO ERR {type(e).__name__}: {e}")
                continue
            await asyncio.sleep(6)
            print("inputs:", await pg.locator("input").count(),
                  "| visible:", await pg.locator("input[type='text']").first.is_visible() if await pg.locator("input").count() else False)
            print("body[:500]:", (await pg.inner_text("body"))[:500].replace("\n", " | "))
        await b.close()

asyncio.run(main())