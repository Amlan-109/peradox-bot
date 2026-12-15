"""Recovery-flow locale catalogue (Meta underscore codes)."""
from __future__ import annotations
import secrets

RECOVERY_LOCALES: tuple[tuple[str, str, str], ...] = (
    ("en_US", "English (US)", "🇺🇸"), ("en_GB", "English (UK)", "🇬🇧"),
    ("ar_AR", "العربية", "🌍"), ("bn_BD", "বাংলা (BD)", "🇧🇩"), ("bn_IN", "বাংলা (IN)", "🇮🇳"),
    ("hi_IN", "हिन्दी", "🇮🇳"), ("id_ID", "Bahasa Indonesia", "🇮🇩"), ("vi_VN", "Tiếng Việt", "🇻🇳"),
    ("tr_TR", "Türkçe", "🇹🇷"), ("pt_BR", "Português (BR)", "🇧🇷"), ("es_ES", "Español", "🇪🇸"),
    ("ru_RU", "Русский", "🇷🇺"), ("ur_PK", "اردو", "🇵🇰"), ("fa_IR", "فارسی", "🇮🇷"),
    # …fill to 76 from the reference grid
)
LOCALE_CODES = frozenset(c for c, _, _ in RECOVERY_LOCALES)
DEFAULT_LOCALE = "en_US"


def resolve_locale(mode: str, chosen: str | None) -> str:
    if mode == "random":
        return secrets.choice(tuple(LOCALE_CODES))
    if mode == "custom" and chosen in LOCALE_CODES:
        return chosen
    return DEFAULT_LOCALE


def bcp47(code: str) -> str:
    return code.replace("_", "-")