import asyncio, time
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True, args=["--no-sandbox"])
        page = await browser.new_page()
        t0 = time.time()
        try:
            resp = await page.goto("https://www.facebook.com/login/identify/?ctx=recover&locale2=en_US",
                                   wait_until="domcontentloaded", timeout=30000)
            print(f"direct: status={resp.status} ({time.time()-t0:.1f}s) inputs={await page.locator('input').count()}")
        except Exception as e:
            print(f"direct: FAIL ({time.time()-t0:.1f}s) {type(e).__name__}: {str(e)[:100]}")
        await browser.close()

asyncio.run(main())