"""Per-transport recovery URLs and selector sets."""
from __future__ import annotations

_SEL_MBASIC = "input[type='text'], input:not([type='hidden'])"
_SEL_LITE = "input[type='text'], input:not([type='hidden'])"
_SEL_OFFICIAL = "input[type='text']:visible, input:not([type='hidden']):visible"

TRANSPORTS: dict[str, tuple[str, str]] = {
    "mbasic": ("https://mbasic.facebook.com/login/identify/?ctx=recover", _SEL_MBASIC),
    "lite": ("https://lite.facebook.com/login/identify/?ctx=recover", _SEL_LITE),
    "official": ("https://www.facebook.com/login/identify/?ctx=recover", _SEL_OFFICIAL),
}
TRANSPORT_ORDER = ("lite", "mbasic", "official")
DEFAULT_TRANSPORT = "official"