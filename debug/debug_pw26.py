import asyncio, secrets
from playwright.async_api import async_playwright

def safe(s):
    return s.encode("ascii", "replace").decode()

async def main():
    async with async_playwright() as p:
        sid = secrets.token_hex(4)
        b = await p.chromium.launch(proxy={"server": "http://gw.tprx.io:8080", "username": f"k654hlg7hlfc-country-ml-session-{sid}", "password": "hy9Gw6lFE6EWDt5gCKxD"}, headless=True, args=["--no-sandbox"])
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
        print("session:", sid)
        await pg.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=fr_ML", timeout=30000, wait_until="domcontentloaded")
        f = pg.locator("input[type='text']").first
        await f.wait_for(state="visible", timeout=30000)
        print("input visible, filling")
        await f.fill("+22370123456")
        await pg.locator("xpath=//div[@role='button'][contains(., 'Continuer')]").first.click(timeout=10000)
        print("clicked Continuer")
        for i in range(8):
            await asyncio.sleep(10)
            body = (await pg.inner_text("body")).lower()
            print(f"--- +{(i+1)*10}s url:", safe(pg.url[:130]))
            print(" body:", safe((await pg.inner_text("body"))[:500]))
            if "send_sms" in (await pg.content()).lower() or "choisissez" in body:
                print("CHOOSER HIT")
                break
        await b.close()

asyncio.run(main())