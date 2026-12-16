"""Shared handler dependencies, state helpers, and channel/quota guards."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from peradox.config import Settings
from peradox.db.repository import PeradoxRepository
from peradox.i18n import t
from peradox.keyboards import (
    build_channel_gate_keyboard,
    build_main_reply_keyboard,
    build_paywall_keyboard,
)
from peradox.services.channel_gate import is_channel_member
from peradox.services.messaging import MessagingService, OtpService
from peradox.services.subscription import QuotaDecision, SubscriptionService


@dataclass
class AppServices:
    """Container stored in `application.bot_data['services']`."""

    settings: Settings
    repo: PeradoxRepository
    subscriptions: SubscriptionService
    messaging: MessagingService
    otp: OtpService


def get_services(context: ContextTypes.DEFAULT_TYPE) -> AppServices:
    """Retrieve the AppServices container from bot_data."""
    services = context.bot_data.get("services")
    if not isinstance(services, AppServices):
        raise RuntimeError("AppServices not initialized in bot_data.")
    return services


def clear_pending_state(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Reset any active multi-step input state for the user."""
    for key in ("awaiting", "draft_recipient", "draft_message", "draft_otp_recipient"):
        context.user_data.pop(key, None)


async def ensure_user(update: Update, context: ContextTypes.DEFAULT_TYPE) -> dict[str, Any] | None:
    """Upsert Telegram user into the database and return the user row."""
    tg_user = update.effective_user
    if tg_user is None:
        return None
    svc = get_services(context)
    return await svc.repo.upsert_user(
        user_id=tg_user.id,
        username=tg_user.username,
        full_name=tg_user.full_name,
    )


async def reply_target(update: Update, text: str, **kwargs: Any):
    """Reply gracefully whether triggered by a message or a callback query."""
    kwargs.setdefault("parse_mode", ParseMode.HTML)
    if update.callback_query and update.callback_query.message:
        return await update.callback_query.message.reply_text(text, **kwargs)
    if update.effective_message:
        return await update.effective_message.reply_text(text, **kwargs)
    return None


_GATE_TTL = 300.0


async def _gate_cached(context: ContextTypes.DEFAULT_TYPE, user_id: int, settings) -> bool:
    """Cache channel membership for 5 minutes; Telegram is the bottleneck."""
    cache: dict[int, tuple[bool, float]] = context.bot_data.setdefault("gate_cache", {})
    hit = cache.get(user_id)
    now = time.monotonic()
    if hit is not None and now - hit[1] < _GATE_TTL:
        return hit[0]
    ok = await is_channel_member(context.bot, user_id, settings)
    cache[user_id] = (ok, now)
    return ok


def _offer_once(context: ContextTypes.DEFAULT_TYPE, user_id: int) -> bool:
    """True the first time this process offers the bonus to this user."""
    shown: set[int] = context.bot_data.setdefault("gate_offer_shown", set())
    if user_id in shown:
        return False
    shown.add(user_id)
    return True


async def check_channel_gate(
    update: Update, context: ContextTypes.DEFAULT_TYPE, user: dict[str, Any]
) -> bool:
    """Advisory gate. Returns False only for a banned user; otherwise always True."""
    svc = get_services(context)
    if user.get("is_banned"):
        await reply_target(
            update,
            t(user["language"], "banned", admin=svc.settings.admin_contact),
        )
        return False

    if not svc.settings.required_channel_id:
        return True
    if svc.settings.is_admin_id(user["user_id"]):
        return True
    if user.get("channel_bonus_granted"):
        return True
    if await _gate_cached(context, user["user_id"], svc.settings):
        return True
    if not svc.settings.required_channel_url:
        return True

    # Only nag when the wall is close, and only once.
    if svc.subscriptions.trial_remaining(user) > 2:
        return True
    if not _offer_once(context, user["user_id"]):
        return True

    await reply_target(
        update,
        t(
            user["language"],
            "trial_offer",
            bonus=svc.settings.channel_bonus,
        ),
        reply_markup=build_channel_gate_keyboard(svc.settings.required_channel_url),
    )
    return True


async def check_and_prompt_quota(
    update: Update, context: ContextTypes.DEFAULT_TYPE, user: dict[str, Any]
) -> QuotaDecision | None:
    """Check quota; if blocked, send the matching prompt and return None."""
    svc = get_services(context)
    decision = await svc.subscriptions.check_quota(user)
    if decision.allowed:
        return decision

    lang = user["language"]
    if decision.reason == "rate_limited":
        await reply_target(update, t(lang, "rate_limited"))
    elif decision.reason == "banned":
        await reply_target(update, t(lang, "banned", admin=svc.settings.admin_contact))
    else:
        await reply_target(
            update,
            t(
                lang,
                "trial_exhausted",
                price=svc.settings.weekly_plan_price_label,
                admin=svc.settings.admin_contact,
                channel=svc.settings.required_channel_url or svc.settings.admin_contact,
            ),
            reply_markup=build_paywall_keyboard(svc.settings.weekly_plan_price_label),
        )
    return None


async def send_main_hub(
    update: Update, context: ContextTypes.DEFAULT_TYPE, user: dict[str, Any]
) -> None:
    """Send the welcome card and main reply keyboard in a single message."""
    svc = get_services(context)
    await reply_target(
        update,
        t(user["language"], "main_menu", bot_name=svc.settings.bot_name),
        reply_markup=build_main_reply_keyboard(),
    )