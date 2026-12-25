"""Session pool. One identity per number, or a fixed pool, both capped.

`per_number` mode builds a fresh IP and cookie jar for every number and burns
it after use. `fixed` mode recycles `POOL_SIZE` identities instead. Either way
only `MAX_INFLIGHT` sessions are ever live, because gateways cap sockets.
"""

from __future__ import annotations

import asyncio
import random
import secrets
import time
from urllib.parse import quote

import httpx

from peradox.engine.geo import GeoProfile

# Light warm page: sets `datr` for a few KB instead of ~40KB of full HTML.
WARM_URL = "https://mbasic.facebook.com/login/identify/?ctx=recover"

_UA = (
    "Mozilla/5.0 (Linux; Android 14; SM-A536B) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"
)


class Bucket:
    """Per-session token bucket, requests per minute."""

    def __init__(self, rate_per_min: int, burst: int = 3) -> None:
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
    """One egress identity: its own IP, cookie jar, and rate bucket.

    Always used by one number at a time, so jars never interleave.
    """

    __slots__ = ("sid", "proxy_url", "bucket", "geo", "_gateway", "_timeout", "client")

    def __init__(
        self, gateway, sid: str, geo: GeoProfile, rate_per_slot: int, timeout: float
    ) -> None:
        self._gateway = gateway
        self.geo = geo
        self._timeout = timeout
        self.sid = sid
        self.proxy_url = gateway.url(sid, geo) if gateway else None
        self.bucket = Bucket(rate_per_slot * 3, burst=3)
        self.client: httpx.AsyncClient | None = None

    async def open(self, warm: bool = True) -> None:
        await self._make_client()
        if warm:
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
        if self._gateway is not None:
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
    """Bounded session factory.

    per_number: a new identity per acquire(), closed on release().
    fixed: `size` recycled identities, each one request at a time.
    """

    def __init__(
        self,
        gateway,
        geo: GeoProfile,
        size: int,
        rate_per_slot: int,
        direct_concurrency: int,
        timeout: float = 15.0,
        mode: str = "per_number",
        max_inflight: int = 40,
        warm: bool = True,
    ) -> None:
        self.gateway = gateway
        self.geo = geo
        self._timeout = timeout
        self._rate = rate_per_slot
        self._warm = warm
        self._mode = mode if gateway is not None else "fixed"
        self._inflight = asyncio.Semaphore(max(1, max_inflight))
        self._lock = asyncio.Lock()
        self._live: dict[int, Session] = {}
        self._next = 0
        self._open = False
        self._fixed: list[Session] = []
        self._sems: list[asyncio.Semaphore] = []

        if self._mode == "fixed":
            count = (
                max(1, min(direct_concurrency, size))
                if gateway is not None
                else max(1, direct_concurrency)
            )
            sid = "static" if gateway is not None else "direct"
            self._fixed = [
                Session(gateway, sid, geo, rate_per_slot, timeout) for _ in range(count)
            ]
            self._sems = [asyncio.Semaphore(1) for _ in self._fixed]

        # Worker count. Per-number mode is capped by MAX_INFLIGHT, not by
        # the number list, so this is fixed for the life of the batch.
        self.width = (
            len(self._fixed) if self._mode == "fixed" else max(1, max_inflight)
        )

    @property
    def concurrency(self) -> int:
        return self.width

    @property
    def sticky(self) -> bool:
        return bool(self.gateway and self.gateway.sticky)

    @property
    def mode(self) -> str:
        return self._mode

    async def open(self) -> None:
        if self._open:
            return
        self._open = True
        if self._mode == "fixed":
            await asyncio.gather(
                *(s.open(self._warm) for s in self._fixed), return_exceptions=True
            )

    async def close(self) -> None:
        self._open = False
        sessions = list(self._fixed) + list(self._live.values())
        self._live.clear()
        await asyncio.gather(*(s.close() for s in sessions), return_exceptions=True)

    async def acquire(self) -> tuple[int, Session]:
        await self._inflight.acquire()

        if self._mode == "fixed":
            order = list(range(len(self._fixed)))
            random.shuffle(order)
            for index in order:
                if not self._sems[index].locked():
                    await self._sems[index].acquire()
                    return index, self._fixed[index]
            index = order[0]
            await self._sems[index].acquire()
            return index, self._fixed[index]

        async with self._lock:
            index = self._next
            self._next += 1
        session = Session(self.gateway, new_sid(), self.geo, self._rate, self._timeout)
        self._live[index] = session
        try:
            await session.open(self._warm)
        except Exception:  # noqa: BLE001
            self._live.pop(index, None)
            self._inflight.release()
            raise
        return index, session

    async def release(self, index: int) -> None:
        if self._mode == "fixed":
            try:
                self._sems[index].release()
            except ValueError:
                pass
            self._inflight.release()
            return

        session = self._live.pop(index, None)
        if session is not None:
            await session.close()
        self._inflight.release()


def build_proxy_url(gateway, sid: str, geo: GeoProfile) -> str:
    return gateway.url(sid, geo)


def quote_cred(value: str) -> str:
    return quote(value, safe="")