import asyncio
from playwright.async_api import async_playwright

def safe(s):
    return s.encode("ascii", "replace").decode()

async def poll(pg, pred, timeout_s=50, label=""):
    for i in range(timeout_s // 3):
        try:
            body = await pg.inner_text("body")
            if pred(body):
                print(f"  poll {label}: hit at {(i+1)*3}s")
                return body
        except Exception:
            pass
        await asyncio.sleep(3)
    return None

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
        print("clicking Continuer")
        await pg.locator("xpath=//div[@role='button'][contains(., 'Continuer')]").first.click(timeout=10000)
        body = await poll(pg, lambda t: "Recevoir le code par SMS" in t or "captcha" in t.lower(), 50, "chooser")
        print("CHOOSER:", safe(body[:500]) if body else "NONE")
        if body and "Recevoir le code par SMS" in body:
            await pg.locator("xpath=//label[contains(., 'SMS')]").first.click(timeout=10000)
            print("clicked SMS label")
            await pg.locator("xpath=//div[@role='button'][contains(., 'Continuer')]").first.click(timeout=10000)
            print("clicked Continuer")
            body = await poll(pg, lambda t: "captcha" in t.lower() or "saisissez" in t.lower() or "code" in t.lower(), 50, "sms-screen")
            print("FINAL:", safe(body[:700]) if body else "NONE")
            print("FINAL url:", safe(pg.url[:160]))
        await b.close()

asyncio.run(main())