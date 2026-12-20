"""Per-transport recovery URLs and selector sets."""

from __future__ import annotations

_SEL_COMMON = (
    "input[type='text']:visible, input[name='identify_search_text_input']:visible, "
    "input[name='email']:visible, input#identify_email:visible"
)

TRANSPORTS: dict[str, tuple[str, str]] = {
    "mbasic": ("https://mbasic.facebook.com/login/identify/?ctx=recover", _SEL_COMMON),
    "lite": ("https://m.facebook.com/login/identify/?ctx=recover", _SEL_COMMON),
    "official": ("https://www.facebook.com/login/identify/?ctx=recover", _SEL_COMMON),
}
TRANSPORT_ORDER = ("lite", "mbasic", "official")
DEFAULT_TRANSPORT = "mbasic"