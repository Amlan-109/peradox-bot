"""Official Telegram channel membership verification gate."""

from __future__ import annotations

import logging
from telegram import Bot
from telegram.constants import ChatMemberStatus
from telegram.error import TelegramError

from peradox.config import Settings

logger = logging.getLogger(__name__)

ALLOWED_STATUSES = {
    ChatMemberStatus.MEMBER,
    ChatMemberStatus.ADMINISTRATOR,
    ChatMemberStatus.OWNER,
    ChatMemberStatus.RESTRICTED,
}


async def is_channel_member(
    bot: Bot, user_id: int, settings: Settings, username: str | None = None
) -> bool:
    """Check if user belongs to REQUIRED_CHANNEL_ID (returns True when disabled)."""
    if not settings.required_channel_id:
        return True
    if settings.is_admin(user_id, username):
        return True

    chat_ref: int | str = settings.required_channel_id
    if isinstance(chat_ref, str) and chat_ref.lstrip("-").isdigit():
        chat_ref = int(chat_ref)

    try:
        member = await bot.get_chat_member(chat_id=chat_ref, user_id=user_id)
        return member.status in ALLOWED_STATUSES
    except TelegramError as exc:
        logger.warning(
            "Channel membership check failed for %s (%s) - allowing through", user_id, exc
        )
        return True