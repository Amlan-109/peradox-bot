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
            await pg.route(pn := pat, handler)
        await pg.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=fr_ML", timeout=30000, wait_until="domcontentloaded")
        f = pg.locator("input[type='text']").first
        await f.wait_for(state="visible", timeout=30000)
        await f.fill("+22370123456")
        await pg.locator("xpath=//div[@role='button'][contains(., 'Continuer')]").first.click(timeout=10000)
        # wait for chooser
        for _ in range(20):
            if "Recevoir le code par SMS" in await pg.inner_text("body"):
                break
            await asyncio.sleep(3)
        print("chooser visible")
        # click the radio input itself (more reliable than label)
        await pg.locator("input[value='send_sms:0-0']").first.click(timeout=10000)
        print("radio clicked")
        await asyncio.sleep(1)
        checked = await pg.evaluate("() => document.querySelector(\"input[value='send_sms:0-0']\")?.checked")
        print("checked:", checked)
        await pg.locator("xpath=//div[@role='button'][contains(., 'Continuer')]").first.click(timeout=10000)
        print("continuer clicked, url:", safe(pg.url[:120]))
        for wait in (15, 15, 15, 15):
            await asyncio.sleep(wait)
            body = await pg.inner_text("body")
            print(f"--- +{wait}s url:", safe(pg.url[:140]))
            print(" body:", safe(body[:800]))
            if "captcha" in body.lower() or "Saisissez" in body or "Entrez" in body:
                break
        els = await pg.evaluate("""() => Array.from(document.querySelectorAll('[role=button], button, a, label, input')).slice(0,20).map(e => e.tagName + '|' + (e.getAttribute('role')||'') + '|' + (e.textContent||e.value||'').trim().slice(0,50) + '|' + (e.getAttribute('aria-label')||''))""")
        for e in els:
            print(" EL:", safe(e))
        await b.close()

asyncio.run(main())