"""Bilingual localization strings (English / Bengali) for Peradox."""

from __future__ import annotations

STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "main_menu": (
            "⟨ PERADOX ⟩ ── LINK ESTABLISHED\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "<blockquote>"
            "🛰 <b>RECOVERY</b> ── fire an SMS code\n"
            "🧾 <b>AUTO CREATE</b> ── batch accounts\n"
            "☰ <b>MENU</b> ── full command deck"
            "</blockquote>\n\n"
            "<i>{bot_name} online. Buttons below.</i>"
        ),
        "menu_title": (
            "⟨ PERADOX ⟩ ── COMMAND DECK\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "Pick a module."
        ),
        "recovery_title": (
            "⟨ RECOVERY ⟩ ── ROUTING\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "<blockquote>"
            "🌐 Proxy ── exit node\n"
            "🗣 Language ── recovery locale\n"
            "🔀 Mode ── transport layer"
            "</blockquote>\n\n"
            "Then fire below."
        ),
        "welcome_hub": (
            "⟨ PERADOX ⟩ <b>{bot_name}</b> services\n\n"
            "🚀 Single SMS · ⚡ Bulk SMS · 🔐 2FA OTP"
        ),
        "channel_required": (
            "⟨ ACCESS ⟩ ── CHANNEL LOCK\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "Join the channel, then hit <b>✅ I Have Joined</b>."
        ),
        "channel_still_missing": "❌ No membership detected. Join, then retry.",
        "channel_verified": "✅ Channel verified. Welcome to {bot_name}.",
        "channel_bonus_granted": (
            "⟨ BONUS ⟩ ── +{bonus} UNLOCKED\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "Thanks for joining. Extra uses credited to your trial."
        ),
        "trial_offer": (
            "⟨ OFFER ⟩ ── +{bonus} FREE\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "Running low. Join the channel for <b>{bonus}</b> more uses, free."
        ),
        "trial_exhausted": (
            "⟨ LIMIT ⟩ ── QUOTA SPENT\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "Channel bonus still unclaimed? Join: {channel}\n\n"
            "Or upgrade for bulk CSV, OTP delivery and reports.\n\n"
            "💎 <b>{price}</b>\n👉 {admin}"
        ),
        "rate_limited": "⏳ Rate gate hit. Wait a minute.",
        "banned": "🚫 Account suspended. Contact {admin}.",
        "cancelled": "✅ Aborted. Back to base.",
        "help_text": (
            "⟨ GUIDE ⟩ ── COMMAND LIST\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "• /start — boot\n"
            "• /menu — command deck\n"
            "• /contacts — opt-in / STOP ledger\n"
            "• /send — one authorized SMS\n"
            "• /bulksend — batch from .txt/.csv\n"
            "• /otp — issue & verify 2FA\n"
            "• /files — CSV exports\n"
            "• /status — quota & plan\n"
            "• /log — delivery history\n"
            "• /setkey — activate key\n"
            "• /back · /cancel — abort\n\n"
            "<i>Consent enforced. STOP is absolute.</i>"
        ),
        "help_admins": (
            "⟨ ADMINS ⟩ ── OPERATORS\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "<blockquote>"
            "Payment · API keys · bugs · bans\n"
            "Tap a handle for a direct line."
            "</blockquote>\n\n"
            "<i>Not an instant channel.</i>"
        ),
        "lang_switched": "🌐 UI language → <b>English</b>.",
        "ask_setkey": (
            "⟨ KEY ⟩ ── INPUT REQUIRED\n\n"
            "Send <code>PRX-XXXX-XXXX-XXXX</code> or /cancel."
        ),
        "key_activated": (
            "✅ <b>KEY LIVE</b>\n"
            "• <code>{key}</code>\n• Plan: <b>{plan}</b>\n• Quota: <b>{quota}</b>\n• Expires: <code>{expires}</code>"
        ),
        "key_invalid": "❌ Invalid key.",
        "key_revoked": "🚫 Key revoked.",
        "key_used": "⚠️ Key bound to another account.",
        "key_expired": "⌛ Key expired.",
        "gift_redeemed": (
            "🎁 <b>GIFT ACCESS ACTIVE</b>\n\n"
            "• Key: <code>{key}</code>\n"
            "• Quota: <b>Unlimited</b>\n"
            "• Expiry: <b>none</b>"
        ),
        "gift_already": "🎁 Gift access is already active on this account.",
        "quota_preflight": (
            "⚠️ Batch is <b>{want}</b> numbers, you have <b>{have}</b> left. "
            "It will stop when the quota runs out."
        ),
        "quota_preflight_blocked": "⚠️ No quota left for a batch.",
        "choose_plan": (
            "⟨ PLAN ⟩ ── SELECT TIER\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "Quota is unlimited on every tier. Pick a duration."
        ),
        "ask_payment_tx": (
            "⟨ PAY ⟩ ── <b>{plan}</b> · {price}\n\n"
            "1. Contact {admin}.\n"
            "2. Paste the transaction ID here.\n\n"
            "/cancel to abort."
        ),
        "payment_submitted": (
            "✅ Reference logged as <b>#{req_id}</b> for <b>{plan}</b>.\n{admin} reviews and issues your key."
        ),
        "bulk_started": "⟨ BULK ⟩ Paste numbers or upload <code>.txt</code>.",
        "bulk_cancelled": "🛑 Stopping after this number…",
        "proxy_menu": "⟨ PROXY ⟩ Test Connection for egress evidence.",
        "language_menu": "⟨ LOCALE ⟩ Mode: <b>{label}</b>",
    },
    "bn": {
        "main_menu": (
            "⟨ PERADOX ⟩ ── লিংক চালু\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "<blockquote>"
            "🛰 <b>RECOVERY</b> ── SMS কোড পাঠান\n"
            "🧾 <b>AUTO CREATE</b> ── ব্যাচ অ্যাকাউন্ট\n"
            "☰ <b>MENU</b> ── সম্পূর্ণ কমান্ড ডেক"
            "</blockquote>\n\n"
            "<i>{bot_name} অনলাইন। নিচের বাটন ব্যবহার করুন।</i>"
        ),
        "menu_title": (
            "⟨ PERADOX ⟩ ── কমান্ড ডেক\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "একটি মডিউল বেছে নিন।"
        ),
        "recovery_title": (
            "⟨ RECOVERY ⟩ ── রাউটিং\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "<blockquote>"
            "🌐 প্রক্সি ── এক্সিট নোড\n"
            "🗣 ভাষা ── রিকভারি লোকেল\n"
            "🔀 মোড ── ট্রান্সপোর্ট লেয়ার"
            "</blockquote>\n\n"
            "তারপর নিচে চাপুন।"
        ),
        "welcome_hub": (
            "⟨ PERADOX ⟩ <b>{bot_name}</b> সার্ভিস\n\n"
            "🚀 সিঙ্গেল SMS · ⚡ বাল্ক SMS · 🔐 2FA OTP"
        ),
        "channel_required": (
            "⟨ ACCESS ⟩ ── চ্যানেল লক\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "চ্যানেলে জয়েন করুন, তারপর <b>✅ I Have Joined</b> চাপুন।"
        ),
        "channel_still_missing": "❌ মেম্বারশিপ পাওয়া যায়নি। জয়েন করে আবার চেষ্টা করুন।",
        "channel_verified": "✅ চ্যানেল যাচাই সম্পন্ন। {bot_name}-এ স্বাগতম।",
        "channel_bonus_granted": (
            "⟨ BONUS ⟩ ── +{bonus} আনলক\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "জয়েন করার জন্য ধন্যবাদ। অতিরিক্ত ব্যবহার যোগ হয়েছে।"
        ),
        "trial_offer": (
            "⟨ OFFER ⟩ ── +{bonus} ফ্রি\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "কোটা কমছে। চ্যানেলে জয়েন করলে আরও <b>{bonus}</b> ফ্রি ব্যবহার পাবেন।"
        ),
        "trial_exhausted": (
            "⟨ LIMIT ⟩ ── কোটা শেষ\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "চ্যানেল বোনাস এখনো নেননি? জয়েন করুন: {channel}\n\n"
            "অথবা বাল্ক CSV, OTP ও রিপোর্টের জন্য আপগ্রেড করুন।\n\n"
            "💎 <b>{price}</b>\n👉 {admin}"
        ),
        "rate_limited": "⏳ রেট লিমিট। এক মিনিট অপেক্ষা করুন।",
        "banned": "🚫 অ্যাকাউন্ট স্থগিত। যোগাযোগ: {admin}",
        "cancelled": "✅ বাতিল। বেসে ফিরে গেছে।",
        "help_text": (
            "⟨ GUIDE ⟩ ── কমান্ড লিস্ট\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "• /start — বুট\n"
            "• /menu — কমান্ড ডেক\n"
            "• /contacts — অপ্ট-ইন / STOP লেজার\n"
            "• /send — একটি অনুমোদিত SMS\n"
            "• /bulksend — .txt/.csv থেকে ব্যাচ\n"
            "• /otp — 2FA ইস্যু ও যাচাই\n"
            "• /files — CSV এক্সপোর্ট\n"
            "• /status — কোটা ও প্ল্যান\n"
            "• /log — ডেলিভারি হিস্ট্রি\n"
            "• /setkey — কী অ্যাক্টিভেট\n"
            "• /back · /cancel — বাতিল\n\n"
            "<i>সম্মতি বাধ্যতামূলক। STOP চূড়ান্ত।</i>"
        ),
        "help_admins": (
            "⟨ ADMINS ⟩ ── অপারেটর\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "<blockquote>"
            "পেমেন্ট · API কী · বাগ · ব্যান\n"
            "সরাসরি লাইনের জন্য হ্যান্ডেলে চাপুন।"
            "</blockquote>\n\n"
            "<i>সাথে সাথেই রিপ্লাই পাওয়া যাবে না।</i>"
        ),
        "lang_switched": "🌐 UI ভাষা → <b>বাংলা</b>।",
        "ask_setkey": (
            "⟨ KEY ⟩ ── ইনপুট প্রয়োজন\n\n"
            "<code>PRX-XXXX-XXXX-XXXX</code> পাঠান, অথবা /cancel।"
        ),
        "key_activated": (
            "✅ <b>কী চালু</b>\n"
            "• <code>{key}</code>\n• প্ল্যান: <b>{plan}</b>\n• কোটা: <b>{quota}</b>\n• মেয়াদ: <code>{expires}</code>"
        ),
        "key_invalid": "❌ ভুল কী।",
        "key_revoked": "🚫 কী বাতিল হয়েছে।",
        "key_used": "⚠️ কী অন্য অ্যাকাউন্টে বাঁধা।",
        "key_expired": "⌛ কী-এর মেয়াদ শেষ।",
        "gift_redeemed": (
            "🎁 <b>গিফট অ্যাক্সেস চালু</b>\n\n"
            "• কী: <code>{key}</code>\n"
            "• কোটা: <b>আনলিমিটেড</b>\n"
            "• মেয়াদ: <b>নেই</b>"
        ),
        "gift_already": "🎁 এই অ্যাকাউন্টে গিফট অ্যাক্সেস আগেই চালু আছে।",
        "quota_preflight": (
            "⚠️ ব্যাচে <b>{want}</b> নম্বর, আপনার আছে <b>{have}</b>। "
            "কোটা শেষ হলে থেমে যাবে।"
        ),
        "quota_preflight_blocked": "⚠️ ব্যাচের জন্য কোটা নেই।",
        "choose_plan": (
            "⟨ PLAN ⟩ ── টিয়ার বেছে নিন\n"
            "▚▞▚▞▚▞▚▞▚▞▚▞▚▞▚▞\n\n"
            "প্রতিটি টিয়ারে কোটা আনলিমিটেড। একটি মেয়াদ বেছে নিন।"
        ),
        "ask_payment_tx": (
            "⟨ PAY ⟩ ── <b>{plan}</b> · {price}\n\n"
            "১. {admin}-এর সাথে যোগাযোগ করুন।\n"
            "২. ট্রানজেকশন আইডি এখানে পাঠান।\n\n"
            "/cancel বাতিলের জন্য।"
        ),
        "payment_submitted": (
            "✅ <b>{plan}</b>-এর জন্য রেফারেন্স <b>#{req_id}</b> হিসেবে জমা হয়েছে।\n{admin} যাচাই করে কী পাঠাবেন।"
        ),
        "bulk_started": "⟨ BULK ⟩ নম্বর পেস্ট করুন বা <code>.txt</code> আপলোড করুন।",
        "bulk_cancelled": "🛑 এই নম্বরের পর থামছে…",
        "proxy_menu": "⟨ PROXY ⟩ যাচাইয়ের জন্য Test Connection চাপুন।",
        "language_menu": "⟨ LOCALE ⟩ মোড: <b>{label}</b>",
    },
}


def t(lang: str, msg_key: str, **kwargs: object) -> str:
    """Lookup localized message template and format placeholders."""
    table = STRINGS.get(lang, STRINGS["en"])
    template = table.get(msg_key) or STRINGS["en"].get(msg_key, msg_key)
    return template.format(**kwargs) if kwargs else template