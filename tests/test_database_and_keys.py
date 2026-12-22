"""Tests for SQLite repository, trial quota, API keys, payments, and admin authorization."""

from __future__ import annotations

from pathlib import Path
import pytest

from peradox.config import Settings
from peradox.db.database import Database
from peradox.db.repository import PeradoxRepository
from peradox.services.subscription import SubscriptionService


def make_settings(tmp_path: Path, **overrides: object) -> Settings:
    base = dict(
        bot_token="12345:TEST_TOKEN",
        bot_name="Peradox",
        admin_contact="@amlan110",
        admin_usernames=("amlan110",),
        admin_ids=(999,),
        required_channel_id="",
        required_channel_url="",
        free_trial_limit=2,
        weekly_plan_price_label="$10 USDT / Weekly",
        database_url="",
        database_path=tmp_path / "test.db",
        reports_dir=tmp_path / "reports",
        webhook_url="",
        webhook_secret="test_secret_token",
        port=8080,
        sms_provider="sandbox",
        twilio_account_sid="",
        twilio_auth_token="",
        twilio_from_number="",
        custom_sms_webhook_url="",
        custom_sms_webhook_token="",
        require_opt_in=True,
        rate_limit_per_minute=30,
        fernet_key="MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA=",
        bulk_engine="http",
        pool_size=10,
        rate_per_slot=8,
        retry_max=1,
        progress_ms=2500,
        max_active_per_user=1,
        direct_concurrency=4,
        bulk_geo="",
        http_timeout=15.0,
        inflight_ttl=300,
    )
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


async def test_trial_quota_and_api_key_lifecycle(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    db = Database(settings.database_path)
    conn = await db.connect()
    try:
        repo = PeradoxRepository(conn)
        subs = SubscriptionService(repo, settings)

        user = await repo.upsert_user(101, "alice", "Alice")
        assert user["trial_used"] == 0

        # Consume 2 trial requests
        for expected_rem in (2, 1):
            u = await repo.get_user(101)
            assert u is not None
            decision = await subs.check_quota(u)
            assert decision.allowed is True
            assert decision.source == "trial"
            assert decision.remaining == expected_rem
            await subs.consume(101, decision)

        # 3rd request should be blocked
        u = await repo.get_user(101)
        assert u is not None
        blocked = await subs.check_quota(u)
        assert blocked.allowed is False
        assert blocked.reason == "trial_exhausted"

        # Generate and redeem an API key
        key = await subs.create_key(plan_name="weekly", duration_days=7, quota_limit=5, created_by=999)
        assert key["key_code"].startswith("PRX-")

        ok, status, redeemed = await subs.redeem_key(101, key["key_code"])
        assert ok is True
        assert status == "activated"
        assert redeemed is not None

        # Another user cannot reuse the same key
        await repo.upsert_user(202, "bob", "Bob")
        ok2, status2, _ = await subs.redeem_key(202, key["key_code"])
        assert ok2 is False
        assert status2 == "already_used"

        # Quota now uses api_key
        u = await repo.get_user(101)
        assert u is not None
        paid = await subs.check_quota(u)
        assert paid.allowed is True
        assert paid.source == "api_key"
        assert paid.remaining == 5

        # Revoking key removes access
        assert await repo.revoke_api_key(key["key_code"]) is True
        u = await repo.get_user(101)
        assert u is not None
        after_revoke = await subs.check_quota(u)
        assert after_revoke.allowed is False
    finally:
        await db.close()


async def test_payment_requests_and_admin_matching(tmp_path: Path) -> None:
    settings = make_settings(tmp_path)
    assert settings.is_admin(999, None) is True
    assert settings.is_admin(123, "amlan110") is True
    assert settings.is_admin(123, "@Amlan110") is True
    assert settings.is_admin(123, "someone_else") is False

    db = Database(settings.database_path)
    conn = await db.connect()
    try:
        repo = PeradoxRepository(conn)
        await repo.upsert_user(500, "buyer", "Buyer")
        req = await repo.create_payment_request(500, "weekly", "$10 USDT", "TXHASH123")
        assert req["status"] == "pending"

        pending = await repo.list_pending_payments()
        assert len(pending) == 1
        await repo.resolve_payment_request(req["id"], "approved", 999, issued_key="PRX-1111-2222-3333")
        resolved = await repo.get_payment_request(req["id"])
        assert resolved is not None
        assert resolved["status"] == "approved"
        assert resolved["issued_key"] == "PRX-1111-2222-3333"
    finally:
        await db.close()