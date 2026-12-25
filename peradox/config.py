"""Application configuration loaded from environment variables."""

from __future__ import annotations

import base64
import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv


def _parse_admin_ids(raw: str) -> tuple[int, ...]:
    ids: list[int] = []
    for part in raw.split(","):
        cleaned = part.strip()
        if cleaned:
            try:
                ids.append(int(cleaned))
            except ValueError:
                continue
    return tuple(ids)


def _parse_admin_usernames(raw: str) -> tuple[str, ...]:
    names: list[str] = []
    for part in raw.split(","):
        cleaned = part.strip().lstrip("@").lower()
        if cleaned:
            names.append(cleaned)
    return tuple(names)


def _parse_bool(raw: str | None, default: bool = True) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _derive_fernet_key(bot_token: str) -> str:
    """Stable urlsafe-base64 Fernet key derived from the bot token."""
    digest = hashlib.sha256(f"peradox-proxy::{bot_token}".encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii")


@dataclass(frozen=True)
class Plan:
    """A sellable subscription tier."""

    code: str
    days: int
    price_usd: int

    @property
    def price_label(self) -> str:
        return f"${self.price_usd} USDT / {self.days} days"

    @property
    def short_label(self) -> str:
        return f"${self.price_usd} · {self.days}d"


PLANS: tuple[Plan, ...] = (
    Plan("7d", 7, 6),
    Plan("15d", 15, 10),
    Plan("30d", 30, 18),
)

PLANS_BY_CODE: dict[str, Plan] = {plan.code: plan for plan in PLANS}

DEFAULT_PLAN_CODE = "7d"

BULK_ENGINES = frozenset({"http", "playwright"})
POOL_MODES = frozenset({"per_number", "fixed"})


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings for Peradox."""

    bot_token: str
    bot_name: str
    admin_contact: str
    admin_usernames: tuple[str, ...]
    admin_ids: tuple[int, ...]
    required_channel_id: str
    required_channel_url: str
    free_trial_limit: int
    weekly_plan_price_label: str
    database_url: str
    database_path: Path
    reports_dir: Path
    webhook_url: str
    webhook_secret: str
    port: int
    sms_provider: str
    twilio_account_sid: str
    twilio_auth_token: str
    twilio_from_number: str
    custom_sms_webhook_url: str
    custom_sms_webhook_token: str
    require_opt_in: bool
    rate_limit_per_minute: int
    fernet_key: str
    bulk_engine: str
    pool_mode: str
    max_inflight: int
    warm_sessions: bool
    stop_min_done: int
    pool_size: int
    rate_per_slot: int
    retry_max: int
    progress_ms: int
    max_active_per_user: int
    direct_concurrency: int
    bulk_geo: str
    http_timeout: float
    inflight_ttl: int
    playwright_proxy: str = ""
    admin_contact_2: str = "@SOAIBISLAM07"
    default_locale: str = "en_US"
    default_locale_mode: str = "normal"
    default_transport: str = "mbasic"
    bulk_max_rows: int = 3000
    bulk_max_bytes: int = 2097152
    bulk_concurrency: int = 30
    context_reuse: int = 100
    playwright_timeout: float = 60.0
    playwright_goto_timeout: float = 40.0
    channel_bonus: int = 25
    gift_key_code: str = ""

    @classmethod
    def from_env(cls, env_file: str | Path | None = None) -> "Settings":
        """Load settings from `.env` and process environment."""
        if env_file:
            load_dotenv(dotenv_path=env_file, override=False)
        else:
            load_dotenv(override=False)

        db_url = os.getenv("DATABASE_URL", "").strip()
        if db_url.startswith("postgres://"):
            db_url = "postgresql://" + db_url[len("postgres://"):]
        db_path = Path(os.getenv("DATABASE_PATH", "data/peradox.db"))
        reports_dir = Path(os.getenv("REPORTS_DIR", "data/reports"))
        bot_token = os.getenv("BOT_TOKEN", "").strip()
        webhook_url = (
            os.getenv("WEBHOOK_URL", "").strip()
            or os.getenv("RENDER_EXTERNAL_URL", "").strip()
        ).rstrip("/")
        webhook_secret = os.getenv("WEBHOOK_SECRET", "").strip()
        if not webhook_secret and bot_token:
            webhook_secret = hashlib.sha256(bot_token.encode("utf-8")).hexdigest()[:32]

        engine = os.getenv("BULK_ENGINE", "http").strip().lower()
        if engine not in BULK_ENGINES:
            engine = "http"

        pool_mode = os.getenv("POOL_MODE", "per_number").strip().lower()
        if pool_mode not in POOL_MODES:
            pool_mode = "per_number"

        fernet_key = os.getenv("FERNET_KEY", "").strip() or _derive_fernet_key(bot_token)

        return cls(
            bot_token=bot_token,
            bot_name=os.getenv("BOT_NAME", "Peradox").strip() or "Peradox",
            admin_contact=os.getenv("ADMIN_CONTACT", "@amlan110").strip() or "@amlan110",
            admin_contact_2=os.getenv("ADMIN_CONTACT_2", "@soaibislam07").strip() or "@soaibislam07",
            admin_usernames=_parse_admin_usernames(
                os.getenv("ADMIN_USERNAMES", "amlan110,soaibislam07")
            ),
            admin_ids=_parse_admin_ids(os.getenv("ADMIN_IDS", "")),
            required_channel_id=os.getenv("REQUIRED_CHANNEL_ID", "").strip(),
            required_channel_url=os.getenv("REQUIRED_CHANNEL_URL", "").strip(),
            free_trial_limit=max(0, int(os.getenv("FREE_TRIAL_LIMIT", "25"))),
            weekly_plan_price_label=os.getenv("WEEKLY_PLAN_PRICE_LABEL", PLANS[0].price_label).strip(),
            database_url=db_url,
            database_path=db_path,
            reports_dir=reports_dir,
            webhook_url=webhook_url,
            webhook_secret=webhook_secret,
            port=max(1, int(os.getenv("PORT", "8080"))),
            sms_provider=os.getenv("SMS_PROVIDER", "sandbox").strip().lower() or "sandbox",
            twilio_account_sid=os.getenv("TWILIO_ACCOUNT_SID", "").strip(),
            twilio_auth_token=os.getenv("TWILIO_AUTH_TOKEN", "").strip(),
            twilio_from_number=os.getenv("TWILIO_FROM_NUMBER", "").strip(),
            custom_sms_webhook_url=os.getenv("CUSTOM_SMS_WEBHOOK_URL", "").strip(),
            custom_sms_webhook_token=os.getenv("CUSTOM_SMS_WEBHOOK_TOKEN", "").strip(),
            require_opt_in=_parse_bool(os.getenv("REQUIRE_OPT_IN"), default=True),
            rate_limit_per_minute=max(1, int(os.getenv("RATE_LIMIT_PER_MINUTE", "600"))),
            fernet_key=fernet_key,
            bulk_engine=engine,
            pool_mode=pool_mode,
            max_inflight=max(1, min(500, int(os.getenv("MAX_INFLIGHT", "40")))),
            warm_sessions=_parse_bool(os.getenv("WARM_SESSIONS"), default=True),
            stop_min_done=max(5, int(os.getenv("STOP_MIN_DONE", "20"))),
            pool_size=max(1, min(1000, int(os.getenv("POOL_SIZE", "250")))),
            rate_per_slot=max(1, min(120, int(os.getenv("RATE_PER_SLOT", "8")))),
            retry_max=max(0, min(5, int(os.getenv("RETRY_MAX", "1")))),
            progress_ms=max(1000, int(os.getenv("PROGRESS_MS", "2500"))),
            max_active_per_user=max(1, int(os.getenv("MAX_ACTIVE_PER_USER", "1"))),
            direct_concurrency=max(1, min(20, int(os.getenv("DIRECT_CONCURRENCY", "8")))),
            bulk_geo=os.getenv("BULK_GEO", "").strip().upper(),
            http_timeout=max(5.0, float(os.getenv("HTTP_TIMEOUT", "15"))),
            inflight_ttl=max(60, int(os.getenv("INFLIGHT_TTL", "300"))),
            playwright_proxy=os.getenv("PLAYWRIGHT_PROXY", "").strip(),
            playwright_timeout=max(3.0, float(os.getenv("PLAYWRIGHT_TIMEOUT", "60"))),
            playwright_goto_timeout=max(3.0, float(os.getenv("PLAYWRIGHT_GOTO_TIMEOUT", "40"))),
            default_locale=os.getenv("DEFAULT_LOCALE", "en_US").strip() or "en_US",
            default_locale_mode=os.getenv("DEFAULT_LOCALE_MODE", "normal").strip(),
            default_transport=os.getenv("DEFAULT_TRANSPORT", "mbasic").strip(),
            bulk_max_rows=max(1, int(os.getenv("BULK_MAX_ROWS", "3000"))),
            bulk_max_bytes=max(1024, int(os.getenv("BULK_MAX_BYTES", "2097152"))),
            bulk_concurrency=max(1, min(60, int(os.getenv("BULK_CONCURRENCY", "30")))),
            context_reuse=max(1, int(os.getenv("PLAYWRIGHT_CONTEXT_REUSE", "100"))),
            channel_bonus=max(0, int(os.getenv("CHANNEL_BONUS", "25"))),
            gift_key_code=os.getenv("GIFT_KEY_CODE", "").strip().upper(),
        )

    def ensure_directories(self) -> None:
        """Create parent directories for SQLite database and generated reports."""
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def plan(self, code: str | None) -> Plan:
        """Resolve a plan code, falling back to the cheapest tier."""
        return PLANS_BY_CODE.get((code or "").strip().lower(), PLANS_BY_CODE[DEFAULT_PLAN_CODE])

    @property
    def cheapest_plan(self) -> Plan:
        return PLANS[0]

    @property
    def admin_contacts(self) -> str:
        """All operator handles, for user-facing contact lines."""
        handles = [self.admin_contact, self.admin_contact_2]
        return " or ".join(dict.fromkeys(h for h in handles if h))

    def is_admin(self, user_id: int | None, username: str | None) -> bool:
        """Return True if the Telegram user matches configured admin IDs or usernames."""
        if user_id is not None and user_id in self.admin_ids:
            return True
        if username:
            return username.strip().lstrip("@").lower() in self.admin_usernames
        return False

    def is_admin_id(self, user_id: int | None) -> bool:
        """ID-only check. Usernames can be released and re-registered by strangers."""
        return user_id is not None and user_id in self.admin_ids