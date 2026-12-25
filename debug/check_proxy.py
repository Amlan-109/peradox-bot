import httpx

for label, user in [
    ("sticky abc123", "k654hlg7hlfc-country-ml-session-abc123"),
    ("sticky xyz789", "k654hlg7hlfc-country-ml-session-xyz789"),
    ("rotate", "k654hlg7hlfc-country-ml-rotate"),
]:
    url = f"http://{user}:hy9Gw6lFE6EWDt5gCKxD@gw.tprx.io:8080"
    try:
        with httpx.Client(proxy=url, timeout=15.0) as c:
            r = c.get("https://api.ipify.org?format=json")
        print(label, "->", r.status_code, r.text.strip())
    except Exception as e:
        print(label, "-> FAIL", type(e).__name__, str(e)[:120])