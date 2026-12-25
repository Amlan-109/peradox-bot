"""Measure what a proxy can actually take against Facebook.

Usage:
  python diag.py                 (auto-detect the proxy)
  python diag.py 1.2.3.4:8080
"""

from __future__ import annotations

import asyncio
import dataclasses
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from peradox.config import Settings  # noqa: E402
from peradox.services.messaging import PlaywrightMessagingProvider  # noqa: E402
from peradox.transports import TRANSPORTS  # noqa: E402

PAGE = f"{TRANSPORTS['mbasic'][0]}?locale=en_US"
LEVELS = (1, 5, 10, 20)
ROUND_SIZE = 10


def discover() -> str:
    """Use the configured proxy, else the most recently saved one."""
    proxy = Settings.from_env().playwright_proxy
    if proxy:
        print(f"using PLAYWRIGHT_PROXY: {proxy}\n")
        return proxy
    db = Path(__file__).resolve().parent / "data" / "peradox.db"
    if db.exists():
        with sqlite3.connect(db) as conn:
            row = conn.execute(
                "SELECT proxy_url FROM users WHERE proxy_url IS NOT NULL AND proxy_url <> '' "
                "ORDER BY proxy_updated_at DESC LIMIT 1"
            ).fetchone()
        if row and row[0]:
            print(f"using saved proxy: {row[0]}\n")
            return row[0]
    raise SystemExit("No proxy found. Pass one: python diag.py host:port")


async def one(provider: PlaywrightMessagingProvider, proxy: str) -> tuple[bool, str]:
    started = time.perf_counter()
    try:
        context_args = provider._context_args(proxy, "en_US")
        slot, context = await provider._bank.acquire(
            (proxy, "en_US", True), lambda: provider._new_context(context_args, True)
        )
        page = None
        try:
            page = await context.new_page()
            await page.goto(PAGE, wait_until="domcontentloaded", timeout=40_000)
            body = (await page.inner_text("body", timeout=3_000)).lower()
            ok = any(m in body for m in ("phone", "email", "identify", "search"))
            return ok, f"{time.perf_counter() - started:.1f}s" if ok else "loaded, no field"
        finally:
            if page is not None:
                await page.close()
            provider._bank.release(slot)
    except Exception as exc:  # noqa: BLE001
        message = str(exc)
        code = ""
        for marker in ("net::ERR_", "ERR_"):
            index = message.find(marker)
            if index != -1:
                code = message[index:].split()[0].rstrip(",)")
                break
        return False, f"{time.perf_counter() - started:.1f}s {code or type(exc).__name__}"


async def level(proxy: str, parallel: int) -> None:
    settings = dataclasses.replace(Settings.from_env(), sms_provider="playwright")
    provider = PlaywrightMessagingProvider(proxy, parallel, 100, 60.0, 40_000)
    try:
        await provider.warm()
        results = await asyncio.gather(*(one(provider, proxy) for _ in range(ROUND_SIZE)))
        ok = sum(1 for passed, _ in results if passed)
        print(f"concurrency {parallel:>2}: {ok}/{ROUND_SIZE} loaded")
        for passed, detail in results:
            print(f"   {'OK  ' if passed else 'FAIL'} {detail}")
        print()
    finally:
        await provider.shutdown()


async def main(proxy: str) -> None:
    for parallel in LEVELS:
        await level(proxy, parallel)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else discover()))