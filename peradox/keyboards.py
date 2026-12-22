"""Telegram ReplyKeyboardMarkup and InlineKeyboardMarkup builders for Peradox."""

from __future__ import annotations

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)
from peradox.config import PLANS
try:
    from peradox.engine.geo import flag
except ImportError:  # geo.py out of date — keep the bot importable

    def flag(region: str | None) -> str:
        region = (region or "").upper()
        if len(region) != 2 or not region.isalpha():
            return "🏳"
        return "".join(chr(0x1F1E6 + ord(ch) - ord("A")) for ch in region)
from peradox.locales import LOCALE_LABELS, clamp_page, page_count, page_slice


# Button styles (Bot API 9.4). primary = blue, success = green, danger = red.
# Omit the style to fall back to the client default (grey).
STYLE_PRIMARY = "primary"
STYLE_SUCCESS = "success"
STYLE_DANGER = "danger"


# Button label constants so handlers match cleanly
BTN_RECOVERY = "⚡ Recovery"
BTN_AUTOCREATE = "🆕 Auto Create"
BTN_ACCOUNT = "🔑 My Account"
BTN_LANGUAGE = "🌐 English / বাংলা"
BTN_MAIN_MENU = "🏠 Menu / মেনু"
BTN_HELP = "📖 Guide & Help"

# Menu-only labels (kept so typed text still routes)
BTN_SINGLE_SMS = "🚀 Single SMS"
BTN_BULK_SMS = "📨 Bulk SMS"
BTN_OTP = "🔐 2FA / OTP Verify"
BTN_CONTACTS = "👥 Opt-In Contacts"
BTN_PROXY = "🛰 Proxy"
BTN_SWITCH_MODE = "🔀 Switch Mode"
BTN_STATS = "📊 My Stats"
BTN_HISTORY = "📜 History"
BTN_FILES = "📁 Delivery Reports"
BTN_PROVIDER = "📡 Channel / Provider"
BTN_TIMEZONE = "🕒 Timezone"
BTN_BACK = "⬅️ Back"

# Help-screen targets
CHANNEL_URL = "https://t.me/paradoxbot01"
ADMIN_HANDLES: tuple[tuple[str, str], ...] = (
    ("Amlan", "amlan110"),
    ("Soaib Islam", "SOAIBISLAM07"),
)


def build_main_reply_keyboard() -> ReplyKeyboardMarkup:
    """Persistent reply keyboard. Auto Create is the one highlighted action."""
    rows = [
        [KeyboardButton(BTN_RECOVERY)],
        [KeyboardButton(BTN_AUTOCREATE, style=STYLE_SUCCESS)],
        [KeyboardButton(BTN_ACCOUNT), KeyboardButton(BTN_LANGUAGE)],
        [KeyboardButton(BTN_MAIN_MENU), KeyboardButton(BTN_HELP)],
    ]
    return ReplyKeyboardMarkup(rows, resize_keyboard=True, is_persistent=True)


def build_recovery_keyboard(mode_label: str = "FB Official") -> InlineKeyboardMarkup:
    """Recovery hub: routing controls first, the two senders below."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🛰 Proxy", callback_data="nav:proxy"),
                InlineKeyboardButton("🗣 Recovery Language", callback_data="nav:lang"),
            ],
            [
                InlineKeyboardButton(
                    f"🔀 Mode · {mode_label}",
                    callback_data="nav:switch",
                    style=STYLE_PRIMARY,
                ),
            ],
            [
                InlineKeyboardButton("🚀 Single SMS", callback_data="nav:single_sms", style=STYLE_SUCCESS),
                InlineKeyboardButton("📨 Bulk SMS", callback_data="nav:bulk_sms", style=STYLE_SUCCESS),
            ],
            [
                InlineKeyboardButton("⬅️ Back", callback_data="nav:back"),
                InlineKeyboardButton("🏠 Menu", callback_data="nav:menu"),
            ],
        ]
    )


def build_menu_keyboard() -> InlineKeyboardMarkup:
    """Everything that is not a primary service."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🔑 My Account", callback_data="nav:account"),
                InlineKeyboardButton("📊 My Stats", callback_data="nav:stats"),
            ],
            [
                InlineKeyboardButton("📜 History", callback_data="nav:history"),
                InlineKeyboardButton("📁 Delivery Reports", callback_data="nav:files"),
            ],
            [
                InlineKeyboardButton("🔐 2FA / OTP", callback_data="nav:otp_menu"),
                InlineKeyboardButton("👥 Opt-In Contacts", callback_data="nav:contacts"),
            ],
            [
                InlineKeyboardButton("📡 Channel / Provider", callback_data="nav:provider"),
                InlineKeyboardButton("🕒 Timezone", callback_data="nav:timezone"),
            ],
            [
                InlineKeyboardButton("🌐 English / বাংলা", callback_data="nav:lang_ui"),
                InlineKeyboardButton("📖 Guide & Help", callback_data="nav:help"),
            ],
            [InlineKeyboardButton("⬅️ Back", callback_data="nav:back")],
        ]
    )


def build_hub_inline_keyboard(mode_label: str = "FB Official") -> InlineKeyboardMarkup:
    """Legacy alias — the hub card is the menu card."""
    return build_menu_keyboard()


def build_help_keyboard() -> InlineKeyboardMarkup:
    """Guide screen footer: official channel and admin roster."""
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("📣 Official Channel", url=CHANNEL_URL, style=STYLE_PRIMARY)],
            [InlineKeyboardButton("👤 Admins", callback_data="help:admins")],
            [InlineKeyboardButton("🏠 Menu", callback_data="nav:menu")],
        ]
    )


def build_admins_keyboard() -> InlineKeyboardMarkup:
    """Direct-message links to the operators."""
    rows = [
        [InlineKeyboardButton(f"💬 {label} · @{handle}", url=f"https://t.me/{handle}", style=STYLE_PRIMARY)]
        for label, handle in ADMIN_HANDLES
    ]
    rows.append(
        [
            InlineKeyboardButton("⬅️ Back", callback_data="nav:help"),
            InlineKeyboardButton("🏠 Menu", callback_data="nav:menu"),
        ]
    )
    return InlineKeyboardMarkup(rows)


def build_channel_gate_keyboard(channel_url: str) -> InlineKeyboardMarkup:
    """Inline keyboard for the advisory channel offer."""
    rows = []
    if channel_url:
        rows.append(
            [InlineKeyboardButton("📣 Join Official Channel", url=channel_url, style=STYLE_PRIMARY)]
        )
    rows.append([InlineKeyboardButton("✅ I Have Joined", callback_data="gate:verify", style=STYLE_SUCCESS)])
    return InlineKeyboardMarkup(rows)


def build_paywall_keyboard(price_label: str | None = None) -> InlineKeyboardMarkup:
    """Paywall shown when the free trial is spent. One row per tier."""
    rows: list[list[InlineKeyboardButton]] = []
    for index, plan in enumerate(PLANS):
        # The caller-supplied label describes the cheapest tier; keep it there.
        label = price_label if index == 0 and price_label else plan.short_label
        rows.append(
            [
                InlineKeyboardButton(
                    f"💎 {label}",
                    callback_data=f"sub:plan:{plan.code}",
                    style=STYLE_SUCCESS,
                )
            ]
        )
    rows.append([InlineKeyboardButton("🔑 Set Key", callback_data="sub:setkey", style=STYLE_PRIMARY)])
    rows.append(
        [
            InlineKeyboardButton("⬅️ Back", callback_data="nav:back"),
            InlineKeyboardButton("🏠 Home", callback_data="nav:home"),
        ]
    )
    return InlineKeyboardMarkup(rows)


def build_plan_keyboard() -> InlineKeyboardMarkup:
    """Subscription tier picker. Quota is unlimited on every tier."""
    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                f"💎 {plan.short_label}",
                callback_data=f"sub:plan:{plan.code}",
                style=STYLE_SUCCESS,
            )
        ]
        for plan in PLANS
    ]
    rows.append(
        [
            InlineKeyboardButton("🔑 Set Key", callback_data="sub:setkey", style=STYLE_PRIMARY),
            InlineKeyboardButton("⬅️ Back", callback_data="nav:back"),
        ]
    )
    return InlineKeyboardMarkup(rows)


def build_account_keyboard() -> InlineKeyboardMarkup:
    """Inline actions inside My Account."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🔑 Set Key", callback_data="sub:setkey", style=STYLE_PRIMARY),
                InlineKeyboardButton("💎 Buy API Key", callback_data="sub:buy", style=STYLE_SUCCESS),
            ],
            [
                InlineKeyboardButton("📊 Stats", callback_data="nav:stats"),
                InlineKeyboardButton("🏠 Home", callback_data="nav:home"),
            ],
        ]
    )


def build_files_keyboard() -> InlineKeyboardMarkup:
    """Inline actions for CSV report exports."""
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("📥 Delivered Logs", callback_data="files:sent", style=STYLE_SUCCESS)],
            [InlineKeyboardButton("📥 Failed / Blocked", callback_data="files:failed", style=STYLE_SUCCESS)],
            [InlineKeyboardButton("📥 Opt-In Contacts", callback_data="files:contacts", style=STYLE_SUCCESS)],
            [
                InlineKeyboardButton("⬅️ Back", callback_data="nav:back"),
                InlineKeyboardButton("🏠 Main Menu", callback_data="nav:home"),
            ],
        ]
    )


def build_otp_keyboard() -> InlineKeyboardMarkup:
    """Inline actions for 2FA OTP issuance & verification."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("📤 Send OTP Code", callback_data="otp:send", style=STYLE_SUCCESS),
                InlineKeyboardButton("✅ Verify OTP Code", callback_data="otp:verify", style=STYLE_PRIMARY),
            ],
            [
                InlineKeyboardButton("⬅️ Back", callback_data="nav:back"),
                InlineKeyboardButton("🏠 Main Menu", callback_data="nav:home"),
            ],
        ]
    )


def build_contacts_keyboard() -> InlineKeyboardMarkup:
    """Inline actions for managing opt-in recipient consent."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("➕ Add Opt-In", callback_data="contacts:add", style=STYLE_PRIMARY),
                InlineKeyboardButton("🚫 Opt-Out (STOP)", callback_data="contacts:stop", style=STYLE_DANGER),
            ],
            [InlineKeyboardButton("📋 View Opt-In List", callback_data="contacts:list")],
            [
                InlineKeyboardButton("⬅️ Back", callback_data="nav:back"),
                InlineKeyboardButton("🏠 Main Menu", callback_data="nav:home"),
            ],
        ]
    )


def build_provider_channel_keyboard(current_channel: str) -> InlineKeyboardMarkup:
    """Inline selector for authorized delivery channel."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    "💬 SMS",
                    callback_data="pref:channel:sms",
                    style=STYLE_PRIMARY if current_channel == "sms" else None,
                ),
                InlineKeyboardButton(
                    "🟢 WhatsApp",
                    callback_data="pref:channel:whatsapp",
                    style=STYLE_PRIMARY if current_channel == "whatsapp" else None,
                ),
            ],
            [
                InlineKeyboardButton("⬅️ Back", callback_data="nav:back"),
                InlineKeyboardButton("🏠 Main Menu", callback_data="nav:home"),
            ],
        ]
    )


def build_timezone_keyboard(current_tz: str) -> InlineKeyboardMarkup:
    """Inline timezone selector."""
    zones = ["UTC", "Asia/Dhaka", "Asia/Kolkata", "Europe/London", "America/New_York"]
    rows = []
    for z in zones:
        rows.append(
            [
                InlineKeyboardButton(
                    f"🕒 {z}",
                    callback_data=f"pref:tz:{z}",
                    style=STYLE_PRIMARY if current_tz == z else None,
                )
            ]
        )
    rows.append([InlineKeyboardButton("🏠 Main Menu", callback_data="nav:home")])
    return InlineKeyboardMarkup(rows)


def build_proxy_keyboard(
    mode: str, saved: str | None, region: str | None = None
) -> InlineKeyboardMarkup:
    """Proxy settings screen, including the number country for local input."""
    rows: list[list[InlineKeyboardButton]] = []
    if saved:
        rows.append([InlineKeyboardButton(f"💾 Saved: {saved[:32]}", callback_data="proxy:noop")])
    rows.append(
        [
            InlineKeyboardButton(
                f"🌍 Country · {flag(region)} {region}" if region else "🌍 Country · not set",
                callback_data="proxy:country",
                style=STYLE_PRIMARY if region else None,
            )
        ]
    )
    rows += [
        [
            InlineKeyboardButton("✏️ Set / Change Proxy", callback_data="proxy:set", style=STYLE_PRIMARY),
            InlineKeyboardButton("📡 Test Connection", callback_data="proxy:test", style=STYLE_SUCCESS),
        ],
        [
            InlineKeyboardButton(
                "🔌 Direct",
                callback_data="proxy:direct",
                style=STYLE_PRIMARY if mode == "direct" else None,
            ),
            InlineKeyboardButton(
                "🛰 Server Default",
                callback_data="proxy:server",
                style=STYLE_PRIMARY if mode == "server_default" else None,
            ),
        ],
        [
            InlineKeyboardButton("⬅️ Back", callback_data="nav:back"),
            InlineKeyboardButton("🏠 Home", callback_data="nav:home"),
        ],
    ]
    return InlineKeyboardMarkup(rows)


def build_language_keyboard(
    mode: str, locale: str | None, page: int = 0
) -> InlineKeyboardMarkup:
    """Paginated recovery-language picker."""
    page = clamp_page(page)
    entries = page_slice(page)
    total = page_count()

    rows: list[list[InlineKeyboardButton]] = [
        [
            InlineKeyboardButton(
                "🎯 Normal",
                callback_data="lang:normal",
                style=STYLE_PRIMARY if mode == "normal" else None,
            ),
            InlineKeyboardButton(
                "🎲 Random",
                callback_data="lang:random",
                style=STYLE_PRIMARY if mode == "random" else None,
            ),
        ]
    ]
    if mode == "custom" and locale:
        rows.append(
            [
                InlineKeyboardButton(
                    f"✏️ Custom: {LOCALE_LABELS.get(locale, locale)}",
                    callback_data="lang:noop",
                    style=STYLE_PRIMARY,
                )
            ]
        )

    for i in range(0, len(entries), 2):
        rows.append(
            [
                InlineKeyboardButton(
                    ("✅ " if code == locale else "") + f"{flag} {label}",
                    callback_data=f"lang:set:{code}",
                    style=STYLE_PRIMARY if code == locale else None,
                )
                for code, label, flag in entries[i:i + 2]
            ]
        )

    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅️", callback_data=f"lang:page:{page - 1}"))
    nav.append(InlineKeyboardButton(f"{page + 1}/{total}", callback_data="lang:noop"))
    if page < total - 1:
        nav.append(InlineKeyboardButton("➡️", callback_data=f"lang:page:{page + 1}"))
    rows.append(nav)

    rows.append(
        [
            InlineKeyboardButton("⌨️ Enter code", callback_data="lang:custom"),
            InlineKeyboardButton("🏠 Home", callback_data="nav:home"),
        ]
    )
    return InlineKeyboardMarkup(rows)


def build_bulk_running_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("🛑 Cancel", callback_data="bulk:cancel", style=STYLE_DANGER)]]
    )


def build_bulk_done_keyboard(has_failures: bool) -> InlineKeyboardMarkup:
    row = []
    if has_failures:
        row.append(InlineKeyboardButton("⚠️ Failed", callback_data="bulk:failed", style=STYLE_DANGER))
    row.append(InlineKeyboardButton("🚀 New Bulk", callback_data="bulk:new", style=STYLE_SUCCESS))
    return InlineKeyboardMarkup(
        [
            row,
            [
                InlineKeyboardButton("🏠 Menu", callback_data="nav:menu"),
                InlineKeyboardButton("⬅️ Back", callback_data="nav:back"),
            ],
        ]
    )