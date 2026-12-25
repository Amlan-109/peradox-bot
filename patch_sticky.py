import io
p = "peradox/services/proxy_check.py"
t = io.open(p, encoding="utf-8").read().replace("\r\n", "\n")

old = '''    cfg = {"server": f"http://{gateway.host}:{gateway.port}"}
    if gateway.user:
        cfg["username"] = gateway.user.replace(SID_TOKEN, secrets.token_hex(4)).replace(CC_TOKEN, "")
        cfg["password"] = gateway.password.replace(SID_TOKEN, secrets.token_hex(4)).replace(CC_TOKEN, "")
    return cfg'''
new = '''    cfg = {"server": f"http://{gateway.host}:{gateway.port}"}
    if gateway.user:
        user = gateway.user.replace(SID_TOKEN, secrets.token_hex(4)).replace(CC_TOKEN, "")
        pw = gateway.password.replace(SID_TOKEN, secrets.token_hex(4)).replace(CC_TOKEN, "")
        # A "-rotate" username changes IP on every request, breaking the
        # whole page load; pin one sticky session for the whole send.
        if "-rotate" in user:
            user = user.replace("-rotate", f"-session-{secrets.token_hex(4)}", 1)
        cfg["username"] = user
        cfg["password"] = pw
    return cfg'''
assert old in t
t = t.replace(old, new)
io.open(p, "w", encoding="utf-8", newline="\n").write(t)

p2 = "peradox/services/messaging.py"
t2 = io.open(p2, encoding="utf-8").read().replace("\r\n", "\n")

old2 = '''async def _read_state(page) -> str:
    """HTML plus visible text, lowercased, for keyword checks."""
    parts: list[str] = []
    for read in (page.content, lambda: page.inner_text("body")):
        try:
            parts.append(await read())
        except Exception:  # noqa: BLE001
            parts.append("")
    return "\\n".join(parts).lower()'''
new2 = '''async def _read_state(page) -> str:
    """Visible text only, lowercased. Full HTML includes JS bundles that
    contain 'captcha' strings even when no challenge is shown."""
    try:
        return (await page.inner_text("body")).lower()
    except Exception:  # noqa: BLE001
        return ""'''
assert old2 in t2
t2 = t2.replace(old2, new2)
io.open(p2, "w", encoding="utf-8", newline="\n").write(t2)
print("patched")