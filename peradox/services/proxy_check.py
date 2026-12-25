"""Proxy parsing (static IP or sticky gateway), live egress probes, geo lookup."""

from __future__ import annotations

import asyncio
import logging
import re
import secrets
from dataclasses import dataclass
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)

_FORM = re.compile(
    r"^(?:https?://)?(?:(?P<user>[^:@\s]+):(?P<pw>[^@\s]*)@)?"
    r"(?P<host>[A-Za-z0-9.\-]+):(?P<port>\d{1,5})$"
)
_CRED_FORM = re.compile(r"^(?:https?://)?(?P<host>[A-Za-z0-9.\-]+):(?P<port>\d{1,5}):(?P<user>[^:\s]+):(?P<pw>[^:\s]*)$")

SID_TOKEN = "{sid}"
CC_TOKEN = "{cc}"


class ProxyFormatError(ValueError):
    pass


@dataclass(frozen=True)
class Gateway:
    """A proxy template. Sticky when the username carries a {sid} placeholder."""

    host: str
    port: int
    user: str
    password: str

    @property
    def sticky(self) -> bool:
        return SID_TOKEN in self.user or SID_TOKEN in self.password

    @property
    def country_aware(self) -> bool:
        return CC_TOKEN in self.user or CC_TOKEN in self.password

    def url(self, sid: str = "", geo=None) -> str:
        user, password = self.user, self.password
        if sid:
            user = user.replace(SID_TOKEN, sid)
            password = password.replace(SID_TOKEN, sid)
        if geo is not None:
            user = user.replace(CC_TOKEN, geo.proxy_cc)
            password = password.replace(CC_TOKEN, geo.proxy_cc)
        user = user.replace(SID_TOKEN, "").replace(CC_TOKEN, "")
        cred = f"{quote(user, safe='')}:{quote(password, safe='')}@"
        return f"http://{cred}{self.host}:{self.port}"


def parse_gateway(raw: str | None) -> Gateway | None:
    """Strict parse. Raises ProxyFormatError with a usable message."""
    if not raw:
        return None
    text = raw.strip()
    match = _CRED_FORM.match(text) or _FORM.match(text)
    if not match:
        raise ProxyFormatError(
            "Send proxy as host:port:user:pass, or user:pass@host:port. "
            "Use {sid} in the username for sticky sessions, e.g. "
            "gw.provider.com:8000:acct-country-{cc}-session-{sid}:pass"
        )
    port = int(match["port"])
    if not 1 <= port <= 65535:
        raise ProxyFormatError("Port must be between 1 and 65535.")
    return Gateway(
        host=match["host"],
        port=port,
        user=match["user"] or "",
        password=match["pw"] or "",
    )


# Back-compat: Playwright needs a server/username/password dict.
def parse_proxy(raw: str | None) -> dict | None:
    gateway = parse_gateway(raw)
    if gateway is None:
        return None
    cfg = {"server": f"http://{gateway.host}:{gateway.port}"}
    if gateway.user:
        user = gateway.user.replace(SID_TOKEN, secrets.token_hex(4)).replace(CC_TOKEN, "")
        pw = gateway.password.replace(SID_TOKEN, secrets.token_hex(4)).replace(CC_TOKEN, "")
        # A "-rotate" username changes IP on every request, breaking the
        # whole page load; pin one sticky session for the whole send.
        if "-rotate" in user:
            user = user.replace("-rotate", f"-session-{secrets.token_hex(4)}", 1)
        cfg["username"] = user
        cfg["password"] = pw
    return cfg


def proxy_url(cfg: dict | None) -> str | None:
    """Build the URL httpx needs: http://user:pass@host:port (credentials quoted)."""
    if not cfg:
        return None
    user = cfg.get("username")
    if user:
        cred = f"{quote(user, safe='')}:{quote(cfg.get('password') or '', safe='')}@"
    else:
        cred = ""
    return cfg["server"].replace("http://", f"http://{cred}", 1)


async def _egress_ip(url: str | None) -> str | None:
    try:
        async with httpx.AsyncClient(proxy=url, timeout=20.0) as client:
            response = await client.get("https://api.ipify.org?format=json")
            response.raise_for_status()
            return response.json()["ip"]
    except Exception as exc:  # noqa: BLE001
        logger.warning("proxy probe failed: %s", exc)
        return None


async def lookup_region(ip: str | None) -> str | None:
    """ISO-3166 alpha-2 for an egress IP, best effort. Two providers, direct call."""
    if not ip:
        return None
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"http://ip-api.com/json/{ip}", params={"fields": "status,countryCode"}
            )
            data = response.json()
        code = data.get("countryCode")
        if data.get("status") == "success" and code:
            return str(code).upper()
    except Exception as exc:  # noqa: BLE001
        logger.warning("geo lookup failed on ip-api: %s", exc)

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"https://ipwho.is/{ip}")
            data = response.json()
        code = data.get("country_code")
        if data.get("success") and code:
            return str(code).upper()
    except Exception as exc:  # noqa: BLE001
        logger.warning("geo lookup failed on ipwho: %s", exc)
    return None


async def probe_egress_ip(raw: str) -> str | None:
    """Return the egress IP observed through this proxy, or None on any failure."""
    try:
        gateway = parse_gateway(raw)
    except ProxyFormatError:
        return None
    if gateway is None:
        return None
    return await _egress_ip(gateway.url("probe" if gateway.sticky else "", _NeutralCC))


class _NeutralCC:
    proxy_cc = ""


async def probe_gateway(raw: str) -> dict:
    """Full pre-flight: reachability, stickiness, and 429 tolerance.

    Returns {"ok", "reason", "sticky", "egress", "capacity"}.
    """
    try:
        gateway = parse_gateway(raw)
    except ProxyFormatError as exc:
        return {"ok": False, "reason": str(exc), "sticky": False, "egress": None, "capacity": 0}
    if gateway is None:
        return {"ok": True, "reason": "direct", "sticky": False, "egress": None, "capacity": 8}

    first = await _egress_ip(gateway.url("probe" if gateway.sticky else "", _NeutralCC))
    if first is None:
        return {"ok": False, "reason": "proxy did not answer", "sticky": False, "egress": None, "capacity": 0}

    # Does a second request leave from the same place?
    second = await _egress_ip(gateway.url("probe" if gateway.sticky else "", _NeutralCC))
    sticky = bool(second) and second == first
    if not gateway.sticky and not sticky:
        return {
            "ok": False,
            "reason": "gateway rotates per request and has no {sid} placeholder",
            "sticky": False,
            "egress": first,
            "capacity": 1,
        }

    # How many parallel sockets does one IP survive?
    capacity = 0
    for width in (16, 8, 4, 2, 1):
        codes = await _burst(gateway, width)
        if codes.count(200) >= width - 1:
            capacity = width
            break
    return {
        "ok": capacity > 0,
        "reason": "ok" if capacity else "throttled on every parallel probe",
        "sticky": sticky,
        "egress": first,
        "capacity": capacity,
    }


async def _burst(gateway: Gateway, width: int) -> list[int]:
    url = gateway.url("burst" if gateway.sticky else "", _NeutralCC)

    async def one() -> int:
        try:
            async with httpx.AsyncClient(proxy=url, timeout=20.0) as client:
                response = await client.get(
                    "https://m.facebook.com/login/identify/?ctx=recover",
                    follow_redirects=False,
                )
                return response.status_code
        except Exception:  # noqa: BLE001
            return 0

    return list(await asyncio.gather(*[one() for _ in range(width)]))


async def direct_egress_ip() -> str | None:
    return await _egress_ip(None)