"""Mobile recovery endpoints for the two-request OTP chain."""

from __future__ import annotations

MOBILE_HOST = "https://m.facebook.com"
MBASIC_HOST = "https://mbasic.facebook.com"

# Mode -> host. www and lite are dropped; they bounce or need extra steps.
TRANSPORTS: dict[str, str] = {"m": MOBILE_HOST, "mbasic": MBASIC_HOST}
TRANSPORT_ORDER = ("m", "mbasic")
DEFAULT_TRANSPORT = "m"

IDENTIFY_PATH = "/login/identify?ctx=recover&locale={locale}"
INITIATE_PATH = "/ajax/recover/initiate/?ars={ars}&rm={rm}"
RM_ORDER = ("sms", "whatsapp", "email")