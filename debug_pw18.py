import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(proxy={"server": "http://gw.tprx.io:8080", "username": "k654hlg7hlfc-country-ml-session-abc123", "password": "hy9Gw6lFE6EWDt5gCKxD"}, headless=True, args=["--no-sandbox"])
        pg = await (await b.new_context()).new_page()
        seen = [0]

        async def handler(route):
            if seen[0] >= 1:
                await route.continue_()
                return
            seen[0] += 1
            r = await route.fetch()
            print("URL:", r.url[:90])
            print("STATUS:", r.status)
            for k, v in r.headers.items():
                print(" ", k, ":", v)
            print("REQ HEADERS:")
            for k, v in route.request.headers.items():
                print(" ", k, ":", v)
            await route.fulfill(response=r)

        await pg.route("**static.xx.fbcdn.net**", handler)
        await pg.goto("https://www.facebook.com/login/identify/?ctx=recover", timeout=30000, wait_until="domcontentloaded")
        await asyncio.sleep(8)
        await b.close()

asyncio.run(main())