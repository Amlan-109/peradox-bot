"""Bilingual localization strings (English / Bengali) for Peradox."""

from __future__ import annotations

STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "welcome_hub": (
            "🏠 <b>{bot_name} SERVICES</b>\n\n"
            "<blockquote>"
            "🚀 <b>Single SMS</b> · Send to an opted-in recipient\n"
            "⚡ <b>Bulk SMS</b> · CSV/list broadcast to opted-in contacts\n"
            "🔐 <b>2FA OTP</b> · Authorized OTP issuance &amp; verification"
            "</blockquote>\n\n"
            "⬅️ Back to return · /menu to restore buttons"
        ),
        "main_menu": (
            "🏠 <b>Main Menu</b>\n"
            "Choose an option using the buttons below.\n"
            "If the buttons are hidden, tap Telegram Menu → /menu."
        ),
        "channel_required": (
            "📢 <b>Channel Membership Required!</b>\n\n"
            "To use {bot_name}, please join our official channel below, "
            "then tap '<b>✅ I Have Joined</b>'."
        ),
        "channel_still_missing": "❌ You have not joined the channel yet. Please join first and tap '✅ I Have Joined'.",
        "channel_verified": "✅ Channel membership verified! Welcome to {bot_name}.",
        "trial_exhausted": (
            "⚠️ <b>Free Trial Limit Reached</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "You have used all your free requests. Upgrade to our Paid Plan for extended access:\n\n"
            "💎 <b>Paid Plan Details:</b>\n"
            "• Price: <b>{price}</b>\n"
            "• Authorized bulk CSV &amp; 2FA OTP delivery\n"
            "• Dedicated API key &amp; delivery reports\n\n"
            "👉 Contact admin to purchase: <b>{admin}</b>"
        ),
        "rate_limited": "⏳ Rate limit reached. Please wait a minute before sending more requests.",
        "banned": "🚫 Your account has been suspended. Contact {admin} for support.",
        "cancelled": "✅ Action cancelled. Returned to Main Menu.",
        "help_text": (
            "📖 <b>{bot_name} Guide &amp; Commands</b>\n\n"
            "• /start — Start or restart {bot_name}\n"
            "• /menu — Restore main menu &amp; keyboard buttons\n"
            "• /contacts — Register or opt-out recipient consent (E.164)\n"
            "• /send — Send a single authorized message\n"
            "• /bulksend — Upload a .txt/.csv of opted-in numbers\n"
            "• /otp — Issue &amp; verify a 2FA OTP code\n"
            "• /files — Download delivery &amp; contact CSV reports\n"
            "• /status — View quota, active key &amp; stats\n"
            "• /log — View recent delivery logs\n"
            "• /setkey — Activate a subscription API key\n"
            "• /back or /cancel — Cancel current input\n\n"
            "🔒 <i>Consent Policy: Only opted-in recipients can be messaged; opt-outs (STOP) are strictly blocked.</i>"
        ),
        "lang_switched": "🌐 Language switched to <b>English</b>.",
        "ask_setkey": (
            "🔑 <b>Set API Key</b>\n"
            "Send your Peradox API key (example: <code>PRX-XXXX-XXXX-XXXX</code>), "
            "or tap /cancel to go back."
        ),
        "key_activated": (
            "✅ <b>API Key Activated!</b>\n"
            "• Key: <code>{key}</code>\n"
            "• Plan: <b>{plan}</b>\n"
            "• Quota: <b>{quota}</b>\n"
            "• Expires: <code>{expires}</code>"
        ),
        "key_invalid": "❌ Invalid API key. Please check the key and try again.",
        "key_revoked": "🚫 This API key has been revoked.",
        "key_used": "⚠️ This API key is already bound to another account.",
        "key_expired": "⌛ This API key has expired.",
        "ask_payment_tx": (
            "💳 <b>Buy API Key ({price})</b>\n\n"
            "1. Contact <b>{admin}</b> for payment instructions.\n"
            "2. After payment, paste your <b>Transaction ID / Reference</b> here so the admin can review and issue your key.\n\n"
            "Tap /cancel to return."
        ),
       "payment_submitted": (
           "✅ Payment reference submitted (Request <b>#{req_id}</b>).\n"
        "Admin <b>{admin}</b> will review it and send your API key once approved."
),
        "bulk_started": "📋 <b>Bulk SMS Send</b>\n\nPaste phone numbers or upload a <code>.txt</code> file.",
        "bulk_cancelled": "🛑 Cancelling after the current number…",
        "proxy_menu": "🌐 <b>Proxy</b>\nUse Test Connection for backend evidence.",
        "language_menu": "🗣 <b>Recovery Language</b>\nRecovery Mode: Active: <b>{label}</b>",
},
    "bn": {
        "welcome_hub": (
            "🏠 <b>{bot_name} সার্ভিসেস</b>\n\n"
            "<blockquote>"
            "🚀 <b>Single SMS</b> · সম্মতিপ্রাপ্ত নম্বরে মেসেজ পাঠান\n"
            "⚡ <b>Bulk SMS</b> · সম্মতিপ্রাপ্ত তালিকায় বাল্ক মেসেজ\n"
            "🔐 <b>2FA OTP</b> · অনুমোদিত OTP কোড পাঠানো ও যাচাই"
            "</blockquote>\n\n"
            "⬅️ ফিরে যেতে Back · বাটন ফেরাতে /menu চাপুন"
        ),
        "main_menu": (
            "🏠 <b>মেইন মেনু</b>\n"
            "নিচের বাটনগুলো থেকে একটি অপশন বেছে নিন।\n"
            "বাটন লুকানো থাকলে টেলিগ্রাম মেনু → /menu চাপুন।"
        ),
        "channel_required": (
            "📢 <b>চ্যানেল মেম্বারশিপ প্রয়োজন!</b>\n\n"
            "{bot_name} ব্যবহার করতে নিচের অফিসিয়াল চ্যানেলে জয়েন করুন, "
            "তারপর '<b>✅ I Have Joined</b>' চাপুন।"
        ),
        "channel_still_missing": "❌ আপনি এখনো চ্যানেলে জয়েন করেননি। জয়েন করে আবার '✅ I Have Joined' চাপুন।",
        "channel_verified": "✅ চ্যানেল মেম্বারশিপ যাচাই সম্পন্ন হয়েছে! {bot_name}-এ স্বাগতম।",
        "trial_exhausted": (
            "⚠️ <b>ফ্রি ট্রায়াল সীমা শেষ</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n"
            "আপনার ফ্রি রিকোয়েস্ট শেষ হয়েছে। আনলিমিটেড অ্যাক্সেসের জন্য পেইড প্ল্যানে আপগ্রেড করুন:\n\n"
            "💎 <b>পেইড প্ল্যান বিবরণ:</b>\n"
            "• মূল্য: <b>{price}</b>\n"
            "• অনুমোদিত বাল্ক CSV ও 2FA OTP ডেলিভারি\n"
            "• ডেডিকেটেড API Key এবং ডেলিভারি রিপোর্ট\n\n"
            "👉 কিনতে অ্যাডমিনের সাথে যোগাযোগ করুন: <b>{admin}</b>"
        ),
        "rate_limited": "⏳ অনেক দ্রুত রিকোয়েস্ট পাঠানো হচ্ছে। অনুগ্রহ করে ১ মিনিট অপেক্ষা করুন।",
        "banned": "🚫 আপনার অ্যাকাউন্ট স্থগিত করা হয়েছে। সহায়তার জন্য {admin}-এর সাথে যোগাযোগ করুন।",
        "cancelled": "✅ কাজ বাতিল করা হয়েছে। মেইন মেনুতে ফিরে আসা হয়েছে।",
        "help_text": (
            "📖 <b>{bot_name} গাইড ও কমান্ডসমূহ</b>\n\n"
            "• /start — বট শুরু বা রিস্টার্ট করুন\n"
            "• /menu — মেইন মেনু ও বাটন দেখুন\n"
            "• /contacts — অপ্ট-ইন / অপ্ট-আউট (STOP) নম্বর পরিচালনা\n"
            "• /send — একটি অনুমোদিত মেসেজ পাঠান\n"
            "• /bulksend — অপ্ট-ইন নম্বরের .txt/.csv ফাইল পাঠান\n"
            "• /otp — 2FA OTP কোড পাঠান ও যাচাই করুন\n"
            "• /files — ডেলিভারি ও কন্টাক্ট CSV রিপোর্ট ডাউনলোড\n"
            "• /status — আপনার স্ট্যাটাস ও কোটা দেখুন\n"
            "• /log — সাম্প্রতিক হিস্ট্রি দেখুন\n"
            "• /setkey — API Key অ্যাক্টিভেট করুন\n"
            "• /back বা /cancel — বর্তমান কাজ বাতিল করুন"
        ),
        "lang_switched": "🌐 ভাষা পরিবর্তন করে <b>বাংলা</b> করা হয়েছে।",
        "ask_setkey": (
            "🔑 <b>API Key সেট করুন</b>\n"
            "আপনার Peradox API Key পাঠান (যেমন: <code>PRX-XXXX-XXXX-XXXX</code>), "
            "অথবা ফিরে যেতে /cancel চাপুন।"
        ),
        "key_activated": (
            "✅ <b>API Key অ্যাক্টিভেট হয়েছে!</b>\n"
            "• Key: <code>{key}</code>\n"
            "• প্ল্যান: <b>{plan}</b>\n"
            "• কোটা: <b>{quota}</b>\n"
            "• মেয়াদ শেষ: <code>{expires}</code>"
        ),
        "key_invalid": "❌ ভুল API Key। অনুগ্রহ করে সঠিক Key দিন।",
        "key_revoked": "🚫 এই API Key-টি বাতিল (revoked) করা হয়েছে।",
        "key_used": "⚠️ এই API Key ইতিমধ্যে অন্য অ্যাকাউন্টে ব্যবহৃত হচ্ছে।",
        "key_expired": "⌛ এই API Key-টির মেয়াদ শেষ হয়ে গেছে।",
        "ask_payment_tx": (
            "💳 <b>API Key কিনুন ({price})</b>\n\n"
            "১. পেমেন্টের তথ্যের জন্য <b>{admin}</b>-এর সাথে যোগাযোগ করুন।\n"
            "২. পেমেন্টের পর আপনার <b>Transaction ID / Reference</b> এখানে পাঠান।\n\n"
            "ফিরে যেতে /cancel চাপুন।"
        ),
        "payment_submitted": (
            "✅ পেমেন্ট রেফারেন্স জমা হয়েছে (রিকোয়েস্ট <b>#{req_id}</b>)।\n"
            "অ্যাডমিন <b>{admin}</b> যাচাই করে আপনার API Key পাঠাবেন।"
),
            "bulk_started": "📋 <b>বাল্ক SMS</b>\n\nনম্বর পেস্ট করুন বা <code>.txt</code> ফাইল পাঠান।",
            "bulk_cancelled": "🛑 চলমান নম্বরের পর বাতিল হচ্ছে…",
        "proxy_menu": "🌐 <b>প্রক্সি</b>\nযাচাই করতে Test Connection চাপুন।",
        "language_menu": "🗣 <b>রিকভারি ভাষা</b>\nসক্রিয় মোড: <b>{label}</b>",
        
    },
}


def t(lang: str, key: str, **kwargs: object) -> str:
    """Lookup localized message template and format placeholders."""
    table = STRINGS.get(lang, STRINGS["en"])
    template = table.get(key) or STRINGS["en"].get(key, key)
    return template.format(**kwargs) if kwargs else template
