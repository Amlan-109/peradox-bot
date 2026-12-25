def patch(path, pairs):
    t = open(path, encoding="utf-8", newline="").read().replace("\r\n", "\n")
    for old, new in pairs:
        assert t.count(old) == 1, (path, old[:60], t.count(old))
        t = t.replace(old, new)
    open(path, "w", encoding="utf-8", newline="\n").write(t)
    print("patched", path)

patch("peradox/services/messaging.py", [
    # helper before _wait_advance
    ('async def _wait_advance(page, before: str, timeout_ms: int = 20_000) -> bool:',
     '''async def _install_fbcdn_fix(page) -> None:
    """Chromium 160+ sends accept-encoding on CORS requests; Facebook's
    fbcdn assets then fail CORS and the React app never renders.
    Strip the header for fbcdn assets so scripts/styles load."""

    async def handler(route):
        headers = {k: v for k, v in route.request.headers.items()
                   if k.lower() != "accept-encoding"}
        try:
            response = await route.fetch(headers=headers)
            await route.fulfill(response=response)
        except Exception:  # noqa: BLE001
            await route.continue_()

    for pattern in ("**static.xx.fbcdn.net/**", "**z-m-static.xx.fbcdn.net/**",
                    "***.fbcdn.net/**"):
        await page.route(pattern, handler)


async def _wait_advance(page, before: str, timeout_ms: int = 20_000) -> bool:'''),
    # call after new_page
    ('            page = await context.new_page()\n',
     '            page = await context.new_page()\n            await _install_fbcdn_fix(page)\n'),
])
print("done")