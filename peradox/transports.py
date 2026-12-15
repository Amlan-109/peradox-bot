"""Per-transport recovery URLs and selector sets."""
from __future__ import annotations

_SEL_MBASIC = "input[name='identify_search_text_input'], input[name='email'], input#identify_email"
_SEL_LITE = "input[name='email'], input[name='identify_search_text_input']"
_SEL_OFFICIAL = "input#identify_search_text_input, input[name='email']"

TRANSPORTS: dict[str, tuple[str, str]] = {
    "mbasic": ("https://mbasic.facebook.com/recover/initiate", _SEL_MBASIC),
    "lite": ("https://lite.facebook.com/recover/initiate", _SEL_LITE),
    "official": ("https://www.facebook.com/recover/initiate", _SEL_OFFICIAL),
}
TRANSPORT_ORDER = ("lite", "mbasic", "official")
DEFAULT_TRANSPORT = "mbasic"