import asyncio, httpx
PROXY = "http://k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD@gw.tprx.io:8080"
UA = "Mozilla/5.0 (Linux; Android 14; SM-A536B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"

async def probe(label, proxy):
    async with httpx.AsyncClient(proxy=proxy, timeout=25, follow_redirects=True,
                                 headers={"User-Agent": UA}) as c:
        for url in ["https://www.facebook.com/login", "https://mbasic.facebook.com/login",
                    "https://lite.facebook.com/login", "https://www.instagram.com/",
                    "https://www.google.com/"]:
            try:
                r = await c.get(url)
                print(label, url, "->", r.status_code, len(r.text))
            except Exception as e:
                print(label, url, "ERR", type(e).__name__, e)

async def main():
    await probe("DIRECT ", None)
    await probe("PROXY  ", PROXY)

asyncio.run(main())