import subprocess, asyncio
PROXY = "gw.tprx.io:8080"
AUTH = "k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD"
DESKTOP = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"

def run(label, args):
    r = subprocess.run(["curl.exe", "-s", "-x", f"http://{PROXY}", "--proxy-user", AUTH, "-A", DESKTOP, *args],
                       capture_output=True, text=True, timeout=40)
    print(f"--- {label} ---")
    print(r.stdout[:1200])

run("desktop full body www.facebook.com/login", ["https://www.facebook.com/login"])
run("facebook.com (no www)", ["https://facebook.com/login"])
run("http:// www.facebook.com/login", ["http://www.facebook.com/login"])

async def pw():
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(proxy={"server": f"http://{PROXY}", "username": AUTH.split(':')[0], "password": AUTH.split(':')[1]}, headless=True)
        pg = await b.new_page()
        r = await pg.goto("https://www.facebook.com/login/identify/?ctx=recover", timeout=30000)
        print("--- PLAYWRIGHT www identify ---", r.status if r else None, pg.url)
        print((await pg.content())[:400].replace("\n", " "))
        await b.close()

asyncio.run(pw())