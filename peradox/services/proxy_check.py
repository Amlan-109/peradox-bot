"""Strict proxy parsing and live egress probe."""
from __future__ import annotations
import re
import httpx

_PROXY_RE = re.compile(
    r"^(?P<host>[A-Za-z0-9.\-]+):(?P<port>\d{1,5})(?::(?P<user>[^:\s]+):(?P<pw>[^:\s]+))?$"
)


class ProxyFormatError(ValueError):
    pass


def parse_proxy(raw: str | None) -> dict | None:
    if not raw:
        return None
    m = _PROXY_RE.match(raw.strip())
    if not m:
        raise ProxyFormatError("Send proxy in format: host:port:username:password or host:port")
    port = int(m["port"])
    if not 1 <= port <= 65535:
        raise ProxyFormatError("Port must be between 1 and 65535.")
    cfg = {"server": f"http://{m['host']}:{port}"}
    if m["user"]:
        cfg["username"], cfg["password"] = m["user"], m["pw"]
    return cfg


async def probe_egress_ip(raw: str) -> str | None:
    try:
        async with httpx.AsyncClient(proxy=f"http://{raw}", timeout=15.0) as c:
            r = await c.get("https://api.ipify.org?format=json")
            r.raise_for_status()
            return r.json()["ip"]
    except Exception:
        return None


async def direct_egress_ip() -> str | None:
    try:
        async with httpx.AsyncClient(timeout=10.0) as c:
            r = await c.get("https://api.ipify.org?format=json")
            return r.json()["ip"]
    except Exception:
        return None