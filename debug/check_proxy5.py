import httpx, secrets

for label, user in [
    ("country-ml-session-" + secrets.token_hex(4), None),
    ("country-ml-session-" + secrets.token_hex(4), None),
    ("country-ml-rotate", None),
    ("country-ml-rotate", None),
]:
    u = f"k654hlg7hlfc-{label}"
    try:
        with httpx.Client(proxy=f"http://{u}:hy9Gw6lFE6EWDt5gCKxD@gw.tprx.io:8080", timeout=15.0) as c:
            r = c.get("http://ip-api.com/json/?fields=status,country,isp,query")
        print(label, "->", r.text.strip())
    except Exception as e:
        print(label, "-> FAIL", type(e).__name__, str(e)[:100])