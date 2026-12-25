"""Geo profiles: proxy country, Accept-Language, and FB locale must agree."""

from __future__ import annotations

from dataclasses import dataclass

import phonenumbers

from peradox.locales import DEFAULT_LOCALE, LOCALE_CODES


@dataclass(frozen=True)
class GeoProfile:
    """One coherent geo identity for a batch."""

    region: str        # ISO-3166 alpha-2, also the phonenumbers region
    proxy_cc: str      # value substituted into {cc} in a gateway template
    accept_lang: str
    locale: str        # Meta underscore locale, e.g. fr_FR

    @property
    def label(self) -> str:
        return f"{self.region} · {self.locale}"


def _p(region: str, lang: str, locale: str) -> GeoProfile:
    cc = region.lower()
    return GeoProfile(
        region=region,
        proxy_cc=cc,
        accept_lang=f"{lang}-{region},{lang};q=0.9",
        locale=locale,
    )


GEO: dict[str, GeoProfile] = {
    "US": _p("US", "en", "en_US"),
    "GB": _p("GB", "en", "en_GB"),
    "NG": _p("NG", "en", "en_US"),
    "GH": _p("GH", "en", "en_US"),
    "KE": _p("KE", "en", "en_US"),
    "ZA": _p("ZA", "en", "en_US"),
    "IN": _p("IN", "hi", "hi_IN"),
    "BD": _p("BD", "bn", "bn_BD"),
    "PK": _p("PK", "ur", "ur_PK"),
    "ID": _p("ID", "id", "id_ID"),
    "PH": _p("PH", "en", "en_US"),
    "MY": _p("MY", "ms", "ms_MY"),
    "TH": _p("TH", "th", "th_TH"),
    "VN": _p("VN", "vi", "vi_VN"),
    "BR": _p("BR", "pt", "pt_BR"),
    "MX": _p("MX", "es", "es_LA"),
    "AR": _p("AR", "es", "es_LA"),
    "FR": _p("FR", "fr", "fr_FR"),
    "DE": _p("DE", "de", "de_DE"),
    "IT": _p("IT", "it", "it_IT"),
    "ES": _p("ES", "es", "es_ES"),
    "TR": _p("TR", "tr", "tr_TR"),
    "EG": _p("EG", "ar", "ar_AR"),
    "SA": _p("SA", "ar", "ar_AR"),
    "AE": _p("AE", "ar", "ar_AR"),
    "RU": _p("RU", "ru", "ru_RU"),
    "UA": _p("UA", "uk", "uk_UA"),
    "ML": _p("ML", "fr", "fr_ML"),
    "CI": _p("CI", "fr", "fr_CI"),
    "SN": _p("SN", "fr", "fr_SN"),
    "DZ": _p("DZ", "fr", "fr_DZ"),
    "MA": _p("MA", "fr", "fr_MA"),
    "MN": _p("MN", "mn", "en_US"),
    "KH": _p("KH", "km", "en_KH"),
}

NEUTRAL = GeoProfile(
    region="XX",
    proxy_cc="",
    accept_lang="en-US,en;q=0.9",
    locale=DEFAULT_LOCALE,
)


def flag(region: str | None) -> str:
    """Regional-indicator emoji for an alpha-2 code."""
    region = (region or "").upper()
    if len(region) != 2 or not region.isalpha():
        return "🏳"
    return "".join(chr(0x1F1E6 + ord(ch) - ord("A")) for ch in region)


def dial_code(region: str | None) -> str:
    """`+880` style dial prefix, or empty when unknown."""
    if not region:
        return ""
    code = phonenumbers.country_code_for_region(region.upper())
    return f"+{code}" if code else ""


def region_from_input(text: str | None) -> str | None:
    """Accept `BD`, `bd`, `880` or `+880`."""
    token = (text or "").strip().upper()
    if len(token) == 2 and token.isalpha():
        return token if phonenumbers.country_code_for_region(token) else None
    digits = token.lstrip("+").strip()
    if digits.isdigit():
        return phonenumbers.region_code_for_country_code(int(digits)) or None
    return None


def region_from_settings(stored: dict, fallback: str | None = None) -> str | None:
    """The proxy's country when a custom proxy is active, else the forced geo."""
    if stored.get("proxy_mode") == "custom" and stored.get("proxy_region"):
        return str(stored["proxy_region"]).upper()
    return (fallback or "").upper() or None


def geo_for_region(region: str | None) -> GeoProfile:
    """Curated profile for a region, or a synthesized one for anywhere else."""
    if not region:
        return NEUTRAL
    region = region.upper()
    curated = GEO.get(region)
    if curated is not None:
        return curated
    lang = region.lower()
    return GeoProfile(
        region=region,
        proxy_cc=lang,
        accept_lang=f"{lang}-{region},{lang};q=0.9",
        locale=DEFAULT_LOCALE,
    )


def resolve_geo(
    numbers_region: str | None,
    forced: str | None = None,
    locale_override: str | None = None,
) -> GeoProfile:
    """Pick a profile. A user-chosen locale always wins over the geo default."""
    base = geo_for_region(forced or numbers_region)
    if locale_override and locale_override in LOCALE_CODES:
        return GeoProfile(
            region=base.region,
            proxy_cc=base.proxy_cc,
            accept_lang=base.accept_lang,
            locale=locale_override,
        )
    return base


def modal_region(regions: list[str]) -> str | None:
    """Most common region in the parsed list, ignoring blanks."""
    counts: dict[str, int] = {}
    for region in regions:
        if region:
            counts[region] = counts.get(region, 0) + 1
    if not counts:
        return None
    return max(counts.items(), key=lambda kv: kv[1])[0]