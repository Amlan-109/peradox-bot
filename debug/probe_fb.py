"""Dump what Facebook actually serves through the proxy, per transport."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from peradox.config import Settings  # noqa: E402
from peradox.services.messaging import PlaywrightMessagingProvider  # noqa: E402
from peradox.transports import TRANSPORTS  # noqa: E402


async def look(provider: PlaywrightMessagingProvider, proxy: str, name: str) -> None:
    print(f"===== {name} =====")
    context_args = provider._context_args(proxy, "en_US")
    slot, context = await provider._bank.acquire(
        (proxy, "en_US", False), lambda: provider._new_context(context_args, False)
    )
    page = None
    try:
        page = await context.new_page()
        try:
            response = await page.goto(TRANSPORTS[name][0], wait_until="domcontentloaded", timeout=30_000)
            print(f"status: {response.status if response else 'none'}")
        except Exception as exc:  # noqa: BLE001
            print(f"goto failed: {type(exc).__name__}: {str(exc)[:120]}")
            return
        print(f"final url: {page.url}")
        try:
            body = await page.inner_text("body", timeout=5_000)
        except Exception:  # noqa: BLE001
            body = ""
        flat = " ".join(body.split())
        print(f"body length: {len(flat)}")
        print(f"text: {flat[:400]}")
        inputs = await page.locator("input").evaluate_all(
            "els => els.map(e => [e.type, e.name, e.id].join('|'))"
        )
        print(f"inputs: {inputs[:12]}")
        buttons = await page.locator("button, [role='button']").evaluate_all(
            "els => els.slice(0, 8).map(e => (e.innerText || e.getAttribute('aria-label') || '').trim())"
        )
        print(f"buttons: {[b for b in buttons if b]}")
        shot = Path(__file__).resolve().parent / f"diag_{name}.png"
        await page.screenshot(path=str(shot), full_page=True)
        print(f"screenshot: {shot.name}")
    finally:
        if page is not None:
            await page.close()
        provider._bank.release(slot)
        print()


async def main(proxy: str) -> None:
    settings = Settings.from_env()
    provider = PlaywrightMessagingProvider(proxy, 1, 100, 45.0, 30_000)
    try:
        await provider.warm()
        for name in ("mbasic", "lite", "official"):
            try:
                await look(provider, proxy, name)
            except Exception as exc:  # noqa: BLE001
                print(f"{name} blew up: {type(exc).__name__}: {str(exc)[:120]}\n")
    finally:
        await provider.shutdown()


def discover() -> str:
    import sqlite3

    proxy = Settings.from_env().playwright_proxy
    if proxy:
        return proxy
    db = Path(__file__).resolve().parent / "data" / "peradox.db"
    if db.exists():
        with sqlite3.connect(db) as conn:
            row = conn.execute(
                "SELECT proxy_url FROM users WHERE proxy_url IS NOT NULL "
                "ORDER BY proxy_updated_at DESC LIMIT 1"
            ).fetchone()
        if row and row[0]:
            return row[0]
    raise SystemExit("Pass the proxy: python probe_fb.py host:port")


if __name__ == "__main__":
    chosen = sys.argv[1] if len(sys.argv) > 1 else discover()
    print(f"proxy: {chosen}\n")
    asyncio.run(main(chosen))