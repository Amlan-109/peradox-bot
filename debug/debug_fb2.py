import asyncio, httpx
PROXY = "http://k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD@gw.tprx.io:8080"
UA = "Mozilla/5.0 (Linux; Android 14; SM-A536B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"

async def main():
    async with httpx.AsyncClient(proxy=PROXY, timeout=25, follow_redirects=True,
                                 headers={"User-Agent": UA}) as c:
        # 1 warmup home
        r = await c.get("https://m.facebook.com/")
        print("warmup m.facebook.com:", r.status_code, len(r.text), list(c.cookies.keys()))
        # 2 identify variants
        for url in [
            "https://m.facebook.com/login/identify/?ctx=recover",
            "https://m.facebook.com/login/identify/?ctx=recover&locale=en_US",
            "https://www.facebook.com/login/identify/?ctx=recover",
            "https://m.facebook.com/login/identify/?ctx=recover&next=https%3A%2F%2Fm.facebook.com%2Flogin%2Fidentify%2F",
        ]:
            r = await c.get(url)
            print("GET", url, "->", r.status_code, len(r.text), "ars:", "ars" in r.text[:4000].lower())
        # 3 POST identify (mbasic style)
        r = await c.post("https://m.facebook.com/login/identify/?ctx=recover",
                         data={"ctx": "recover", "email": "+22370123456", "did_submit": "Search"})
        print("POST identify ->", r.status_code, len(r.text), "url:", r.url)
        print("snippet:", r.text[:400].replace("\n", " "))

asyncio.run(main())