p = ".env"
t = open(p, newline="").read()
old = "PLAYWRIGHT_PROXY=\n"
new = "PLAYWRIGHT_PROXY=gw.tprx.io:8080:k654hlg7hlfc-country-ml-rotate:hy9Gw6lFE6EWDt5gCKxD\n"
assert t.count(old) == 1, t.count(old)
open(p, "w", newline="").write(t.replace(old, new))
print("proxy set")