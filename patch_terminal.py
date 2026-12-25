import io

p = "peradox/engine/trigger.py"
t = io.open(p, encoding="utf-8").read().replace("\r\n", "\n")

old = 'RETRYABLE = frozenset({"RATE_LIMITED", "PROXY_FAIL", "UNKNOWN"})\nTERMINAL = frozenset({"OK_SMS", "NO_ACCOUNT", "CHECKPOINT", "2FA"})'
new = 'RETRYABLE = frozenset({"RATE_LIMITED", "PROXY_FAIL", "UNKNOWN", "CAPTCHA"})\nTERMINAL = frozenset({"OK_SMS", "NO_ACCOUNT", "CHECKPOINT", "2FA", "CAPTCHA"})'
assert old in t
t = t.replace(old, new)
io.open(p, "w", encoding="utf-8", newline="\n").write(t)

p2 = "peradox/config.py"
t2 = io.open(p2, encoding="utf-8").read().replace("\r\n", "\n")
old2 = 'BULK_ENGINES = ("http", "playwright")'
new2 = 'BULK_ENGINES = ("http", "playwright")'
assert old2 in t2
io.open(p2, "w", encoding="utf-8", newline="\n").write(t2)
print("ok")