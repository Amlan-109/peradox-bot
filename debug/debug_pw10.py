import asyncio, sys
sys.path.insert(0, ".")
from peradox.config import Settings

async def main():
    s = Settings.from_env()
    from playwright.async_api import async_playwright
    parts = s.playwright_proxy.split(":")
    pw_proxy = {"server": f"http://{parts[0]}:{parts[1]}", "username": parts[2], "password": parts[3]}
    async with async_playwright() as p:
        for label, proxy in [("DIRECT", None), ("PROXY", pw_proxy)]:
            b = await p.chromium.launch(proxy=proxy, headless=True, args=["--no-sandbox"])
            pg = await (await b.new_context(locale="fr_ML")).new_page()
            try:
                r = await pg.goto("https://z-m-static.xx.fbcdn.net/rsrc.php/v4/yA/r/W8y78LFC7US.js", timeout=20000)
                print(label, "fbcdn js:", r.status if r else None)
            except Exception as e:
                print(label, "fbcdn js ERR:", type(e).__name__, str(e)[:120])
            try:
                r = await pg.goto("https://www.facebook.com/login/identify/?ctx=recover", timeout=30000, wait_until="domcontentloaded")
                await asyncio.sleep(10)
                print(label, "identify:", r.status if r else None, "url:", pg.url,
                      "inputs:", await pg.locator("input").count(),
                      "visible:", await pg.locator("input[type='text']").first.is_visible() if await pg.locator("input").count() else False)
            except Exception as e:
                print(label, "identify ERR:", type(e).__name__, str(e)[:120])
            await b.close()

asyncio.run(main())