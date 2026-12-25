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
        await asyncio.sleep(25)
        print("url:", pg.url)
        chain = await pg.evaluate("""() => {
            const e = document.querySelector("input[type='text']");
            if (!e) return 'NO INPUT';
            const out = [];
            let el = e;
            while (el && el !== document.documentElement) {
                const c = getComputedStyle(el);
                out.push(el.tagName + '#' + (el.id||'') + '.' + (el.className.baseVal !== undefined ? '' : String(el.className).slice(0,40)) + ' d=' + c.display + ' v=' + c.visibility + ' op=' + c.opacity + ' w=' + el.getBoundingClientRect().width + ' h=' + el.getBoundingClientRect().height);
                el = el.parentElement;
            }
            const splash = document.querySelector('#splash-screen');
            const sc = splash ? getComputedStyle(splash) : null;
            return {chain: out, splash: splash ? {d: sc.display, v: sc.visibility, w: splash.getBoundingClientRect().width, h: splash.getBoundingClientRect().height} : 'NO SPLASH'};
        }""")
        print(chain)
        await b.close()

asyncio.run(main())