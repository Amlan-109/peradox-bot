import asyncio, sys
sys.path.insert(0, ".")
from peradox.config import Settings
from peradox.locales import bcp47, resolve_locale

async def main():
    s = Settings.from_env()
    print("default_locale:", s.default_locale, "-> bcp47:", bcp47(s.default_locale))
    print("resolve_locale('normal', fr_ML):", resolve_locale("normal", "fr_ML"))
    from peradox.transports import TRANSPORTS
    print("transports:", list(TRANSPORTS.keys()))

    from playwright.async_api import async_playwright
    parts = s.playwright_proxy.split(":")
    pw_proxy = {"server": f"http://{parts[0]}:{parts[1]}", "username": parts[2], "password": parts[3]}
    async with async_playwright() as p:
        b = await p.chromium.launch(proxy=pw_proxy, headless=True, args=["--no-sandbox"])
        ctx = await b.new_context(locale="fr_ML",
                                  user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
        pg = await ctx.new_page()
        for name, (base, sel) in TRANSPORTS.items():
            try:
                r = await pg.goto(base + "?locale2=fr_ML", timeout=30000)
                await pg.wait_for_load_state("networkidle", timeout=10000)
            except Exception as e:
                print(name, "goto ERR", type(e).__name__, e)
                continue
            print(f"--- {name}: status={r.status if r else None} url={pg.url}")
            print("title:", await pg.title())
            print("inputs:", await pg.locator("input").count(),
                  "| first 3:", [await i.get_attribute("name") for i in (await pg.locator("input").all())[:3]])
            print("snippet:", (await pg.content())[:250].replace("\n", " "))
        await b.close()

asyncio.run(main())