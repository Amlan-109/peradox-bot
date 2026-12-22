"""Async SQLite & PostgreSQL database manager with unified query adapter."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Sequence
import aiosqlite
import psycopg

SQLITE_SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    full_name TEXT,
    language TEXT NOT NULL DEFAULT 'en',
    timezone TEXT NOT NULL DEFAULT 'UTC',
    preferred_channel TEXT NOT NULL DEFAULT 'sms',
    trial_used INTEGER NOT NULL DEFAULT 0,
    bonus_credits INTEGER NOT NULL DEFAULT 0,
    total_sent INTEGER NOT NULL DEFAULT 0,
    total_failed INTEGER NOT NULL DEFAULT 0,
    active_key TEXT,
    is_banned INTEGER NOT NULL DEFAULT 0,
    proxy_mode TEXT NOT NULL DEFAULT 'direct',
    proxy_url TEXT,
    proxy_enc TEXT,
    proxy_region TEXT,
    proxy_updated_at TEXT,
    recovery_mode TEXT NOT NULL DEFAULT 'normal',
    recovery_locale TEXT,
    active_mode TEXT NOT NULL DEFAULT 'fb_official',
    channel_bonus_granted INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS api_keys (
    key_code TEXT PRIMARY KEY,
    plan_name TEXT NOT NULL,
    duration_days INTEGER NOT NULL,
    quota_limit INTEGER,
    quota_used INTEGER NOT NULL DEFAULT 0,
    is_revoked INTEGER NOT NULL DEFAULT 0,
    created_by INTEGER,
    redeemed_by INTEGER,
    redeemed_at TEXT,
    expires_at TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (redeemed_by) REFERENCES users(user_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS gift_redemptions (
    user_id INTEGER PRIMARY KEY,
    code TEXT NOT NULL,
    redeemed_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_user_id INTEGER NOT NULL,
    phone_e164 TEXT NOT NULL,
    label TEXT,
    consent_status TEXT NOT NULL DEFAULT 'opted_in',
    consent_source TEXT NOT NULL DEFAULT 'manual_opt_in',
    consented_at TEXT NOT NULL,
    opted_out_at TEXT,
    UNIQUE(owner_user_id, phone_e164),
    FOREIGN KEY (owner_user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS message_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    recipient TEXT NOT NULL,
    channel TEXT NOT NULL,
    provider TEXT NOT NULL,
    mode TEXT NOT NULL,
    body_preview TEXT NOT NULL,
    status TEXT NOT NULL,
    provider_message_id TEXT,
    error_message TEXT,
    locale TEXT,
    transport TEXT,
    batch_id TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS otp_challenges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    recipient TEXT NOT NULL,
    code_hash TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 5,
    status TEXT NOT NULL DEFAULT 'pending',
    expires_at TEXT NOT NULL,
    verified_at TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS payment_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    plan_name TEXT NOT NULL,
    amount_label TEXT NOT NULL,
    tx_reference TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    issued_key TEXT,
    reviewed_by INTEGER,
    reviewed_at TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS batches (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    geo TEXT NOT NULL,
    engine TEXT NOT NULL DEFAULT 'http',
    locale TEXT,
    status TEXT NOT NULL DEFAULT 'queued',
    total INTEGER NOT NULL,
    processed INTEGER NOT NULL DEFAULT 0,
    ok INTEGER NOT NULL DEFAULT 0,
    quota_consumed INTEGER NOT NULL DEFAULT 0,
    chat_id INTEGER NOT NULL,
    msg_id INTEGER,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS targets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id TEXT NOT NULL,
    number TEXT NOT NULL,
    state TEXT,
    masked TEXT,
    attempts INTEGER NOT NULL DEFAULT 0,
    claimed_at TEXT,
    UNIQUE (batch_id, number),
    FOREIGN KEY (batch_id) REFERENCES batches(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_contacts_owner_phone
    ON contacts(owner_user_id, phone_e164);

CREATE INDEX IF NOT EXISTS idx_logs_user_created
    ON message_logs(user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_logs_batch
    ON message_logs(batch_id);

CREATE INDEX IF NOT EXISTS idx_otp_user_recipient
    ON otp_challenges(user_id, recipient, status);

CREATE INDEX IF NOT EXISTS idx_batches_user_status
    ON batches(user_id, status);

CREATE INDEX IF NOT EXISTS idx_targets_pending
    ON targets(batch_id) WHERE state IS NULL;
"""


POSTGRES_SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS users (
        user_id BIGINT PRIMARY KEY,
        username TEXT,
        full_name TEXT,
        language TEXT NOT NULL DEFAULT 'en',
        timezone TEXT NOT NULL DEFAULT 'UTC',
        preferred_channel TEXT NOT NULL DEFAULT 'sms',
        trial_used INTEGER NOT NULL DEFAULT 0,
        bonus_credits INTEGER NOT NULL DEFAULT 0,
        total_sent INTEGER NOT NULL DEFAULT 0,
        total_failed INTEGER NOT NULL DEFAULT 0,
        active_key TEXT,
        is_banned INTEGER NOT NULL DEFAULT 0,
        proxy_mode TEXT NOT NULL DEFAULT 'direct',
        proxy_url TEXT,
        proxy_enc TEXT,
        proxy_region TEXT,
        proxy_updated_at TEXT,
        recovery_mode TEXT NOT NULL DEFAULT 'normal',
        recovery_locale TEXT,
        active_mode TEXT NOT NULL DEFAULT 'fb_official',
        channel_bonus_granted INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS api_keys (
        key_code TEXT PRIMARY KEY,
        plan_name TEXT NOT NULL,
        duration_days INTEGER NOT NULL,
        quota_limit INTEGER,
        quota_used INTEGER NOT NULL DEFAULT 0,
        is_revoked INTEGER NOT NULL DEFAULT 0,
        created_by BIGINT,
        redeemed_by BIGINT REFERENCES users(user_id) ON DELETE SET NULL,
        redeemed_at TEXT,
        expires_at TEXT,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS gift_redemptions (
        user_id BIGINT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
        code TEXT NOT NULL,
        redeemed_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS contacts (
        id BIGSERIAL PRIMARY KEY,
        owner_user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
        phone_e164 TEXT NOT NULL,
        label TEXT,
        consent_status TEXT NOT NULL DEFAULT 'opted_in',
        consent_source TEXT NOT NULL DEFAULT 'manual_opt_in',
        consented_at TEXT NOT NULL,
        opted_out_at TEXT,
        UNIQUE(owner_user_id, phone_e164)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS message_logs (
        id BIGSERIAL PRIMARY KEY,
        user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
        recipient TEXT NOT NULL,
        channel TEXT NOT NULL,
        provider TEXT NOT NULL,
        mode TEXT NOT NULL,
        body_preview TEXT NOT NULL,
        status TEXT NOT NULL,
        provider_message_id TEXT,
        error_message TEXT,
        locale TEXT,
        transport TEXT,
        batch_id TEXT,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS otp_challenges (
        id BIGSERIAL PRIMARY KEY,
        user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
        recipient TEXT NOT NULL,
        code_hash TEXT NOT NULL,
        attempts INTEGER NOT NULL DEFAULT 0,
        max_attempts INTEGER NOT NULL DEFAULT 5,
        status TEXT NOT NULL DEFAULT 'pending',
        expires_at TEXT NOT NULL,
        verified_at TEXT,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS payment_requests (
        id BIGSERIAL PRIMARY KEY,
        user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
        plan_name TEXT NOT NULL,
        amount_label TEXT NOT NULL,
        tx_reference TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending',
        issued_key TEXT,
        reviewed_by BIGINT,
        reviewed_at TEXT,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS batches (
        id TEXT PRIMARY KEY,
        user_id BIGINT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
        geo TEXT NOT NULL,
        engine TEXT NOT NULL DEFAULT 'http',
        locale TEXT,
        status TEXT NOT NULL DEFAULT 'queued',
        total INTEGER NOT NULL,
        processed INTEGER NOT NULL DEFAULT 0,
        ok INTEGER NOT NULL DEFAULT 0,
        quota_consumed INTEGER NOT NULL DEFAULT 0,
        chat_id BIGINT NOT NULL,
        msg_id BIGINT,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS targets (
        id BIGSERIAL PRIMARY KEY,
        batch_id TEXT NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
        number TEXT NOT NULL,
        state TEXT,
        masked TEXT,
        attempts INTEGER NOT NULL DEFAULT 0,
        claimed_at TEXT,
        UNIQUE (batch_id, number)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_contacts_owner_phone ON contacts(owner_user_id, phone_e164)",
    "CREATE INDEX IF NOT EXISTS idx_logs_user_created ON message_logs(user_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_logs_batch ON message_logs(batch_id)",
    "CREATE INDEX IF NOT EXISTS idx_otp_user_recipient ON otp_challenges(user_id, recipient, status)",
    "CREATE INDEX IF NOT EXISTS idx_batches_user_status ON batches(user_id, status)",
    "CREATE INDEX IF NOT EXISTS idx_targets_pending ON targets(batch_id) WHERE state IS NULL",
]


def _translate_placeholders(sql: str) -> str:
    """Translate SQLite `?` positional placeholders to PostgreSQL `%s`."""
    return sql.replace("?", "%s")


SETTING_COLUMNS = [
    ("proxy_mode", "TEXT NOT NULL DEFAULT 'direct'"),
    ("proxy_url", "TEXT"),
    ("proxy_enc", "TEXT"),
    ("proxy_region", "TEXT"),
    ("proxy_updated_at", "TEXT"),
    ("recovery_mode", "TEXT NOT NULL DEFAULT 'normal'"),
    ("recovery_locale", "TEXT"),
    ("active_mode", "TEXT NOT NULL DEFAULT 'fb_official'"),
    ("channel_bonus_granted", "INTEGER NOT NULL DEFAULT 0"),
]
LOG_COLUMNS = [
    ("locale", "TEXT"),
    ("transport", "TEXT"),
    ("batch_id", "TEXT"),
]


async def _migrate(raw: Any, backend: str) -> None:
    """Add settings and log-evidence columns to pre-existing databases (idempotent)."""
    for table, columns in (("users", SETTING_COLUMNS), ("message_logs", LOG_COLUMNS)):
        for name, ddl in columns:
            if backend == "postgres":
                await raw.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {name} {ddl}")
            else:
                try:
                    await raw.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
                except Exception:  # noqa: BLE001 - column already present
                    pass
    await raw.commit()


class DBConnection:
    """Unified async connection wrapper over aiosqlite or psycopg."""

    def __init__(self, backend: str, raw_conn: Any, owner: "Database | None" = None) -> None:
        self.backend = backend
        self.raw_conn = raw_conn
        self._owner = owner

    async def _run(self, op):
        """Run a Postgres op, reconnecting once if the socket was dropped."""
        if self.backend != "postgres":
            return await op()
        try:
            return await op()
        except (psycopg.OperationalError, psycopg.InterfaceError):
            if self._owner is None:
                raise
            self.raw_conn = await self._owner._open_postgres()
            return await op()

    async def execute(self, sql: str, params: Sequence[Any] = ()) -> int:
        async def _op() -> int:
            if self.backend == "postgres":
                cur = await self.raw_conn.execute(_translate_placeholders(sql), tuple(params))
                return int(cur.rowcount or 0)
            cur = await self.raw_conn.execute(sql, tuple(params))
            return int(cur.rowcount or 0)

        return await self._run(_op)

    async def executemany(self, sql: str, seq: Sequence[Sequence[Any]]) -> int:
        """Bulk insert. SQLite uses executemany; Postgres batches through execute."""
        rows = [tuple(r) for r in seq]
        if not rows:
            return 0

        async def _op() -> int:
            if self.backend == "postgres":
                pg_sql = _translate_placeholders(sql)
                async with self.raw_conn.cursor() as cur:
                    await cur.executemany(pg_sql, rows)
                    return int(cur.rowcount or 0)
            cur = await self.raw_conn.executemany(sql, rows)
            return int(cur.rowcount or 0)

        return await self._run(_op)

    async def insert_returning_id(self, sql: str, params: Sequence[Any] = ()) -> int:
        async def _op() -> int:
            if self.backend == "postgres":
                pg_sql = _translate_placeholders(sql).rstrip().rstrip(";") + " RETURNING id"
                cur = await self.raw_conn.execute(pg_sql, tuple(params))
                row = await cur.fetchone()
                assert row is not None
                return int(row["id"])
            cur = await self.raw_conn.execute(sql, tuple(params))
            assert cur.lastrowid is not None
            return int(cur.lastrowid)

        return await self._run(_op)

    async def fetchone(self, sql: str, params: Sequence[Any] = ()) -> dict[str, Any] | None:
        async def _op() -> dict[str, Any] | None:
            if self.backend == "postgres":
                cur = await self.raw_conn.execute(_translate_placeholders(sql), tuple(params))
                row = await cur.fetchone()
                return dict(row) if row is not None else None
            async with self.raw_conn.execute(sql, tuple(params)) as cur:
                row = await cur.fetchone()
                return dict(row) if row is not None else None

        return await self._run(_op)

    async def fetchall(self, sql: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
        async def _op() -> list[dict[str, Any]]:
            if self.backend == "postgres":
                cur = await self.raw_conn.execute(_translate_placeholders(sql), tuple(params))
                rows = await cur.fetchall()
                return [dict(r) for r in rows]
            async with self.raw_conn.execute(sql, tuple(params)) as cur:
                rows = await cur.fetchall()
                return [dict(r) for r in rows]

        return await self._run(_op)

    async def commit(self) -> None:
        async def _op() -> None:
            await self.raw_conn.commit()

        await self._run(_op)

    async def close(self) -> None:
        await self.raw_conn.close()


class Database:
    """Async database lifecycle manager (PostgreSQL when database_url is set, else SQLite)."""

    def __init__(self, db_path: str | Path, database_url: str = "") -> None:
        self.db_path = Path(db_path)
        self.database_url = database_url.strip()
        self._wrapper: DBConnection | None = None

    @property
    def backend_name(self) -> str:
        return "postgres" if self.database_url else "sqlite"

    async def _open_postgres(self) -> Any:
        """Open a fresh Postgres connection and make sure the schema exists."""
        from psycopg.rows import dict_row

        raw = await psycopg.AsyncConnection.connect(
            self.database_url,
            row_factory=dict_row,
            autocommit=False,
        )
        for stmt in POSTGRES_SCHEMA_STATEMENTS:
            await raw.execute(stmt)
        await raw.commit()
        await _migrate(raw, "postgres")
        return raw

    async def connect(self) -> DBConnection:
        if self._wrapper is not None:
            return self._wrapper

        if self.database_url:
            raw = await self._open_postgres()
            self._wrapper = DBConnection("postgres", raw, owner=self)
            return self._wrapper

        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        raw_sqlite = await aiosqlite.connect(str(self.db_path))
        raw_sqlite.row_factory = aiosqlite.Row
        await raw_sqlite.executescript(SQLITE_SCHEMA_SQL)
        await raw_sqlite.commit()
        await _migrate(raw_sqlite, "sqlite")
        self._wrapper = DBConnection("sqlite", raw_sqlite, owner=self)
        return self._wrapper

    @property
    def conn(self) -> DBConnection:
        if self._wrapper is None:
            raise RuntimeError("Database is not connected. Call connect() first.")
        return self._wrapper

    async def close(self) -> None:
        if self._wrapper is not None:
            await self._wrapper.close()
            self._wrapper = None