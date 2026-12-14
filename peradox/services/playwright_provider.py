from __future__ import annotations

import logging
from playwright.async_api import async_playwright

logger = logging.getLogger("peradox.playwright")


def parse_proxy(proxy_str: str | None) -> dict | None:
    """Converts host:port:user:pass or host:port into Playwright proxy config."""
    if not proxy_str:
        return None
    parts = proxy_str.strip().split(":")
    if len(parts) == 2:
        return {"server": f"http://{parts[0]}:{parts[1]}"}
    if len(parts) == 4:
        return {
            "server": f"http://{parts[0]}:{parts[1]}",
            "username": parts[2],
            "password": parts[3],
        }
    return None


async def send_via_playwright(phone_number: str, proxy_str: str | None = None) -> tuple[bool, str]:
    """Triggers recovery flow via headless Chromium. Returns (success, detail_message)."""
    proxy_cfg = parse_proxy(proxy_str)
    context_args = {
        "user_agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "viewport": {"width": 1280, "height": 720},
    }
    if proxy_cfg:
        context_args["proxy"] = proxy_cfg

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(**context_args)
            page = await context.new_page()

            await page.goto("https://facebook.com", timeout=20000, wait_until="domcontentloaded")
            search_input = page.locator("input#identify_search_text_input, input[name='email']").first
            await search_input.fill(phone_number, timeout=8000)
            await search_input.press("Enter")

            await page.wait_for_timeout(3500)
            html = await page.content()
            current_url = page.url
            await browser.close()

            if "recover" in current_url or "send_code" in html or "SMS" in html:
                return True, "OTP recovery triggered"
            return False, "Account not found or rate-limited"

    except Exception as exc:
        logger.warning("Playwright error for %s: %s", phone_number, exc)
        return False, f"Browser/Proxy error: {str(exc)[:80]}"
