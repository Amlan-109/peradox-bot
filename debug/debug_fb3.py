import asyncio, httpx
PROXY = "http://k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD@gw.tprx.io:8080"
UA = "Mozilla/5.0 (Linux; Android 14; SM-A536B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"

async def main():
    async with httpx.AsyncClient(proxy=PROXY, timeout=25, headers={"User-Agent": UA}) as c:
        r = await c.get("https://m.facebook.com/")
        print("=== FULL 400 BODY ===")
        print(r.text)
        print("=== HEADERS ===")
        for k, v in r.headers.items():
            print(k, ":", v)

asyncio.run(main())