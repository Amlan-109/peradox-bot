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
        await pg.goto("https://www.facebook.com/login/identify/?ctx=recover", timeout=30000, wait_until="domcontentloaded")
        await asyncio.sleep(20)
        print("url:", pg.url)
        f = pg.locator("input[type='text']").first
        print("count:", await pg.locator("input").count())
        print("is_visible:", await f.is_visible())
        print("box:", await f.bounding_box())
        info = await f.evaluate("""e => {
            const cs = getComputedStyle(e);
            let chain = [];
            let el = e;
            while (el && el !== document.body) {
                const c = getComputedStyle(el);
                chain.push(el.tagName + '#' + (el.id||'') + ' display=' + c.display + ' vis=' + c.visibility + ' op=' + c.opacity);
                el = el.parentElement;
            }
            return {html: e.outerHTML.slice(0,300), display: cs.display, visibility: cs.visibility, opacity: cs.opacity, rect: e.getBoundingClientRect().toJSON(), offsetParent: !!e.offsetParent, chain: chain.slice(0,6)};
        }""")
        for k, v in info.items():
            print(k, ":", v)
        print("splash count:", await pg.locator("#splash-screen").count())
        print("body text len:", len(await pg.inner_text("body")))
        print("body text[:400]:", (await pg.inner_text("body"))[:400].replace("\n", " | "))
        await b.close()

asyncio.run(main())