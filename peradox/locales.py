"""Recovery-flow locale catalogue (Meta underscore codes)."""

from __future__ import annotations

import secrets

RECOVERY_LOCALES: tuple[tuple[str, str, str], ...] = (
    ("en_US", "English (US)", "🇺🇸"), ("en_GB", "English (UK)", "🇬🇧"),
    ("en_AU", "English (AU)", "🇦🇺"), ("ar_AR", "العربية", "🌍"),
    ("bn_BD", "বাংলা (BD)", "🇧🇩"), ("bn_IN", "বাংলা (IN)", "🇮🇳"),
    ("hi_IN", "हिन्दी", "🇮🇳"), ("ur_PK", "اردو", "🇵🇰"),
    ("fa_IR", "فارسی", "🇮🇷"), ("id_ID", "Bahasa Indonesia", "🇮🇩"),
    ("ms_MY", "Bahasa Melayu", "🇲🇾"), ("vi_VN", "Tiếng Việt", "🇻🇳"),
    ("th_TH", "ไทย", "🇹🇭"), ("km_KH", "ខ្មែរ", "🇰🇭"),
    ("lo_LA", "ລາວ", "🇱🇦"), ("my_MM", "မြန်မာ", "🇲🇲"),
    ("si_LK", "සිංහල", "🇱🇰"), ("ta_IN", "தமிழ்", "🇮🇳"),
    ("te_IN", "తెలుగు", "🇮🇳"), ("ml_IN", "മലയാളം", "🇮🇳"),
    ("kn_IN", "ಕನ್ನಡ", "🇮🇳"), ("gu_IN", "ગુજરાતી", "🇮🇳"),
    ("mr_IN", "मराठी", "🇮🇳"), ("pa_IN", "ਪੰਜਾਬੀ", "🇮🇳"),
    ("ne_NP", "नेपाली", "🇳🇵"), ("tr_TR", "Türkçe", "🇹🇷"),
    ("pt_BR", "Português (BR)", "🇧🇷"), ("pt_PT", "Português (PT)", "🇵🇹"),
    ("es_ES", "Español (ES)", "🇪🇸"), ("es_LA", "Español (LatAm)", "🌎"),
    ("fr_FR", "Français", "🇫🇷"), ("fr_ML", "Français (Mali)", "🇲🇱"),
    ("fr_CI", "Français (Côte d'Ivoire)", "🇨🇮"), ("fr_SN", "Français (Sénégal)", "🇸🇳"),
    ("fr_DZ", "Français (Algérie)", "🇩🇿"), ("fr_MA", "Français (Maroc)", "🇲🇦"),
    ("de_DE", "Deutsch", "🇩🇪"),
    ("it_IT", "Italiano", "🇮🇹"), ("nl_NL", "Nederlands", "🇳🇱"),
    ("pl_PL", "Polski", "🇵🇱"), ("ru_RU", "Русский", "🇷🇺"),
    ("uk_UA", "Українська", "🇺🇦"), ("ro_RO", "Română", "🇷🇴"),
    ("el_GR", "Ελληνικά", "🇬🇷"), ("cs_CZ", "Čeština", "🇨🇿"),
    ("sk_SK", "Slovenčina", "🇸🇰"), ("hu_HU", "Magyar", "🇭🇺"),
    ("bg_BG", "Български", "🇧🇬"), ("hr_HR", "Hrvatski", "🇭🇷"),
    ("sr_RS", "Српски", "🇷🇸"), ("sl_SI", "Slovenščina", "🇸🇮"),
    ("lt_LT", "Lietuvių", "🇱🇹"), ("lv_LV", "Latviešu", "🇱🇻"),
    ("et_EE", "Eesti", "🇪🇪"), ("fi_FI", "Suomi", "🇫🇮"),
    ("sv_SE", "Svenska", "🇸🇪"), ("da_DK", "Dansk", "🇩🇰"),
    ("nb_NO", "Norsk", "🇳🇴"), ("is_IS", "Íslenska", "🇮🇸"),
    ("he_IL", "עברית", "🇮🇱"), ("ka_GE", "ქართული", "🇬🇪"),
    ("hy_AM", "Հայերեն", "🇦🇲"), ("az_AZ", "Azərbaycan", "🇦🇿"),
    ("kk_KZ", "Қазақша", "🇰🇿"), ("uz_UZ", "Oʻzbek", "🇺🇿"),
    ("ky_KG", "Кыргызча", "🇰🇬"), ("tg_TJ", "Тоҷикӣ", "🇹🇯"),
    ("mn_MN", "Монгол", "🇲🇳"), ("sq_AL", "Shqip", "🇦🇱"),
    ("mk_MK", "Македонски", "🇲🇰"), ("bs_BA", "Bosanski", "🇧🇦"),
    ("ga_IE", "Gaeilge", "🇮🇪"), ("cy_GB", "Cymraeg", "🏴"),
    ("mt_MT", "Malti", "🇲🇹"), ("af_ZA", "Afrikaans", "🇿🇦"),
    ("sw_KE", "Kiswahili", "🇰🇪"), ("am_ET", "አማርኛ", "🇪🇹"),
    ("so_SO", "Soomaali", "🇸🇴"), ("ha_NG", "Hausa", "🇳🇬"),
    ("yo_NG", "Yorùbá", "🇳🇬"), ("zu_ZA", "isiZulu", "🇿🇦"),
)

LOCALE_CODES = frozenset(code for code, _, _ in RECOVERY_LOCALES)
LOCALE_LABELS = {code: label for code, label, _ in RECOVERY_LOCALES}
_LOCALE_TUPLE = tuple(LOCALE_CODES)
DEFAULT_LOCALE = "en_US"
PER_PAGE = 12


def resolve_locale(mode: str, chosen: str | None) -> str:
    if mode == "random":
        return secrets.choice(_LOCALE_TUPLE)
    if chosen in LOCALE_CODES:
        return chosen
    return DEFAULT_LOCALE


def bcp47(code: str) -> str:
    return code.replace("_", "-")


def page_count() -> int:
    return max(1, -(-len(RECOVERY_LOCALES) // PER_PAGE))


def clamp_page(page: int) -> int:
    return min(max(0, page), page_count() - 1)


def page_slice(page: int) -> list[tuple[str, str, str]]:
    start = clamp_page(page) * PER_PAGE
    return list(RECOVERY_LOCALES[start:start + PER_PAGE])