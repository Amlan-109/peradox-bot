import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(headless=True, args=["--no-sandbox"])
        ctx = await b.new_context(locale="fr_ML")
        pg = await ctx.new_page()

        async def handler(route):
            h = {k: v for k, v in route.request.headers.items() if k.lower() != "accept-encoding"}
            r = await route.fetch(headers=h)
            await route.fulfill(response=r)

        await pg.route("**static.xx.fbcdn.net/**", handler)
        await pg.route("**z-m-static.xx.fbcdn.net/**", handler)
        r = await pg.goto("https://www.facebook.com/login/identify/?ctx=recover", timeout=30000, wait_until="domcontentloaded")
        await asyncio.sleep(15)
        print("status:", r.status if r else None, "url:", pg.url)
        print("inputs:", await pg.locator("input").count())
        f = pg.locator("input[type='text']").first
        print("visible:", await f.is_visible() if await pg.locator("input").count() else False)
        print("body len:", len(await pg.inner_text("body")))
        print("body[:600]:", (await pg.inner_text("body"))[:600].replace("\n", " | "))
        await b.close()

asyncio.run(main())