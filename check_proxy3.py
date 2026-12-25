import httpx

for label, user in [
    ("country-ml-rotate", "k654hlg7hlfc-country-ml-rotate"),
    ("country-ml-session-abc123", "k654hlg7hlfc-country-ml-session-abc123"),
    ("ml-rotate", "k654hlg7hlfc-ml-rotate"),
]:
    url = f"http://{user}:hy9Gw6lFE6EWDt5gCKxD@gw.tprx.io:8080"
    try:
        with httpx.Client(proxy=url, timeout=15.0) as c:
            r = c.get("http://ip-api.com/json/?fields=status,country,isp")
        print(label, "->", r.text.strip())
    except Exception as e:
        print(label, "-> FAIL", type(e).__name__, str(e)[:120])