import asyncio, httpx, sys
sys.path.insert(0, ".")
from peradox.services.proxy_check import parse_gateway, probe_gateway

async def main():
    gw = parse_gateway("gw.tprx.io:8080:k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD")
    url = gw.url("test123")
    print("url:", url.replace("hy9Gw6lFE6EWDt5gCKxD", "***"))
    print("sticky:", gw.sticky, "country_aware:", gw.country_aware)
    print("probe:", await probe_gateway("gw.tprx.io:8080:k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD"))
    async with httpx.AsyncClient(proxy=url, timeout=20) as c:
        for i in range(3):
            r = await c.get("https://api.ipify.org?format=json")
            print("egress", i, r.text)
        r = await c.get("https://m.facebook.com/login/identify/?ctx=recover&locale=fr_ML",
                        headers={"User-Agent": "Mozilla/5.0 (Linux; Android 14; SM-A536B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"})
        print("GET identify:", r.status_code, len(r.text))
        print("cookies:", list(c.cookies.keys()))
        print("snippet:", r.text[:300].replace("\n", " "))

asyncio.run(main())