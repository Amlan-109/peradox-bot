"""Guards for the recovery-locale catalogue."""

from __future__ import annotations

from peradox.locales import LOCALE_CODES, RECOVERY_LOCALES, page_count, resolve_locale


def test_catalogue_size_and_uniqueness() -> None:
    assert len(RECOVERY_LOCALES) == 81
    assert len(LOCALE_CODES) == 81


def test_default_locale_present() -> None:
    assert "en_US" in LOCALE_CODES


def test_random_locale_is_in_set() -> None:
    for _ in range(50):
        assert resolve_locale("random", None) in LOCALE_CODES


def test_custom_falls_back_when_unknown() -> None:
    assert resolve_locale("custom", "xx_XX") == "en_US"
    assert resolve_locale("custom", "ar_AR") == "ar_AR"


def test_pages_cover_every_entry() -> None:
    assert page_count() == 7