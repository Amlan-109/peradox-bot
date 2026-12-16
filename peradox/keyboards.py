"""Telegram ReplyKeyboardMarkup and InlineKeyboardMarkup builders for Peradox."""

from __future__ import annotations

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup
from peradox.locales import LOCALE_LABELS, clamp_page, page_count, page_slice


# Colour roles. Emoji only — the Bot API exposes no style field on any button.
# Blue = opens another screen. Green = performs the action now.
# Red = destructive. Purple = current selection. Black = back / menu.
C_NAV = "🟦"
C_ACT = "🟩"
C_DEST = "🟥"
C_STATE = "🟪"
C_IDLE = "⬛"


# Button label constants so handlers match cleanly
BTN_RECOVERY = f"{C_NAV} Recovery"
BTN_AUTOCREATE = f"{C_NAV} Auto Create"
BTN_ACCOUNT = f"{C_NAV} My Account"
BTN_LANGUAGE = f"{C_ACT} English / বাংলা"
BTN_MAIN_MENU = f"{C_NAV} Menu / মেনু"
BTN_HELP = f"{C_NAV} Guide & Help"

# Menu-only labels (kept so typed text still routes)
BTN_SINGLE_SMS = f"{C_ACT} Single SMS"
BTN_BULK_SMS = f"{C_ACT} Bulk SMS"
BTN_OTP = f"{C_NAV} 2FA / OTP Verify"
BTN_CONTACTS = f"{C_NAV} Opt-In Contacts"
BTN_PROXY = f"{C_NAV} Proxy"
BTN_SWITCH_MODE = f"{C_ACT} Switch Mode"
BTN_STATS = f"{C_NAV} My Stats"
BTN_HISTORY = f"{C_NAV} History"
BTN_FILES = f"{C_NAV} Delivery Reports"
BTN_PROVIDER = f"{C_NAV} Channel / Provider"
BTN_TIMEZONE = f"{C_NAV} Timezone"
BTN_BACK = f"{C_IDLE} Back"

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
                InlineKeyboardButton(f"{C_NAV} Proxy", callback_data="nav:proxy"),
                InlineKeyboardButton(f"{C_NAV} Recovery Language", callback_data="nav:lang"),
            ],
            [
                InlineKeyboardButton(
                    f"{C_STATE} Mode · {mode_label}", callback_data="nav:switch"
                ),
            ],
            [
                InlineKeyboardButton(f"{C_ACT} Single SMS", callback_data="nav:single_sms"),
                InlineKeyboardButton(f"{C_ACT} Bulk SMS", callback_data="nav:bulk_sms"),
            ],
            [
                InlineKeyboardButton(f"{C_IDLE} Back", callback_data="nav:back"),
                InlineKeyboardButton(f"{C_IDLE} Menu", callback_data="nav:menu"),
            ],
        ]
    )


def build_menu_keyboard() -> InlineKeyboardMarkup:
    """Everything that is not a primary service."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(f"{C_NAV} My Account", callback_data="nav:account"),
                InlineKeyboardButton(f"{C_NAV} My Stats", callback_data="nav:stats"),
            ],
            [
                InlineKeyboardButton(f"{C_NAV} History", callback_data="nav:history"),
                InlineKeyboardButton(f"{C_NAV} Delivery Reports", callback_data="nav:files"),
            ],
            [
                InlineKeyboardButton(f"{C_NAV} 2FA / OTP", callback_data="nav:otp_menu"),
                InlineKeyboardButton(f"{C_NAV} Opt-In Contacts", callback_data="nav:contacts"),
            ],
            [
                InlineKeyboardButton(f"{C_NAV} Channel / Provider", callback_data="nav:provider"),
                InlineKeyboardButton(f"{C_NAV} Timezone", callback_data="nav:timezone"),
            ],
            [
                InlineKeyboardButton(f"{C_ACT} English / বাংলা", callback_data="nav:lang_ui"),
                InlineKeyboardButton(f"{C_NAV} Guide & Help", callback_data="nav:help"),
            ],
            [InlineKeyboardButton(f"{C_IDLE} Back", callback_data="nav:back")],
        ]
    )


def build_hub_inline_keyboard(mode_label: str = "FB Official") -> InlineKeyboardMarkup:
    """Legacy alias — the hub card is the menu card."""
    return build_menu_keyboard()


def build_help_keyboard() -> InlineKeyboardMarkup:
    """Guide screen footer: official channel and admin roster."""
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(f"{C_ACT} Official Channel", url=CHANNEL_URL)],
            [InlineKeyboardButton(f"{C_NAV} Admins", callback_data="help:admins")],
            [InlineKeyboardButton(f"{C_IDLE} Menu", callback_data="nav:menu")],
        ]
    )


def build_admins_keyboard() -> InlineKeyboardMarkup:
    """Direct-message links to the operators."""
    rows = [
        [InlineKeyboardButton(f"{C_ACT} {label} · @{handle}", url=f"https://t.me/{handle}")]
        for label, handle in ADMIN_HANDLES
    ]
    rows.append(
        [
            InlineKeyboardButton(f"{C_IDLE} Back", callback_data="nav:help"),
            InlineKeyboardButton(f"{C_IDLE} Menu", callback_data="nav:menu"),
        ]
    )
    return InlineKeyboardMarkup(rows)


def build_channel_gate_keyboard(channel_url: str) -> InlineKeyboardMarkup:
    """Inline keyboard for forced channel membership gate."""
    rows = []
    if channel_url:
        rows.append(
            [InlineKeyboardButton(f"{C_ACT} Join Official Channel", url=channel_url)]
        )
    rows.append([InlineKeyboardButton(f"{C_ACT} I Have Joined", callback_data="gate:verify")])
    return InlineKeyboardMarkup(rows)


def build_paywall_keyboard(price_label: str) -> InlineKeyboardMarkup:
    """Inline keyboard shown when free trial limit is reached."""
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(f"{C_ACT} Buy API Key ({price_label})", callback_data="sub:buy")],
            [InlineKeyboardButton(f"{C_NAV} Set Key", callback_data="sub:setkey")],
            [
                InlineKeyboardButton(f"{C_IDLE} Back", callback_data="nav:back"),
                InlineKeyboardButton(f"{C_IDLE} Home", callback_data="nav:home"),
            ],
        ]
    )


def build_account_keyboard() -> InlineKeyboardMarkup:
    """Inline actions inside My Account."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(f"{C_NAV} Set Key", callback_data="sub:setkey"),
                InlineKeyboardButton(f"{C_NAV} Buy API Key", callback_data="sub:buy"),
            ],
            [
                InlineKeyboardButton(f"{C_NAV} Stats", callback_data="nav:stats"),
                InlineKeyboardButton(f"{C_IDLE} Home", callback_data="nav:home"),
            ],
        ]
    )


def build_files_keyboard() -> InlineKeyboardMarkup:
    """Inline actions for CSV report exports."""
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(f"{C_ACT} Delivered Logs", callback_data="files:sent")],
            [InlineKeyboardButton(f"{C_ACT} Failed / Blocked", callback_data="files:failed")],
            [InlineKeyboardButton(f"{C_ACT} Opt-In Contacts", callback_data="files:contacts")],
            [
                InlineKeyboardButton(f"{C_IDLE} Back", callback_data="nav:back"),
                InlineKeyboardButton(f"{C_IDLE} Main Menu", callback_data="nav:home"),
            ],
        ]
    )


def build_otp_keyboard() -> InlineKeyboardMarkup:
    """Inline actions for 2FA OTP issuance & verification."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(f"{C_ACT} Send OTP Code", callback_data="otp:send"),
                InlineKeyboardButton(f"{C_ACT} Verify OTP Code", callback_data="otp:verify"),
            ],
            [
                InlineKeyboardButton(f"{C_IDLE} Back", callback_data="nav:back"),
                InlineKeyboardButton(f"{C_IDLE} Main Menu", callback_data="nav:home"),
            ],
        ]
    )


def build_contacts_keyboard() -> InlineKeyboardMarkup:
    """Inline actions for managing opt-in recipient consent."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(f"{C_NAV} Add Opt-In", callback_data="contacts:add"),
                InlineKeyboardButton(f"{C_DEST} Opt-Out (STOP)", callback_data="contacts:stop"),
            ],
            [InlineKeyboardButton(f"{C_ACT} View Opt-In List", callback_data="contacts:list")],
            [
                InlineKeyboardButton(f"{C_IDLE} Back", callback_data="nav:back"),
                InlineKeyboardButton(f"{C_IDLE} Main Menu", callback_data="nav:home"),
            ],
        ]
    )


def build_provider_channel_keyboard(current_channel: str) -> InlineKeyboardMarkup:
    """Inline selector for authorized delivery channel."""
    sms_mark = C_STATE if current_channel == "sms" else C_ACT
    wa_mark = C_STATE if current_channel == "whatsapp" else C_ACT
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(f"{sms_mark} SMS", callback_data="pref:channel:sms"),
                InlineKeyboardButton(f"{wa_mark} WhatsApp", callback_data="pref:channel:whatsapp"),
            ],
            [
                InlineKeyboardButton(f"{C_IDLE} Back", callback_data="nav:back"),
                InlineKeyboardButton(f"{C_IDLE} Main Menu", callback_data="nav:home"),
            ],
        ]
    )


def build_timezone_keyboard(current_tz: str) -> InlineKeyboardMarkup:
    """Inline timezone selector."""
    zones = ["UTC", "Asia/Dhaka", "Asia/Kolkata", "Europe/London", "America/New_York"]
    rows = []
    for z in zones:
        mark = C_STATE if current_tz == z else C_ACT
        rows.append([InlineKeyboardButton(f"{mark} {z}", callback_data=f"pref:tz:{z}")])
    rows.append([InlineKeyboardButton(f"{C_IDLE} Main Menu", callback_data="nav:home")])
    return InlineKeyboardMarkup(rows)


def build_proxy_keyboard(mode: str, saved: str | None) -> InlineKeyboardMarkup:
    """Proxy settings screen."""
    rows: list[list[InlineKeyboardButton]] = []
    if saved:
        rows.append(
            [InlineKeyboardButton(f"{C_STATE} Saved: {saved[:32]}", callback_data="proxy:noop")]
        )
    rows += [
        [
            InlineKeyboardButton(f"{C_NAV} Set / Change Proxy", callback_data="proxy:set"),
            InlineKeyboardButton(f"{C_ACT} Test Connection", callback_data="proxy:test"),
        ],
        [
            InlineKeyboardButton(
                f"{C_STATE if mode == 'direct' else C_ACT} Direct",
                callback_data="proxy:direct",
            ),
            InlineKeyboardButton(
                f"{C_STATE if mode == 'server_default' else C_ACT} Server Default",
                callback_data="proxy:server",
            ),
        ],
        [
            InlineKeyboardButton(f"{C_IDLE} Back", callback_data="nav:back"),
            InlineKeyboardButton(f"{C_IDLE} Home", callback_data="nav:home"),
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
                f"{C_STATE if mode == 'normal' else C_ACT} Normal", callback_data="lang:normal"
            ),
            InlineKeyboardButton(
                f"{C_STATE if mode == 'random' else C_ACT} Random", callback_data="lang:random"
            ),
        ]
    ]
    if mode == "custom" and locale:
        rows.append([
            InlineKeyboardButton(
                f"{C_STATE} Custom: {LOCALE_LABELS.get(locale, locale)}",
                callback_data="lang:noop",
            )
        ])

    # Locale grid stays glyph-free so the wall of buttons does not turn green.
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
        InlineKeyboardButton(f"{C_NAV} Enter code", callback_data="lang:custom"),
        InlineKeyboardButton(f"{C_IDLE} Home", callback_data="nav:home"),
    ])
    return InlineKeyboardMarkup(rows)


def build_bulk_running_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(f"{C_DEST} Cancel", callback_data="bulk:cancel")]]
    )


def build_bulk_done_keyboard(has_failures: bool) -> InlineKeyboardMarkup:
    row = []
    if has_failures:
        row.append(InlineKeyboardButton(f"{C_NAV} Failed", callback_data="bulk:failed"))
    row.append(InlineKeyboardButton(f"{C_ACT} New Bulk", callback_data="bulk:new"))
    return InlineKeyboardMarkup(
        [
            row,
            [
                InlineKeyboardButton(f"{C_IDLE} Menu", callback_data="nav:menu"),
                InlineKeyboardButton(f"{C_IDLE} Back", callback_data="nav:back"),
            ],
        ]
    )