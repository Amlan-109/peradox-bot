"""Data access layer for Peradox (works on both SQLite and PostgreSQL)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from peradox.db.database import DBConnection


def utcnow() -> datetime:
    """Return current UTC datetime."""
    return datetime.now(timezone.utc)


def utcnow_iso() -> str:
    """Return ISO-8601 UTC timestamp string."""
    return utcnow().isoformat()


SETTING_KEYS = {
    "proxy_mode",
    "proxy_url",
    "proxy_enc",
    "proxy_region",
    "recovery_mode",
    "recovery_locale",
    "active_mode",
}

TERMINAL_STATES = frozenset({"OK_SMS", "NO_ACCOUNT", "CHECKPOINT", "2FA", "UNKNOWN", "FAILED"})


class PeradoxRepository:
    """Async repository encapsulating all database operations."""

    def __init__(self, conn: DBConnection, fernet_key: str | None = None) -> None:
        self.conn = conn
        self._fernet = Fernet(fernet_key.encode("ascii")) if fernet_key else None

    # ------------------------------------------------------------------
    # Users
    # ------------------------------------------------------------------
    async def upsert_user(
        self,
        user_id: int,
        username: str | None = None,
        full_name: str | None = None,
    ) -> dict[str, Any]:
        """Create user record if missing or refresh profile metadata."""
        now = utcnow_iso()
        await self.conn.execute(
            """
            INSERT INTO users (user_id, username, full_name, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username = COALESCE(excluded.username, users.username),
                full_name = COALESCE(excluded.full_name, users.full_name),
                updated_at = excluded.updated_at
            """,
            (user_id, username, full_name, now, now),
        )
        await self.conn.commit()
        user = await self.get_user(user_id)
        assert user is not None
        return user

    async def get_user(self, user_id: int) -> dict[str, Any] | None:
        return await self.conn.fetchone("SELECT * FROM users WHERE user_id = ?", (user_id,))

    async def set_user_language(self, user_id: int, language: str) -> None:
        await self.conn.execute(
            "UPDATE users SET language = ?, updated_at = ? WHERE user_id = ?",
            (language, utcnow_iso(), user_id),
        )
        await self.conn.commit()

    async def set_user_timezone(self, user_id: int, tz_name: str) -> None:
        await self.conn.execute(
            "UPDATE users SET timezone = ?, updated_at = ? WHERE user_id = ?",
            (tz_name, utcnow_iso(), user_id),
        )
        await self.conn.commit()

    async def set_user_channel(self, user_id: int, channel: str) -> None:
        await self.conn.execute(
            "UPDATE users SET preferred_channel = ?, updated_at = ? WHERE user_id = ?",
            (channel, utcnow_iso(), user_id),
        )
        await self.conn.commit()

    async def set_user_banned(self, user_id: int, banned: bool) -> None:
        await self.conn.execute(
            "UPDATE users SET is_banned = ?, updated_at = ? WHERE user_id = ?",
            (1 if banned else 0, utcnow_iso(), user_id),
        )
        await self.conn.commit()

    async def add_bonus_credits(self, user_id: int, amount: int) -> None:
        await self.conn.execute(
            "UPDATE users SET bonus_credits = GREATEST(0, bonus_credits + ?), updated_at = ? WHERE user_id = ?"
            if self.conn.backend == "postgres"
            else "UPDATE users SET bonus_credits = MAX(0, bonus_credits + ?), updated_at = ? WHERE user_id = ?",
            (amount, utcnow_iso(), user_id),
        )
        await self.conn.commit()

    async def grant_channel_bonus(self, user_id: int, amount: int) -> bool:
        """Credit the one-time channel bonus. Returns False if already granted."""
        count = await self.conn.execute(
            """
            UPDATE users
            SET channel_bonus_granted = 1,
                bonus_credits = bonus_credits + ?,
                updated_at = ?
            WHERE user_id = ? AND channel_bonus_granted = 0
            """,
            (amount, utcnow_iso(), user_id),
        )
        await self.conn.commit()
        return count > 0

    async def increment_user_delivery(self, user_id: int, success: bool) -> None:
        col = "total_sent" if success else "total_failed"
        await self.conn.execute(
            f"UPDATE users SET {col} = {col} + 1, updated_at = ? WHERE user_id = ?",
            (utcnow_iso(), user_id),
        )
        await self.conn.commit()

    async def list_all_users(self, limit: int = 500) -> list[dict[str, Any]]:
        return await self.conn.fetchall(
            "SELECT * FROM users ORDER BY created_at DESC LIMIT ?", (limit,)
        )

    async def get_settings(self, user_id: int) -> dict[str, Any]:
        row = await self.conn.fetchone(
            "SELECT proxy_mode, proxy_url, proxy_enc, proxy_region, proxy_updated_at, "
            "recovery_mode, recovery_locale, active_mode FROM users WHERE user_id = ?",
            (user_id,),
        )
        return row or {}

    async def set_setting(self, user_id: int, key: str, value: str | None) -> None:
        if key not in SETTING_KEYS:
            raise ValueError(f"unknown setting: {key}")
        await self.conn.execute(
            f"UPDATE users SET {key} = ?, updated_at = ? WHERE user_id = ?",
            (value, utcnow_iso(), user_id),
        )
        await self.conn.commit()

    # ------------------------------------------------------------------
    # Proxy (encrypted at rest, plaintext mirror for the admin list)
    # ------------------------------------------------------------------
    def encrypt(self, value: str) -> str | None:
        if self._fernet is None:
            return None
        return self._fernet.encrypt(value.encode("utf-8")).decode("ascii")

    def decrypt(self, value: str | None) -> str | None:
        if not value or self._fernet is None:
            return None
        try:
            return self._fernet.decrypt(value.encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError):
            return None

    async def set_user_proxy(
        self, user_id: int, url: str | None, mode: str, region: str | None = None
    ) -> None:
        """Persist a proxy route, its egress country, and when it last changed."""
        now = utcnow_iso()
        await self.conn.execute(
            "UPDATE users SET proxy_url = ?, proxy_enc = ?, proxy_mode = ?, "
            "proxy_region = COALESCE(?, proxy_region), proxy_updated_at = ?, updated_at = ? "
            "WHERE user_id = ?",
            (url, self.encrypt(url) if url else None, mode, region, now, now, user_id),
        )
        await self.conn.commit()

    async def list_users_with_proxy(self, limit: int = 25) -> list[dict[str, Any]]:
        """Users who have a proxy stored, newest first (admin visibility)."""
        return await self.conn.fetchall(
            "SELECT user_id, username, proxy_mode, proxy_url, proxy_region, proxy_updated_at, "
            "total_sent, total_failed FROM users "
            "WHERE COALESCE(proxy_url, proxy_enc) IS NOT NULL "
            "ORDER BY proxy_updated_at DESC LIMIT ?",
            (limit,),
        )

    async def resolve_proxy(self, user_id: int, server_default: str | None) -> str | None:
        """Return the plaintext proxy template for a user, honouring the mode."""
        s = await self.get_settings(user_id)
        mode = s.get("proxy_mode", "direct")
        if mode == "custom":
            return self.decrypt(s.get("proxy_enc")) or s.get("proxy_url")
        if mode == "server_default":
            return server_default
        return None

    # ------------------------------------------------------------------
    # Batches & targets
    # ------------------------------------------------------------------
    async def create_batch(
        self,
        batch_id: str,
        user_id: int,
        geo: str,
        engine: str,
        locale: str | None,
        total: int,
        chat_id: int,
        numbers: list[str],
    ) -> None:
        await self.conn.execute(
            "INSERT INTO batches (id, user_id, geo, engine, locale, total, chat_id, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (batch_id, user_id, geo, engine, locale, total, chat_id, utcnow_iso()),
        )
        await self.conn.executemany(
            "INSERT INTO targets (batch_id, number) VALUES (?, ?) ON CONFLICT DO NOTHING",
            [(batch_id, number) for number in numbers],
        )
        await self.conn.commit()

    async def get_batch(self, batch_id: str) -> dict[str, Any] | None:
        return await self.conn.fetchone("SELECT * FROM batches WHERE id = ?", (batch_id,))

    async def set_batch_status(self, batch_id: str, status: str) -> None:
        await self.conn.execute("UPDATE batches SET status = ? WHERE id = ?", (status, batch_id))
        await self.conn.commit()

    async def set_batch_message(self, batch_id: str, msg_id: int) -> None:
        await self.conn.execute("UPDATE batches SET msg_id = ? WHERE id = ?", (msg_id, batch_id))
        await self.conn.commit()

    async def count_active_batches(self, user_id: int) -> int:
        """Only live batches block a new run. `paused` must never block."""
        row = await self.conn.fetchone(
            "SELECT COUNT(*) AS cnt FROM batches "
            "WHERE user_id = ? AND status IN ('queued','running')",
            (user_id,),
        )
        return int(row["cnt"]) if row else 0

    async def paused_batches(self, user_id: int) -> list[dict[str, Any]]:
        """Paused batches that still have unprocessed numbers."""
        return await self.conn.fetchall(
            "SELECT b.* FROM batches b WHERE b.user_id = ? AND b.status = 'paused' "
            "AND EXISTS (SELECT 1 FROM targets t WHERE t.batch_id = b.id AND t.state IS NULL) "
            "ORDER BY b.created_at DESC",
            (user_id,),
        )

    async def pending_count(self, batch_id: str) -> int:
        row = await self.conn.fetchone(
            "SELECT COUNT(*) AS cnt FROM targets WHERE batch_id = ? AND state IS NULL",
            (batch_id,),
        )
        return int(row["cnt"]) if row else 0

    async def release_all_inflight(self, batch_id: str) -> int:
        """Put every in-flight number back in the queue. Called before any resume."""
        count = await self.conn.execute(
            "UPDATE targets SET state = NULL, claimed_at = NULL "
            "WHERE batch_id = ? AND state = 'inflight'",
            (batch_id,),
        )
        await self.conn.commit()
        return count

    async def abandon_batch(self, batch_id: str) -> None:
        """Drop a batch without touching its recorded results."""
        await self.conn.execute(
            "UPDATE batches SET status = 'abandoned' WHERE id = ? AND status != 'done'",
            (batch_id,),
        )
        await self.conn.commit()

    async def resumable_batches(self) -> list[dict[str, Any]]:
        return await self.conn.fetchall(
            "SELECT * FROM batches WHERE status IN ('queued','running') ORDER BY created_at ASC"
        )

    async def release_stale_inflight(self, batch_id: str, older_than_iso: str) -> int:
        """Numbers left mid-flight by a crash go back to pending."""
        count = await self.conn.execute(
            "UPDATE targets SET state = NULL, claimed_at = NULL "
            "WHERE batch_id = ? AND state = 'inflight' AND claimed_at < ?",
            (batch_id, older_than_iso),
        )
        await self.conn.commit()
        return count

    async def fetch_running_batch(self, user_id: int) -> dict[str, Any] | None:
        return await self.conn.fetchone(
            "SELECT * FROM batches WHERE user_id = ? AND status = 'running' "
            "ORDER BY created_at DESC LIMIT 1",
            (user_id,),
        )

    async def pending_targets(self, batch_id: str) -> list[dict[str, Any]]:
        return await self.conn.fetchall(
            "SELECT id, number, attempts FROM targets WHERE batch_id = ? AND state IS NULL "
            "ORDER BY id",
            (batch_id,),
        )

    async def claim_target(self, target_id: int) -> None:
        await self.conn.execute(
            "UPDATE targets SET state = 'inflight', attempts = attempts + 1, claimed_at = ? "
            "WHERE id = ?",
            (utcnow_iso(), target_id),
        )
        await self.conn.commit()

    async def settle_target(self, target_id: int, state: str, masked: str | None) -> None:
        await self.conn.execute(
            "UPDATE targets SET state = ?, masked = ? WHERE id = ?",
            (state, masked, target_id),
        )
        await self.conn.commit()

    async def requeue_target(self, target_id: int) -> None:
        await self.conn.execute(
            "UPDATE targets SET state = NULL, claimed_at = NULL WHERE id = ?", (target_id,)
        )
        await self.conn.commit()

    async def bump_batch_progress(self, batch_id: str, ok: int, processed: int) -> None:
        await self.conn.execute(
            "UPDATE batches SET ok = ok + ?, processed = processed + ? WHERE id = ?",
            (ok, processed, batch_id),
        )
        await self.conn.commit()

    async def batch_targets(self, batch_id: str) -> list[dict[str, Any]]:
        return await self.conn.fetchall(
            "SELECT number, state, masked FROM targets WHERE batch_id = ? ORDER BY id",
            (batch_id,),
        )

    async def batch_counts(self, batch_id: str) -> dict[str, int]:
        rows = await self.conn.fetchall(
            "SELECT COALESCE(state, 'PENDING') AS state, COUNT(*) AS cnt "
            "FROM targets WHERE batch_id = ? GROUP BY COALESCE(state, 'PENDING')",
            (batch_id,),
        )
        return {row["state"]: int(row["cnt"]) for row in rows}

    # ------------------------------------------------------------------
    # Gift access
    # ------------------------------------------------------------------
    async def has_gift(self, user_id: int) -> bool:
        row = await self.conn.fetchone(
            "SELECT 1 AS ok FROM gift_redemptions WHERE user_id = ?", (user_id,)
        )
        return row is not None

    async def redeem_gift(self, user_id: int, code: str) -> bool:
        """Grant gift access. Returns False if the user already has it."""
        if await self.has_gift(user_id):
            return False
        await self.conn.execute(
            "INSERT INTO gift_redemptions (user_id, code, redeemed_at) VALUES (?, ?, ?)",
            (user_id, code, utcnow_iso()),
        )
        await self.conn.commit()
        return True

    async def revoke_gift(self, user_id: int) -> bool:
        count = await self.conn.execute(
            "DELETE FROM gift_redemptions WHERE user_id = ?", (user_id,)
        )
        await self.conn.commit()
        return count > 0

    async def count_gifts(self) -> int:
        row = await self.conn.fetchone("SELECT COUNT(*) AS cnt FROM gift_redemptions")
        return int(row["cnt"]) if row else 0

    # ------------------------------------------------------------------
    # API Keys & Subscriptions
    # ------------------------------------------------------------------
    async def create_api_key(
        self,
        key_code: str,
        plan_name: str,
        duration_days: int,
        quota_limit: int | None,
        created_by: int | None,
    ) -> dict[str, Any]:
        """Insert an unsold key. `expires_at` stays NULL until redemption."""
        now = utcnow_iso()
        await self.conn.execute(
            """
            INSERT INTO api_keys (
                key_code, plan_name, duration_days, quota_limit, created_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (key_code, plan_name, duration_days, quota_limit, created_by, now),
        )
        await self.conn.commit()
        key = await self.get_api_key(key_code)
        assert key is not None
        return key

    async def get_api_key(self, key_code: str) -> dict[str, Any] | None:
        return await self.conn.fetchone(
            "SELECT * FROM api_keys WHERE key_code = ?", (key_code.strip(),)
        )

    async def activate_api_key(
        self, key_code: str, user_id: int, expires_at_iso: str
    ) -> None:
        now = utcnow_iso()
        await self.conn.execute(
            """
            UPDATE api_keys
            SET redeemed_by = ?, redeemed_at = ?, expires_at = ?
            WHERE key_code = ?
            """,
            (user_id, now, expires_at_iso, key_code),
        )
        await self.conn.execute(
            "UPDATE users SET active_key = ?, updated_at = ? WHERE user_id = ?",
            (key_code, now, user_id),
        )
        await self.conn.commit()

    async def revoke_api_key(self, key_code: str, unbind: bool = False) -> bool:
        """Revoke a key. `unbind=True` also detaches it so another account can redeem it."""
        code = key_code.strip()
        if unbind:
            await self.conn.execute(
                """
                UPDATE api_keys
                SET is_revoked = 0, redeemed_by = NULL, redeemed_at = NULL,
                    expires_at = NULL, quota_used = 0
                WHERE key_code = ?
                """,
                (code,),
            )
        else:
            await self.conn.execute(
                "UPDATE api_keys SET is_revoked = 1 WHERE key_code = ?", (code,)
            )
        await self.conn.execute(
            "UPDATE users SET active_key = NULL, updated_at = ? WHERE active_key = ?",
            (utcnow_iso(), code),
        )
        await self.conn.commit()
        return True

    async def expire_due_keys(self) -> int:
        """Mark expired keys revoked and detach them from their holders."""
        now = utcnow_iso()
        await self.conn.execute(
            "UPDATE users SET active_key = NULL, updated_at = ? WHERE active_key IN "
            "(SELECT key_code FROM api_keys WHERE expires_at IS NOT NULL "
            "AND expires_at <= ? AND is_revoked = 0)",
            (now, now),
        )
        count = await self.conn.execute(
            "UPDATE api_keys SET is_revoked = 1 WHERE expires_at IS NOT NULL "
            "AND expires_at <= ? AND is_revoked = 0",
            (now,),
        )
        await self.conn.commit()
        return count

    async def list_unsold_keys(self, plan_name: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        """Unsold, unrevoked keys, optionally filtered to one plan."""
        if plan_name:
            return await self.conn.fetchall(
                "SELECT key_code, plan_name FROM api_keys WHERE redeemed_by IS NULL "
                "AND is_revoked = 0 AND plan_name = ? ORDER BY id LIMIT ?",
                (plan_name, limit),
            )
        return await self.conn.fetchall(
            "SELECT key_code, plan_name FROM api_keys WHERE redeemed_by IS NULL "
            "AND is_revoked = 0 ORDER BY id LIMIT ?",
            (limit,),
        )

    async def count_unsold_keys(self) -> dict[str, int]:
        rows = await self.conn.fetchall(
            "SELECT plan_name, COUNT(*) AS cnt FROM api_keys WHERE redeemed_by IS NULL "
            "AND is_revoked = 0 GROUP BY plan_name"
        )
        return {r["plan_name"]: int(r["cnt"]) for r in rows}

    async def consume_quota(
        self, user_id: int, source: str, key_code: str | None = None
    ) -> None:
        now = utcnow_iso()
        if source == "api_key" and key_code:
            await self.conn.execute(
                "UPDATE api_keys SET quota_used = quota_used + 1 WHERE key_code = ?",
                (key_code,),
            )
        elif source == "bonus":
            fn = "GREATEST" if self.conn.backend == "postgres" else "MAX"
            await self.conn.execute(
                f"UPDATE users SET bonus_credits = {fn}(0, bonus_credits - 1), updated_at = ? WHERE user_id = ?",
                (now, user_id),
            )
        elif source in {"admin", "gift"}:
            return
        else:
            await self.conn.execute(
                "UPDATE users SET trial_used = trial_used + 1, updated_at = ? WHERE user_id = ?",
                (now, user_id),
            )
        await self.conn.commit()

    # ------------------------------------------------------------------
    # Payment Requests
    # ------------------------------------------------------------------
    async def create_payment_request(
        self,
        user_id: int,
        plan_name: str,
        amount_label: str,
        tx_reference: str,
    ) -> dict[str, Any]:
        now = utcnow_iso()
        req_id = await self.conn.insert_returning_id(
            """
            INSERT INTO payment_requests (user_id, plan_name, amount_label, tx_reference, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, plan_name, amount_label, tx_reference.strip(), now),
        )
        await self.conn.commit()
        req = await self.get_payment_request(req_id)
        assert req is not None
        return req

    async def get_payment_request(self, request_id: int) -> dict[str, Any] | None:
        return await self.conn.fetchone(
            "SELECT * FROM payment_requests WHERE id = ?", (request_id,)
        )

    async def resolve_payment_request(
        self,
        request_id: int,
        status: str,
        reviewed_by: int,
        issued_key: str | None = None,
    ) -> None:
        await self.conn.execute(
            """
            UPDATE payment_requests
            SET status = ?, reviewed_by = ?, reviewed_at = ?, issued_key = ?
            WHERE id = ?
            """,
            (status, reviewed_by, utcnow_iso(), issued_key, request_id),
        )
        await self.conn.commit()

    async def list_pending_payments(self, limit: int = 20) -> list[dict[str, Any]]:
        return await self.conn.fetchall(
            "SELECT * FROM payment_requests WHERE status = 'pending' ORDER BY created_at ASC LIMIT ?",
            (limit,),
        )

    # ------------------------------------------------------------------
    # Opt-in Contacts
    # ------------------------------------------------------------------
    async def upsert_contact(
        self,
        owner_user_id: int,
        phone_e164: str,
        label: str | None = None,
        consent_source: str = "manual_opt_in",
    ) -> dict[str, Any]:
        now = utcnow_iso()
        await self.conn.execute(
            """
            INSERT INTO contacts (
                owner_user_id, phone_e164, label, consent_status, consent_source, consented_at, opted_out_at
            ) VALUES (?, ?, ?, 'opted_in', ?, ?, NULL)
            ON CONFLICT(owner_user_id, phone_e164) DO UPDATE SET
                label = COALESCE(excluded.label, contacts.label),
                consent_status = 'opted_in',
                consent_source = excluded.consent_source,
                consented_at = excluded.consented_at,
                opted_out_at = NULL
            """,
            (owner_user_id, phone_e164, label, consent_source, now),
        )
        await self.conn.commit()
        contact = await self.get_contact(owner_user_id, phone_e164)
        assert contact is not None
        return contact

    async def opt_out_contact(self, owner_user_id: int, phone_e164: str) -> bool:
        count = await self.conn.execute(
            """
            UPDATE contacts
            SET consent_status = 'opted_out', opted_out_at = ?
            WHERE owner_user_id = ? AND phone_e164 = ?
            """,
            (utcnow_iso(), owner_user_id, phone_e164),
        )
        await self.conn.commit()
        return count > 0

    async def get_contact(
        self, owner_user_id: int, phone_e164: str
    ) -> dict[str, Any] | None:
        return await self.conn.fetchone(
            "SELECT * FROM contacts WHERE owner_user_id = ? AND phone_e164 = ?",
            (owner_user_id, phone_e164),
        )

    async def list_contacts(
        self, owner_user_id: int, status: str | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        if status:
            return await self.conn.fetchall(
                """
                SELECT * FROM contacts
                WHERE owner_user_id = ? AND consent_status = ?
                ORDER BY consented_at DESC LIMIT ?
                """,
                (owner_user_id, status, limit),
            )
        return await self.conn.fetchall(
            """
            SELECT * FROM contacts
            WHERE owner_user_id = ?
            ORDER BY consented_at DESC LIMIT ?
            """,
            (owner_user_id, limit),
        )

    # ------------------------------------------------------------------
    # Message Logs
    # ------------------------------------------------------------------
    async def log_message(
        self,
        user_id: int,
        recipient: str,
        channel: str,
        provider: str,
        mode: str,
        body_preview: str,
        status: str,
        provider_message_id: str | None = None,
        error_message: str | None = None,
        batch_id: str | None = None,
        locale: str | None = None,
        transport: str | None = None,
    ) -> int:
        row_id = await self.conn.insert_returning_id(
            """
            INSERT INTO message_logs (
                user_id, recipient, channel, provider, mode, body_preview,
                status, provider_message_id, error_message, batch_id,
                locale, transport, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                recipient,
                channel,
                provider,
                mode,
                body_preview[:160],
                status,
                provider_message_id,
                error_message,
                batch_id,
                locale,
                transport,
                utcnow_iso(),
            ),
        )
        await self.conn.commit()
        return row_id

    async def list_user_logs(
        self, user_id: int, limit: int = 20, status: str | None = None
    ) -> list[dict[str, Any]]:
        if status:
            return await self.conn.fetchall(
                """
                SELECT * FROM message_logs
                WHERE user_id = ? AND status = ?
                ORDER BY id DESC LIMIT ?
                """,
                (user_id, status, limit),
            )
        return await self.conn.fetchall(
            "SELECT * FROM message_logs WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        )

    async def count_recent_requests(self, user_id: int, since_iso: str) -> int:
        row = await self.conn.fetchone(
            "SELECT COUNT(*) AS cnt FROM message_logs WHERE user_id = ? AND created_at >= ?",
            (user_id, since_iso),
        )
        return int(row["cnt"]) if row else 0

    # ------------------------------------------------------------------
    # OTP Challenges (Legitimate 2FA verification)
    # ------------------------------------------------------------------
    async def create_otp_challenge(
        self, user_id: int, recipient: str, code_hash: str, expires_at_iso: str
    ) -> int:
        await self.conn.execute(
            """
            UPDATE otp_challenges
            SET status = 'superseded'
            WHERE user_id = ? AND recipient = ? AND status = 'pending'
            """,
            (user_id, recipient),
        )
        row_id = await self.conn.insert_returning_id(
            """
            INSERT INTO otp_challenges (user_id, recipient, code_hash, expires_at, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, recipient, code_hash, expires_at_iso, utcnow_iso()),
        )
        await self.conn.commit()
        return row_id

    async def get_active_otp(self, user_id: int, recipient: str) -> dict[str, Any] | None:
        return await self.conn.fetchone(
            """
            SELECT * FROM otp_challenges
            WHERE user_id = ? AND recipient = ? AND status = 'pending'
            ORDER BY id DESC LIMIT 1
            """,
            (user_id, recipient),
        )

    async def update_otp_attempt(
        self, challenge_id: int, attempts: int, status: str, verified: bool = False
    ) -> None:
        verified_at = utcnow_iso() if verified else None
        await self.conn.execute(
            """
            UPDATE otp_challenges
            SET attempts = ?, status = ?, verified_at = COALESCE(?, verified_at)
            WHERE id = ?
            """,
            (attempts, status, verified_at, challenge_id),
        )
        await self.conn.commit()

    # ------------------------------------------------------------------
    # Global Stats (Admin)
    # ------------------------------------------------------------------
    async def get_global_stats(self) -> dict[str, int]:
        stats: dict[str, int] = {}
        queries = {
            "total_users": "SELECT COUNT(*) AS cnt FROM users",
            "active_keys": "SELECT COUNT(*) AS cnt FROM api_keys WHERE is_revoked = 0 AND redeemed_by IS NOT NULL",
            "unused_keys": "SELECT COUNT(*) AS cnt FROM api_keys WHERE is_revoked = 0 AND redeemed_by IS NULL",
            "pending_payments": "SELECT COUNT(*) AS cnt FROM payment_requests WHERE status = 'pending'",
            "total_contacts": "SELECT COUNT(*) AS cnt FROM contacts WHERE consent_status = 'opted_in'",
            "total_sent": "SELECT COUNT(*) AS cnt FROM message_logs WHERE status = 'sent'",
            "total_failed": "SELECT COUNT(*) AS cnt FROM message_logs WHERE status != 'sent'",
            "gift_users": "SELECT COUNT(*) AS cnt FROM gift_redemptions",
            "running_batches": "SELECT COUNT(*) AS cnt FROM batches WHERE status = 'running'",
        }
        for name, sql in queries.items():
            row = await self.conn.fetchone(sql)
            stats[name] = int(row["cnt"]) if row else 0
        return stats