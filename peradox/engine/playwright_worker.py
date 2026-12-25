"""Playwright bulk worker: one browser, one sticky session per number.

The HTTP trigger chain (engine/trigger.py) gets HTTP 400 from Facebook, so
bulk runs through a real Chromium. Each number gets a fresh sticky proxy
session (one IP per number, then burn it), transport=official, no fallback.
"""

from __future__ import annotations

import asyncio
import secrets

from peradox.engine.geo import GEO, NEUTRAL, GeoProfile
from peradox.engine.pool import new_sid
from peradox.services.messaging import PlaywrightMessagingProvider
from peradox.services.proxy_check import Gateway, parse_gateway

_CAPTCHA_HINTS = ("captcha",)
_RETRYABLE_HINTS = (
    "proxy", "tunnel", "timeout", "timed out", "connection",
    "chooser", "submit", "recovery input", "goto", "field",
    "no confirmation", "did not appear",
)


def _sticky_url(gateway: Gateway, geo: GeoProfile) -> str:
    """Fresh sticky URL for one number: {sid}/{cc} substituted, and a
    '-rotate' username pinned to '-session-<id>' so the whole page load
    stays on one IP. Templates that hardcode '-country-XX' are rewritten
    to the geo's country so a Mali template works for any region."""
    url = gateway.url(new_sid(), geo)
    import re
    if geo.proxy_cc:
        url = re.sub(r"-country-[a-z]{2}", f"-country-{geo.proxy_cc}", url, count=1)
    if "-rotate" in url:
        url = url.replace("-rotate", f"-session-{secrets.token_hex(4)}", 1)
    return url


class PlaywrightWorker:
    """Bounded browser work; each number gets a fresh sticky proxy session."""

    def __init__(
        self,
        proxy_template: str | None,
        locale: str,
        concurrency: int,
        geo_region: str = "",
        goto_timeout_ms: int = 40_000,
    ) -> None:
        self._gateway = parse_gateway(proxy_template) if proxy_template else None
        self._locale = locale
        self._geo = GEO.get(geo_region.upper(), NEUTRAL) if geo_region else NEUTRAL
        self._sem = asyncio.Semaphore(max(1, concurrency))
        self._provider = PlaywrightMessagingProvider(proxy_template, goto_timeout_ms=goto_timeout_ms)

    async def __aenter__(self) -> "PlaywrightWorker":
        return self

    async def __aexit__(self, *exc) -> None:
        await self.close()

    async def close(self) -> None:
        await self._provider.shutdown()

    async def send(self, number: str) -> str:
        """Run one number. Returns an Outcome state string.

        Dud sticky IPs (~40% of picks) fail the whole load, so retry
        retryable failures with a fresh sticky session.
        """
        async with self._sem:
            for _attempt in range(5):
                proxy = _sticky_url(self._gateway, self._geo) if self._gateway else None
                result = await self._provider.send(
                    number,
                    "",
                    proxy=proxy,
                    locale=self._locale,
                    transport="official",
                    fallback=False,
                )
                if result.success:
                    return "OK_SMS"
                err = (result.error or "").lower()
                if any(h in err for h in _CAPTCHA_HINTS):
                    return "CAPTCHA"
                if "no facebook account" in err or "no account" in err:
                    return "NO_ACCOUNT"
                if any(h in err for h in _RETRYABLE_HINTS):
                    continue  # fresh sticky IP next attempt
                return "UNKNOWN"
            return "PROXY_FAIL"

    async def run_all(self, numbers: list[str]) -> list[str]:
        """Send every number concurrently (bounded by the semaphore)."""
        results = await asyncio.gather(
            *(self.send(n) for n in numbers),
            return_exceptions=True,
        )
        return [r if isinstance(r, str) else "UNKNOWN" for r in results]