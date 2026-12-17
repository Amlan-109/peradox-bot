"""API key, subscription plan, quota, admin bypass, and gift access service."""

from __future__ import annotations

import secrets
import string
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from peradox.config import Settings
from peradox.db.repository import PeradoxRepository, utcnow


@dataclass(frozen=True)
class QuotaDecision:
    """Result of checking whether a user may send another request."""

    allowed: bool
    source: str  # "admin" | "gift" | "api_key" | "bonus" | "trial" | "blocked"
    remaining: int | None
    key_code: str | None = None
    reason: str = ""


class SubscriptionService:
    """Manages free trial limits, API key generation/redemption, and quota checks."""

    KEY_ALPHABET = string.ascii_uppercase + string.digits

    def __init__(self, repo: PeradoxRepository, settings: Settings) -> None:
        self.repo = repo
        self.settings = settings

    @classmethod
    def generate_key_code(cls, prefix: str = "PRX") -> str:
        """Generate a readable random API key such as PRX-A7K9-M2Q4-X8B1."""
        groups = ["".join(secrets.choice(cls.KEY_ALPHABET) for _ in range(4)) for _ in range(3)]
        return f"{prefix}-{'-'.join(groups)}"

    async def create_key(
        self,
        plan_name: str = "weekly",
        duration_days: int = 7,
        quota_limit: int | None = None,
        created_by: int | None = None,
    ) -> dict[str, Any]:
        """Persist a newly generated API key."""
        key_code = self.generate_key_code()
        return await self.repo.create_api_key(
            key_code=key_code,
            plan_name=plan_name,
            duration_days=duration_days,
            quota_limit=quota_limit,
            created_by=created_by,
        )

    def _gift_row(self, user_id: int) -> dict[str, Any]:
        """Synthetic key row so gift access flows through the normal display path."""
        return {
            "key_code": self.settings.gift_key_code,
            "plan_name": "gift",
            "duration_days": 3650,
            "quota_limit": None,
            "quota_used": 0,
            "is_revoked": 0,
            "redeemed_by": user_id,
            "expires_at": (utcnow() + timedelta(days=3650)).isoformat(),
        }

    async def redeem_key(
        self, user_id: int, raw_key: str
    ) -> tuple[bool, str, dict[str, Any] | None]:
        """Validate and bind an API key, or the shared gift code."""
        key_code = raw_key.strip().upper()

        if self.settings.gift_key_code and key_code == self.settings.gift_key_code:
            if await self.repo.has_gift(user_id):
                return False, "gift_already", self._gift_row(user_id)
            await self.repo.redeem_gift(user_id, key_code)
            return True, "gift", self._gift_row(user_id)

        key = await self.repo.get_api_key(key_code)
        if key is None:
            return False, "invalid", None
        if key["is_revoked"]:
            return False, "revoked", key
        if key["redeemed_by"] is not None and key["redeemed_by"] != user_id:
            return False, "already_used", key

        if key["expires_at"]:
            expires_at = datetime.fromisoformat(key["expires_at"])
            if expires_at <= utcnow():
                return False, "expired", key
            expires_iso = key["expires_at"]
        else:
            expires_at = utcnow() + timedelta(days=int(key["duration_days"]))
            expires_iso = expires_at.isoformat()

        await self.repo.activate_api_key(key_code, user_id, expires_iso)
        updated = await self.repo.get_api_key(key_code)
        return True, "activated", updated

    async def get_active_subscription(self, user: dict[str, Any]) -> dict[str, Any] | None:
        """Return the active, non-expired, non-revoked API key for the user if any."""
        key_code = user.get("active_key")
        if not key_code:
            return None
        if self.settings.gift_key_code and key_code == self.settings.gift_key_code:
            return None
        key = await self.repo.get_api_key(key_code)
        if not key or key["is_revoked"] or key["redeemed_by"] != user["user_id"]:
            return None
        if key["expires_at"]:
            expires_at = datetime.fromisoformat(key["expires_at"])
            if expires_at <= utcnow():
                return None
        if key["quota_limit"] is not None and key["quota_used"] >= key["quota_limit"]:
            return None
        return key

    def trial_remaining(self, user: dict[str, Any]) -> int:
        """Free trial plus channel bonus still available."""
        left = self.settings.free_trial_limit - int(user.get("trial_used", 0))
        return max(0, left) + int(user.get("bonus_credits", 0))

    async def check_quota(
        self, user: dict[str, Any], skip_rate: bool = False
    ) -> QuotaDecision:
        """Resolve entitlement: banned -> admin -> rate -> gift -> key -> bonus -> trial."""
        if user.get("is_banned"):
            return QuotaDecision(allowed=False, source="blocked", remaining=0, reason="banned")

        if self.settings.is_admin_id(user["user_id"]):
            return QuotaDecision(allowed=True, source="admin", remaining=None)

        if not skip_rate:
            one_min_ago = (utcnow() - timedelta(minutes=1)).isoformat()
            recent = await self.repo.count_recent_requests(user["user_id"], one_min_ago)
            if recent >= self.settings.rate_limit_per_minute:
                return QuotaDecision(
                    allowed=False, source="blocked", remaining=0, reason="rate_limited"
                )

        if await self.repo.has_gift(user["user_id"]):
            return QuotaDecision(allowed=True, source="gift", remaining=None)

        active_key = await self.get_active_subscription(user)
        if active_key is not None:
            limit = active_key["quota_limit"]
            remaining = None if limit is None else max(0, limit - active_key["quota_used"])
            return QuotaDecision(
                allowed=True,
                source="api_key",
                remaining=remaining,
                key_code=active_key["key_code"],
            )

        bonus = int(user.get("bonus_credits", 0))
        if bonus > 0:
            return QuotaDecision(allowed=True, source="bonus", remaining=bonus)

        trial_remaining = max(0, self.settings.free_trial_limit - int(user.get("trial_used", 0)))
        if trial_remaining > 0:
            return QuotaDecision(allowed=True, source="trial", remaining=trial_remaining)

        return QuotaDecision(allowed=False, source="blocked", remaining=0, reason="trial_exhausted")

    async def consume(self, user_id: int, decision: QuotaDecision) -> None:
        """Consume one request unit after an authorized send attempt."""
        if not decision.allowed or decision.source in {"blocked", "admin", "gift"}:
            return
        await self.repo.consume_quota(user_id, decision.source, decision.key_code)