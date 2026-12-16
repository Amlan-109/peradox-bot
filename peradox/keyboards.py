"""Telegram ReplyKeyboardMarkup and InlineKeyboardMarkup builders for Peradox."""

from __future__ import annotations

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup
from peradox.locales import LOCALE_LABELS, clamp_page, page_count, page_slice


# Button label constants so handlers match cleanly
BTN_RECOVERY = "🛰 Recovery"
BTN_AUTOCREATE = "🧾 Auto Create"
BTN_ACCOUNT = "🔑 My Account"
BTN_LANGUAGE = "🌐 English / বাংলা"
BTN_MAIN_MENU = "☰ Menu / মেনু"
BTN_HELP = "📖 Guide & Help"

# Menu-only labels (kept so typed text still routes)
BTN_SINGLE_SMS = "🚀 Single SMS"
BTN_BULK_SMS = "⚡ Bulk SMS"
BTN_OTP = "🔐 2FA / OTP Verify"
BTN_CONTACTS = "👥 Opt-In Contacts"
BTN_PROXY = "🌐 Proxy"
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
    """Persistent reply keyboard. Primary services on the top row."""
    rows = [
        [BTN_RECOVERY, BTN_AUTOCREATE],
        [BTN_ACCOUNT, BTN_LANGUAGE],
        [BTN_MAIN_MENU, BTN_HELP],
    ]
    return ReplyKeyboardMarkup(rows, resize_keyboard=True, is_persistent=True)


def build_recovery_keyboard(mode_label: str = "FB Official") -> InlineKeyboardMarkup:
    """Recovery hub: routing controls first, the two senders below."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🌐 Proxy", callback_data="nav:proxy"),
                InlineKeyboardButton("🗣 Recovery Language", callback_data="nav:lang"),
            ],
            [
                InlineKeyboardButton(f"🔀 Switch Mode ({mode_label})", callback_data="nav:switch"),
            ],
            [
                InlineKeyboardButton("🚀 Single SMS", callback_data="nav:single_sms"),
                InlineKeyboardButton("⚡ Bulk SMS", callback_data="nav:bulk_sms"),
            ],
            [
                InlineKeyboardButton("⬅️ Back", callback_data="nav:back"),
                InlineKeyboardButton("☰ Menu", callback_data="nav:menu"),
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
            [InlineKeyboardButton("📢 Official Channel", url=CHANNEL_URL)],
            [InlineKeyboardButton("🛡 Admins", callback_data="help:admins")],
            [InlineKeyboardButton("☰ Menu", callback_data="nav:menu")],
        ]
    )


def build_admins_keyboard() -> InlineKeyboardMarkup:
    """Direct-message links to the operators."""
    rows = [
        [InlineKeyboardButton(f"👤 {label} · @{handle}", url=f"https://t.me/{handle}")]
        for label, handle in ADMIN_HANDLES
    ]
    rows.append(
        [
            InlineKeyboardButton("⬅️ Back", callback_data="nav:help"),
            InlineKeyboardButton("☰ Menu", callback_data="nav:menu"),
        ]
    )
    return InlineKeyboardMarkup(rows)


def build_channel_gate_keyboard(channel_url: str) -> InlineKeyboardMarkup:
    """Inline keyboard for forced channel membership gate."""
    rows = []
    if channel_url:
        rows.append([InlineKeyboardButton("📢 Join Official Channel", url=channel_url)])
    rows.append([InlineKeyboardButton("✅ I Have Joined", callback_data="gate:verify")])
    return InlineKeyboardMarkup(rows)


def build_paywall_keyboard(price_label: str) -> InlineKeyboardMarkup:
    """Inline keyboard shown when free trial limit is reached."""
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(f"💳 Buy API Key ({price_label})", callback_data="sub:buy")],
            [InlineKeyboardButton("➕ Set Key", callback_data="sub:setkey")],
            [
                InlineKeyboardButton("⬅️ Back", callback_data="nav:back"),
                InlineKeyboardButton("🏠 Home", callback_data="nav:home"),
            ],
        ]
    )


def build_account_keyboard() -> InlineKeyboardMarkup:
    """Inline actions inside My Account."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("➕ Set Key", callback_data="sub:setkey"),
                InlineKeyboardButton("💳 Buy API Key", callback_data="sub:buy"),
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
            [InlineKeyboardButton("📥 Delivered Logs", callback_data="files:sent")],
            [InlineKeyboardButton("📥 Failed / Blocked", callback_data="files:failed")],
            [InlineKeyboardButton("📥 Opt-In Contacts", callback_data="files:contacts")],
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
                InlineKeyboardButton("📤 Send OTP Code", callback_data="otp:send"),
                InlineKeyboardButton("✅ Verify OTP Code", callback_data="otp:verify"),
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
                InlineKeyboardButton("➕ Add Opt-In", callback_data="contacts:add"),
                InlineKeyboardButton("🚫 Opt-Out (STOP)", callback_data="contacts:stop"),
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
    sms_mark = "✅ " if current_channel == "sms" else ""
    wa_mark = "✅ " if current_channel == "whatsapp" else ""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(f"{sms_mark}📱 SMS", callback_data="pref:channel:sms"),
                InlineKeyboardButton(f"{wa_mark}💬 WhatsApp", callback_data="pref:channel:whatsapp"),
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
        mark = "✅ " if current_tz == z else ""
        rows.append([InlineKeyboardButton(f"{mark}{z}", callback_data=f"pref:tz:{z}")])
    rows.append([InlineKeyboardButton("🏠 Main Menu", callback_data="nav:home")])
    return InlineKeyboardMarkup(rows)


def build_proxy_keyboard(mode: str, saved: str | None) -> InlineKeyboardMarkup:
    """Proxy settings screen."""
    rows: list[list[InlineKeyboardButton]] = []
    if saved:
        rows.append([InlineKeyboardButton(f"Saved: {saved[:34]}", callback_data="proxy:noop")])
    rows += [
        [
            InlineKeyboardButton("Set / Change Proxy", callback_data="proxy:set"),
            InlineKeyboardButton("Test Connection", callback_data="proxy:test"),
        ],
        [
            InlineKeyboardButton(("• " if mode == "direct" else "") + "Direct",
                                 callback_data="proxy:direct"),
            InlineKeyboardButton(("• " if mode == "server_default" else "") + "Server Default",
                                 callback_data="proxy:server"),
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
            InlineKeyboardButton(("• " if mode == "normal" else "") + "Normal", callback_data="lang:normal"),
            InlineKeyboardButton(("• " if mode == "random" else "") + "Random", callback_data="lang:random"),
        ]
    ]
    if mode == "custom" and locale:
        rows.append([
            InlineKeyboardButton(
                f"Custom: {LOCALE_LABELS.get(locale, locale)}", callback_data="lang:noop"
            )
        ])

    for i in range(0, len(entries), 2):
        rows.append([
            InlineKeyboardButton(
                ("✅ " if code == locale else "") + f"{flag} {label}",
                callback_data=f"lang:set:{code}",
            )
            for code, label, flag in entries[i:i + 2]
        ])

    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅️", callback_data=f"lang:page:{page - 1}"))
    nav.append(InlineKeyboardButton(f"{page + 1}/{total}", callback_data="lang:noop"))
    if page < total - 1:
        nav.append(InlineKeyboardButton("➡️", callback_data=f"lang:page:{page + 1}"))
    rows.append(nav)

    rows.append([
        InlineKeyboardButton("⌨️ Enter code", callback_data="lang:custom"),
        InlineKeyboardButton("🏠 Home", callback_data="nav:home"),
    ])
    return InlineKeyboardMarkup(rows)


def build_bulk_running_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[InlineKeyboardButton("Cancel", callback_data="bulk:cancel")]])


def build_bulk_done_keyboard(has_failures: bool) -> InlineKeyboardMarkup:
    row = []
    if has_failures:
        row.append(InlineKeyboardButton("Failed", callback_data="bulk:failed"))
    row.append(InlineKeyboardButton("New Bulk", callback_data="bulk:new"))
    return InlineKeyboardMarkup(
        [row, [InlineKeyboardButton("☰ Menu", callback_data="nav:menu"),
               InlineKeyboardButton("⬅️ Back", callback_data="nav:back")]]
    )