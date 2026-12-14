"""Telegram ReplyKeyboardMarkup and InlineKeyboardMarkup builders for Peradox."""

from __future__ import annotations

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup


# Button label constants so handlers match cleanly
BTN_SINGLE_SMS = "🚀 Single SMS"
BTN_BULK_SMS = "⚡ Bulk SMS"
BTN_OTP = "🔐 2FA / OTP Verify"
BTN_CONTACTS = "👥 Opt-In Contacts"
BTN_ACCOUNT = "🔑 My Account"
BTN_PROVIDER = "📡 Channel / Provider"
BTN_STATS = "📊 My Stats"
BTN_HISTORY = "📜 History"
BTN_FILES = "📁 Delivery Reports"
BTN_TIMEZONE = "🕒 Timezone"
BTN_LANGUAGE = "🌐 English / বাংলা"
BTN_HELP = "📖 Guide & Help"
BTN_BACK = "⬅️ Back"
BTN_MAIN_MENU = "🏠 Main Menu"


def build_main_reply_keyboard() -> ReplyKeyboardMarkup:
    """Persistent 7-row reply keyboard for Peradox."""
    rows = [
        [BTN_SINGLE_SMS, BTN_BULK_SMS],
        [BTN_OTP, BTN_CONTACTS],
        [BTN_ACCOUNT, BTN_PROVIDER],
        [BTN_STATS, BTN_HISTORY],
        [BTN_FILES, BTN_TIMEZONE],
        [BTN_LANGUAGE, BTN_HELP],
        [BTN_BACK, BTN_MAIN_MENU],
    ]
    return ReplyKeyboardMarkup(rows, resize_keyboard=True, is_persistent=True)


def build_hub_inline_keyboard() -> InlineKeyboardMarkup:
    """Inline service launcher shown on /start and /menu."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🚀 Single SMS", callback_data="nav:single_sms"),
                InlineKeyboardButton("⚡ Bulk SMS", callback_data="nav:bulk_sms"),
            ],
            [
                InlineKeyboardButton("🔐 2FA OTP Verify", callback_data="nav:otp_menu"),
                InlineKeyboardButton("👥 Opt-In Contacts", callback_data="nav:contacts"),
            ],
            [
                InlineKeyboardButton("🔑 My Account", callback_data="nav:account"),
                InlineKeyboardButton("📁 Reports", callback_data="nav:files"),
            ],
        ]
    )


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
            [
                InlineKeyboardButton("📋 View Opt-In List", callback_data="contacts:list"),
            ],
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
                InlineKeyboardButton(f"{wa_mark}💬 WhatsApp (Twilio)", callback_data="pref:channel:whatsapp"),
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


def build_files_keyboard() -> InlineKeyboardMarkup:
    """Inline CSV export selector for /files."""
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("📥 Delivered Logs (.csv)", callback_data="files:sent")],
            [InlineKeyboardButton("📥 Failed / Blocked Logs (.csv)", callback_data="files:failed")],
            [InlineKeyboardButton("📥 Opt-In Contacts (.csv)", callback_data="files:contacts")],
            [InlineKeyboardButton("🏠 Main Menu", callback_data="nav:home")],
        ]
    )
