"""Sticky session pool. One warm cookie jar and one bucket per egress IP."""

from __future__ import annotations

import asyncio
import random
import secrets
import time
from urllib.parse import quote

import httpx

from peradox.engine.geo import GeoProfile

WARM_URL = "https://m.facebook.com/login/identify/?ctx=recover"

_UA = (
    "Mozilla/5.0 (Linux; Android 14; SM-A536B) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"
)


class Bucket:
    """Per-session token bucket, requests per minute."""

    def __init__(self, rate_per_min: int, burst: int = 2) -> None:
        self.rate = max(1, rate_per_min) / 60.0
        self.burst = max(1, burst)
        self.tokens = float(self.burst)
        self.stamp = time.monotonic()

    async def take(self) -> None:
        while True:
            now = time.monotonic()
            self.tokens = min(self.burst, self.tokens + (now - self.stamp) * self.rate)
            self.stamp = now
            if self.tokens >= 1:
                self.tokens -= 1
                return
            await asyncio.sleep((1 - self.tokens) / self.rate)


class Session:
    """One sticky egress identity: its own IP, cookie jar, and rate bucket."""

    __slots__ = ("sid", "proxy_url", "bucket", "geo", "_gateway", "_timeout", "client")

    def __init__(
        self, gateway, sid: str, geo: GeoProfile, rate_per_slot: int, timeout: float
    ) -> None:
        self._gateway = gateway
        self.geo = geo
        self._timeout = timeout
        self.sid = sid
        self.proxy_url = gateway.url(sid, geo) if gateway else None
        # One number burns 2-3 tokens (identify + initiate sms + whatsapp).
        # Scale so rate_per_slot is numbers/min, not requests/min.
        self.bucket = Bucket(rate_per_slot * 3, burst=3)
        self.client: httpx.AsyncClient | None = None

    async def open(self) -> None:
        """Build the jar and warm it so `datr` exists before any number."""
        await self._make_client()
        await self.warm()

    async def _make_client(self) -> None:
        if self.client is not None:
            await self.close()
        self.client = httpx.AsyncClient(
            proxy=self.proxy_url,
            follow_redirects=False,
            timeout=self._timeout,
            headers={
                "User-Agent": _UA,
                "Accept-Language": self.geo.accept_lang,
                "Accept": "*/*",
            },
        )
        self.client.cookies.set("locale", self.geo.locale)

    async def warm(self) -> None:
        if self.client is None:
            return
        try:
            await self.bucket.take()
            await self.client.get(
                f"{WARM_URL}&locale={self.geo.locale}", follow_redirects=True
            )
        except Exception:  # noqa: BLE001
            pass

    async def rotate(self) -> None:
        """Burn the IP after a throttle. New sid, new jar, re-warmed."""
        if self._gateway is None:
            await self._make_client()
            await self.warm()
            return
        self.sid = new_sid()
        self.proxy_url = self._gateway.url(self.sid, self.geo)
        await self._make_client()
        await self.warm()

    async def close(self) -> None:
        if self.client is not None:
            try:
                await self.client.aclose()
            except Exception:  # noqa: BLE001
                pass
            self.client = None


def new_sid() -> str:
    return f"s{secrets.token_hex(5)}"


class ProxyPool:
    """Sticky sessions with a hard concurrency of one per IP.

    A rotating gateway yields `size` sessions. A static proxy yields one session
    with a wider semaphore, because there is only one IP to share.
    """

    def __init__(
        self,
        gateway,
        geo: GeoProfile,
        size: int,
        rate_per_slot: int,
        direct_concurrency: int,
        timeout: float = 15.0,
    ) -> None:
        self.gateway = gateway
        self.geo = geo
        self._timeout = timeout
        if gateway is None:
            self._width = max(1, direct_concurrency)
            self._sessions = [Session(None, "direct", geo, rate_per_slot * self._width, timeout)]
        elif gateway.sticky:
            self._width = 1
            self._sessions = [
                Session(gateway, new_sid(), geo, rate_per_slot, timeout) for _ in range(size)
            ]
        else:
            self._width = max(1, min(direct_concurrency, size))
            self._sessions = [Session(gateway, "static", geo, rate_per_slot * self._width, timeout)]
        self._sems = [asyncio.Semaphore(self._width) for _ in self._sessions]
        self._load = [0] * len(self._sessions)
        self._open = False

    @property
    def concurrency(self) -> int:
        return len(self._sessions) * self._width

    @property
    def sticky(self) -> bool:
        return bool(self.gateway and self.gateway.sticky)

    async def open(self) -> None:
        if self._open:
            return
        await asyncio.gather(*(s.open() for s in self._sessions), return_exceptions=True)
        self._open = True

    async def close(self) -> None:
        self._open = False
        await asyncio.gather(*(s.close() for s in self._sessions), return_exceptions=True)

    async def acquire(self) -> tuple[int, Session]:
        """Block until some session has a free slot. Prefers the least loaded."""
        order = list(range(len(self._sessions)))
        random.shuffle(order)
        for index in order:
            if not self._sems[index].locked():
                await self._sems[index].acquire()
                self._load[index] += 1
                return index, self._sessions[index]
        index = min(order, key=lambda i: self._load[i])
        await self._sems[index].acquire()
        self._load[index] += 1
        return index, self._sessions[index]

    def release(self, index: int) -> None:
        self._load[index] = max(0, self._load[index] - 1)
        try:
            self._sems[index].release()
        except ValueError:
            pass


def build_proxy_url(gateway, sid: str, geo: GeoProfile) -> str:
    return gateway.url(sid, geo)


def quote_cred(value: str) -> str:
    return quote(value, safe="")