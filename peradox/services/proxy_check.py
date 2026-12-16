"""Strict proxy parsing and live egress probe."""
from __future__ import annotations
import logging
import re
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)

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


async def probe_egress_ip(raw: str) -> str | None:
    """Return the egress IP observed through this proxy, or None on any failure."""
    try:
        cfg = parse_proxy(raw)
    except ProxyFormatError:
        return None
    if cfg is None:
        return None
    try:
        async with httpx.AsyncClient(proxy=proxy_url(cfg), timeout=20.0) as c:
            r = await c.get("https://api.ipify.org?format=json")
            r.raise_for_status()
            return r.json()["ip"]
    except Exception as exc:  # noqa: BLE001
        logger.warning("proxy probe failed for %s: %s", raw, exc)
        return None


async def direct_egress_ip() -> str | None:
    try:
        async with httpx.AsyncClient(timeout=10.0) as c:
            r = await c.get("https://api.ipify.org?format=json")
            return r.json()["ip"]
    except Exception:  # noqa: BLE001
        return None