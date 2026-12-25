import httpx

for label, user in [
    ("rotate", "k654hlg7hlfc-rotate"),
    ("session abc123", "k654hlg7hlfc-session-abc123"),
]:
    url = f"http://{user}:hy9Gw6lFE6EWDt5gCKxD@gw.tprx.io:8080"
    try:
        with httpx.Client(proxy=url, timeout=15.0) as c:
            r = c.get("https://api.ipify.org?format=json")
        print(label, "->", r.status_code, r.text.strip())
        with httpx.Client(proxy=url, timeout=15.0) as c:
            r = c.get("http://ip-api.com/json/?fields=status,country,isp")
        print("  geo:", r.text.strip())
    except Exception as e:
        print(label, "-> FAIL", type(e).__name__, str(e)[:120])