"""Application configuration loaded from environment variables."""

from __future__ import annotations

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
    playwright_proxy: str = ""
    default_locale: str = "en_US"
    default_locale_mode: str = "normal"
    default_transport: str = "m"
    bulk_max_rows: int = 5000
    bulk_max_bytes: int = 524288
    bulk_concurrency: int = 60
    bulk_rpm_per_ip: int = 8
    bulk_probe_count: int = 12
    bulk_min_distinct_ips: int = 2
    playwright_timeout: float = 25.0
    channel_bonus: int = 25
    gift_key_code: str = "PRX-AM00-SI11-PX10"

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

        return cls(
            bot_token=bot_token,
            bot_name=os.getenv("BOT_NAME", "Peradox").strip() or "Peradox",
            admin_contact=os.getenv("ADMIN_CONTACT", "@amlan110").strip() or "@amlan110",
            admin_usernames=_parse_admin_usernames(os.getenv("ADMIN_USERNAMES", "amlan110")),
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
            rate_limit_per_minute=max(1, int(os.getenv("RATE_LIMIT_PER_MINUTE", "5000"))),
            playwright_proxy=os.getenv("PLAYWRIGHT_PROXY", "").strip(),
            playwright_timeout=max(3.0, float(os.getenv("PLAYWRIGHT_TIMEOUT", "25"))),
            default_locale=os.getenv("DEFAULT_LOCALE", "en_US").strip() or "en_US",
            default_locale_mode=os.getenv("DEFAULT_LOCALE_MODE", "normal").strip(),
            default_transport=os.getenv("DEFAULT_TRANSPORT", "m").strip(),
            bulk_max_rows=max(1, int(os.getenv("BULK_MAX_ROWS", "5000"))),
            bulk_max_bytes=max(1024, int(os.getenv("BULK_MAX_BYTES", "524288"))),
            bulk_concurrency=max(1, min(120, int(os.getenv("BULK_CONCURRENCY", "60")))),
            bulk_rpm_per_ip=max(1, min(30, int(os.getenv("BULK_RPM_PER_IP", "8")))),
            bulk_probe_count=max(2, int(os.getenv("BULK_PROBE_COUNT", "12"))),
            bulk_min_distinct_ips=max(1, int(os.getenv("BULK_MIN_DISTINCT_IPS", "2"))),
            channel_bonus=max(0, int(os.getenv("CHANNEL_BONUS", "25"))),
            gift_key_code=os.getenv("GIFT_KEY_CODE", "PRX-AM00-SI11-PX10").strip().upper()
            or "PRX-AM00-SI11-PX10",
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