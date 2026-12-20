"""Sticky session pool. One semaphore per egress IP, never shared."""

from __future__ import annotations

import asyncio
import random
import secrets
import time
from urllib.parse import quote

from peradox.engine.geo import GeoProfile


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
    """One sticky egress identity. Holds its own proxy URL and rate bucket."""

    __slots__ = ("sid", "proxy_url", "bucket", "_gateway")

    def __init__(self, gateway, sid: str, geo: GeoProfile, rate_per_slot: int) -> None:
        self._gateway = gateway
        self.sid = sid
        self.proxy_url = gateway.url(sid, geo) if gateway else None
        self.bucket = Bucket(rate_per_slot)

    def rotate(self) -> None:
        """New session ID after a throttle, so the retry leaves from a new IP."""
        if self._gateway is None:
            return
        self.sid = new_sid()
        self.proxy_url = self._gateway.url(self.sid, self._geo_hint())

    def _geo_hint(self) -> GeoProfile:
        return self._gateway.geo  # type: ignore[union-attr]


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
    ) -> None:
        self.gateway = gateway
        self.geo = geo
        if gateway is None:
            self._width = max(1, direct_concurrency)
            self._sessions = [Session(None, "direct", geo, rate_per_slot * self._width)]
        elif gateway.sticky:
            self._width = 1
            self._sessions = [Session(gateway, new_sid(), geo, rate_per_slot) for _ in range(size)]
        else:
            # Static IP: one identity, but allow a few sockets through it.
            self._width = max(1, min(direct_concurrency, size))
            self._sessions = [Session(gateway, "static", geo, rate_per_slot * self._width)]
        self._sems = [asyncio.Semaphore(self._width) for _ in self._sessions]

    @property
    def concurrency(self) -> int:
        return len(self._sessions) * self._width

    @property
    def sticky(self) -> bool:
        return bool(self.gateway and self.gateway.sticky)

    async def acquire(self) -> tuple[int, Session]:
        """Block until some session has a free slot."""
        order = list(range(len(self._sessions)))
        random.shuffle(order)
        # Fast path: take anything that is free right now.
        for index in order:
            if self._sems[index].locked() is False:
                await self._sems[index].acquire()
                return index, self._sessions[index]
        index = order[0]
        await self._sems[index].acquire()
        return index, self._sessions[index]

    def release(self, index: int) -> None:
        try:
            self._sems[index].release()
        except ValueError:
            pass


def build_proxy_url(gateway, sid: str, geo: GeoProfile) -> str:
    return gateway.url(sid, geo)


def quote_cred(value: str) -> str:
    return quote(value, safe="")