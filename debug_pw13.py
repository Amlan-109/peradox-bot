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
        fails = []
        pg.on("requestfailed", lambda r: fails.append((r.url[:100], r.failure)))
        pg.on("response", lambda r: fails.append((r.url[:100], f"HTTP {r.status}")) if r.status >= 400 else None)
        r = await pg.goto("https://www.facebook.com/login/identify/?ctx=recover", timeout=30000, wait_until="domcontentloaded")
        print("status:", r.status if r else None, "url:", pg.url)
        for t in [5, 15, 30, 45]:
            await asyncio.sleep(15 if t > 5 else 5)
            print(f"t+{t}s mount display:", await pg.evaluate("() => { const m = document.querySelector('[id^=mount_]'); return m ? getComputedStyle(m).display : 'NO MOUNT'; }"),
                  "| body len:", len(await pg.inner_text("body")))
        print("--- FAILURES (first 20) ---")
        for u, e in fails[:20]:
            print(e, u)
        print("total failures:", len(fails))
        await b.close()

asyncio.run(main())