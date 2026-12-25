import asyncio, sys
sys.path.insert(0, ".")
from peradox.config import Settings

async def main():
    s = Settings.from_env()
    from playwright.async_api import async_playwright
    parts = s.playwright_proxy.split(":")
    pw_proxy = {"server": f"http://{parts[0]}:{parts[1]}", "username": parts[2], "password": parts[3]}
    JS = "https://static.xx.fbcdn.net/rsrc.php/v4i9G54/yu/l/fr_FR-j/bURAUpa-yJt.js"
    async with async_playwright() as p:
        for label, proxy in [("DIRECT", None), ("PROXY", pw_proxy)]:
            b = await p.chromium.launch(proxy=proxy, headless=True, args=["--no-sandbox"])
            pg = await (await b.new_context()).new_page()
            pg.on("requestfailed", lambda r: print(label, "REQFAIL", r.url[:80], r.failure))
            try:
                r = await pg.goto(JS, timeout=20000)
                print(label, "static.xx.fbcdn.net ->", r.status if r else None, "len:", len(await pg.content()))
            except Exception as e:
                print(label, "ERR:", type(e).__name__, str(e)[:150])
            await b.close()

asyncio.run(main())