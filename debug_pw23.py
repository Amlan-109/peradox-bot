import asyncio
from playwright.async_api import async_playwright

def safe(s):
    return s.encode("ascii", "replace").decode()

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(proxy={"server": "http://gw.tprx.io:8080", "username": "k654hlg7hlfc-country-ml-session-abc123", "password": "hy9Gw6lFE6EWDt5gCKxD"}, headless=True, args=["--no-sandbox"])
        ctx = await b.new_context(locale="fr_ML")
        pg = await ctx.new_page()
        async def handler(route):
            h = {k: v for k, v in route.request.headers.items() if k.lower() != "accept-encoding"}
            try:
                r = await route.fetch(headers=h); await route.fulfill(response=r)
            except Exception:
                await route.continue_()
        for pat in ("**static.xx.fbcdn.net/**", "**z-m-static.xx.fbcdn.net/**", "***.fbcdn.net/**"):
            await pg.route(pat, handler)
        await pg.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=fr_ML", timeout=30000, wait_until="domcontentloaded")
        f = pg.locator("input[type='text']").first
        await f.wait_for(state="visible", timeout=30000)
        await f.fill("+22370123456")
        print("filled, clicking Continuer")
        btn = pg.locator("xpath=//div[@role='button'][contains(., 'Continuer')]").first
        await btn.click(timeout=10000)
        for wait in (10, 10, 15):
            await asyncio.sleep(wait)
            print(f"--- after +{wait}s url:", safe(pg.url[:160]))
            print(" body:", safe((await pg.inner_text("body"))[:900]))
            if "captcha" in (await pg.inner_text("body")).lower() or "code" in (await pg.inner_text("body")).lower():
                break
        els = await pg.evaluate("""() => Array.from(document.querySelectorAll('[role=button], button, a, label, input')).slice(0,30).map(e => e.tagName + '|' + (e.getAttribute('role')||'') + '|' + (e.textContent||e.value||'').trim().slice(0,60) + '|' + (e.getAttribute('aria-label')||''))""")
        for e in els:
            print(" EL:", safe(e))
        await b.close()

asyncio.run(main())