"""Tests for bilingual i18n strings, keyboards, and app builder validation."""

from __future__ import annotations

from pathlib import Path
import pytest

from main import build_application
from peradox.config import Settings
from peradox.db.database import Database, POSTGRES_SCHEMA_STATEMENTS, _translate_placeholders
from peradox.i18n import STRINGS, t
from peradox.keyboards import (
    BTN_AUTOCREATE,
    BTN_RECOVERY,
    build_admins_keyboard,
    build_channel_gate_keyboard,
    build_help_keyboard,
    build_main_reply_keyboard,
    build_menu_keyboard,
    build_paywall_keyboard,
    build_recovery_keyboard,
)
from tests.test_database_and_keys import make_settings


def test_bilingual_string_parity() -> None:
    assert set(STRINGS["en"].keys()) == set(STRINGS["bn"].keys())
    assert "Peradox" in t("en", "welcome_hub", bot_name="Peradox")
    assert "Peradox" in t("bn", "welcome_hub", bot_name="Peradox")
    assert "@amlan110" in t("en", "trial_exhausted", price="$6 USDT / 7 days", admin="@amlan110", channel="@channel")


def test_keyboards_build() -> None:
    rk = build_main_reply_keyboard()
    assert len(rk.keyboard) == 4
    assert rk.keyboard[0][0].text == BTN_RECOVERY
    assert rk.keyboard[1][0].text == BTN_AUTOCREATE
    assert rk.keyboard[1][0].style == "success"
    assert rk.keyboard[2][0].style is None
    assert len(build_recovery_keyboard().inline_keyboard) == 4
    assert len(build_menu_keyboard().inline_keyboard) == 6
    assert len(build_help_keyboard().inline_keyboard) == 3
    assert len(build_admins_keyboard().inline_keyboard) == 3
    assert len(build_channel_gate_keyboard("https://t.me/example").inline_keyboard) == 2
    assert len(build_paywall_keyboard().inline_keyboard) == 5


def test_build_application_requires_real_token(tmp_path: Path) -> None:
    bad = make_settings(tmp_path, bot_token="123456789:replace-with-your-botfather-token")
    with pytest.raises(ValueError, match="BOT_TOKEN"):
        build_application(bad)

    good = make_settings(tmp_path, bot_token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11")
    app = build_application(good)
    assert app is not None


def test_postgres_and_render_env_parsing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("BOT_TOKEN", "123456:TEST_TOKEN_FOR_RENDER")
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@host:5432/db?sslmode=require")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://peradox-bot.onrender.com/")
    monkeypatch.setenv("PORT", "10000")
    monkeypatch.delenv("WEBHOOK_URL", raising=False)

    s = Settings.from_env(env_file=tmp_path / "missing.env")
    assert s.database_url.startswith("postgresql://")
    assert s.webhook_url == "https://peradox-bot.onrender.com"
    assert s.port == 10000
    assert len(s.webhook_secret) == 32

    db = Database(s.database_path, database_url=s.database_url)
    assert db.backend_name == "postgres"
    assert _translate_placeholders("SELECT * FROM users WHERE user_id = ? AND language = ?") == (
        "SELECT * FROM users WHERE user_id = %s AND language = %s"
    )
    assert len(POSTGRES_SCHEMA_STATEMENTS) >= 6